"""Phase 3 - The Fed vs. The Market: do stocks react to the Fed's DECISION or to the SURPRISE?

BACKBONE: data steps work (load_data, load_surprises); the analysis steps are named stubs with the plan in their docstrings.
Run from the repo root:  python -m fed.fed_test

Pipeline:
    1. load_data          S&P 500, fed funds rate, 2y / 10y yields, VIX, CPI, unemployment, GDP, recessions
    2. load_surprises     every FOMC announcement 1994-2023 with its futures-based surprise (Bauer & Swanson)
       fomc_meetings      + target rate before/after, actual change, hawkish / dovish
    3. policy_surprise    extend the surprise to 2024-2026 (Kuttner from fed funds futures, or 2-year yield proxy)
    4. build_dataset      meeting-level table: surprise, S&P 500 reaction, VIX, inflation, unemployment, regime
    5. reaction_tests     RQ1/RQ2/RQ4: average S&P 500 move around meetings; expected vs surprise; by regime
    6. predict            RQ5: does adding surprises improve a return forecast vs history alone?
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import requests

import lazy_prices.lazy_prices as lp     # daily_adjclose (Yahoo prices, cached), ols_cluster

HERE = Path(__file__).parent
CACHE = HERE / "cache"                   # downloaded series (git-ignored)
OUT = HERE / "output"                    # tables and charts (git-ignored)

START = "1994-01-01"                     # 1994: the Fed began announcing its decisions right after each meeting
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}"      # public CSV, no key needed

# name -> FRED series id (and how often it is published)
SERIES = {
    "target_old": "DFEDTAR",      # fed funds target rate, 1982-2008 (single number), daily
    "target_up": "DFEDTARU",      # target range UPPER bound, Dec 2008 -> today, daily
    "ffr": "DFF",                 # effective fed funds rate, daily
    "y2": "DGS2",                 # 2-year Treasury yield (reacts to expected policy), daily
    "y10": "DGS10",               # 10-year Treasury yield, daily
    "vix": "VIXCLS",              # VIX, daily
    "cpi": "CPIAUCSL",            # consumer price index, monthly
    "unrate": "UNRATE",           # unemployment rate, monthly
    "gdp": "GDPC1",               # real GDP, quarterly
    "recession": "USREC",         # 1 = NBER recession month, monthly
    "tbill": "DTB3",              # 3-month T-bill yield: what "cash" earns while we are out of stocks, daily
}


def fred(series_id: str) -> pd.Series:
    """One FRED series as a Series indexed by date. Saved to CACHE, so a rerun downloads nothing."""
    path = CACHE / f"{series_id}.csv"
    if not path.exists():
        r = requests.get(FRED_URL.format(series_id), timeout=60)
        r.raise_for_status()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(r.text, encoding="utf-8")
    d = pd.read_csv(path, parse_dates=[0], index_col=0)
    return pd.to_numeric(d.iloc[:, 0], errors="coerce").dropna().rename(series_id)


def load_data() -> dict[str, pd.Series]:
    """All series in SERIES plus the S&P 500 index level 'sp500' (Yahoo ^GSPC; the SP500 series on FRED only goes back
    10 years), each cut to START. Frequencies differ (daily / monthly / quarterly): we do NOT line them up here, see
    build_dataset. The fed funds target is one series: the old single target before Dec 2008, the range's upper bound after."""
    data = {name: fred(sid) for name, sid in SERIES.items()}
    old, new = data.pop("target_old"), data.pop("target_up")
    data["target"] = pd.concat([old[old.index < new.index[0]], new]).rename("target")
    data["sp500"] = lp.daily_adjclose("^GSPC", start="1993-01-01").rename("sp500")
    # Total-return version of the S&P 500 (dividends reinvested): the fair thing to compare strategies with.
    data["sp500tr"] = lp.daily_adjclose("^SP500TR", start="1993-01-01").rename("sp500tr")
    return {k: v[v.index >= START] for k, v in data.items()}


# --------------------------------------------------------------------------- #
# 2 + 3. FOMC announcements and the surprise (Bauer & Swanson, from the SF Fed: built from FUTURES prices)
# --------------------------------------------------------------------------- #
MPS_URL = "https://www.frbsf.org/wp-content/uploads/monetary-policy-surprises-data.xlsx"
MPS_SHEET = "FOMC (update 2023)"         # every FOMC announcement from Feb 1988 to Dec 2023


