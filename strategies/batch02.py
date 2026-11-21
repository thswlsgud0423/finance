"""Batch 2: factor overlays, big-cap momentum, a cost haircut on batch 1, and REAL ETFs (with their fees) vs SPY.

HOW IT WORKS
  A. 'Market + factor': add a long-short factor (momentum, value, profitability, investment, reversal) on top of the market.
  B. Big-cap momentum from Ken French's 6 size-momentum portfolios (cheaper to trade than small-cap momentum).
  C. Read output/batch1.csv (from batch01), take the 'solid' strategies and subtract a cost haircut (3%/yr momentum sorts,
     1% others); t is re-estimated as alpha_after / (alpha / t).
  D. Download 12 real ETFs (MTUM, QUAL, VLUE, ...) and compute their alpha against SPY.
  Needs batch01 to have been run first.
"""
import numpy as np
import pandas as pd
from statistics import NormalDist

import lazy_prices.lazy_prices as lp

pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 70)
FIN = 0.005 / 12
ff = lp.french_factors()
rf_all = ff["RF"]
mkt_all = ff["Mkt-RF"] + rf_all
ff5 = lp._french_csv("F-F_Research_Data_5_Factors_2x3_CSV.zip")
st_rev = lp._french_csv("F-F_ST_Reversal_Factor_CSV.zip")["ST_Rev"]
START, END = pd.Period("1963-07", "M"), pd.Period("2026-09", "M")


def alpha(y, x, lags=6):
    a, t = lp.ols_hac(y, pd.DataFrame({"m": x}), lags=lags)
    return 1200 * a["alpha"], t["alpha"]


def lever(g):
    vg = g.rolling(120).std().shift(1)
    vm = mkt_all.reindex(g.index).rolling(120).std().shift(1)
    L = (vm / vg).clip(0.5, 2.0)
    rf = rf_all.reindex(g.index)
    return rf + L * (g - rf) - FIN * (L - 1).clip(lower=0)


def evaluate(name, net, bench=None, rf=None, start=START, end=END, note=""):
    bench = mkt_all if bench is None else bench
    rf = rf_all if rf is None else rf
    net = net.dropna()
    net = net[(net.index >= start) & (net.index <= end)]
    b, r = bench.reindex(net.index), rf.reindex(net.index)
    ok = b.notna() & r.notna()
    net, b, r = net[ok], b[ok], r[ok]
    n = len(net)
    ann = lambda x: (1 + x).prod() ** (12 / len(x)) - 1
    sh = lambda x: (x - r).mean() * 12 / (x.std() * np.sqrt(12))
    a, t = alpha(net - r, b - r)
    h = n // 2
    a1 = alpha(net.iloc[:h] - r.iloc[:h], (b - r).iloc[:h])[0]
    a2 = alpha(net.iloc[h:] - r.iloc[h:], (b - r).iloc[h:])[0]
    late = net.index >= pd.Period("2014-01", "M")
    a3 = alpha(net[late] - r[late], (b - r)[late])[0] if late.sum() > 60 else np.nan
    cum = (1 + net).cumprod()
    return {"strategy": name, "from": str(net.index[0]), "months": n, "ret_%": 100 * ann(net), "bench_ret_%": 100 * ann(b),
            "sharpe": sh(net), "bench_sharpe": sh(b), "alpha_%yr": a, "alpha_t": t, "alpha_1st": a1, "alpha_2nd": a2,
            "alpha_2014+": a3, "maxDD_%": 100 * (cum / cum.cummax() - 1).min(), "note": note}


rows = []
# ---------------------------------------------------------------- A. market + a long-short factor overlay (needs shorting)
fac = {"UMD momentum": ff["MOM"], "HML value": ff["HML"], "RMW profitability": ff5["RMW"], "CMA conservative investment": ff5["CMA"],
       "Short-term reversal": st_rev}
mixf = (ff["HML"] + ff["MOM"] + ff5["RMW"] + ff5["CMA"]) / 4
for k, f in fac.items():
    rows.append(evaluate(f"Market + {k} factor (long-short overlay)", mkt_all + f.reindex(mkt_all.index), note="shorting costs ignored"))
