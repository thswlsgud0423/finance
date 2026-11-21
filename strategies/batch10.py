"""Batch 10: ensembles. Components (all net of costs, haircuts for paper momentum): A = levered trend stock+bond; B = trend-filtered momentum+profitability+low-variance mix;
C = 49-industry momentum top 10; D = quality mix; E = 10-month trend on the market (unlevered). Compare equal-weight mixes with the S&P 500 in both halves.

HOW IT WORKS
  Builds five monthly return series: A = strat() with a 12-month trend, 15% target volatility, 3x cap; B = trend-filtered
  momentum + profitability + low-variance mix; C = top 10 of 49 industries by momentum; D = quality mix; E = 10-month market
  trend. Then itertools.combinations makes all 31 equal-weight blends (sum(components) / len(components)) and compares each
  with the S&P 500 over the full sample and over both halves (1994-2011, 2012-2026).
"""
import itertools
import numpy as np
import pandas as pd
exec(open("strategies/batch08.py", encoding="utf-8").read().split("# ------------------------------------------------ Part 1")[0])
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 70)
fr = lp._french_csv
mkt_all = ff["Mkt-RF"] + ff.RF if False else ff["Mkt-RF"] + rf
lvl = (1 + mkt_all).cumprod()
trend = (lvl > lvl.rolling(10).mean()).shift(1).astype(float)
px2 = pd.DataFrame({"SPX": monthly_px("^SP500TR", "1986-01-01"), "BND": monthly_px("VFITX", "1986-01-01")}).dropna()
ret2 = px2.pct_change()
A = strat(px2, ret2, ["SPX", "BND"], 12, 0.15, 3.0)
mom = fr("10_Portfolios_Prior_12_2_CSV.zip")["Hi PRIOR"]
op = fr("Portfolios_Formed_on_OP_CSV.zip")["Hi 10"]
var = fr("Portfolios_Formed_on_VAR_CSV.zip")["Lo 10"]
mix = (mom + op + var) / 3
tr = trend.reindex(mix.index)
B = (tr * mix + (1 - tr) * rf.reindex(mix.index) - TC * tr.diff().abs().fillna(0) - 0.03 / 12).dropna()
ind = fr("49_Industry_Portfolios_CSV.zip").where(lambda x: x > -0.99)
sc = np.log1p(ind).rolling(12).sum().shift(2)
w = pd.DataFrame(0.0, index=ind.index, columns=ind.columns)
for t in ind.index:
    s = sc.loc[t].dropna()
    if len(s) >= 10:
        w.loc[t, s.nlargest(10).index] = 0.1
C = ((w * ind.fillna(0)).sum(axis=1) - TC * 0.5 * w.diff().abs().sum(axis=1) - 0.01 / 12)[sc.notna().sum(axis=1) >= 10]
quality = (fr("Portfolios_Formed_on_OP_CSV.zip")["Hi 20"] + fr("Portfolios_Formed_on_INV_CSV.zip")["Lo 20"] + fr("Portfolios_Formed_on_BETA_CSV.zip")["Lo 20"]) / 3
D = quality - 0.01 / 12
E = (trend * mkt_all + (1 - trend) * rf - TC * trend.diff().abs().fillna(0)).dropna()
comps = {"A levered trend stock+bond": A, "B trend-filtered momentum mix": B, "C industry momentum": C, "D quality mix": D, "E 10m trend (unlevered)": E}
bench = ret2.SPX
idx = bench.dropna().index
for k in comps:
    idx = idx.intersection(comps[k].dropna().index)
idx = idx[idx >= pd.Period("1994-02", "M")]
print("common sample", idx[0], idx[-1], len(idx), "months; benchmark = S&P 500 total return")
rows = []
combos = {"S&P 500": None}
for r in range(1, 6):
    for c in itertools.combinations(comps, r):
        combos[" + ".join(x[0] for x in c) + "  (" + ", ".join(x.split(' ', 1)[1][:18] for x in c) + ")"] = c
for name, c in combos.items():
    g = bench.loc[idx] if c is None else sum(comps[k].reindex(idx) for k in c) / len(c)
    m_all = metrics(g, bench)
    m_all = metrics(g.loc[idx], bench.loc[idx])
    e = metrics(g, bench.loc[idx], lo="1994-02", hi="2011-12")
    l = metrics(g, bench.loc[idx], lo="2012-01")
    rows.append({"mix": name, "ret": m_all["ret"], "bret": m_all["bret"], "vol": m_all["vol"], "sh": m_all["sh"], "bsh": m_all["bsh"], "alpha": m_all["alpha"], "t": m_all["t"],
                 "dd": m_all["dd"], "bdd": m_all["bdd"], "e_ret": e["ret"], "e_b": e["bret"], "e_sh": e["sh"], "e_bsh": e["bsh"], "l_ret": l["ret"], "l_b": l["bret"], "l_sh": l["sh"], "l_bsh": l["bsh"]})
d = pd.DataFrame(rows)
d["beat_full"] = (d.ret > d.bret) & (d.sh > d.bsh)
d["beat_both"] = d.beat_full & (d.e_ret > d.e_b) & (d.l_ret > d.l_b)
d["sharpe_both"] = (d.e_sh > d.e_bsh) & (d.l_sh > d.l_bsh)
d.to_csv("strategies/output/batch10.csv", index=False)
print(len(d) - 1, "mixes; beat S&P on return and Sharpe (full):", int(d.beat_full.sum()), "; beat on RETURN in both 1994-2011 and 2012-2026:", int(d.beat_both.sum()), "; higher Sharpe in both halves:", int(d.sharpe_both.sum()))
cols = ["mix", "ret", "bret", "vol", "sh", "bsh", "alpha", "t", "dd", "bdd", "e_ret", "e_b", "l_ret", "l_b"]
print(d[d.beat_both].sort_values("sh", ascending=False)[cols].round(2).head(15).to_string(index=False))
print("\nSingle components:")
print(d[d.mix.str.count(r"\+") == 0].round(2)[cols].to_string(index=False))
