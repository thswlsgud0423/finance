"""Batch 8: stress-test 'trend-filtered risk parity' with FINANCING COSTS charged, many parameter choices, subperiods, and a longer 1991+ history.

HOW IT WORKS
  strat(px, ret, assets, n_trend, tvol, cap) is the engine (batch09 and batch10 reuse it):
    each month, weights = inverse trailing volatility among the assets whose trend flag is on; scale the whole portfolio so its
    volatility (trailing 12-month covariance) equals tvol, capped at `cap`; leftover weight earns T-bills; borrowing is charged.
  metrics() gives return, Sharpe, alpha, t and drawdown for the whole sample and for 2012+.
  Part 1: loop asset sets x trend length x target volatility x cap on real ETFs (2005+).
  Part 2: S&P 500 total return + an intermediate-Treasury fund from 1991.
"""
import itertools

import numpy as np
import pandas as pd

import lazy_prices.lazy_prices as lp

pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 90)
SP = "strategies/output/"
TC, FIN = 0.001, 0.005 / 12
ff = lp.french_factors()
rf = ff["RF"]


def monthly_px(t, start="1986-01-01"):
    s = lp.daily_adjclose(t, start=start).resample("ME").last()
    s.index = s.index.to_period("M")
    return s


def build(assets_px, ret_start):
    px = pd.DataFrame(assets_px).dropna()
    return px, px.pct_change()


def strat(px, ret, assets, n_trend, tvol, cap, lookback=12, cost=TC):
    cash = rf.reindex(ret.index)
    on = pd.DataFrame({a: (px[a] > px[a].rolling(n_trend).mean()).shift(1).astype(float) for a in assets})
    out = {}
    for i, t in enumerate(ret.index):
        if i < max(lookback, n_trend) + 1:
            continue
        hist = ret[assets].iloc[i - lookback:i]                       # only past months
        vol = hist.std() * np.sqrt(12)
        iw = (1 / vol) / (1 / vol).sum()
        w = iw * on.loc[t]
        if w.sum() == 0:
            out[t] = w
            continue
        cov = hist.cov() * 12
        pv = float(np.sqrt(w.values @ cov.values @ w.values))
        scale = min(max(tvol / pv, 0.0), cap) if pv > 0 else 1.0
        out[t] = w * scale
    W = pd.DataFrame(out).T.reindex(ret.index).fillna(0)
    tot = W.sum(axis=1)
    g = (W * ret[assets].fillna(0)).sum(axis=1) + (1 - tot) * cash - FIN * (tot - 1).clip(lower=0) - cost * 0.5 * W.diff().abs().sum(axis=1).fillna(0)
    return g[W.index >= ret.index[max(lookback, n_trend) + 1]]


def metrics(net, bench, lo=None, hi=None):
    net = net.dropna()
    if lo:
        net = net[net.index >= pd.Period(lo, "M")]
    if hi:
        net = net[net.index <= pd.Period(hi, "M")]
    b, f = bench.reindex(net.index), rf.reindex(net.index)
    ann = lambda x: (1 + x).prod() ** (12 / len(x)) - 1
    sh = lambda x: (x - f).mean() * 12 / (x.std() * np.sqrt(12))
    a, t = lp.ols_hac(net - f, pd.DataFrame({"m": b - f}), lags=6)
    cum, bc = (1 + net).cumprod(), (1 + b).cumprod()
    return {"ret": 100 * ann(net), "bret": 100 * ann(b), "vol": 100 * net.std() * np.sqrt(12), "sh": sh(net), "bsh": sh(b),
            "alpha": 1200 * a["alpha"], "t": t["alpha"], "dd": 100 * (cum / cum.cummax() - 1).min(), "bdd": 100 * (bc / bc.cummax() - 1).min(), "n": len(net)}


# ------------------------------------------------ Part 1: real ETFs 2005-2026
px1, ret1 = build({t: monthly_px(t, "2000-01-01") for t in ["SPY", "EFA", "IEF", "TLT", "GLD", "VNQ"]}, None)
sets1 = {"SPY+IEF": ["SPY", "IEF"], "SPY+IEF+GLD": ["SPY", "IEF", "GLD"], "SPY+TLT+GLD": ["SPY", "TLT", "GLD"],
         "SPY+EFA+IEF+GLD": ["SPY", "EFA", "IEF", "GLD"], "SPY+EFA+IEF+GLD+VNQ": ["SPY", "EFA", "IEF", "GLD", "VNQ"]}
