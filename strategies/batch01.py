"""Batch 1: many published strategies vs the US market, with a strict, pre-declared bar. Scratch work.
Bar (declared BEFORE looking at results):
  beats_raw  : net return/yr AND Sharpe both above the market over the same months
  suggestive : beats_raw + alpha t >= 2 + alpha > 0 in both halves of its sample
  solid      : beats_raw + alpha t >= Bonferroni threshold for the number of variants tried + alpha > 0 in both halves
               + alpha >= 0 after 2014
Costs: 10 bps per unit of one-way turnover (rotation / timing), financing = T-bill + 0.5%/yr on borrowed money.
Factor portfolios are paper portfolios (Ken French, value-weighted): no turnover cost modelled (flagged).

HOW IT WORKS
  1. Load about 15 Ken French portfolios (value, momentum, quality, low risk, size...).
  2. Build them as single sorts and 2-3 way mixes; build industry momentum (rank 49 or 10 industries on past return, hold the
     top k); build market timing (trend, 10-month rule, calendar).
  3. Each strategy is registered through add(), which also adds a copy levered to market volatility (lever()).
  4. evaluate() computes return, Sharpe, alpha, t, alpha in each half of the sample, alpha since 2014 and max drawdown.
  5. At the end three flags are set against the PRE-DECLARED bar: beats_raw, suggestive, solid. The Bonferroni cut-off is
     NormalDist().inv_cdf(1 - 0.05 / (2N)) for N variants (a stricter t when many are tried).
  Output: strategies/output/batch1.csv (read by batch02).

BUILDING BLOCKS (these repeat in almost every script, so learn them here once)
  lp._french_csv(zip)   Ken French file -> monthly returns (decimals), one column per portfolio, indexed by month.
  lp.french_factors()   Mkt-RF (market minus T-bill), RF (T-bill), SMB, HML, MOM. Market return = Mkt-RF + RF.
  lp.daily_adjclose(t)  Yahoo prices adjusted for dividends/splits; .resample("ME").last() makes them monthly.
  .shift(1)             NO LOOK-AHEAD: a signal known at the end of month t is traded in month t+1. Check every signal for it.
  annual return         (1 + r).prod() ** (12 / n) - 1   (compounded, not the average).
  Sharpe                mean monthly excess return * 12 / (monthly volatility * sqrt(12)).
  alpha and t           lp.ols_hac(strategy - rf, market - rf): regress on the market; intercept * 1200 = alpha in %/yr;
                        t uses Newey-West standard errors (robust to autocorrelation). t >= 2 = probably not luck (one test).
  drawdown              cum / cum.cummax() - 1, then .min().
  cost                  TC * 0.5 * sum(|change in weights|): 10 bps per unit traded one way.
  financing             FIN * (leverage - 1) when leverage > 1: T-bill + 0.5%/yr on borrowed money.
  lever(g)              scale a return series so its volatility matches the market's, using only the trailing 120 months.
  top-k rotation        each month rank industries by past return (nlargest(k)), weight 1/k each, multiply by next-month returns.
  trend filter          price > price.rolling(n).mean(), shifted one month: 1 = hold stocks, 0 = hold T-bills or bonds.
"""
import sys

import numpy as np
import pandas as pd
from statistics import NormalDist

import lazy_prices.lazy_prices as lp

TC = 0.001  # trading cost
FIN = 0.005 / 12  # financing cost
START = pd.Period("1963-07", "M")
END = pd.Period("2026-09", "M")

fr = lambda name: lp._french_csv(name) # loading French factors from CSV files
ff = lp.french_factors()                               # Mkt-RF SMB HML RF MOM (1927+)
# ff - The Fama-French factors, including the risk-free rate (RF),
# the market excess return (Mkt-RF), the size factor (SMB: small companies - big companies),
# and the value factor (HML: high book-to-market - low book-to-market).
# MOM (Last year's winners - losers)
rf_all = ff["RF"]
mkt_all = ff["Mkt-RF"] + rf_all # monthly return of the whole US stock market
mkt_xs = ff["Mkt-RF"]


def nw_alpha(y, x, lags=6):
    a, t = lp.ols_hac(y, pd.DataFrame({"m": x}), lags=lags)
    return 1200 * a["alpha"], t["alpha"], a["m"]


