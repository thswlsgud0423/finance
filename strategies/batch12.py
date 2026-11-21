"""Batch 12: strategies 13-28 of the user's list, as far as free data allows.
Paper portfolios = Ken French (1963-2026) and AQR's QMJ / BAB factors; real ETFs where one exists.
Not testable with free data: PEAD (needs analyst estimates), insider buying (needs Form 4 parsing), spin-offs.

HOW IT WORKS
  Same structure as batch11. New: aqr() reads AQR's QMJ and BAB Excel files (the USA column). A long-short factor has no
  meaningful return on its own, so it is added on top of the market: mkt + factor - 3%/yr cost - 0.5% financing.
  The Piotroski, NOA and shareholder-yield proxies are averages of the closest Ken French deciles. Real ETFs follow.
"""
import numpy as np, pandas as pd
import lazy_prices.lazy_prices as lp
pd.set_option("display.width", 250)
ff = lp.french_factors(); rf = ff["RF"]; mkt = ff["Mkt-RF"] + rf
fr = lp._french_csv
D = lambda f, c: fr(f)[c]
H = lambda g, h: g - h / 1200                       # extra yearly cost haircut for paper portfolios


def aqr(path, sheet):
    d = pd.read_excel(path, sheet_name=sheet, header=None, skiprows=18)
    d.columns = d.iloc[0]; d = d.iloc[1:]
    s = pd.Series(pd.to_numeric(d["USA"], errors="coerce").values, index=pd.to_datetime(d["DATE"]).dt.to_period("M")).dropna()
    return s


qmj = aqr("strategies/output/qmj.xlsx", "QMJ Factors"); bab = aqr("strategies/output/bab.xlsx", "BAB Factors")
print("AQR USA factors:", qmj.index[0], "-", qmj.index[-1], "| BAB", bab.index[0], "-", bab.index[-1])
lo = lambda f, c: D(f, c)
S = {
 "14 Low volatility (lowest-beta decile)": H(D("Portfolios_Formed_on_BETA_CSV.zip", "Lo 10"), 1),
 "14 Low volatility (lowest-variance decile)": H(D("Portfolios_Formed_on_VAR_CSV.zip", "Lo 10"), 1),
 "15 Low investment / asset growth (lowest decile)": H(D("Portfolios_Formed_on_INV_CSV.zip", "Lo 10"), 1),
 "16 Buyback proxy (lowest net share issuance)": H(D("Portfolios_Formed_on_NI_CSV.zip", "Lo 10"), 1),
 "17 Low accruals (lowest decile)": H(D("Portfolios_Formed_on_AC_CSV.zip", "Lo 10"), 1),
 "19 Gross-profit proxy (highest operating profitability)": H(D("Portfolios_Formed_on_OP_CSV.zip", "Hi 10"), 1),
 "21 Long-term reversal (5y losers)": H(D("10_Portfolios_Prior_60_13_CSV.zip", "Lo PRIOR"), 2),
 "22 Piotroski proxy* (value+profit+low invest+low issuance)": H((D("Portfolios_Formed_on_BE-ME_CSV.zip", "Hi 10") + D("Portfolios_Formed_on_OP_CSV.zip", "Hi 10") + D("Portfolios_Formed_on_INV_CSV.zip", "Lo 10") + D("Portfolios_Formed_on_NI_CSV.zip", "Lo 10")) / 4, 1),
 "23 Operating cash flow yield (top cash-flow/price decile)": H(D("Portfolios_Formed_on_CF-P_CSV.zip", "Hi 10"), 1),
 "24 NOA proxy* (low investment + low accruals)": H((D("Portfolios_Formed_on_INV_CSV.zip", "Lo 10") + D("Portfolios_Formed_on_AC_CSV.zip", "Lo 10")) / 2, 1),
 "27 Shareholder yield + quality proxy* (div yield+low issuance+profit)": H((D("Portfolios_Formed_on_D-P_CSV.zip", "Hi 10") + D("Portfolios_Formed_on_NI_CSV.zip", "Lo 10") + D("Portfolios_Formed_on_OP_CSV.zip", "Hi 10")) / 3, 1),
}
# long/short AQR factors are excess returns: show them as "market + 1x factor" (3%/yr extra cost for the short side, + financing)
for nm, f in (("18 QMJ (AQR, USA): market + 1x factor", qmj), ("14 BAB (AQR, USA): market + 1x factor", bab)):
    g = f.reindex(mkt.index).dropna()
    S[nm] = (mkt.reindex(g.index) + g) - 3 / 1200 - 0.5 / 1200


def st(r, lo):
    r = r[r.index >= pd.Period(lo, "M")].dropna(); b = mkt.reindex(r.index); f = rf.reindex(r.index)
    ann = lambda x: (1 + x).prod() ** (12 / len(x)) - 1; sh = lambda x: (x - f).mean() * 12 / (x.std() * np.sqrt(12))
    a, t = lp.ols_hac(r - f, pd.DataFrame({"m": b - f}), lags=6); c = (1 + r).cumprod()
    return dict(ret=100 * ann(r), diff=100 * (ann(r) - ann(b)), sh=sh(r), msh=sh(b), t=t["alpha"], dd=100 * (c / c.cummax() - 1).min(), n=len(r))


rows = []
for k, r in S.items():
    start = max(r.dropna().index[0], pd.Period("1963-07", "M"))
    for lo_ in (str(start), "2000-01", "2014-01", "2020-01"):
        rows.append(dict(strategy=k, since=lo_[:4], **st(r, lo_)))
d = pd.DataFrame(rows)
print(d.pivot(index="strategy", columns="since", values=["diff", "t"]).round(1).to_string())
print(d.groupby("strategy").first()[["ret", "sh", "msh", "dd"]].round(2).to_string())

# real ETFs
def m(t):
    x = lp.daily_adjclose(t, start="2003-01-01").resample("ME").last(); x.index = x.index.to_period("M"); return x
rows = []
for t, what in [("USMV", "14 low vol"), ("SPLV", "14 low vol"), ("PKW", "16 buyback"), ("SYLD", "27 shareholder yield"), ("FDVV", "27 dividend+quality"),
                ("QUAL", "18 quality"), ("DBV", "28 currency carry"), ("COWZ", "23 free cash flow yield"), ("SPY", "base")]:
    try:
        px = m(t); rows.append((t, what, px))
    except Exception as e:
        print(t, "no data", str(e)[:50])
spy = dict((t, p) for t, w, p in rows)["SPY"].pct_change()
out = []
for t, what, px in rows:
    if t == "SPY": continue
    x = px.pct_change().dropna(); x = x[x.index <= rf.index[-1]]; b = spy.reindex(x.index); f = rf.reindex(x.index)
    ann = lambda z: (1 + z).prod() ** (12 / len(z)) - 1; a, tt = lp.ols_hac(x - f, pd.DataFrame({"m": b - f}), lags=6)
    out.append(dict(etf=t, idea=what, start=str(x.index[0]), ret=100 * ann(x), spy=100 * ann(b), diff=100 * (ann(x) - ann(b)), t=tt["alpha"]))
print("\nREAL ETFs vs SPY:"); print(pd.DataFrame(out).round(1).to_string(index=False))
