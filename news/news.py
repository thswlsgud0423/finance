"""Phase 2 - News & events: do positive / negative news really move stock prices?

Imitates Tetlock, Saar-Tsechansky & Macskassy (2008, "More Than Words", Journal of Finance):
negative-word share of a firm's news vs its next-day abnormal return, with controls and t-stats.
Run from the repo root:  python -m news.news_test

Pipeline:
    1. fetch_news       get headlines for each stock
    2. score_negativity share of negative words in a headline (Tetlock's measure), 0 ... 1
    3. build_events     one row per (stock, trading day): average negativity of that day's headlines
    4. event_returns    abnormal return = stock minus what the market model expected (MacKinlay 1997)
    5. summarize        regress abnormal return on negativity (+ control: the stock's past return), with t-stats

Re-used from Phase 1 (lazy_prices): prices, Fama-French factors, clustered standard errors.
"""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests

import lazy_prices.lazy_prices as lp   # daily_adjclose, monthly_returns, french_factors, ols_cluster, UNIVERSE_200

HERE = Path(__file__).parent
CACHE = HERE / "cache"        # downloaded news and scores live here (git-ignored)
OUT = HERE / "output"         # charts and CSVs (git-ignored)

WINDOWS = (0, 1, 5, 20)       # look 0, 1, 5, 20 trading days after the news
MARKET = "SPY"                # the "average stock" the market model compares with
BETA_DAYS = 250               # the market model is fitted on this many trading days BEFORE the event (MacKinlay)


# --------------------------------------------------------------------------- #
# 1. News
# --------------------------------------------------------------------------- #
FINNHUB_URL = "https://finnhub.io/api/v1/company-news"
NY = "America/New_York"       # the US market clock: the 4pm close is what matters for timing
PAUSE = 1.1                   # seconds between calls (free plan: 60 calls a minute)
TRUNCATED = 240               # one call returns at most about 250 headlines; at this many we may have lost some


def _parse_finnhub(items: list[dict], ticker: str) -> pd.DataFrame:
    """Turn Finnhub's JSON list into our table. `datetime` is unix seconds in UTC; we convert it to New York time."""
    cols = ["ticker", "published", "headline", "source", "url"]
    if not items:
        return pd.DataFrame(columns=cols)    
    d = pd.DataFrame(items)
    out = pd.DataFrame({
        "ticker": ticker,
        "published": pd.to_datetime(d["datetime"], unit="s", utc=True).dt.tz_convert(NY),
        "headline": d["headline"].fillna("").str.strip(),
        "source": d.get("source", ""),
        "url": d.get("url", ""),
    })
    return out[out.headline != ""][cols]


def _call(ticker: str, d0: pd.Timestamp, d1: pd.Timestamp, key: str) -> list[dict]:
    """One API call for the days d0..d1 (inclusive)."""
    params = {"symbol": ticker, "from": str(d0.date()), "to": str(d1.date()), "token": key}
    for attempt in range(4):
        r = requests.get(FINNHUB_URL, params=params, timeout=30)
        if r.status_code == 429:                       # too many calls: wait and try again
            time.sleep(15 * (attempt + 1))
            continue
        r.raise_for_status()
        time.sleep(PAUSE)
        return r.json()
    raise RuntimeError(f"Finnhub kept refusing {ticker} {d0.date()}..{d1.date()} (rate limit)")