def load_surprises() -> pd.DataFrame:
    """One row per FOMC announcement since START (about 260, incl. unscheduled ones), from Bauer & Swanson (2023).
    The surprise is the change in futures rates in the 30 MINUTES around the announcement, so it is "what the market
    expected" vs "what it heard", free of other news that day. Columns (rates and returns in percent):
      date, time, unscheduled (True = emergency / conference-call meeting)
      mps        raw surprise: 1st principal component of the next four quarters' rate futures. It carries BOTH the
                 rate decision AND the guidance about the path of rates over the next year (the "predicted" rate).
                 > 0 = hawkish (rates higher than expected), < 0 = dovish.
      mps_orth   same, with what the Fed could already infer from the economy removed (NaN in Mar-Dec 2020)
      ff1        change in the current-month fed funds futures rate (the pure "this meeting" surprise; since 2010)
      ed1..ed4   change in the futures rate 1..4 quarters ahead (ed4 minus ff1 = how much the PATH moved)
      sp500_30m  S&P 500 futures return in the same 30 minutes (100 x log change), so no other news mixes in
      tnote02, tnote10  2- and 10-year yield changes in the same window
    Sample ENDS Dec 2023: 2024-2026 are not covered by this file (see README)."""
    path = CACHE / "mps.xlsx"
    if not path.exists():
        r = requests.get(MPS_URL, headers={"User-Agent": "Mozilla/5.0"}, timeout=60)
        r.raise_for_status()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(r.content)
    d = pd.read_excel(path, sheet_name=MPS_SHEET)       # needs the openpyxl package
    d = d.rename(columns={"Date": "date", "Time": "time", "Unscheduled": "unscheduled", "MPS": "mps",
                          "MPS_ORTH": "mps_orth", "FF1": "ff1", "ED1": "ed1", "ED2": "ed2", "ED3": "ed3", "ED4": "ed4",
                          "SP500": "sp500_30m", "TNOTE02": "tnote02", "TNOTE10": "tnote10"})
    d["date"] = pd.to_datetime(d["date"])
    d["unscheduled"] = d["unscheduled"].astype(bool)
    keep = ["date", "time", "unscheduled", "mps", "mps_orth", "ff1", "ed1", "ed2", "ed3", "ed4",
            "sp500_30m", "tnote02", "tnote10"]
    return d.loc[d.date >= START, keep].reset_index(drop=True)


SURPRISE_CUT = 0.02    # |mps| above this = a real surprise (about 1/3 of its typical size, 0.059). Below = "inline".


def fomc_meetings(data: dict[str, pd.Series]) -> pd.DataFrame:
    """One row per FOMC announcement: everything from load_surprises() PLUS what the Fed actually did:
        target_before  fed funds target the day before the announcement      (percent)
        target_after   target on the announcement day (the new rate takes effect that day)
        change         target_after - target_before                          (0.25 = a quarter-point hike)
        decision       "hike" / "cut" / "hold"
        tone           "hawkish" (mps > +SURPRISE_CUT) / "dovish" (mps < -SURPRISE_CUT) / "inline"
    Why both: `decision` is the ACTUAL move, `tone` is the SURPRISE. A cut that was fully expected is a "cut" with
    tone "inline"; a hold that disappoints the market is a "hold" with tone "hawkish". That difference is the project."""
    m = load_surprises()
    target = data["target"]                                  # one value per calendar day (weekends repeat Friday)

    # .asof(day) = "the last value on or before this day". For day-1 that is the rate in force BEFORE the meeting.
    m["target_before"] = [target.asof(d - pd.Timedelta(days=1)) for d in m.date]
    # AFTER = the rate one day later. Why +1 day: since 2008 a new target range takes effect the day AFTER the
    # announcement (e.g. announced 2022-03-16, effective 03-17), while before 2008 it took effect the same day.
    # Looking up to one day ahead catches both. (Checking known dates by hand found this: the 2022 hike showed as "hold".)
    m["target_after"] = [target.asof(d + pd.Timedelta(days=1)) for d in m.date]
    m["change"] = (m.target_after - m.target_before).round(4)         # round: avoids 0.2499999 from float maths

    # np.select picks the first matching label for each row; the last argument is the "otherwise" label.
    m["decision"] = np.select([m.change > 0, m.change < 0], ["hike", "cut"], default="hold")
    m["tone"] = np.select([m.mps > SURPRISE_CUT, m.mps < -SURPRISE_CUT], ["hawkish", "dovish"], default="inline")
    return m


def surprise_regression(meetings: pd.DataFrame) -> pd.DataFrame:
    """FIRST TEST of RQ2: in the 30 minutes around the announcement, does the S&P 500 respond to what the Fed DID
    (change) or to what it did compared with expectations (mps)?
        sp500_30m = a + b * change              (spec 1: the decision alone)
        sp500_30m = a + b * mps                 (spec 2: the surprise alone)
        sp500_30m = a + b1 * change + b2 * mps  (spec 3: both together: which one survives?)
    Units: sp500_30m is in percent. change is in percentage points of the rate (0.25 = 25 bp), mps is the surprise
    (typical size 0.06). Expect b on mps NEGATIVE (hawkish surprise -> stocks fall). t-stats are heteroskedasticity-robust
    (each meeting its own 'cluster'); the sample is small (~250 announcements), so read |t| > 2 as 'suggestive'."""
    d = meetings.dropna(subset=["sp500_30m", "mps"]).copy()
    d["row"] = range(len(d))                                  # one cluster per row = White robust standard errors
    rows = []
    for spec, xs in [("1: decision only", ["change"]), ("2: surprise only", ["mps"]),
                     ("3: both", ["change", "mps"])]:
        coefs, _, tstats = lp.ols_cluster(d, "sp500_30m", xs, ["row"])
        for x in xs:
            rows.append({"spec": spec, "variable": x, "coef": coefs[x], "t": tstats[x], "n": len(d)})
    return pd.DataFrame(rows)


