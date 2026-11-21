"""Batch 5: industry momentum with REAL sector ETFs (SPDR Select Sector funds, fees included in prices) vs SPY.

HOW IT WORKS
  Nine SPDR sector ETFs. Score = sum of log returns over the past L months, shifted 2 months. Hold the top k at 1/k each.
  Optionally go to T-bills when SPY is below its 10-month average. Grid: L in (3, 6, 9, 12), k in (1-4).
  Real funds, so fees are already in the prices. 10 bps cost per unit of turnover.
"""
import itertools

import numpy as np
import pandas as pd

import lazy_prices.lazy_prices as lp

pd.set_option("display.width", 250)
TC = 0.001
ff = lp.french_factors()
rf = ff["RF"]


def monthly(t):
    s = lp.daily_adjclose(t, start="1998-01-01").resample("ME").last().pct_change().dropna()
    s.index = s.index.to_period("M")
    return s


secs = {t: monthly(t) for t in ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"]}
ind = pd.DataFrame(secs).dropna()
spy = monthly("SPY").reindex(ind.index)
print("sector ETFs from", ind.index[0], "to", ind.index[-1], len(ind), "months")


def alpha(y, x):
    a, t = lp.ols_hac(y, pd.DataFrame({"m": x}), lags=6)
    return 1200 * a["alpha"], t["alpha"]


def row(name, net, lo=None):
    net = net.dropna()
    if lo:
        net = net[net.index >= pd.Period(lo, "M")]
    b, f = spy.reindex(net.index), rf.reindex(net.index)
    ann = lambda x: (1 + x).prod() ** (12 / len(x)) - 1
    sh = lambda x: (x - f).mean() * 12 / (x.std() * np.sqrt(12))
    a, t = alpha(net - f, b - f)
    cum = (1 + net).cumprod()
    bc = (1 + b).cumprod()
    return {"strategy": name, "from": str(net.index[0]), "ret_%": 100 * ann(net), "spy_ret_%": 100 * ann(b), "sharpe": sh(net),
            "spy_sharpe": sh(b), "alpha_%yr": a, "t": t, "maxDD_%": 100 * (cum / cum.cummax() - 1).min(), "spyDD_%": 100 * (bc / bc.cummax() - 1).min()}


lr = np.log1p(ind)
spx = (1 + spy).cumprod()
trend = (spx > spx.rolling(10).mean()).shift(1).astype(float)
rows = []
for L, k in itertools.product((3, 6, 9, 12), (1, 2, 3, 4)):
    sc = lr.rolling(L).sum().shift(2 if L > 1 else 1)
    w = pd.DataFrame(0.0, index=ind.index, columns=ind.columns)
    for t in ind.index:
        s = sc.loc[t].dropna()
        if len(s) >= k:
            w.loc[t, s.nlargest(k).index] = 1 / k
    ok = sc.notna().sum(axis=1) >= k
    g = (w * ind).sum(axis=1)[ok] - TC * (0.5 * w.diff().abs().sum(axis=1))[ok]
    rows.append(row(f"Sector ETFs: top {k} by past {L}m return", g))
    gt = trend.reindex(g.index) * g + (1 - trend.reindex(g.index)) * rf.reindex(g.index) - TC * trend.diff().abs().reindex(g.index).fillna(0)
    rows.append(row(f"  same + SPY 10-month trend filter", gt))
rows.append(row("Equal-weight 9 sector ETFs (monthly rebalanced)", ind.mean(axis=1)))
df = pd.DataFrame(rows)
print(df.round(2).to_string(index=False))
n_beat = int(((df["ret_%"] > df["spy_ret_%"]) & (df["sharpe"] > df["spy_sharpe"])).sum())
n_sig = int(((df["ret_%"] > df["spy_ret_%"]) & (df["sharpe"] > df["spy_sharpe"]) & (df.t >= 2)).sum())
print(f"\n{len(df)} variants with real ETFs; beat SPY on return and Sharpe: {n_beat}; also alpha t>=2: {n_sig}")
