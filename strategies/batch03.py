"""Batch 3: ~500 strategy variants. DISCOVER on 1963-1999 only, then TEST on 2000-2026 (never used for selection).
Selection rule (train only): Sharpe above the market AND alpha t >= 2.
Win in the test period: return AND Sharpe above the market AND alpha t >= 2 AND alpha > 0.
Costs: 10 bps per unit one-way turnover on rotation/timing; 0.5%/yr financing on borrowed money.
Static sorted portfolios (Ken French) are paper portfolios (no turnover cost modelled).

HOW IT WORKS
  1. Build a dict `strategies` of: every Ken French decile and 25-portfolio sort; single industries; an industry-rotation grid
     (lookback x top-k x winners/losers); a timing grid (trend 3-15 months, time-series momentum, volatility-managed
     market, calendar); all 2-way mixes of 11 base portfolios.
  2. stats() is run twice: on 1963-99 (TRAIN: selected = Sharpe above market and t >= 2) and on 2000-26 (TEST: test_win).
  3. Cluster the test winners by the correlation of their active returns (above 0.8 = the same idea). This shows the winners
     are a few ideas repeated, not 500 independent discoveries.
  Output: output/batch3.csv and output/winners3.pkl (read by batch04).
"""
import itertools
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
    if len(r) < 120:
        return None
    b, f = mkt_all.reindex(r.index), rf_all.reindex(r.index)
    ann = lambda x: (1 + x).prod() ** (12 / len(x)) - 1
    sh = lambda x: (x - f).mean() * 12 / (x.std() * np.sqrt(12))
    a, t = alpha(r - f, b - f)
    return {"ret": 100 * ann(r), "mret": 100 * ann(b), "sh": sh(r), "msh": sh(b), "alpha": a, "t": t, "n": len(r)}


strategies = {}      # name -> (net series, family)


def add(name, family, g, turn=None, lev=True):
    g = g.dropna()
    if turn is not None:
        g = g - TC * turn.reindex(g.index).fillna(0)
    strategies[name] = (g, family)
    if lev:
        strategies[name + " [lev]"] = (lever(g), family)


# ---------------------------------------------------------------- 1. every French sorted portfolio (deciles / 25 / industries)
decile_files = {"BE/ME": "Portfolios_Formed_on_BE-ME_CSV.zip", "E/P": "Portfolios_Formed_on_E-P_CSV.zip",
                "CF/P": "Portfolios_Formed_on_CF-P_CSV.zip", "D/P": "Portfolios_Formed_on_D-P_CSV.zip",
                "OP": "Portfolios_Formed_on_OP_CSV.zip", "INV": "Portfolios_Formed_on_INV_CSV.zip",
                "NI": "Portfolios_Formed_on_NI_CSV.zip", "VAR": "Portfolios_Formed_on_VAR_CSV.zip",
                "BETA": "Portfolios_Formed_on_BETA_CSV.zip", "SIZE": "Portfolios_Formed_on_ME_CSV.zip",
                "MOM": "10_Portfolios_Prior_12_2_CSV.zip"}
for key, f in decile_files.items():
    d = fr(f)
    d = d[list(d.columns)[-10:]]
    for c in d.columns:
        add(f"{key} decile {c}", "static sort", d[c])
for f in ["25_Portfolios_5x5_CSV.zip", "25_Portfolios_ME_Prior_12_2_CSV.zip"]:
    d = fr(f)
    for c in d.columns:
        add(f"{f[:20]} {c}", "static sort", d[c])
for f, nm in [("10_Industry_Portfolios_CSV.zip", "10 ind"), ("49_Industry_Portfolios_CSV.zip", "49 ind")]:
    d = fr(f).where(lambda x: x > -0.99)
    for c in d.columns:
        add(f"{nm} {c}", "single industry", d[c], lev=False)
print("static:", len(strategies), file=sys.stderr)

# ---------------------------------------------------------------- 2. industry rotation grid
for nmi, f in [("49", "49_Industry_Portfolios_CSV.zip"), ("10", "10_Industry_Portfolios_CSV.zip")]:
    ind = fr(f).where(lambda x: x > -0.99)
    lr = np.log1p(ind)
    for L, k, direction in itertools.product((1, 3, 6, 9, 12), (1, 3, 5, 10), (1, -1)):
        if nmi == "10" and k > 5:
            continue
        skip = 1 if L > 1 else 0
        score = lr.rolling(L).sum().shift(1 + skip - 1 if L > 1 else 1) * direction
        w = pd.DataFrame(0.0, index=ind.index, columns=ind.columns)
        for t in ind.index:
            s = score.loc[t].dropna()
            if len(s) >= k:
                w.loc[t, s.nlargest(k).index] = 1 / k
        ok = score.notna().sum(axis=1) >= k
        g = (w * ind.fillna(0)).sum(axis=1)[ok]
        add(f"{nmi} industries: {'winners' if direction == 1 else 'LOSERS'} of past {L}m, top {k}", "industry rotation", g,
            turn=0.5 * w.diff().abs().sum(axis=1), lev=True)
print("with rotation:", len(strategies), file=sys.stderr)

# ---------------------------------------------------------------- 3. market timing grid
lvl = (1 + mkt_all).cumprod()


def timing(pos, name, lev=False):
    pos = pos.astype(float).dropna()
    add(name, "timing", pos * mkt_all.reindex(pos.index) + (1 - pos) * rf_all.reindex(pos.index), turn=pos.diff().abs(), lev=lev)