def policy_surprise(meetings: pd.DataFrame, data: dict[str, pd.Series]) -> pd.DataFrame:
    """EXTENSION to 2024-2026, where Bauer-Swanson has no data. Two options, always labelled in results:
      a) Kuttner (2001) from the daily fed funds futures price (Yahoo ZQ=F, since 2000): implied rate = 100 - price;
         surprise = (rate after - rate before the announcement) x days-in-month / days-left-in-month.
         Daily closes, so noisier than the 30-minute window.
      b) the 2-year yield change on announcement day (data['y2'].diff()): also moves on other news that day.
    Check on 2010-2023 that the extension correlates with mps before trusting it for 2024-2026."""
    raise NotImplementedError("step 3: extend the surprise to 2024-2026")


# --------------------------------------------------------------------------- #
# 4. Meeting-level dataset
# --------------------------------------------------------------------------- #
def build_dataset(meetings: pd.DataFrame, data: dict[str, pd.Series]) -> pd.DataFrame:
    """One row per meeting: surprise + S&P 500 return on the day (and 1, 3, 6, 12 months after) + VIX level +
    inflation (CPI, 12-month change) + unemployment + regime (recession / expansion from USREC; 'soft landing' later).
    Monthly series are only known AFTER release (CPI about 2 weeks after the month): use the last value that was
    already published at the meeting date, never the month it describes (look-ahead trap).
    BUILT so far: macro columns + regimes (below). Still to add: S&P 500 returns 1/3/6/12 months after (RQ1)."""
    df = meetings.copy()

    def known_at(series: pd.Series, lag: pd.DateOffset) -> pd.Series:
        """Re-date a monthly/quarterly series to the day it was PUBLISHED (period start + lag), so that
        .asof(meeting date) returns only numbers that already existed on that day (no look-ahead)."""
        s = series.copy()
        s.index = s.index + lag
        return s

    # Year-over-year changes need a year of EARLIER data, so use the full FRED history (data[...] is cut at 1994,
    # which would leave the 1994 meetings without an inflation number).
    cpi_yoy = fred(SERIES["cpi"]).pct_change(12) * 100                      # inflation: % change vs a year earlier
    gdp_yoy = fred(SERIES["gdp"]).pct_change(4) * 100                       # growth: % change vs a year earlier (4 quarters)
    cpi_pub = known_at(cpi_yoy.dropna(), pd.DateOffset(months=1, days=15))   # CPI for March comes out mid-April
    un_pub = known_at(fred(SERIES["unrate"]), pd.DateOffset(months=1, days=7))   # unemployment: first Friday of next month
    gdp_pub = known_at(gdp_yoy.dropna(), pd.DateOffset(months=3, days=30))   # quarter ends, first estimate ~1 month later

    day_before = df.date - pd.Timedelta(days=1)                              # market data: the close BEFORE the meeting
    df["inflation"] = [cpi_pub.asof(d) for d in df.date]
    df["unemployment"] = [un_pub.asof(d) for d in df.date]
    df["gdp_growth"] = [gdp_pub.asof(d) for d in df.date]
    df["vix"] = [data["vix"].asof(d) for d in day_before]
    df["y10"] = [data["y10"].asof(d) for d in day_before]
    df["y2"] = [data["y2"].asof(d) for d in day_before]
    # NBER dates recessions months AFTER the fact: fine for describing the regime, not for trading on it.
    df["recession"] = [bool(data["recession"].asof(d)) for d in df.date]

    # REGIMES (simple, explicit splits; the thresholds are our choice, see README)
    df["regime"] = np.where(df.recession, "recession", "expansion")
    df["inflation_regime"] = np.where(df.inflation >= 3.0, "high inflation (>=3%)", "low inflation (<3%)")
    df["unemp_regime"] = np.where(df.unemployment >= df.unemployment.median(), "high unemployment (above median)",
                                  "low unemployment (below median)")
    return df


