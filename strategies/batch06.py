"""Batch 6: DAILY strategies on the US market 1926-2026: leveraged trend, vol targeting, calendar effects.
Discover on 1927-1999, test on 2000-2026. Costs: 10 bps per unit of position change, financing = T-bill + 0.5%/yr on borrowed money.

HOW IT WORKS
  Uses Ken French's DAILY market file (1926-). The core is levered_return(w):
      rf + w * (mkt - rf) - financing * (w - 1) - cost * |change in w|
  Every strategy is just a different weight series w:
      trend:            on * m            (on = price above its n-day average; m = 1, 1.5, 2, 3x)
      trend + vol target: on * (0.15 / 20-day vol)
      vol target only:  tgt / vol
      calendar:         0/1 masks for turn of the month and weekdays
  Selected on 1927-99 (return and Sharpe above market, t >= 2), tested on 2000-26.
"""
import io
import itertools
import zipfile

import numpy as np
import pandas as pd
import requests

import lazy_prices.lazy_prices as lp

pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 80)
SP = "strategies/output/"
TC = 0.001
FINd = 0.005 / 252


def french_daily():
    path = lp.CACHE / "F-F_Research_Data_Factors_daily_CSV.zip"
    if not path.exists():
        r = requests.get("https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_daily_CSV.zip",
                         headers={"User-Agent": "Mozilla/5.0"}, timeout=120)
        r.raise_for_status()
        path.write_bytes(r.content)
    raw = zipfile.ZipFile(path).read(zipfile.ZipFile(path).namelist()[0]).decode("latin-1").splitlines()
    rows = []
    for line in raw:
        p = [x.strip() for x in line.split(",")]
        if len(p) >= 5 and len(p[0]) == 8 and p[0].isdigit():
            rows.append(p[:5])
    d = pd.DataFrame(rows, columns=["date", "mkt_rf", "smb", "hml", "rf"]).astype({"mkt_rf": float, "smb": float, "hml": float, "rf": float})
    d.index = pd.to_datetime(d.pop("date"), format="%Y%m%d")
    return d / 100


d = french_daily()
rf = d.rf
mkt = d.mkt_rf + rf
print("daily data", d.index[0].date(), d.index[-1].date(), len(d))
lvl = (1 + mkt).cumprod()
T1, T2 = pd.Timestamp("1999-12-31"), pd.Timestamp("2026-12-31")
TEST0 = pd.Timestamp("2000-01-01")


def nw_alpha(y, x, lags=10):
    a, t = lp.ols_hac(y, pd.DataFrame({"m": x}), lags=lags)
    return 252 * 100 * a["alpha"], t["alpha"]


def stats(net, lo, hi):
    r = net[(net.index >= lo) & (net.index <= hi)].dropna()
    b, f = mkt.reindex(r.index), rf.reindex(r.index)
    ann = lambda x: (1 + x).prod() ** (252 / len(x)) - 1
    sh = lambda x: (x - f).mean() * 252 / (x.std() * np.sqrt(252))
    a, t = nw_alpha(r - f, b - f)
    cum = (1 + r).cumprod()
    bc = (1 + b).cumprod()
    return {"ret": 100 * ann(r), "mret": 100 * ann(b), "sh": sh(r), "msh": sh(b), "alpha": a, "t": t,
            "dd": 100 * (cum / cum.cummax() - 1).min(), "mdd": 100 * (bc / bc.cummax() - 1).min(), "vol": 100 * r.std() * np.sqrt(252)}


strategies = {}


def levered_return(weight):
    """Daily return with exposure `weight` (can exceed 1): borrow at T-bill + 0.5%, costs on weight changes."""
    w = weight.astype(float)
    r = rf + w * (mkt - rf) - FINd * (w - 1).clip(lower=0) - TC * w.diff().abs().fillna(0)
    return r


