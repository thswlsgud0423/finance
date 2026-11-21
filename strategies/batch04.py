"""Batch 4: (A) realism check of batch-3 winners; (B) new candidates (3-way mixes, trend-filtered mixes), same train/test rule.

HOW IT WORKS
  A. Reload the batch03 winners (output/winners3.pkl), subtract the cost haircut and re-measure on 2000+ and 2014+.
  B. Build 3-way mixes and trend-filtered mixes (g = trend * mix + (1 - trend) * rf, with turnover cost on each switch) and
     repeat the train (1963-99) / test (2000-26) rule.
  Needs batch03 to have been run first.
"""
import itertools
import pickle
import sys

import numpy as np
import pandas as pd

import lazy_prices.lazy_prices as lp

pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 70)
SP = "strategies/output/"
TC, FIN = 0.001, 0.005 / 12
ff = lp.french_factors()
rf_all = ff["RF"]
mkt_all = ff["Mkt-RF"] + rf_all
fr = lp._french_csv
T0, T1, T2 = pd.Period("1963-07", "M"), pd.Period("1999-12", "M"), pd.Period("2026-09", "M")
TEST0 = pd.Period("2000-01", "M")


def alpha(y, x, lags=6):
    a, t = lp.ols_hac(y, pd.DataFrame({"m": x}), lags=lags)
    return 1200 * a["alpha"], t["alpha"]


def lever(g):
    vg, vm = g.rolling(120).std().shift(1), mkt_all.reindex(g.index).rolling(120).std().shift(1)
    L = (vm / vg).clip(0.5, 2.0)
    rf = rf_all.reindex(g.index)
    return rf + L * (g - rf) - FIN * (L - 1).clip(lower=0)


def stats(net, lo, hi):
    r = net[(net.index >= lo) & (net.index <= hi)].dropna()
    if len(r) < 60:
        return None
    b, f = mkt_all.reindex(r.index), rf_all.reindex(r.index)
    ann = lambda x: (1 + x).prod() ** (12 / len(x)) - 1
    sh = lambda x: (x - f).mean() * 12 / (x.std() * np.sqrt(12))
    a, t = alpha(r - f, b - f)
    cum = (1 + r).cumprod()
    return {"ret": 100 * ann(r), "mret": 100 * ann(b), "sh": sh(r), "msh": sh(b), "alpha": a, "t": t,
            "dd": 100 * (cum / cum.cummax() - 1).min(), "mdd": 100 * (((1 + b).cumprod()) / ((1 + b).cumprod()).cummax() - 1).min()}


# ======================================================= A. realism check on the batch-3 winners
win = pickle.load(open(SP + "winners3.pkl", "rb"))
leaders = ["MIX: VAR Lo 10 + MOM Hi PRIOR", "10 industries: winners of past 6m, top 5", "MIX: OP Hi 10 + MOM Hi PRIOR",
           "10 industries: winners of past 12m, top 5 [lev]", "MIX: E/P Hi 10 + OP Hi 10", "49 industries: winners of past 12m, top 5 [lev]",
           "25_Portfolios_ME_Pri ME2 PRIOR4", "MIX: D/P Hi 10 + MOM Hi PRIOR", "25_Portfolios_ME_Pri ME1 PRIOR4"]
rows = []
for k in leaders:
    net = win[k]
    h = 3.0 if ("MOM" in k or "PRIOR" in k) and "industries" not in k else (1.0 if "industries" in k else 1.0)
    adj = net - h / 100 / 12
    for lab, series, hc in (("as tested", net, 0.0), (f"after {h:.0f}%/yr extra cost", adj, h)):
        te, late = stats(series, TEST0, T2), stats(series, pd.Period("2014-01", "M"), T2)
        pre = stats(series, T0, T1)
        rows.append({"strategy": k, "version": lab, "ret_2000+": te["ret"], "mkt_2000+": te["mret"], "alpha_2000+": te["alpha"], "t_2000+": te["t"],
                     "alpha_2014+": late["alpha"] if late else np.nan, "t_2014+": late["t"] if late else np.nan,
                     "maxDD_%": te["dd"], "mktDD_%": te["mdd"]})
print("A. Realism check of the 9 cluster leaders found on 1963-99 (test = 2000-2026)")
print(pd.DataFrame(rows).round(2).to_string(index=False))

# ======================================================= B. new candidates
decile_files = {"BE/ME": ("Portfolios_Formed_on_BE-ME_CSV.zip", "Hi 10"), "E/P": ("Portfolios_Formed_on_E-P_CSV.zip", "Hi 10"),
                "CF/P": ("Portfolios_Formed_on_CF-P_CSV.zip", "Hi 10"), "D/P": ("Portfolios_Formed_on_D-P_CSV.zip", "Hi 10"),
                "OP": ("Portfolios_Formed_on_OP_CSV.zip", "Hi 10"), "INV": ("Portfolios_Formed_on_INV_CSV.zip", "Lo 10"),
                "NI": ("Portfolios_Formed_on_NI_CSV.zip", "Lo 10"), "VAR": ("Portfolios_Formed_on_VAR_CSV.zip", "Lo 10"),
                "BETA": ("Portfolios_Formed_on_BETA_CSV.zip", "Lo 10"), "SIZE": ("Portfolios_Formed_on_ME_CSV.zip", "Lo 10")}