def lever(g, rf, cap=(0.5, 2.0)):
    """Scale excess return so volatility matches the market's, using only trailing 120 months (no look-ahead)."""
    vg = g.rolling(120).std().shift(1) # recent volatility, one month lag
    vm = mkt_all.reindex(g.index).rolling(120).std().shift(1) # market volatility, one month lag
    L = (vm / vg).clip(*cap) # clip sets the lower and upper bounds for the leverage ratio
    net = rf + L * (g - rf) - FIN * (L - 1).clip(lower=0)
    return net, L


def evaluate(name, family, net, turn=None, note=""):
    net = net.dropna()
    if turn is not None:
        net = net - TC * turn.reindex(net.index).fillna(0)
    net = net[(net.index >= START) & (net.index <= END)]
    rf = rf_all.reindex(net.index)
    m = mkt_all.reindex(net.index)
    n = len(net)
    # 연복리 수익률 계산
    # (1+r) -> monthly returns like 100% + 2% = 1.02
    ann = lambda r: (1 + r).prod() ** (12 / len(r)) - 1 # annual return
    # sharp = (평균 수익률 - 현금 수익률) / 변동성
    # 대략적인 기준:
    # - 0.4~0.6: 보통 주식시장 수준
    # - 0.8 이상: 아주 좋음
    # - 1.0 이상: 훌륭하지만, 너무 좋아서 의심해 봐야 하는 경우가 많음
    sharpe = lambda r, rfx: (r - rfx).mean() * 12 / (r.std() * np.sqrt(12))
    a, t, beta = nw_alpha(net - rf, mkt_xs.reindex(net.index))
    half = n // 2
    a1, _, _ = nw_alpha(net.iloc[:half] - rf.iloc[:half], mkt_xs.reindex(net.index).iloc[:half])
    a2, _, _ = nw_alpha(net.iloc[half:] - rf.iloc[half:], mkt_xs.reindex(net.index).iloc[half:])
    late = net.index >= pd.Period("2014-01", "M")
    a3 = nw_alpha(net[late] - rf[late], mkt_xs.reindex(net.index)[late])[0] if late.sum() > 60 else np.nan
    # drawdown - the maximum loss from a peak to a trough of a portfolio
    cum = (1 + net).cumprod()
    return {"strategy": name, "family": family, "from": str(net.index[0]), "months": n,
            "ret_%": 100 * ann(net), "mkt_ret_%": 100 * ann(m), "vol_%": 100 * net.std() * np.sqrt(12),
            "sharpe": sharpe(net, rf), "mkt_sharpe": sharpe(m, rf), "beta": beta,
            "alpha_%yr": a, "alpha_t": t, "alpha_1st_half": a1, "alpha_2nd_half": a2, "alpha_since_2014": a3,
            "maxDD_%": 100 * (cum / cum.cummax() - 1).min(), "note": note}


rows = []


def add(name, family, g, rf=None, turn=None, lev=True, note="paper portfolio, no turnover cost"):
    """Register a strategy: unlevered, and (optionally) levered to market volatility."""
    g = g.dropna()
    rows.append(evaluate(name, family, g, turn, note))
    if lev:
        net, L = lever(g, rf_all.reindex(g.index))
        rows.append(evaluate(name + " [levered to mkt vol]", family, net, turn, note + "; leverage uses trailing 120m vol"))


# ---------------------------------------------------------------- Family 1: factor portfolios
# download the CSV files
V = fr("Portfolios_Formed_on_BE-ME_CSV.zip")
EP = fr("Portfolios_Formed_on_E-P_CSV.zip")
CFP = fr("Portfolios_Formed_on_CF-P_CSV.zip")
DP = fr("Portfolios_Formed_on_D-P_CSV.zip")
MOM = fr("10_Portfolios_Prior_12_2_CSV.zip")
SZ = fr("Portfolios_Formed_on_ME_CSV.zip")
S6 = fr("6_Portfolios_2x3_CSV.zip")
VAR = fr("Portfolios_Formed_on_VAR_CSV.zip")
BETA = fr("Portfolios_Formed_on_BETA_CSV.zip")
OP = fr("Portfolios_Formed_on_OP_CSV.zip")
INV = fr("Portfolios_Formed_on_INV_CSV.zip")
NI = fr("Portfolios_Formed_on_NI_CSV.zip")