for n, m in itertools.product((50, 100, 150, 200, 250), (1.0, 1.5, 2.0, 3.0)):
    on = (lvl > lvl.rolling(n).mean()).shift(1).fillna(False)
    strategies[f"Trend {n}d, {m}x when in stocks"] = (levered_return(on * m), "leveraged trend")
for n, m in itertools.product((100, 200), (1.5, 2.0, 3.0)):
    on = (lvl > lvl.rolling(n).mean()).shift(1).fillna(False)
    vol = mkt.rolling(20).std().shift(1) * np.sqrt(252)
    w = (on * (0.15 / vol)).clip(0, m)
    strategies[f"Trend {n}d + vol target 15% (max {m}x)"] = (levered_return(w), "trend + vol target")
for tgt, cap in itertools.product((0.10, 0.15, 0.20), (1.5, 2.0, 3.0)):
    vol = mkt.rolling(20).std().shift(1) * np.sqrt(252)
    w = (tgt / vol).clip(0, cap)
    strategies[f"Vol target {int(tgt*100)}% (max {cap}x)"] = (levered_return(w), "vol target")

# calendar effects (daily): turn-of-month window, days around holidays, day of week
idx = mkt.index
month = idx.to_period("M")
pos_in_month = pd.Series(range(len(idx)), idx).groupby(month).cumcount()
n_in_month = pd.Series(1, idx).groupby(month).transform("sum")
from_end = n_in_month - 1 - pos_in_month          # 0 = last trading day of the month
for before, after in itertools.product((0, 1, 2, 3), (1, 2, 3, 4, 5)):
    inn = ((from_end < before + 1) & (before >= 0) & (from_end <= before)) | (pos_in_month < after)
    for m in (1.0, 2.0):
        strategies[f"Turn of month: last {before + 1} + first {after} days, {m}x"] = (levered_return(inn.shift(1).fillna(False) * m * 0 + inn * m), "calendar")
for m in (1.0, 2.0):
    dow = pd.Series(idx.dayofweek, idx)
    strategies[f"Avoid Mondays, {m}x"] = (levered_return((dow != 0) * m), "calendar")
    strategies[f"Only Tuesday-Friday closes (skip Monday), {m}x"] = (levered_return((dow != 0) * m), "calendar")
strategies = {k: v for k, v in strategies.items()}
rows = []
for name, (net, fam) in strategies.items():
    tr, te = stats(net, pd.Timestamp("1927-01-01"), T1), stats(net, TEST0, T2)
    rows.append({"strategy": name, "family": fam, "tr_ret": tr["ret"], "tr_mret": tr["mret"], "tr_sh": tr["sh"], "tr_msh": tr["msh"], "tr_t": tr["t"],
                 "te_ret": te["ret"], "te_mret": te["mret"], "te_sh": te["sh"], "te_msh": te["msh"], "te_alpha": te["alpha"], "te_t": te["t"],
                 "te_dd": te["dd"], "te_mdd": te["mdd"], "te_vol": te["vol"]})
df = pd.DataFrame(rows)
df["selected"] = (df.tr_ret > df.tr_mret) & (df.tr_sh > df.tr_msh) & (df.tr_t >= 2)
df["test_win"] = df.selected & (df.te_ret > df.te_mret) & (df.te_sh > df.te_msh) & (df.te_t >= 2) & (df.te_alpha > 0)
df.to_csv(SP + "batch6.csv", index=False)
s = df[df.selected]
print(f"variants {len(df)}; selected on 1927-99 (return AND Sharpe above market, t>=2): {len(s)}; won on 2000-26: {int(s.test_win.sum())}")
print(s.groupby("family").agg(selected=("strategy", "size"), won=("test_win", "sum")).to_string())
cols = ["strategy", "tr_ret", "tr_mret", "te_ret", "te_mret", "te_sh", "te_msh", "te_alpha", "te_t", "te_vol", "te_dd", "te_mdd"]
print("\nWinners (sorted by test return):")
print(s[s.test_win].sort_values("te_ret", ascending=False)[cols].round(2).head(30).to_string(index=False))
