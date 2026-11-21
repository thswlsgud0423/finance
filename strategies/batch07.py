"""Batch 7: multi-asset strategies with REAL ETFs (SPY, EFA, EEM, IEF, TLT, AGG, GLD, VNQ) vs SPY. Monthly, 10 bps per unit of turnover.

HOW IT WORKS
  Monthly ETF prices (SPY, EFA, IEF, GLD, VNQ, AGG...). sma_on(asset, n) is the trend flag; run_weights(w, name) turns a weight
  table into returns (cash earns T-bills, cost on weight changes). Variants: equal 1/N with trend (Faber); dual momentum (SPY vs
  EFA vs bonds, 6/9/12 months); top-k asset momentum with a trend filter; risk parity with trend (inverse-volatility weights).
  KNOWN FLAW: it forgot to charge borrowing cost on leverage, so results were too good. batch08 fixes this.
"""
import itertools

import numpy as np
import pandas as pd

import lazy_prices.lazy_prices as lp

pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 80)
TC = 0.001
ff = lp.french_factors()
rf = ff["RF"]


def monthly_px(t):
    s = lp.daily_adjclose(t, start="2000-01-01").resample("ME").last()
    s.index = s.index.to_period("M")
    return s


tick = ["SPY", "EFA", "EEM", "IEF", "TLT", "AGG", "GLD", "VNQ"]
px = pd.DataFrame({t: monthly_px(t) for t in tick})
print({t: str(px[t].first_valid_index()) for t in tick})
common = px[["SPY", "EFA", "IEF", "GLD", "VNQ", "AGG"]].dropna().index[0]
px = px[px.index >= common]
ret = px.pct_change()
spy = ret.SPY
START = ret.dropna(subset=["SPY", "EFA", "IEF", "GLD", "VNQ", "AGG"]).index[12]       # leave 12 months for the trend filters
print("evaluation from", START)


def alpha(y, x):
    a, t = lp.ols_hac(y, pd.DataFrame({"m": x}), lags=6)
    return 1200 * a["alpha"], t["alpha"]


def row(name, net, lo=None):
    net = net.dropna()
    net = net[net.index >= (lo or START)]
    b, f = spy.reindex(net.index), rf.reindex(net.index)
    ann = lambda x: (1 + x).prod() ** (12 / len(x)) - 1
    sh = lambda x: (x - f).mean() * 12 / (x.std() * np.sqrt(12))
    a, t = alpha(net - f, b - f)
    cum, bc = (1 + net).cumprod(), (1 + b).cumprod()
    h = len(net) // 2
    a1 = alpha(net.iloc[:h] - f.iloc[:h], (b - f).iloc[:h])[0]
    a2 = alpha(net.iloc[h:] - f.iloc[h:], (b - f).iloc[h:])[0]
    return {"strategy": name, "months": len(net), "ret_%": 100 * ann(net), "spy_%": 100 * ann(b), "vol_%": 100 * net.std() * np.sqrt(12),
            "sharpe": sh(net), "spy_sh": sh(b), "alpha_%yr": a, "t": t, "a_1st": a1, "a_2nd": a2,
            "maxDD_%": 100 * (cum / cum.cummax() - 1).min(), "spyDD_%": 100 * (bc / bc.cummax() - 1).min()}


rows = []
cash = rf.reindex(ret.index)


def sma_on(asset, n):
    return (px[asset] > px[asset].rolling(n).mean()).shift(1)


def run_weights(w, name):
    w = w.reindex(ret.index).fillna(0)
    cashw = (1 - w.sum(axis=1)).clip(lower=0)
    g = (w * ret.fillna(0)).sum(axis=1) + cashw * cash - TC * 0.5 * w.diff().abs().sum(axis=1).fillna(0)
    rows.append(row(name, g))
    return g


rows.append(row("SPY buy and hold", spy))
rows.append(row("60/40 SPY/AGG, rebalanced monthly", 0.6 * spy + 0.4 * ret.AGG))
sets = {"5 assets (SPY EFA IEF GLD VNQ)": ["SPY", "EFA", "IEF", "GLD", "VNQ"], "4 assets (SPY EFA IEF GLD)": ["SPY", "EFA", "IEF", "GLD"],
        "3 assets (SPY IEF GLD)": ["SPY", "IEF", "GLD"]}