# 수익성 가장 높은 상위 20% (Hi 20) 포트폴리오, 수익성 가장 낮은 하위 20% (Lo 20) 포트폴리오
hv, ep, cf, dp = V["Hi 20"], EP["Hi 20"], CFP["Hi 20"], DP["Hi 20"]
mo = MOM["Hi PRIOR"]
mo9 = MOM["PRIOR 9"]
smv, bgv = S6["SMALL HiBM"], S6["BIG HiBM"]
small = SZ["Lo 20"]
lowvar, lowbeta = VAR["Lo 20"], BETA["Lo 20"]
prof, lowinv, lowiss = OP["Hi 20"], INV["Lo 20"], NI["Lo 20"]
idx = hv.index
quality = (prof + lowinv + lowbeta) / 3
singles = {"Value (book/price top 20%)": hv, "Value (earnings/price top 20%)": ep, "Value (cash flow/price top 20%)": cf,
           "Dividend yield top 20%": dp, "Momentum (top decile)": mo, "Momentum (9th decile)": mo9,
           "Small value": smv, "Big value": bgv, "Small caps (smallest 20%)": small, "Low variance (lowest 20%)": lowvar,
           "Low beta (lowest 20%)": lowbeta, "Profitability (top 20%)": prof, "Conservative investment (low 20%)": lowinv,
           "Low share issuance (lowest 20%)": lowiss, "Quality mix (profit+low invest+low beta)": quality}
for k, s in singles.items():
    add(k, "factor", s)
combos = {"Value + Momentum": (hv + mo) / 2, "Value + Momentum + Quality": (hv + mo + quality) / 3,
          "Small value + Momentum + Quality": (smv + mo + quality) / 3, "Value + Quality": (hv + quality) / 2,
          "Momentum + Quality": (mo + quality) / 2, "Value(book+earnings+cashflow) mix": (hv + ep + cf) / 3}
for k, s in combos.items():
    add(k, "factor mix", s)

# ---------------------------------------------------------------- Family 2: industry momentum
# 사업별 가장 많이 오른 k개
for nm, file, k, look in [("49 industries, top 5, 12-1 month momentum", "49_Industry_Portfolios_CSV.zip", 5, 11),
                          ("49 industries, top 5, 6-1 month momentum", "49_Industry_Portfolios_CSV.zip", 5, 5),
                          ("10 industries, top 3, 12-1 month momentum", "10_Industry_Portfolios_CSV.zip", 3, 11),
                          ("49 industries, top 10, 12-1 month momentum", "49_Industry_Portfolios_CSV.zip", 10, 11)]:
    ind = fr(file).where(lambda d: d > -0.99)           # French codes missing returns as -99.99
    score = np.log1p(ind).rolling(look).sum().shift(1)      # past return, skipping the latest month
    w = pd.DataFrame(0.0, index=ind.index, columns=ind.columns)
    for t in ind.index:
        s = score.loc[t].dropna()
        if len(s) >= k:
            w.loc[t, s.nlargest(k).index] = 1 / k
    g = (w * ind.fillna(0)).sum(axis=1)[score.notna().sum(axis=1) >= k]
    turn = 0.5 * w.diff().abs().sum(axis=1)
    add(nm, "industry momentum", g, turn=turn, note="monthly rebalance, turnover cost applied")

# ---------------------------------------------------------------- Family 3: market timing
# 매달 "주식 or 현금(T-bill)"을 고르는 규칙들
lvl = (1 + mkt_all).cumprod()          # 시장 지수 (1달러가 얼마가 됐나)


def timing(pos, name, family="timing", lev=False):
    pos = pos.astype(float).dropna()                                                # 1 = 주식, 0 = 현금
    g = pos * mkt_all.reindex(pos.index) + (1 - pos) * rf_all.reindex(pos.index)    # 주식이면 시장 수익, 현금이면 T-bill 이자
    add(name, family, g, turn=pos.diff().abs(), lev=lev, note="costs on switches")  # 1<->0 바뀔 때마다 거래비용


# 규칙 1. 추세: 지수가 n개월 평균 위면 주식, 아니면 현금
for n in (6, 10, 12):
    timing((lvl > lvl.rolling(n).mean()).shift(1),     # shift(1) = 다음 달에 거래 (미래 엿보기 방지)
           f"Trend: stocks if above {n}-month average", lev=(n == 10))

# 규칙 2. 듀얼 모멘텀: 최근 12개월 시장 수익률이 T-bill보다 좋았으면 주식
timing(((mkt_all.rolling(12).apply(lambda x: np.prod(1 + x) - 1)         # 시장 12개월 누적 수익률
         - rf_all.rolling(12).apply(lambda x: np.prod(1 + x) - 1)) > 0).shift(1),   # T-bill 12개월 누적 수익률보다 큰가
       "Dual momentum: stocks if past 12m beat T-bills", lev=True)