# --------------------------------------------------------------------------- #
# 5. Reaction tests
# --------------------------------------------------------------------------- #
def reaction_tests(df: pd.DataFrame) -> pd.DataFrame:
    """RQ1: average S&P 500 return 1/3/6/12 months after the first cut of each cutting cycle, recession vs expansion.
    RQ2: regress the meeting-day S&P 500 return on the expected change AND the surprise (two separate columns):
         which one matters? Hawkish vs dovish surprises separately.
    RQ4: repeat the RQ2 regression split by regime / inflation / unemployment.
    t-stats: Newey-West or heteroskedasticity-robust (only ~250 meetings since 1994: small sample, say so).
    BUILT so far: RQ4 = the surprise regression split by regime (below). RQ1 still to do."""
    d = df.dropna(subset=["sp500_30m", "mps", "inflation", "unemployment"]).copy()
    d["row"] = range(len(d))
    cuts = {"all announcements": d, "scheduled meetings only": d[~d.unscheduled]}       # robustness: drop emergencies
    for col in ["regime", "inflation_regime", "unemp_regime"]:
        for label, part in d.groupby(col):
            cuts[label] = part
    rows = []
    for label, part in cuts.items():
        part = part.copy()
        part["row"] = range(len(part))
        if len(part) < 15:                                  # too few points for a regression: skip, do not pretend
            continue
        coefs, _, t = lp.ols_cluster(part, "sp500_30m", ["mps"], ["row"])
        rows.append({"subsample": label, "n": len(part), "coef_mps": coefs["mps"], "t": t["mps"],
                     "avg_move_hawkish_%": part.loc[part.tone == "hawkish", "sp500_30m"].mean(),
                     "avg_move_dovish_%": part.loc[part.tone == "dovish", "sp500_30m"].mean()})
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- #
# 5b. Strategy: own stocks while the Fed is cutting, sit in cash while it is hiking?
# --------------------------------------------------------------------------- #
def rate_state(target: pd.Series, rule: str = "last_move", months: int = 6) -> pd.Series:
    """Is the Fed 'easing' (-1), 'tightening' (+1) or 'neutral' (0) at the START of each calendar day?
    Only information up to the PREVIOUS day is used (no look-ahead): shift(1) at the end.
      rule "last_move":  the direction of the most recent rate change, carried forward until the next change.
                         (A cycle: after a cut we are "easing" until the first hike, and the other way round.)
      rule "6m_change":  the sign of (target now - target `months` months ago): hiking over the last 6 months =
                         tightening, cutting = easing, unchanged = neutral. It lets a cycle end after a long pause."""
    t = target.asfreq("D").ffill()                                   # one value for EVERY calendar day
    if rule == "last_move":
        moves = np.sign(t.diff()).replace(0, np.nan)                 # +1 on a hike day, -1 on a cut day, NaN otherwise
        state = moves.ffill().fillna(0)                              # carry the last move forward; before any move: 0
    elif rule == "6m_change":
        state = np.sign(t - t.shift(30 * months)).fillna(0)          # compare with the rate ~6 months (30 x 6 days) ago
    else:
        raise ValueError("rule must be 'last_move' or '6m_change'")
    return state.shift(1).fillna(0)                                  # yesterday's state decides today's position


def _perf(r: pd.Series, cash: pd.Series) -> dict:
    """Summary of a daily return series. Sharpe = excess return over cash / volatility (both yearly)."""
    n = len(r)
    ann = (1 + r).prod() ** (252 / n) - 1                            # compound yearly return
    vol = r.std() * np.sqrt(252)
    sharpe = (r - cash).mean() * 252 / vol if vol > 0 else np.nan
    curve = (1 + r).cumprod()
    return {"ann_return_%": 100 * ann, "volatility_%": 100 * vol, "sharpe": sharpe,
            "worst_drawdown_%": 100 * (curve / curve.cummax() - 1).min()}


def cycle_strategy(data: dict[str, pd.Series], start: str = "1994-02-01") -> tuple[pd.DataFrame, pd.DataFrame]:
    """Test the idea: hold the S&P 500 (total return) while the Fed is lowering rates, hold cash (3-month T-bill)
    while it is raising them. No trading costs. Returns (summary table, regime table).
    Strategies, each tried with both ways of defining a cycle (rate_state rules):
      buy and hold          the benchmark
      stocks unless hiking  stocks when easing or neutral, cash when tightening   <- the idea as stated
      stocks only if easing stocks when easing, cash otherwise                      <- the strict version
    The regime table shows what the S&P 500 itself earned (above cash) in each state, with a t-stat."""
    px = data["sp500tr"]
    r = px.pct_change().dropna()
    r = r[r.index >= start]                                            # stock return each trading day
    cash = (data["tbill"].reindex(r.index, method="ffill") / 100 / 252)   # T-bill yield (%/yr) -> return per trading day

    rows, regimes = [], []
    rows.append({"strategy": "buy and hold", "rule": "-", "time_in_stocks_%": 100.0, **_perf(r, cash)})
    for rule in ["last_move", "6m_change"]:
        state = rate_state(data["target"], rule).reindex(r.index, method="ffill")   # state on each TRADING day
        for name, in_stocks in [("stocks unless hiking", state <= 0), ("stocks only if easing", state < 0)]:
            strat = np.where(in_stocks, r, cash)                       # stocks' return on "in" days, cash's otherwise
            strat = pd.Series(strat, index=r.index)
            rows.append({"strategy": name, "rule": rule, "time_in_stocks_%": 100 * in_stocks.mean(), **_perf(strat, cash)})

        # What did the MARKET do in each state? Regress daily excess return on two dummies (tightening, neutral);
        # the intercept is the average in EASING. Newey-West t-stats (daily returns are not independent).
        ex = (r - cash).rename("excess")
        X = pd.DataFrame({"tightening": (state == 1).astype(float), "neutral": (state == 0).astype(float)}, index=r.index)
        coefs, t = lp.ols_hac(ex, X, lags=10)
        for label, mask in [("easing", state < 0), ("neutral", state == 0), ("tightening", state > 0)]:
            regimes.append({"rule": rule, "state": label, "days": int(mask.sum()),
                            "market_excess_%yr": 252 * 100 * ex[mask].mean()})
        regimes[-1]["t_vs_easing"] = t["tightening"]; regimes[-2]["t_vs_easing"] = t["neutral"]; regimes[-3]["t_vs_easing"] = np.nan
    return pd.DataFrame(rows), pd.DataFrame(regimes)