rows.append(evaluate("Market + equal mix of value, momentum, profitability, investment factors", mkt_all + mixf.reindex(mkt_all.index),
                     note="shorting costs ignored"))
rows.append(evaluate("Market + 0.5 x that mix", mkt_all + 0.5 * mixf.reindex(mkt_all.index), note="shorting costs ignored"))
# ---------------------------------------------------------------- B. big-cap momentum (cheaper to trade than small-cap momentum)
S6M = lp._french_csv("6_Portfolios_ME_Prior_12_2_CSV.zip")
bigmo = S6M["BIG HiPRIOR"]
rows.append(evaluate("Big-cap momentum (top third of the biggest 50%)", bigmo, note="paper portfolio"))
rows.append(evaluate("Big-cap momentum [levered to mkt vol]", lever(bigmo), note="paper portfolio"))
bigval = lp._french_csv("6_Portfolios_2x3_CSV.zip")["BIG HiBM"]
rows.append(evaluate("Big-cap value + big-cap momentum", (bigmo + bigval) / 2, note="paper portfolio"))
rows.append(evaluate("Big-cap value + big-cap momentum [levered to mkt vol]", lever((bigmo + bigval) / 2), note="paper portfolio"))
df2 = pd.DataFrame(rows)
cols = ["strategy", "from", "ret_%", "bench_ret_%", "sharpe", "bench_sharpe", "alpha_%yr", "alpha_t", "alpha_1st", "alpha_2nd", "alpha_2014+", "maxDD_%"]
print("BATCH 2A/B: overlays and big-cap momentum, vs US market")
print(df2[cols].round(2).to_string(index=False))

# ---------------------------------------------------------------- C. cost haircut on batch 1 'solid' strategies
b1 = pd.read_csv("strategies/output/batch1.csv")
s = b1[b1.solid].copy()


def haircut(r):
    nm = r.strategy.lower()
    if "momentum" in nm and "industries" not in nm:
        return 3.0          # momentum sorts: very high turnover, 2-4%/yr of costs is typical
    if "industries" in nm:
        return 1.0          # turnover cost already applied; add slippage
    return 1.0              # value / quality sorts: lower turnover


s["haircut_%"] = s.apply(haircut, axis=1)
s["alpha_after"] = s["alpha_%yr"] - s["haircut_%"] * np.where(s.strategy.str.contains("levered"), 1.0, 1.0)
se = s["alpha_%yr"] / s["alpha_t"]
s["t_after"] = s.alpha_after / se
print("\nBATCH 1 'solid' strategies after an extra cost haircut (3%/yr momentum sorts, 1%/yr others), t = alpha/se approx")
print(s[["strategy", "alpha_%yr", "alpha_t", "haircut_%", "alpha_after", "t_after", "alpha_since_2014"]].round(2).to_string(index=False))

# ---------------------------------------------------------------- D. real ETFs (fees included) vs SPY, since inception
def monthly(t):
    s = lp.daily_adjclose(t, start="2000-01-01").resample("ME").last().pct_change().dropna()
    s.index = s.index.to_period("M")
    return s


spy = monthly("SPY")
etfs = {"MTUM": "iShares momentum", "QUAL": "iShares quality", "VLUE": "iShares value", "USMV": "iShares min volatility",
        "SCHD": "Schwab dividend", "COWZ": "Pacer cash-cow (free cash flow)", "RSP": "Invesco equal-weight S&P 500",
        "VTV": "Vanguard value", "SPMO": "Invesco S&P 500 momentum", "SPHQ": "Invesco S&P 500 quality", "VUG": "Vanguard growth",
        "IWM": "iShares small caps"}
rows = []
for t, nm in etfs.items():
    e = monthly(t)
    r = evaluate(f"{t} ({nm}) vs SPY", e, bench=spy, rf=rf_all, start=pd.Period("2000-01", "M"))
    rows.append(r)
d3 = pd.DataFrame(rows)
print("\nBATCH 2D: real ETFs after fees vs SPY (total return, since each ETF's start; alpha vs SPY)")
print(d3[["strategy", "from", "months", "ret_%", "bench_ret_%", "sharpe", "bench_sharpe", "alpha_%yr", "alpha_t"]].round(2).to_string(index=False))
