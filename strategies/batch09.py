"""Batch 9: lever the trend-filtered stock+bond (and +gold) portfolio up to market-like volatility. Financing charged at T-bill + 0.5%.

HOW IT WORKS
  Imports strat() and metrics() from batch08 (exec of its top part) and loops trend length x target volatility x leverage cap
  (up to 5x) x borrowing spread (0.5% or 1.5%). It reports which variants beat the S&P 500 on return AND Sharpe over the whole
  sample, in 1993-2011 and in 2012-2026.
"""
import itertools
import numpy as np
import pandas as pd
exec(open("strategies/batch08.py", encoding="utf-8").read().split("# ------------------------------------------------ Part 1")[0])
pd.set_option("display.width", 250)
px2 = pd.DataFrame({"SPX": monthly_px("^SP500TR", "1986-01-01"), "BND": monthly_px("VFITX", "1986-01-01")}).dropna()
ret2 = px2.pct_change()
rows = []
for n, tvol, cap, fin in itertools.product((8, 10, 12), (0.10, 0.12, 0.15, 0.18), (2.0, 3.0, 4.0, 5.0), (0.005, 0.015)):
    FIN = fin / 12
    g = strat(px2, ret2, ["SPX", "BND"], n, tvol, cap)
    FIN = 0.005 / 12
    m, m2 = metrics(g, ret2.SPX), metrics(g, ret2.SPX, lo="2012-01")
    m3 = metrics(g, ret2.SPX, lo="1993-01", hi="2011-12")
    rows.append({"trend_n": n, "target_vol": tvol, "cap": cap, "borrow_spread_%": 100 * fin, **m, **{f"late_{k}": v for k, v in m2.items()}, **{f"early_{k}": v for k, v in m3.items()}})
d = pd.DataFrame(rows)
d["beat"] = (d.ret > d.bret) & (d.sh > d.bsh)
d["beat_both_halves"] = d.beat & (d.late_ret > d.late_bret) & (d.early_ret > d.early_bret)
d["higher_ret_lower_dd"] = (d.ret > d.bret) & (d.dd > d.bdd)
d.to_csv("strategies/output/batch9.csv", index=False)
print(len(d), "variants (stocks + Treasuries, 1993-2026). Beat S&P 500 on return AND Sharpe:", int(d.beat.sum()), "; in both 1993-2011 and 2012-2026:", int(d.beat_both_halves.sum()), "; higher return AND shallower worst drawdown:", int(d.higher_ret_lower_dd.sum()))
cols = ["trend_n", "target_vol", "cap", "borrow_spread_%", "ret", "bret", "vol", "sh", "bsh", "alpha", "t", "dd", "bdd", "early_ret", "early_bret", "late_ret", "late_bret"]
print(d[d.beat_both_halves].sort_values("sh", ascending=False)[cols].round(2).head(20).to_string(index=False))