rows = []
for (sn, assets), n, tvol, cap in itertools.product(sets1.items(), (8, 10, 12), (0.08, 0.10, 0.12, 0.15), (1.0, 1.5, 2.0)):
    g = strat(px1, ret1, assets, n, tvol, cap)
    spy = ret1.SPY
    full, late = metrics(g, spy), metrics(g, spy, lo="2012-01")
    rows.append({"assets": sn, "trend_n": n, "target_vol": tvol, "cap": cap, **{f"full_{k}": v for k, v in full.items()}, **{f"late_{k}": v for k, v in late.items()}})
d1 = pd.DataFrame(rows)
d1.to_csv(SP + "batch8_etf.csv", index=False)
d1["beat_full"] = (d1.full_ret > d1.full_bret) & (d1.full_sh > d1.full_bsh)
d1["beat_late"] = (d1.late_ret > d1.late_bret) & (d1.late_sh > d1.late_bsh)
d1["sharpe_late"] = d1.late_sh > d1.late_bsh
print(f"PART 1: {len(d1)} real-ETF variants (2005-2026). Financing charged. Beat SPY on return AND Sharpe: full {int(d1.beat_full.sum())}, since 2012 {int(d1.beat_late.sum())}; higher Sharpe since 2012: {int(d1.sharpe_late.sum())}")
print(d1.groupby("assets").agg(n=("beat_full", "size"), beat_full=("beat_full", "sum"), beat_since_2012=("beat_late", "sum"),
                              med_sharpe=("full_sh", "median"), med_ret=("full_ret", "median"), med_dd=("full_dd", "median")).round(2).to_string())
cols = ["assets", "trend_n", "target_vol", "cap", "full_ret", "full_bret", "full_sh", "full_bsh", "full_alpha", "full_t", "full_dd", "late_ret", "late_bret", "late_sh", "late_bsh", "late_alpha", "late_t"]
print("\nBest by Sharpe (full), with the 2012+ columns:")
print(d1.sort_values("full_sh", ascending=False)[cols].round(2).head(12).to_string(index=False))
print("\nThose that beat SPY on return AND Sharpe in BOTH full and since-2012 samples:")
print(d1[d1.beat_full & d1.beat_late].sort_values("full_sh", ascending=False)[cols].round(2).to_string(index=False))

# ------------------------------------------------ Part 2: longer history 1991-2026 with stock index + bond fund (no gold)
px2 = pd.DataFrame({"SPX": monthly_px("^SP500TR", "1986-01-01"), "BND": monthly_px("VFITX", "1986-01-01")}).dropna()
ret2 = px2.pct_change()
print("\nPART 2: stocks + intermediate Treasuries, from", px2.index[0], "(S&P 500 total return + Vanguard intermediate Treasury fund)")
rows = []
for n, tvol, cap in itertools.product((8, 10, 12), (0.08, 0.10, 0.12, 0.15), (1.0, 1.5, 2.0)):
    g = strat(px2, ret2, ["SPX", "BND"], n, tvol, cap)
    m = metrics(g, ret2.SPX)
    m2 = metrics(g, ret2.SPX, lo="2012-01")
    rows.append({"trend_n": n, "target_vol": tvol, "cap": cap, **m, **{f"late_{k}": v for k, v in m2.items()}})
d2 = pd.DataFrame(rows)
d2["beat"] = (d2.ret > d2.bret) & (d2.sh > d2.bsh)
print(f"{len(d2)} variants; beat the S&P 500 on return AND Sharpe: {int(d2.beat.sum())}; higher Sharpe: {int((d2.sh > d2.bsh).sum())}")
print(d2.sort_values("sh", ascending=False)[["trend_n", "target_vol", "cap", "ret", "bret", "vol", "sh", "bsh", "alpha", "t", "dd", "bdd", "late_ret", "late_bret", "late_sh", "late_bsh"]].round(2).head(10).to_string(index=False))