def industry_rotation(data: dict[str, pd.Series], rule: str = "last_move", min_months: int = 24, top: int = 3):
    """Which INDUSTRIES do well when the Fed eases or tightens, and does rotating between them beat the S&P 500?
    Data: Ken French's 10 value-weighted US industry portfolios, monthly total returns (NoDur, Durbl, Manuf, Enrgy,
    HiTec, Telcm, Shops, Hlth, Utils, Other), benchmark = S&P 500 total return. No trading costs, no shorting costs.
    Returns three things:
      by_industry  IN-SAMPLE: each industry's average yearly return minus the S&P 500, in easing vs tightening months,
                   and whether the gap is reliable (Newey-West t). This uses all the data, so it can only DESCRIBE.
      summary      OUT-OF-SAMPLE rotation: each month, look at the CURRENT state (easing / tightening), rank the industries by
                   how they did relative to the S&P in EARLIER months of the same state, hold the best `top` (equal weight).
                   Compared with the S&P 500, an equal mix of all industries, the worst `top`, and best minus worst.
                   Only past months are used for each pick, so this is a fair test. alpha = yearly return beyond what the
                   S&P 500 explains (OLS on the S&P 500, Newey-West t).
      now          what the same rule would pick TODAY (all data): state, best and worst industries."""
    ind = lp._french_csv("10_Industry_Portfolios_CSV.zip")                  # monthly returns, one column per industry
    ff = lp._french_csv("F-F_Research_Data_Factors_CSV.zip")                # RF = the monthly T-bill return
    spx = data["sp500tr"].resample("ME").last().pct_change().dropna()       # S&P 500 total return, month by month
    spx.index = spx.index.to_period("M")

    months = ind.index.intersection(spx.index).intersection(ff.index)       # months where all three exist
    months = months[months >= pd.Period("1994-02", "M")]
    ind, spx, rf = ind.loc[months], spx.loc[months], ff.loc[months, "RF"]

    daily = rate_state(data["target"], rule)                                # state for every calendar day (yesterday's info)
    state = pd.Series([daily.asof(p.start_time) for p in months], index=months)   # the state on the FIRST day of each month
    rel = ind.sub(spx, axis=0)                                              # each industry minus the S&P 500, per month

    # ---- (1) in-sample table: relative return in easing vs tightening
    keep = state != 0                                                       # ignore "neutral" months (few)
    X = pd.DataFrame({"tightening": (state[keep] == 1).astype(float)})      # 1 in tightening months, 0 in easing months
    rows = []
    for col in ind.columns:
        y = rel.loc[keep, col]
        coefs, t = lp.ols_hac(y, X, lags=3)
        rows.append({"industry": col,
                     "easing_%yr": 1200 * y[state[keep] == -1].mean(),          # monthly mean x 12 x 100 = % per year
                     "tightening_%yr": 1200 * y[state[keep] == 1].mean(),
                     "gap_%yr": 1200 * coefs["tightening"], "t": t["tightening"]})
    by_industry = pd.DataFrame(rows).set_index("industry")

    # ---- (2) out-of-sample rotation
    best_r, worst_r = {}, {}
    for i, t in enumerate(months):
        if state[t] == 0:
            continue
        same_state_before = [p for p in months[:i] if state[p] == state[t]]     # only EARLIER months in the same state
        if len(same_state_before) < min_months:                                 # not enough history to rank yet
            continue
        avg = rel.loc[same_state_before].mean()                                 # average relative return per industry
        best_r[t] = ind.loc[t, avg.nlargest(top).index].mean()                  # buy the best `top` this month
        worst_r[t] = ind.loc[t, avg.nsmallest(top).index].mean()                # (the worst `top`, for comparison)
    best, worst = pd.Series(best_r), pd.Series(worst_r)
    idx = best.index
    series = {"S&P 500": spx.loc[idx], "equal mix of all 10 industries": ind.loc[idx].mean(axis=1),
              f"rotation: best {top}": best, f"worst {top} (for comparison)": worst,
              f"best {top} minus worst {top}": best - worst}
    rows = []
    for name, r in series.items():
        ann = (1 + r).prod() ** (12 / len(r)) - 1
        vol = r.std() * np.sqrt(12)
        sharpe = ((r - rf.loc[idx]).mean() * 12) / vol
        a, ta = lp.ols_hac(r, pd.DataFrame({"sp500": spx.loc[idx]}), lags=3)    # alpha beyond the S&P 500
        alpha, alpha_t = 1200 * a["alpha"], ta["alpha"]
        if name == "S&P 500":                                                   # regressing the S&P on itself says nothing
            alpha = alpha_t = np.nan
        rows.append({"strategy": name, "months": len(r), "ann_return_%": 100 * ann, "volatility_%": 100 * vol,
                     "sharpe": sharpe, "alpha_%yr": alpha, "alpha_t": alpha_t})
    summary = pd.DataFrame(rows).set_index("strategy")

    # ---- (3) what the rule says today
    now_state = daily.iloc[-1]
    same = [p for p in months if state[p] == now_state]
    avg_now = rel.loc[same].mean()
    now = {"state": {-1: "easing", 0: "neutral", 1: "tightening"}[int(now_state)],
           "buy": list(avg_now.nlargest(top).index), "avoid": list(avg_now.nsmallest(top).index)}
    return by_industry, summary, now