for n in range(3, 16):
    timing((lvl > lvl.rolling(n).mean()).shift(1), f"Trend: above {n}-month average", lev=True)
for n in (3, 6, 9, 12):
    r = (1 + mkt_all).rolling(n).apply(np.prod, raw=True) - 1
    q = (1 + rf_all).rolling(n).apply(np.prod, raw=True) - 1
    timing(((r - q) > 0).shift(1), f"Time-series momentum: past {n}m return above T-bills", lev=True)
for n, cap in itertools.product((3, 6, 12), (1.0, 1.5, 2.0)):
    vol = mkt_all.rolling(n).std().shift(1)
    w = (mkt_all.rolling(120).std().shift(1) / vol).clip(0, cap)
    g = rf_all + w * (mkt_all - rf_all) - FIN * (w - 1).clip(lower=0)
    add(f"Vol-managed market: {n}m vol, max {cap}x", "timing", g.dropna(), turn=w.diff().abs(), lev=False)
for months in (list(range(1, 13)),):
    pass
for skip_m in (5, 6, 7, 8, 9):     # sell-in-May style: out of stocks in a block of 6 months
    inn = [(skip_m + i - 1) % 12 + 1 for i in range(6, 12)]
    pos = pd.Series([1.0 if p.month in inn else 0.0 for p in mkt_all.index], index=mkt_all.index)
    timing(pos, f"Calendar: stocks only in months {sorted(inn)}")

# ---------------------------------------------------------------- 4. 2-way mixes of 14 base factor portfolios (top-decile style)
base = {}
for key, col in [("BE/ME", "Hi 10"), ("E/P", "Hi 10"), ("CF/P", "Hi 10"), ("D/P", "Hi 10"), ("OP", "Hi 10"), ("INV", "Lo 10"),
                 ("NI", "Lo 10"), ("VAR", "Lo 10"), ("BETA", "Lo 10"), ("SIZE", "Lo 10"), ("MOM", "Hi PRIOR")]:
    d = fr(decile_files[key])
    base[f"{key} {col}"] = d[col]
for (a, ga), (b, gb) in itertools.combinations(base.items(), 2):
    add(f"MIX: {a} + {b}", "factor mix", (ga + gb) / 2)
print("total variants:", len(strategies), file=sys.stderr)

# ---------------------------------------------------------------- selection on TRAIN, evaluation on TEST
rows = []
for name, (net, fam) in strategies.items():
    tr, te = stats(net, T0, T1), stats(net, pd.Period("2000-01", "M"), T2)
    if tr is None or te is None:
        continue
    rows.append({"strategy": name, "family": fam, "tr_ret": tr["ret"], "tr_mret": tr["mret"], "tr_sh": tr["sh"], "tr_msh": tr["msh"],
                 "tr_alpha": tr["alpha"], "tr_t": tr["t"], "te_ret": te["ret"], "te_mret": te["mret"], "te_sh": te["sh"],
                 "te_msh": te["msh"], "te_alpha": te["alpha"], "te_t": te["t"]})
df = pd.DataFrame(rows)
df["selected"] = (df.tr_sh > df.tr_msh) & (df.tr_t >= 2)
df["test_win"] = (df.te_ret > df.te_mret) & (df.te_sh > df.te_msh) & (df.te_t >= 2) & (df.te_alpha > 0)
df["test_beat"] = (df.te_ret > df.te_mret) & (df.te_sh > df.te_msh)
df.to_csv(SP + "batch3.csv", index=False)
sel = df[df.selected]
print(f"variants: {len(df)}; selected on 1963-99 (Sharpe > market, alpha t>=2): {len(sel)}")
print(f"  of the selected, 2000-26: beat market on return AND Sharpe: {int(sel.test_beat.sum())}; also alpha t>=2 & alpha>0: {int(sel.test_win.sum())}")
print(f"  of ALL variants (no selection), 2000-26 beat on return and Sharpe: {int(df.test_beat.sum())} of {len(df)} ({100*df.test_beat.mean():.0f}%)")
print("\nBy family: selected -> won in the test")
print(sel.groupby("family").agg(selected=("strategy", "size"), beat_test=("test_beat", "sum"), won_test=("test_win", "sum")).to_string())
cols = ["strategy", "tr_ret", "tr_t", "te_ret", "te_mret", "te_sh", "te_msh", "te_alpha", "te_t"]
print("\nSelected on 1963-99 AND won on 2000-26 (sorted by test t):")
print(sel[sel.test_win].sort_values("te_t", ascending=False)[cols].round(2).head(40).to_string(index=False))

# ---------------------------------------------------------------- distinct ideas among the test winners (correlation of active returns)
import pickle
win = sel[sel.test_win].strategy.tolist()
pickle.dump({k: strategies[k][0] for k in win}, open(SP + "winners3.pkl", "wb"))
act = pd.DataFrame({k: (strategies[k][0] - mkt_all.reindex(strategies[k][0].index)) for k in win})
act = act[act.index >= pd.Period("2000-01", "M")].dropna()
corr = act.corr()
clusters = []
for k in sorted(win, key=lambda x: -float(df.set_index("strategy").loc[x, "te_t"])):
    for c in clusters:
        if corr.loc[k, c[0]] > 0.80:
            c.append(k)
            break
    else:
        clusters.append([k])
print(f"\n{len(win)} test winners form {len(clusters)} distinct clusters (active-return correlation > 0.80 = same idea):")
for c in clusters:
    print(f"  [{len(c)}] best: {c[0]}   (others: {', '.join(x[:38] for x in c[1:3])}{'...' if len(c) > 3 else ''})")