def _news_between(ticker: str, d0: pd.Timestamp, d1: pd.Timestamp, key: str) -> list[dict]:
    """EXERCISE 3 (hardest: a function that calls itself, called "recursion").

    PROBLEM: one API call returns only the ~250 NEWEST headlines. A busy stock has more than that in a month, so the
    OLDEST headlines are silently lost. We can't tell how many we lost, but we CAN tell when we hit the cap.

    IDEA: if a call comes back "full" (len(items) >= TRUNCATED), ask for the first half and the second half of the
    dates separately. If a half is still full, split THAT half again, and so on. Smaller ranges hold fewer headlines.

    STEPS (write them in order):
      1. items = _call(ticker, d0, d1, key)                 # ask for the whole range
      2. if the call is NOT full, or d0 == d1 (one day can't be split): return items
      3. otherwise find the middle day:   mid = d0 + (d1 - d0) // 2
      4. return the first half + the second half, each by calling THIS SAME FUNCTION:
            first half  = days d0 .. mid
            second half = days (mid + 1 day) .. d1          (hint: mid + pd.Timedelta(days=1))
      5. (optional) if one single day is still full, print a warning.

    TEST YOURSELF: `python -m news.news_test`: the "splitting" check pretends to be Finnhub with 400 headlines."""

    items = _call(ticker, d0, d1, key)

    # STOP CONDITION (every recursive function needs one, or it calls itself forever):
    #   - fewer than TRUNCATED headlines came back -> the API was not cut off, we have everything: done.
    #   - d0 == d1 -> the range is a single day and cannot be split any further: take what we got.
    if len(items) < TRUNCATED or d0 == d1:
        return items

    # Otherwise the answer was probably cut off (the OLDEST headlines are missing). Split the dates in two.
    # Example: 1st..31st -> mid = 16th. We halve a WHOLE NUMBER of days: (d1 - d0).days is an int and `//` rounds down.
    # (Halving the Timedelta itself would give 12 hours for a 1-day gap, mid would stop being a whole day, and the
    # function would never reach d0 == d1: endless recursion. The real run caught that; the first test did not.)
    mid = d0 + pd.Timedelta(days=(d1 - d0).days // 2)

    # THE RECURSION: ask the same function about each half. Each half may itself be full and split again,
    # like cutting a pile of papers in two until every pile is small enough to read in one go.
    first_half = _news_between(ticker, d0, mid, key)                           # days d0 .. mid
    # The second half starts one day AFTER mid. Without "+ 1 day", the day `mid` would be fetched twice.
    second_half = _news_between(ticker, mid + pd.Timedelta(days=1), d1, key)   # days mid+1 .. d1

    # Lists add up: [a, b] + [c] = [a, b, c]. Nothing is lost and nothing is counted twice.
    return first_half + second_half


def _month_of_news(ticker: str, month: pd.Period, key: str) -> list[dict]:
    """One ticker, one calendar month. Finished months are saved to CACHE, so a rerun costs no API calls."""
    path = CACHE / f"{ticker}_{month}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    items = _news_between(ticker, month.start_time.normalize(), month.end_time.normalize(), key)
    if month < pd.Period.now("M"):                     # the current month is still changing: do not save it
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(items), encoding="utf-8")
    return items


def fetch_news(tickers: list[str], start: str, end: str) -> pd.DataFrame:
    """One row per headline: [ticker, published (New York time), headline, source, url].
    Needs a free Finnhub key in the environment variable FINNHUB_API_KEY (finnhub.io). Free plan: about 1 year back."""
    key = os.environ.get("FINNHUB_API_KEY")
    if not key:
        raise RuntimeError("Set FINNHUB_API_KEY first (free key at https://finnhub.io), e.g.  set FINNHUB_API_KEY=your_key")
    months = pd.period_range(start, end, freq="M")
    frames = []
    for t in tickers:
        for m in months:
            frames.append(_parse_finnhub(_month_of_news(t, m, key), t))
        print(f"  {t}: done", flush=True)
    # Months with no headlines give an EMPTY table whose columns have no type; gluing it to the others would turn the
    # time column into plain text. So glue only the non-empty tables.
    frames = [f for f in frames if not f.empty]
    news = pd.concat(frames, ignore_index=True) if frames else _parse_finnhub([], "")
    news = news.drop_duplicates(["ticker", "headline"]).sort_values(["ticker", "published"]).reset_index(drop=True)
    day = news.published.dt.tz_localize(None).dt.normalize()
    return news[(day >= pd.Timestamp(start)) & (day <= pd.Timestamp(end))].reset_index(drop=True)