def rate_sensitivity_strategy(data: dict[str, pd.Series], rule: str = "last_move", window: int = 60, top: int = 3):
    """Long-short on RATE SENSITIVITY. Idea: some industries do well when interest rates rise, others do badly.
      1. SENSITIVITY of industry i = how its return minus the S&P 500 moves when the 2-year Treasury yield rises by
         1 percentage point (slope of a regression, monthly data). Estimated each month on the previous `window` (60)
         months only, so the strategy never sees the future.
      2. DIRECTION: is the Fed tightening (+1) or easing (-1) this month (rate_state, yesterday's information)?
      3. SCORE = direction x sensitivity. While tightening: buy the `top` industries that are strongest when rates
         rise, SHORT the `top` that are weakest. While easing the sign flips, so we buy the industries that do best
         when rates FALL and short the ones that do worst. Equal weights, no trading or shorting costs.
    Returns (betas, summary, now): the full-sample sensitivities (describing, not testing), the out-of-sample results
    versus the S&P 500, and what the rule holds today."""
    ind = lp._french_csv("10_Industry_Portfolios_CSV.zip")
    ff = lp._french_csv("F-F_Research_Data_Factors_CSV.zip")
    spx = data["sp500tr"].resample("ME").last().pct_change().dropna()
    spx.index = spx.index.to_period("M")
    dy2 = data["y2"].resample("ME").last().diff()                           # monthly change of the 2-year yield, in points
    dy2.index = dy2.index.to_period("M")

    months = ind.index.intersection(spx.index).intersection(ff.index).intersection(dy2.dropna().index)
    months = months[months >= pd.Period("1994-02", "M")]
    ind, spx, rf, dy2 = ind.loc[months], spx.loc[months], ff.loc[months, "RF"], dy2.loc[months]
    rel = ind.sub(spx, axis=0)                                              # industry minus S&P 500
    daily = rate_state(data["target"], rule)
    state = pd.Series([daily.asof(p.start_time) for p in months], index=months)

    def slopes(rows: pd.DatetimeIndex | pd.PeriodIndex) -> pd.Series:
        """Slope of (industry - S&P) on the yield change over the given months, for each industry."""
        x = dy2.loc[rows].to_numpy()
        x = x - x.mean()
        return (rel.loc[rows].sub(rel.loc[rows].mean()).mul(x, axis=0)).sum() / (x @ x)

    # ---- descriptive: full-sample sensitivity with Newey-West t-stats
    rows = []
    for col in ind.columns:
        coefs, t = lp.ols_hac(rel[col], pd.DataFrame({"dy2": dy2}), lags=3)
        rows.append({"industry": col, "pct_per_1pt_rise_in_2y": 100 * coefs["dy2"], "t": t["dy2"]})
    betas = pd.DataFrame(rows).set_index("industry").sort_values("pct_per_1pt_rise_in_2y", ascending=False)

    # ---- out-of-sample long-short
    long_r, short_r = {}, {}
    for i, t in enumerate(months):
        if i < window or state[t] == 0:                                     # need 60 months of history; skip neutral months
            continue
        score = state[t] * slopes(months[i - window:i])                     # only months BEFORE t
        long_r[t] = ind.loc[t, score.nlargest(top).index].mean()
        short_r[t] = ind.loc[t, score.nsmallest(top).index].mean()
    long_s, short_s = pd.Series(long_r), pd.Series(short_r)
    idx = long_s.index
    series = {"S&P 500": spx.loc[idx], "equal mix of all 10 industries": ind.loc[idx].mean(axis=1),
              f"long leg (best {top})": long_s, f"short leg (worst {top}, held long)": short_s,
              "long-short (long leg minus short leg)": long_s - short_s}
    out = []
    for name, r in series.items():
        ann = (1 + r).prod() ** (12 / len(r)) - 1
        vol = r.std() * np.sqrt(12)
        a, ta = lp.ols_hac(r, pd.DataFrame({"sp500": spx.loc[idx]}), lags=3)
        alpha, alpha_t = (np.nan, np.nan) if name == "S&P 500" else (1200 * a["alpha"], ta["alpha"])
        out.append({"strategy": name, "months": len(r), "ann_return_%": 100 * ann, "volatility_%": 100 * vol,
                    "sharpe": ((r - rf.loc[idx]).mean() * 12) / vol, "alpha_%yr": alpha, "alpha_t": alpha_t})
    summary = pd.DataFrame(out).set_index("strategy")

    now_state = int(daily.iloc[-1])
    score_now = now_state * slopes(months[-window:])
    now = {"state": {-1: "easing", 0: "neutral", 1: "tightening"}[now_state],
           "buy": list(score_now.nlargest(top).index), "short": list(score_now.nsmallest(top).index)}
    return betas, summary, now