base = {k: fr(f)[c] for k, (f, c) in decile_files.items()}
mom = fr("10_Portfolios_Prior_12_2_CSV.zip")["Hi PRIOR"]
lvl = (1 + mkt_all).cumprod()
trend_on = (lvl > lvl.rolling(10).mean()).shift(1).astype(float)
strategies = {}


def add(name, fam, g, turn=None, lev=True):
    g = g.dropna()
    if turn is not None:
        g = g - TC * turn.reindex(g.index).fillna(0)
    strategies[name] = (g, fam)
    if lev:
        strategies[name + " [lev]"] = (lever(g), fam)


for combo in itertools.combinations(base, 3):
    add("MIX3: " + " + ".join(combo), "3-way mix (no momentum)", sum(base[c] for c in combo) / 3)
for combo in itertools.combinations(base, 2):
    add("MIX3: MOM + " + " + ".join(combo), "3-way mix (with momentum)", (mom + sum(base[c] for c in combo)) / 3)
tr = trend_on
for nm, g in [("MOM + VAR", (mom + base["VAR"]) / 2), ("MOM + OP", (mom + base["OP"]) / 2), ("MOM + BE/ME", (mom + base["BE/ME"]) / 2),
              ("E/P + OP", (base["E/P"] + base["OP"]) / 2), ("OP + INV + BETA", (base["OP"] + base["INV"] + base["BETA"]) / 3),
              ("MOM + OP + VAR", (mom + base["OP"] + base["VAR"]) / 3), ("BE/ME + MOM + OP", (base["BE/ME"] + mom + base["OP"]) / 3)]:
    gg = tr.reindex(g.index) * g + (1 - tr.reindex(g.index)) * rf_all.reindex(g.index)
    add(f"TREND-FILTERED: {nm}", "mix + trend filter", gg, turn=tr.diff().abs())
for nmi, f in [("49", "49_Industry_Portfolios_CSV.zip"), ("10", "10_Industry_Portfolios_CSV.zip")]:
    ind = fr(f).where(lambda x: x > -0.99)
    lr = np.log1p(ind)
    for L, k in itertools.product((6, 12), (3, 5)):
        sc = lr.rolling(L).sum().shift(2)
        w = pd.DataFrame(0.0, index=ind.index, columns=ind.columns)
        for t in ind.index:
            s = sc.loc[t].dropna()
            if len(s) >= k:
                w.loc[t, s.nlargest(k).index] = 1 / k
        g = (w * ind.fillna(0)).sum(axis=1)[sc.notna().sum(axis=1) >= k]
        gg = tr.reindex(g.index) * g + (1 - tr.reindex(g.index)) * rf_all.reindex(g.index)
        add(f"TREND-FILTERED: {nmi} industries momentum {L}m top {k}", "mix + trend filter", gg,
            turn=0.5 * w.diff().abs().sum(axis=1).reindex(g.index) + tr.diff().abs().reindex(g.index))
print(f"\nB. new candidates: {len(strategies)}", file=sys.stderr)
rows = []
for name, (net, fam) in strategies.items():
    a, b = stats(net, T0, T1), stats(net, TEST0, T2)
    if a is None or b is None:
        continue
    rows.append({"strategy": name, "family": fam, "tr_sh": a["sh"], "tr_msh": a["msh"], "tr_t": a["t"], "te_ret": b["ret"], "te_mret": b["mret"],
                 "te_sh": b["sh"], "te_msh": b["msh"], "te_alpha": b["alpha"], "te_t": b["t"]})
d = pd.DataFrame(rows)
d["selected"] = (d.tr_sh > d.tr_msh) & (d.tr_t >= 2)
d["test_win"] = d.selected & (d.te_ret > d.te_mret) & (d.te_sh > d.te_msh) & (d.te_t >= 2) & (d.te_alpha > 0)
d.to_csv(SP + "batch4.csv", index=False)
s = d[d.selected]
print(f"\nB. variants {len(d)}; selected on 1963-99: {len(s)}; of those, won on 2000-26 (t>=2): {int(s.test_win.sum())}  (chance alone: about {0.025*len(s):.0f})")
print(s.groupby("family").agg(selected=("strategy", "size"), won=("test_win", "sum")).to_string())
print("\nBest new winners by test t (those WITHOUT momentum first):")
w = s[s.test_win].copy()
w["has_mom"] = w.strategy.str.contains("MOM|momentum")
print(w.sort_values(["has_mom", "te_t"], ascending=[True, False])[["strategy", "te_ret", "te_mret", "te_sh", "te_msh", "te_alpha", "te_t"]].round(2).head(25).to_string(index=False))
pickle.dump({k: strategies[k][0] for k in w.strategy}, open(SP + "winners4.pkl", "wb"))