# --------------------------------------------------------------------------- #
# 1b. Clean the news: is the headline really ABOUT the company? does it just report a price move?
# --------------------------------------------------------------------------- #
ALIASES = {"GOOGL": ["google", "alphabet"], "GOOG": ["google", "alphabet"], "META": ["facebook", "instagram"],
           "AMZN": ["amazon"], "AVGO": ["broadcom"], "CSCO": ["cisco"], "ADBE": ["adobe"], "CRM": ["salesforce"]}
GENERIC = {"advanced", "american", "first", "general", "united", "national", "global", "applied", "international"}
_SUFFIX = re.compile(r"\b(inc|corp|corporation|co|company|ltd|plc|holdings|group|the|de|new)\b\.?", re.I)
MOVE_WORDS = ["jump", "surge", "soar", "plunge", "tumble", "sink", "slid", "slump", "skyrocket", "rally", "rallies", "rallied"]
PRICE_TALK = ["stock", "stocks", "share", "shares", "price", "trading"]


def company_names(sec_tickers: dict | None = None) -> dict[str, list[str]]:
    """ticker -> lowercase names a headline might use. From SEC's company list ('Apple Inc.' -> 'apple') plus ALIASES.
    Besides the full cleaned name we also accept its first word ('cisco' for 'Cisco Systems') unless it is generic."""
    if sec_tickers is None:
        sec_tickers = lp._cached_json("company_tickers.json", "https://www.sec.gov/files/company_tickers.json")
    names: dict[str, list[str]] = {}
    for v in sec_tickers.values():
        title = re.sub(r"[^a-z0-9& ]", " ", _SUFFIX.sub("", v["title"]).lower())
        title = " ".join(title.split())
        first = title.split()[0] if title else ""
        found = [title] if title else []
        if len(first) >= 5 and first not in GENERIC and first != title:
            found.append(first)
        names[v["ticker"].upper()] = found
    for t, extra in ALIASES.items():
        names[t] = names.get(t, []) + extra
    return names


def mentions_company(headline: str, ticker: str, names: dict[str, list[str]]) -> bool:

    text = headline.lower()

    for name in names.get(ticker, []):
        if name in text:
            return True

    words = re.findall(r"[A-Za-z]+", headline)

    if len(ticker) >= 3 and ticker in words:
        return True

    return False


def reports_price_move(headline: str) -> bool:
    """EXERCISE 2 (medium: lists and loops).

    Does the headline just REPORT a price move ("Apple stock jumps 5%")? The move came first, so it is not news that
    CAUSES a move; we want to leave those headlines out.

    RULES: True if
      a) some word in the headline STARTS WITH a word from MOVE_WORDS ("jumps" starts with "jump", "surged" with "surge"), OR
      b) the headline has a percent sign "%" AND some word is in PRICE_TALK ("Apple stock falls 3%", but not "Apple's home segment is down 14%").
    Otherwise False.

    HINTS:
      - words = re.findall(r"[a-z]+", headline.lower())     <- the headline as a list of lowercase words
      - `word.startswith(m)` is True if word begins with m.
      - Nested `any`:  any(w.startswith(m) for w in words for m in MOVE_WORDS)
      - "%" in headline  checks for the percent sign.
      - Combine with `or` and `and`. Python reads `a or (b and c)` the way you'd expect if you add the brackets.
      - BONUS TRAP: try it on "Surgery robot maker launches new device". "surgery" starts with "surge", so it is wrongly
        flagged. Fix idea: after cutting off the move word, only accept a short verb ending:
        word[len(m):] in ("", "s", "d", "ed", "es", "ing").   (Do the main version first, then add this.)

    TEST: python -m news.news_test   (the "quotes_move" check)"""

    words = re.findall(r"[a-z]+", headline.lower())

    has_move_word = any(w.startswith(m) for w in words for m in MOVE_WORDS)       # TODO: is there a word w and a move word m with w.startswith(m)?  (nested any)
    has_percent = "%" in headline
    has_price_talk = any(word in PRICE_TALK for word in words)      # TODO: is any word one of PRICE_TALK?

    return has_move_word or (has_percent and has_price_talk)


