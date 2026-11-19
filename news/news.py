"""Phase 2 - News & events: do positive / negative news really move stock prices?

BACKBONE ONLY. Every step has a name, inputs/outputs and a TODO, but nothing is built yet.
Run from the repo root:  python -m news.news_test

Pipeline (an "event study"):
    1. fetch_news       get headlines for each stock
    2. score_sentiment  turn each headline into a number: -1 (bad) ... +1 (good)
    3. build_events     one row per (stock, trading day) with that day's sentiment
    4. event_returns    stock return minus market return after each event ("abnormal return")
    5. summarize        average abnormal return for good news vs bad news, with a t-stat

Re-used from Phase 1 (lazy_prices): prices, Fama-French factors, clustered standard errors.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

import lazy_prices.lazy_prices as lp   # daily_adjclose, monthly_returns, french_factors, ols_cluster, UNIVERSE_200

HERE = Path(__file__).parent
CACHE = HERE / "cache"        # downloaded news and scores live here (git-ignored)
OUT = HERE / "output"         # charts and CSVs (git-ignored)

WINDOWS = (0, 1, 5, 20)       # look 0, 1, 5, 20 trading days after the news
MARKET = "SPY"                # the "average stock" we subtract
SENTIMENT_CUT = 0.3           # score > +cut = good news, < -cut = bad news, otherwise neutral


# --------------------------------------------------------------------------- #
# 1. News
# --------------------------------------------------------------------------- #
def fetch_news(tickers: list[str], start: str, end: str) -> pd.DataFrame:
    """Return one row per headline: columns [ticker, published, headline, source, url].
    `published` must be a timestamp WITH time of day: news after the 4pm close is a next-day event.
    TODO: pick a source (see news/README.md, "Open decisions") and cache raw responses under CACHE."""
    raise NotImplementedError("step 1: choose a news source")


# --------------------------------------------------------------------------- #
# 2. Sentiment
# --------------------------------------------------------------------------- #
def score_sentiment(headlines: list[str]) -> np.ndarray:
    """Return a score in [-1, 1] per headline (-1 very negative, +1 very positive).
    TODO: start with a word list (Loughran-McDonald finance dictionary, same idea as the Lazy Prices word counts);
    later compare with VADER and FinBERT."""
    raise NotImplementedError("step 2: choose a sentiment method")


# --------------------------------------------------------------------------- #
# 3. Events
# --------------------------------------------------------------------------- #
def build_events(news: pd.DataFrame, cut: float = SENTIMENT_CUT) -> pd.DataFrame:
    """Return one row per (ticker, event_date): [ticker, event_date, n_headlines, sentiment, label].
    event_date = first trading day on which the market could react (after-close news -> next trading day).
    sentiment = average of that day's headline scores; label = 'good' / 'bad' / 'neutral' using `cut`.
    TODO: trading-day calendar, merge several headlines per day, drop days with earnings (they dominate)."""
    raise NotImplementedError("step 3: group headlines into events")


# --------------------------------------------------------------------------- #
# 4. Returns after the event
# --------------------------------------------------------------------------- #
def event_returns(events: pd.DataFrame, windows: tuple[int, ...] = WINDOWS) -> pd.DataFrame:
    """Add one column per window: ar_<k> = stock return over trading days 0..k minus MARKET return over the same days.
    Also add ar_before = return over days -5..-1 (if it is already large, the news was old or the price moved first).
    TODO: use lp.daily_adjclose for prices; later swap 'minus market' for a Fama-French (lp.french_factors) alpha."""
    raise NotImplementedError("step 4: abnormal returns")


# --------------------------------------------------------------------------- #
# 5. Answer
# --------------------------------------------------------------------------- #
def summarize(events: pd.DataFrame) -> pd.DataFrame:
    """Table: for label in (good, neutral, bad) x each window -> mean abnormal return, n, t-stat.
    t-stats use lp.ols_cluster with clusters = ticker and event_date (stocks move together on the same day).
    TODO: also a regression  ar_k ~ sentiment  (does a MORE positive score mean a bigger move?)."""
    raise NotImplementedError("step 5: summary table + t-stats")


def main():
    print(__doc__)


if __name__ == "__main__":
    main()