for (sn, assets), n in itertools.product(sets.items(), (6, 8, 10, 12)):
    w = pd.DataFrame({a: sma_on(a, n).astype(float) / len(assets) for a in assets})
    run_weights(w, f"Faber-style trend: {sn}, {n}-month SMA, equal 1/N each")
# dual momentum: SPY vs EFA vs bonds
for look in (6, 9, 12):
    r_s, r_e, r_a = (px[a].pct_change(look) for a in ("SPY", "EFA", "AGG"))
    rfl = (1 + cash).rolling(look).apply(np.prod, raw=True) - 1
    w = pd.DataFrame(0.0, index=ret.index, columns=px.columns)
    for t in ret.index:
        if pd.isna(r_s.get(t)) or pd.isna(r_e.get(t)):
            continue
        prev = ret.index.get_loc(t) - 1
        if prev < 0:
            continue
        p = ret.index[prev]
        if pd.isna(r_s.loc[p]) or pd.isna(r_e.loc[p]):
            continue
        if r_s.loc[p] > rfl.loc[p]:
            w.loc[t, "SPY" if r_s.loc[p] >= r_e.loc[p] else "EFA"] = 1.0
        else:
            w.loc[t, "AGG"] = 1.0
    run_weights(w, f"Dual momentum (SPY / EFA / bonds), {look}-month lookback")
# asset momentum: top k of 6 by past return, trend filter on each
for look, k in itertools.product((3, 6, 12), (1, 2, 3)):
    assets = ["SPY", "EFA", "IEF", "GLD", "VNQ", "AGG"]
    sc = px[assets].pct_change(look).shift(1)
    w = pd.DataFrame(0.0, index=ret.index, columns=px.columns)
    for t in ret.index:
        s = sc.loc[t].dropna() if t in sc.index else pd.Series(dtype=float)
        if len(s) >= k:
            for a in s.nlargest(k).index:
                if sma_on(a, 10).get(t, False):
                    w.loc[t, a] = 1 / k
    run_weights(w, f"Asset momentum: top {k} of 6 by past {look}m, only if above 10m SMA")
# risk parity with trend, levered to 12% vol
for tvol in (0.10, 0.15):
    assets = ["SPY", "IEF", "GLD"]
    vol = ret[assets].rolling(12).std().shift(1) * np.sqrt(12)
    iw = (1 / vol).div((1 / vol).sum(axis=1), axis=0)
    on = pd.DataFrame({a: sma_on(a, 10).astype(float) for a in assets})
    w = iw * on
    portvol = (ret[assets].rolling(12).std().shift(1) * np.sqrt(12)).mul(w).sum(axis=1) * 0.7   # rough scale
    scale = (tvol / (portvol.replace(0, np.nan))).clip(0.5, 2.0).fillna(1)
    run_weights(w.mul(scale, axis=0), f"Risk parity SPY/IEF/GLD with trend filter, target ~{int(tvol*100)}% vol, up to 2x")
df = pd.DataFrame(rows)
df["beat"] = (df["ret_%"] > df["spy_%"]) & (df.sharpe > df.spy_sh)
df["beat_ret_dd"] = (df["ret_%"] > df["spy_%"]) & (df["maxDD_%"] > df["spyDD_%"])
df.to_csv("strategies/output/batch7.csv", index=False)
print(f"\n{len(df)-2} multi-asset variants. Beat SPY on return AND Sharpe: {int(df.beat.sum())}; higher return AND shallower drawdown: {int(df.beat_ret_dd.sum())}")
print(df.sort_values("sharpe", ascending=False)[["strategy", "ret_%", "spy_%", "vol_%", "sharpe", "spy_sh", "alpha_%yr", "t", "a_1st", "a_2nd", "maxDD_%", "spyDD_%"]].round(2).head(22).to_string(index=False))