def tag_headlines(news: pd.DataFrame, names: dict[str, list[str]] | None = None) -> pd.DataFrame:
    """Add two True/False columns:
    about_company: the headline names the company (or an uppercase ticker of 3+ letters). Headlines that only
                   happen to be filed under the ticker (market chatter) get False.
    quotes_move:   the headline reports a price move ('stock jumps 5%'). The move came first, so it is not news that
                   causes a move: keep these out of the main test."""
    names = names or company_names()
    out = news.copy()

    out["about_company"] = [mentions_company(h, t, names) for h, t in zip(out.headline, out.ticker)]   # your exercise 1
    out["quotes_move"] = [reports_price_move(h) for h in out.headline]                               # your exercise 2
    return out


# --------------------------------------------------------------------------- #
# 2. Sentiment
# --------------------------------------------------------------------------- #
# A SMALL stand-in for the Loughran-McDonald negative list (they found general lists misread finance text, e.g.
# "liability" or "tax" are not bad news). Swap in the full list later (sraf.nd.edu); the code below does not change.
NEGATIVE = {"loss", "losses", "lawsuit", "lawsuits", "sued", "fraud", "decline", "declines", "declined", "weak",
            "weaker", "miss", "misses", "missed", "cut", "cuts", "layoffs", "recall", "recalls", "bankruptcy",
            "default", "downgrade", "downgraded", "warns", "warning", "fall", "falls", "fell", "drop", "drops",
            "dropped", "concern", "concerns", "risk", "risks", "slowdown", "investigation", "fine", "fined",
            "breach", "delay", "delayed", "disappoint", "disappoints", "disappointing", "struggle", "struggles"}


def negativity(headline: str) -> float:
    """EXERCISE 4 (easy: counting words). Tetlock's measure: the SHARE of negative words in the text.

        negativity = (number of words that are in NEGATIVE) / (number of words)       -> a number from 0 to 1

    Example: "Apple faces lawsuit and fraud probe" has 6 words, 2 of them negative (lawsuit, fraud) -> 2/6 = 0.333.

    HINTS:
      - words = re.findall(r"[a-z]+", headline.lower())      <- same trick as exercise 2
      - If there are no words (empty headline), return 0.0 so we never divide by zero.
      - Counting with a generator:  sum(w in NEGATIVE for w in words)    (True counts as 1)

    TEST: python -m news.news_test   (exercise 4)"""
    # 1. Cut the headline into lowercase words: "Apple Faces Lawsuit!" -> ["apple", "faces", "lawsuit"]
    words = re.findall(r"[a-z]+", headline.lower())
    # 2. An empty headline has no words; dividing by 0 would crash, so say "0% negative".
    if not words:
        return 0.0
    # 3. Count the negative words. `w in NEGATIVE` is True/False, and sum() counts each True as 1.
    n_negative = sum(w in NEGATIVE for w in words)
    # 4. Share of negative words: 2 negative out of 6 words -> 0.333
    return n_negative / len(words)


def score_negativity(headlines: list[str]) -> np.ndarray:
    """Negativity of every headline, as an array (0 = no negative words)."""
    return np.array([negativity(h) for h in headlines], dtype=float)

    