# 규칙 3. 5월에 팔아라: 11~4월만 주식 (달력은 미리 알 수 있으므로 shift 불필요)
may = pd.Series([1.0 if p.month in (11, 12, 1, 2, 3, 4) else 0.0 for p in mkt_all.index], index=mkt_all.index)
timing(may, "Sell in May (stocks Nov-Apr only)")

# 규칙 4. 변동성 관리 (Moreira-Muir): 불안하면 덜 사고, 조용하면 더 산다
vol6 = mkt_all.rolling(6).std().shift(1)      # 최근 6개월 변동성
tgt = mkt_all.rolling(120).std().shift(1)     # 장기(120개월) 변동성 = 목표
w = (tgt / vol6).clip(0, 1.5)                 # 주식 비중: 0~1.5배로 제한
g = rf_all + w * (mkt_all - rf_all) - FIN * (w - 1).clip(lower=0)    # 1배 넘으면 빌린 돈 이자 차감
add("Volatility-managed market (exposure = target vol / recent vol, max 1.5x)", "timing", g.dropna(), turn=w.diff().abs(), lev=False,
    note="costs on exposure changes")         # 비중이 바뀐 만큼 거래비용

# 규칙 5, 6. FRED 데이터: 수익률곡선과 VIX 필터
import requests, io
for sid in ("T10Y3M", "VIXCLS"):              # 10년-3개월 금리차, VIX 공포지수
    txt = requests.get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}", timeout=60).text   # CSV 다운로드
    s = pd.read_csv(io.StringIO(txt), parse_dates=[0], index_col=0).iloc[:, 0]
    s = pd.to_numeric(s, errors="coerce").dropna()    # 빈 값(".") 제거
    m = s.resample("ME").last()                       # 일별 -> 월말 값
    m.index = m.index.to_period("M")                  # 날짜 형식을 수익률 시리즈와 맞춤
    if sid == "T10Y3M":
        # 규칙 5. 수익률곡선: 금리차 > 0 (정상)이면 주식, 역전되면 현금
        timing((m > 0).shift(1), "Yield curve: stocks only if 10y-3m spread > 0", "timing")
    else:
        # 규칙 6a. VIX가 12개월 평균보다 낮으면 주식
        timing((m < m.rolling(12).mean()).shift(1), "VIX filter: stocks if VIX below its 12-month average", "timing")
        # 규칙 6b. VIX가 30 미만이면 주식
        timing((m < 30).shift(1), "VIX filter: stocks if VIX below 30", "timing")

# ---------------------------------------------------------------- Family 4: factor mix + trend filter
trend_on = (lvl > lvl.rolling(10).mean()).shift(1).astype(float)
for nm, g0 in [("Value + Momentum + Quality", combos["Value + Momentum + Quality"]), ("Quality mix", quality),
               ("Small value + Momentum + Quality", combos["Small value + Momentum + Quality"])]:
    g = trend_on.reindex(g0.index) * g0 + (1 - trend_on.reindex(g0.index)) * rf_all.reindex(g0.index)
    add(f"{nm} + market trend filter", "factor + timing", g.dropna(), turn=trend_on.diff().abs(), lev=True, note="costs on trend switches")

df = pd.DataFrame(rows)
N = len(df)
tcrit = NormalDist().inv_cdf(1 - 0.05 / (2 * N))
df["beats_raw"] = (df["ret_%"] > df["mkt_ret_%"]) & (df["sharpe"] > df["mkt_sharpe"])
df["suggestive"] = df.beats_raw & (df.alpha_t >= 2) & (df.alpha_1st_half > 0) & (df.alpha_2nd_half > 0)
df["solid"] = df.beats_raw & (df.alpha_t >= tcrit) & (df.alpha_1st_half > 0) & (df.alpha_2nd_half > 0) & (df.alpha_since_2014.fillna(0) >= 0)
out = "strategies/output/batch1.csv"
df.to_csv(out, index=False)
print(f"variants tested: {N}; Bonferroni threshold t = {tcrit:.2f}")
print(f"beat the market on return AND Sharpe: {int(df.beats_raw.sum())}; suggestive (t>=2, both halves): {int(df.suggestive.sum())}; solid (t>={tcrit:.1f}, both halves, 2014+ ok): {int(df.solid.sum())}")
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 62)
cols = ["strategy", "from", "ret_%", "mkt_ret_%", "sharpe", "mkt_sharpe", "alpha_%yr", "alpha_t", "alpha_1st_half", "alpha_2nd_half", "alpha_since_2014", "maxDD_%"]
print(df.sort_values("alpha_t", ascending=False)[cols + ["suggestive", "solid"]].round(2).head(30).to_string(index=False))