def banks_vs_largecaps(data: dict[str, pd.Series], rule: str = "last_move", large: str = "hi10"):
    """Your idea: own BANKS + INSURANCE while the Fed is tightening (rates rising), own the biggest companies while it
    is easing (rates falling). Neutral months (almost none): hold the S&P 500. Monthly, no trading costs.
      banks + insurance  equal mix of Ken French's 'Banks' and 'Insur' portfolios (49 industries, value-weighted)
      large companies    large="hi10": the largest 10% of US stocks by market value (about the top 150; Ken French;
                         there is no free history of 'the top 50 at that time'; using today's top 50 would be look-ahead)
                         large="oef": the S&P 100 ETF (the 100 largest, since Oct 2000), a closer match to 'top 50'
    Returns (summary, relative): summary = the switch vs always-banks, always-large, the S&P 500 and the reverse switch;
    relative = banks+insurance MINUS large companies, per year, in tightening vs easing months (the core claim: the
    gap should be positive when tightening and negative when easing), with a Newey-West t for the difference."""
    ind = lp._french_csv("49_Industry_Portfolios_CSV.zip")[["Banks", "Insur"]]
    banks = ind.mean(axis=1)                                                 # equal mix of banks and insurance
    ff = lp._french_csv("F-F_Research_Data_Factors_CSV.zip")
    spx = data["sp500tr"].resample("ME").last().pct_change().dropna()
    spx.index = spx.index.to_period("M")
    if large == "hi10":
        big = lp._french_csv("Portfolios_Formed_on_ME_CSV.zip")["Hi 10"]
    else:
        big = lp.daily_adjclose("OEF", start="1999-01-01").resample("ME").last().pct_change().dropna()
        big.index = big.index.to_period("M")

    months = banks.index.intersection(big.index).intersection(spx.index).intersection(ff.index)
    months = months[months >= pd.Period("1994-02", "M")]
    banks, big, spx, rf = banks.loc[months], big.loc[months], spx.loc[months], ff.loc[months, "RF"]
    assert banks.notna().all() and big.notna().all(), "missing returns (French uses -99.99 for missing)"

    daily = rate_state(data["target"], rule)
    state = pd.Series([daily.asof(p.start_time) for p in months], index=months)    # first day of each month

    switch = pd.Series(np.where(state > 0, banks, np.where(state < 0, big, spx)), index=months)       # your idea
    reverse = pd.Series(np.where(state > 0, big, np.where(state < 0, banks, spx)), index=months)      # opposite (placebo)
    series = {"S&P 500": spx, "banks + insurance, always": banks, "large companies, always": big,
              "SWITCH: banks+insurance when tightening, large when easing": switch,
              "reverse switch (the opposite)": reverse}
    rows = []
    for name, r in series.items():
        ann = (1 + r).prod() ** (12 / len(r)) - 1
        vol = r.std() * np.sqrt(12)
        a, ta = lp.ols_hac(r, pd.DataFrame({"sp500": spx}), lags=3)
        alpha, alpha_t = (np.nan, np.nan) if name == "S&P 500" else (1200 * a["alpha"], ta["alpha"])
        rows.append({"strategy": name, "months": len(r), "ann_return_%": 100 * ann, "volatility_%": 100 * vol,
                     "sharpe": ((r - rf).mean() * 12) / vol, "alpha_%yr": alpha, "alpha_t": alpha_t})
    summary = pd.DataFrame(rows).set_index("strategy")

    gap = (banks - big)[state != 0]                                         # banks+insurance minus large companies
    X = pd.DataFrame({"tightening": (state[state != 0] == 1).astype(float)})   # 1 = tightening month, 0 = easing month
    coefs, t = lp.ols_hac(gap, X, lags=3)
    relative = pd.Series({"gap when easing_%yr": 1200 * gap[state[state != 0] == -1].mean(),
                          "gap when tightening_%yr": 1200 * gap[state[state != 0] == 1].mean(),
                          "difference_%yr": 1200 * coefs["tightening"], "t": t["tightening"],
                          "months easing": int((state == -1).sum()), "months tightening": int((state == 1).sum())})
    return summary, relative


def first_cut_returns(data: dict[str, pd.Series], horizons: tuple[int, ...] = (21, 63, 126, 252)):
    """RQ1: what did the S&P 500 (total return) do 1, 3, 6 and 12 months after the FIRST CUT of each cutting cycle?
    A cutting cycle starts with a cut that directly follows a hike (the last rate change before it was up).
    We 'buy' at the close of the day the cut takes effect. Horizons are in trading days: 21 = 1 month, 63 = 3,
    126 = 6, 252 = 12. Returns: (one row per cycle, summary). 'recession followed' = NBER says a recession started
    within 12 months, known only in hindsight: it separates the cycles into "soft landing" and "recession" ones."""
    t = data["target"].asfreq("D").ffill()
    change = t.diff().dropna()
    change = change[change != 0]                                  # only the days the rate actually changed
    direction = np.sign(change)
    starts = direction.index[(direction == -1) & (direction.shift(1) == 1)]   # a cut right after a hike

    px = data["sp500tr"]
    rec = data["recession"]
    rows = []
    for d in starts:
        pos = px.index.searchsorted(d)                            # first trading day on or after the cut
        row = {"first_cut": d.date(), "cut_size": float(change[d])}
        for h in horizons:
            row[f"{h // 21}m"] = 100 * (px.iloc[pos + h] / px.iloc[pos] - 1) if pos + h < len(px) else np.nan
        row["recession_followed"] = bool(rec[(rec.index > d) & (rec.index <= d + pd.DateOffset(months=12))].any())
        rows.append(row)
    cycles = pd.DataFrame(rows)

    cols = [f"{h // 21}m" for h in horizons]
    uncond = {f"{h // 21}m": 100 * (px.shift(-h) / px - 1).mean() for h in horizons}   # same horizon, ANY day
    summary = pd.DataFrame({
        "all cycles": cycles[cols].mean(),
        "soft landing (no recession within 12m)": cycles.loc[~cycles.recession_followed, cols].mean(),
        "recession followed": cycles.loc[cycles.recession_followed, cols].mean(),
        "any day (benchmark)": pd.Series(uncond)}).T
    summary["n_cycles"] = [len(cycles), int((~cycles.recession_followed).sum()), int(cycles.recession_followed.sum()), np.nan]
    return cycles, summary