# --------------------------------------------------------------------------- #
# 3. Events
# --------------------------------------------------------------------------- #
def event_day(published: pd.Timestamp, trading_days: pd.DatetimeIndex) -> pd.Timestamp:
    """EXERCISE 5 (medium: which trading day can react to this headline?).

    RULES: news at 16:00 New York time or later is too late for today's close, so it counts for the NEXT day.
    Then, if that day is not a trading day (weekend, holiday), move forward to the next trading day.

    HINTS:
      - `published` has a New York time zone. published.hour is 0..23.
      - day = published.tz_localize(None).normalize()      <- the date, as a plain timestamp at midnight
      - pd.Timedelta(days=1) is one day.
      - trading_days is sorted. trading_days.searchsorted(day) is the position of the first trading day >= day.
      - If that position is past the end of the list, return pd.NaT (we have no price for it).

    TEST: python -m news.news_test   (exercise 5: Thursday morning, Thursday 5pm, Friday 5pm, Saturday)"""
    # 1. Keep only the calendar date (drop the clock time and the time zone): 2025-01-02 17:13 -> 2025-01-02 00:00
    day = published.tz_localize(None).normalize()
    # 2. The market closes at 16:00. News at 16:00 or later cannot move today's close, so it counts for tomorrow.
    if published.hour >= 16:
        day = day + pd.Timedelta(days=1)
    # 3. Tomorrow may be a Saturday or a holiday. searchsorted finds the position of the first trading day
    #    that is on or after `day` (the list is sorted, so it can jump straight there).
    i = trading_days.searchsorted(day)
    # 4. If `day` is later than our last price date, there is no such trading day: return "not a time" (NaT).
    return trading_days[i] if i < len(trading_days) else pd.NaT


# Words that say "this is about an earnings report". On those days the earnings number moves the price, not the
# tone of the other headlines, so by default we leave the whole stock-day out. (A rough filter: no earnings calendar.)
EARNINGS = re.compile(r"\b(earnings|eps|quarterly results|q[1-4] (results|earnings)|(first|second|third|fourth)[- ]quarter|"
                      r"beats? (estimates|expectations)|misses? (estimates|expectations))\b", re.I)


def build_events(news: pd.DataFrame, trading_days: pd.DatetimeIndex, drop_earnings: bool = True) -> pd.DataFrame:
    """One row per (ticker, event_date): [ticker, event_date, n_headlines, negativity].
    Keeps only headlines about the company that do not just quote a price move (see tag_headlines), gives each its
    event_date (event_day), then averages the negativity of the headlines of the same stock on the same day.
    With drop_earnings=True, a stock-day where ANY headline matches EARNINGS is left out entirely.
    `news` must already have the columns about_company and quotes_move."""
    keep = news[news.about_company & ~news.quotes_move].copy()
    keep["event_date"] = [event_day(p, trading_days) for p in keep.published]
    keep["negativity"] = score_negativity(list(keep.headline))
    keep["earnings"] = [bool(EARNINGS.search(h)) for h in keep.headline]      # True if the headline is about earnings
    keep = keep.dropna(subset=["event_date"])
    ev = (keep.groupby(["ticker", "event_date"])
          .agg(n_headlines=("headline", "size"), negativity=("negativity", "mean"), earnings_day=("earnings", "max"))
          .reset_index())                                  # earnings_day: did ANY headline of the day mention earnings?
    return ev[~ev.earnings_day].reset_index(drop=True) if drop_earnings else ev