def surprise_drift(meetings: pd.DataFrame, data: dict[str, pd.Series], horizons: tuple[int, ...] = (0, 1, 5, 21, 63)):
    """Does the S&P 500 keep moving in the direction of the surprise AFTER the announcement day, or does it reverse?
    For each announcement on a trading day:
      h = 0   the announcement day itself (close of the day before -> close of that day): includes the 30-minute reaction
      h > 0   the S&P 500 return from the CLOSE of the announcement day to h trading days later: the part you could
              still trade on after the news is out.
    Regression on the surprise (mps); t-stats clustered by YEAR because the longer windows overlap."""
    px = data["sp500tr"]
    rows = []
    for m in meetings.itertuples():
        pos = px.index.searchsorted(m.date)
        if pos >= len(px) or px.index[pos] != m.date or pos < 1:     # weekend announcement or no price: skip
            continue
        row = {"date": m.date, "year": m.date.year, "mps": m.mps, "tone": m.tone}
        for h in horizons:
            base = pos - 1 if h == 0 else pos                  # h=0: from the day before; h>0: from the announcement close
            row[f"r{h}"] = 100 * (px.iloc[pos + h] / px.iloc[base] - 1) if pos + h < len(px) else np.nan
        rows.append(row)
    d = pd.DataFrame(rows)

    out = []
    for h in horizons:
        col = f"r{h}"
        x = d.dropna(subset=[col, "mps"])
        coefs, _, t = lp.ols_cluster(x, col, ["mps"], ["year"])
        out.append({"days after announcement": h, "n": len(x), "coef_mps": coefs["mps"], "t": t["mps"],
                    "avg after dovish_%": x.loc[x.tone == "dovish", col].mean(),
                    "avg after hawkish_%": x.loc[x.tone == "hawkish", col].mean(),
                    "avg after inline_%": x.loc[x.tone == "inline", col].mean()})
    return pd.DataFrame(out).set_index("days after announcement")


def surprise_strategy(meetings: pd.DataFrame, data: dict[str, pd.Series], hold: int = 21) -> pd.DataFrame:
    """Trade the surprise: after each announcement, act for `hold` trading days (21 = about a month). Enter at the close
    of the announcement day, so the 30-minute reaction is already priced in. No trading costs.
      stocks only after dovish   in stocks for `hold` days after a dovish surprise, cash otherwise
      stocks except after hawkish out of stocks for `hold` days after a hawkish surprise, in stocks otherwise
    Compared with buy and hold over the SAME period (Feb 1994 - the last announcement we have a surprise for)."""
    px = data["sp500tr"]
    r = px.pct_change().dropna()
    r = r[(r.index >= meetings.date.min()) & (r.index <= meetings.date.max() + pd.Timedelta(days=60))]
    cash = data["tbill"].reindex(r.index, method="ffill") / 100 / 252

    after = {"dovish": pd.Series(False, index=r.index), "hawkish": pd.Series(False, index=r.index)}
    for m in meetings.itertuples():
        if m.tone not in after:
            continue
        pos = r.index.searchsorted(m.date, side="right")           # the first trading day AFTER the announcement day
        after[m.tone].iloc[pos:pos + hold] = True                  # flag the next `hold` trading days
    plans = {"buy and hold": pd.Series(True, index=r.index),
             "stocks only after dovish": after["dovish"],
             "stocks except after hawkish": ~after["hawkish"]}
    rows = []
    for name, in_stocks in plans.items():
        strat = pd.Series(np.where(in_stocks, r, cash), index=r.index)
        rows.append({"strategy": name, "time_in_stocks_%": 100 * in_stocks.mean(), **_perf(strat, cash)})
    return pd.DataFrame(rows).set_index("strategy")


# --------------------------------------------------------------------------- #
# 6. Prediction
# --------------------------------------------------------------------------- #
def predict(df: pd.DataFrame) -> pd.DataFrame:
    """RQ5: forecast the next 1/3-month S&P 500 return from (a) history only (past return, VIX, yield) and
    (b) history + surprises + macro. Compare OUT-OF-SAMPLE (train on the past, test on later years: expanding window),
    never in-sample R-squared. Expect a small or zero gain; report it honestly either way."""
    raise NotImplementedError("step 6: prediction")


def main():
    print(__doc__)


if __name__ == "__main__":
    main()