# --------------------------------------------------------------------------- #
# 4. Returns after the event
# --------------------------------------------------------------------------- #
def event_returns(events: pd.DataFrame, windows: tuple[int, ...] = WINDOWS, prices: dict | None = None) -> pd.DataFrame:
    """MARKET MODEL (MacKinlay 1997). For each event, fit  stock_return = alpha + beta * market_return  by OLS on the
    BETA_DAYS trading days that END 20 days BEFORE the event (so the news cannot leak into beta). Then, for each day d,
        abnormal_d = stock_return_d - (alpha + beta * market_return_d).
    Add columns ar_<k> = sum of abnormal_d over trading days 0..k (k in windows), and ar_before = sum over days -5..-1
    (a control: if the stock already moved, the news may be old). Day 0 = event_date.
    `prices` (ticker -> daily price Series, must include MARKET) is only for tests; normally prices are downloaded."""
    # 1. Prices: one daily price series per ticker, plus the market (SPY). Downloaded once, cached on disk by lp.
    if prices is None:
        prices = {t: lp.daily_adjclose(t) for t in set(events.ticker) | {MARKET}}
    market = prices[MARKET].pct_change()                  # the market's return each day: 0.01 = +1%

    rows = []
    for ev in events.itertuples(index=False):             # one pass per event (a stock on a day with news)
        stock = prices[ev.ticker].pct_change()            # this stock's return each day
        # 2. Put stock and market side by side, keeping only days where both have a return.
        both = pd.concat([stock, market], axis=1, keys=["stock", "market"]).dropna()
        if ev.event_date not in both.index:               # no price on that day: skip the event
            continue
        pos = both.index.get_loc(ev.event_date)           # row number of day 0 (the event day)

        # 3. FIT the market model on the ~250 days that end 20 days BEFORE the event. "Normally this stock moves
        #    beta * market + alpha." Stopping 20 days early keeps the news itself out of the fit.
        fit = both.iloc[max(0, pos - 20 - BETA_DAYS):pos - 20]
        too_little_history = len(fit) < 100
        too_close_to_the_end = pos + max(windows) >= len(both)    # the 20-day window would run past our prices
        if too_little_history or too_close_to_the_end:
            continue
        beta, alpha = np.polyfit(fit.market, fit.stock, 1)        # straight-line fit; returns slope first, then intercept

        # 4. ABNORMAL return each day = what the stock did minus what the market model expected.
        abnormal = both.stock - (alpha + beta * both.market)

        row = ev._asdict()                                         # keep the event's own columns (ticker, negativity...)
        row["ar_before"] = abnormal.iloc[pos - 5:pos].sum()        # days -5..-1: did the price move BEFORE the news?
        for k in windows:                                          # days 0..k added up (iloc end is exclusive, so +1)
            row[f"ar_{k}"] = abnormal.iloc[pos:pos + k + 1].sum()
        rows.append(row)
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- #
# 5. Answer
# --------------------------------------------------------------------------- #
def summarize(events: pd.DataFrame) -> pd.DataFrame:
    """Tetlock-style test. For each window k: regress  ar_k ~ negativity + ar_before  (OLS), one row per window with
    the negativity coefficient, its t-stat and n. Tetlock expects a NEGATIVE coefficient on day 0 and 1 (more negative
    news -> lower return), and then a small reversal or nothing. t-stats use lp.ols_cluster with clusters = ticker
    and event_date (stocks move together on the same day).
    Also the simple version: average ar_k of events WITH negative words minus events WITHOUT any (most headlines
    have none, so 'top 20%' would be a tie). Returns are shown in percent."""
    # Clustering by ticker needs at least 2 stocks (one cluster has no spread), so with one stock cluster by day only.
    clusters = ["ticker", "event_date"] if events.ticker.nunique() > 1 else ["event_date"]
    # Control for how busy the day is: a day with many headlines is more likely to contain a negative word AND more
    # likely to be a big-news day. log() because the 30th headline matters less than the 2nd.
    events = events.assign(log_headlines=np.log(events.n_headlines))
    rows = []
    for col in [c for c in events.columns if c.startswith("ar_") and c != "ar_before"]:   # ar_0, ar_1, ar_5, ar_20
        # 1. The regression:  ar_k = a + b * negativity + c * ar_before + d * log_headlines.   b says "how much does
        #    the return change when negativity rises by 1 (0% -> 100% negative words)?" Tetlock expects b < 0.
        #    ols_cluster gives honest t-stats: events of the same stock, or on the same day, are not independent.
        coefs, _, tstats = lp.ols_cluster(events, col, ["negativity", "ar_before", "log_headlines"], clusters)
        # 2. The easy-to-read version: average abnormal return with vs without negative words.
        neg = events.loc[events.negativity > 0, col]
        calm = events.loc[events.negativity == 0, col]
        rows.append({
            "window": col, "n": len(events), "n_with_neg_words": len(neg),
            "avg_%_with_neg": 100 * neg.mean(), "avg_%_without": 100 * calm.mean(),
            "gap_%": 100 * (neg.mean() - calm.mean()),
            "coef_negativity": coefs["negativity"], "t_negativity": tstats["negativity"],   # |t| > 2 = reliable
        })
    return pd.DataFrame(rows)


def main():
    print(__doc__)


if __name__ == "__main__":
    main()  
