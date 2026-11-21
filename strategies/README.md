# Phase 4: Can well-known strategies beat the S&P 500?

About 1,500 strategy variants tested against the US market (S&P 500 / Ken French market), net of costs where stated.
Run from the repo root: `PYTHONPATH=. python strategies/batch11.py` (results go to the git-ignored `strategies/output/`).

**Short answer:** no strategy reliably beat the S&P 500 on return. Paper factor strategies beat it before about 2014 but
not after, and real ETFs (MTUM, QUAL, VLUE, VIG, IJS ...) did not beat SPY. What did work was **similar return with
a much smaller drawdown** (trend-filtered, levered stock + Treasury mix).

## Method

- **Data:** Ken French portfolios and factors (monthly, 1926-2026), FRED, Yahoo adjusted closes (S&P 500 total return, ETFs).
- **Costs:** 10 bps per unit of turnover; borrowing at T-bill + 0.5%/yr; extra haircut for paper portfolios
  (3%/yr momentum sorts, 1%/yr others). Early batches (1-5) used fewer costs; later batches are stricter.
- **Honesty rules:** discover on 1963-99 (or 1927-99), test on 2000-26; t >= 2 required (about 3.4 after many tries);
  also report 2012/2014+ because the S&P 500 earned 15%/yr then.
- **Limits:** paper portfolios are not tradable; parameters of the best mix were picked after seeing the full sample; no
  stock-level data (earnings, estimates), so earnings momentum could not be tested.

## Words used below

- **Beat the market:** higher return per year *and* higher Sharpe than the market over the same months.
- **Sharpe:** return above cash divided by how much the return jumps around. Higher = smoother ride per unit of return.
- **Alpha / t:** the part of the return not explained by just owning the market. t >= 2 means "probably not luck" (one test).
- **Drawdown:** biggest fall from a peak to a bottom. The S&P 500 fell 51% at worst.
- **Paper portfolio:** a portfolio from Ken French's database. Great for research, but you can't buy it directly.
- **Trend filter:** hold stocks only while the price is above its average of the last N months, otherwise hold cash or bonds.
- **Leverage:** borrowing to hold more than 100%. Costs T-bill rate + 0.5% a year here.
- **Train / test:** pick strategies on old data (train), then check them on newer data they never saw (test).
- **Multiple testing:** try 500 ideas and some win by pure luck, so winners must clear a higher bar.

## All strategies tested, by name

`*` = rough proxy. "Script" is the file in this folder (or `fed/`) that tests it. Verdict = against the S&P 500 / market, net of costs.

**Factor tilts** (Ken French paper portfolios, 1963-2026)

| Strategy | Idea | Script | Verdict |
|---|---|---|---|
| Value | Buy the cheapest stocks (high book/market) | `batch11` | +2.4/yr since 1963, -1.4 since 2014 |
| Momentum | Buy last year's winners | `batch11` | +2.9, fades after 2000 |
| Quality (profitability) | Buy the most profitable firms | `batch11` | +0.1, but best since 2014 (+1.7) |
| Small-cap value | Cheap small companies | `batch11` | +3.3, -2.9 since 2014 |
| GARP* | Profitable and moderately priced | `batch11` | +0.4 |
| Multi-factor | Value + momentum + quality mix | `batch11` | +1.9 |
| Magic Formula* | Cheap earnings yield + profitability | `batch11` | +1.2, -1.3 since 2014 |
| Low volatility (beta, variance) | Calmer stocks | `batch12` | -1.1 to -1.9, worst since 2014 |
| BAB overlay | Market + long low-beta / short high-beta (AQR) | `batch12` | +5.5, t 3.1, but -2.9 since 2020 |
| QMJ overlay | Market + long quality / short junk (AQR) | `batch12` | +0.9, t 2.5, fading |
| Low asset growth | Companies that invest conservatively | `batch12` | +0.9 |
| Buyback / low share issuance | Firms not issuing shares | `batch12` | -1.4 |
| Low accruals | Earnings backed by cash | `batch12` | +0.2 |
| Gross profitability* | High operating profit / assets | `batch12` | +0.1, +1.7 since 2014 |
| Long-term reversal | 5-year losers | `batch12` | +0.1, -6.9 since 2014 |
| Piotroski F-Score* | Value + profit + low investment + low issuance | `batch12` | +0.8 |
| Operating cash flow yield | High cash flow / price | `batch12` | +1.5, -8.6 since 2014 |
| Net operating assets* | Low investment + low accruals | `batch12` | +0.7 |
| Shareholder yield + quality* | Dividends + low issuance + profit | `batch12` | -0.3 |
| Factor mixes (about 500 two- and three-way blends) | Combinations of the above | `batch03`, `batch04` | winners clustered around a few ideas, shrank after costs |
| Real factor ETFs | MTUM, QUAL, VLUE, IJS, VIG, NOBL, DGRO, COWZ, USMV, SPLV, PKW, SYLD, FDVV | `batch02`, `batch11`, `batch12` | 12 of 13 lose to SPY; MTUM +0.2 |

**Industry and sector rotation**

| Strategy | Idea | Script | Verdict |
|---|---|---|---|
| Sector rotation (industry momentum) | Buy the top 5 of 49 industries by past 12 months | `batch11` | +4.6, t 2.8, -0.1 since 2014 |
| Industry momentum variants | 10 or 49 industries, 3-12 month lookback, top 1-10 | `batch03`, `batch04` | winners faded after costs |
| Sector ETF momentum | Top sector ETFs (XLK, XLE...), with or without trend filter | `batch05` | no reliable win |

**Trend and timing**

| Strategy | Idea | Script | Verdict |
|---|---|---|---|
| 10-month trend (Faber) | Stocks while above the 10-month average, else cash | `batch11` | -1.2, smaller drawdown (-25%) |
| Trend + buy back at -20% | Same, but re-enter after a 20% drop | scratch only | no gain |
| Leveraged trend | 1x-3x the market while above a 50-250 day average | `batch06` | none won after 2000 |
| Volatility targeting | Hold less when the market is jumpy | `batch06` | none won after 2000 |
| Trend-filtered factor mixes | Factor mix that moves to cash in downtrends | `batch04` | held up better than untimed |
| Calendar effects | Turn of the month, skipping Mondays | `batch06` | nothing significant |

**Multi-asset and bonds**

| Strategy | Idea | Script | Verdict |
|---|---|---|---|
| Multi-asset trend | SPY, foreign stocks, Treasuries, gold, REITs, each only above its own trend | `batch07`, `batch08` | high Sharpe, 18 of 180 beat SPY, none since 2012 |
| Risk parity with trend | Weight by inverse volatility, lever to a target | `batch07`, `batch08` | same |
| Dual momentum | Best of SPY / foreign / bonds over 12 months | `batch07`, `batch11` | -1.8/yr (2004-) |
| Levered stock + Treasury trend (A) | Trend filter, lever to market-like risk | `batch09` | 28 of 96 beat the S&P 500, all before 2012 |
| Blends of A-E | Equal-weight mixes of the best ideas | `batch10` | A + C +1.7/yr, Sharpe 0.84, drawdown -25% |

**Fed and index ideas** (`fed/` and scratch tests)

| Strategy | Idea | Verdict |
|---|---|---|
| Easing vs tightening timing | Hold stocks only in rate-cut or rate-hike periods | none beat the S&P 500 |
| Rate-sensitive industries | Long those that rise with rates, short the rest | -2.6%/yr |
| Banks and insurers vs large caps | Switch by rate direction | about the same as the S&P 500 |
| After the first rate cut, and surprise drift | Buy after the first cut or a surprise | no reliable edge (see `fed/README.md`) |
| S&P 500 additions held until removal | Buy new members | no edge net of costs |
| Long-surviving S&P 500 members | Keep stocks that stay a long time | no edge |
| Buffett-style quality | Profitable, stable firms | no edge |

**Not tested (no free data):** earnings momentum, PEAD, insider buying, spin-offs, currency and commodity carry.

## Results: ranking of every strategy

Ranked by return difference vs the market since 1963 (market 10.9%/yr), points per year. `*` = rough proxy.

| Rank | Strategy | Since 1963 | Since 2000 | Since 2014 | Since 2020 | Alpha t |
|---|---|---|---|---|---|---|
| 1 | BAB overlay (market + AQR factor) | +5.5 | +5.0 | +1.3 | -2.9 | **3.1** |
| 2 | Sector rotation (top 5 of 49) | +4.6 | +3.4 | -0.1 | +3.1 | **2.8** |
| 3 | Small-cap value | +3.3 | +2.9 | -2.9 | +2.4 | 1.8 |
| 4 | Momentum | +2.9 | -0.9 | +0.6 | +3.1 | 1.7 |
| 5 | Value | +2.4 | +1.1 | -1.4 | +4.2 | 1.2 |
| 6 | Multi-factor | +1.9 | +0.9 | +0.6 | +3.9 | 1.8 |
| 7 | Operating cash flow yield | +1.5 | -0.1 | -8.6 | -5.8 | 1.2 |
| 8 | Magic Formula* | +1.2 | +1.8 | -1.3 | -0.3 | 1.6 |
| 9 | QMJ overlay (market + AQR factor) | +0.9 | +1.1 | -0.3 | -3.8 | 2.5 |
| 10 | Low asset growth | +0.9 | +0.6 | -1.8 | +0.5 | 0.7 |
| 11 | Piotroski proxy* | +0.8 | +1.1 | -0.7 | +0.8 | 1.0 |
| 12 | NOA proxy* | +0.7 | +0.3 | -0.9 | -1.5 | 0.4 |
| 13 | GARP* | +0.4 | +1.7 | 0.0 | +0.9 | 1.0 |
| 14 | Low accruals | +0.2 | -0.4 | -0.5 | -4.1 | -0.1 |
| 15 | Quality / gross profitability | +0.1 | +1.7 | +1.7 | +2.5 | 0.5 |
| 15 | Long-term reversal | +0.1 | -0.9 | -6.9 | +1.9 | 0.0 |
| 18 | Shareholder yield + quality* | -0.3 | +1.2 | -0.4 | -1.1 | 0.8 |
| 19 | Low volatility (beta) | -1.1 | -0.9 | -4.1 | -6.8 | 1.5 |
| 20 | Trend following (10-month) | -1.2 | -0.3 | -4.7 | -4.3 | 1.5 |
| 21 | Buyback (low share issuance) | -1.4 | -0.6 | -3.3 | -6.7 | -0.5 |
| 22 | Low volatility (variance) | -1.9 | -0.8 | -4.3 | -8.1 | 0.6 |

Since 2020 = from January 2020, just before COVID; the market earned about 15%/yr and every row is a short sample (t-stats under 1.3).
Dual momentum (ETFs, from 2004) lost by 1.8 points a year and is not ranked. Only BAB, sector rotation and QMJ have t >= 2.5;
BAB and QMJ are theoretical long-short factors, so sector rotation is the only tradable one. Since 2014 the best are
quality/gross profitability (+1.7), BAB (+1.3), momentum and multi-factor (+0.6). Overall the best are the risk-adjusted
mixes below, which match or beat the S&P 500 with much smaller drawdowns.

**Real ETFs vs SPY (since launch, points per year):** MTUM +0.2, QUAL -0.3 to -0.5, PKW -0.5, VIG -0.7, DGRO -0.9,
IJS -1.1, SPHQ -1.1, VLUE -1.2, COWZ -1.4 to -2.2, RPV -1.5, IWN -1.8, FDVV -2.2, NOBL -2.9, USMV -3.5, SYLD -3.6, SPLV -4.6.

**Notes:** BAB is a theoretical long-short factor (3%/yr extra cost assumed; market + factor fell 68% at worst; no ETF delivers it).
Low-risk stocks, buybacks, cash-flow yield and long-term reversal have no edge, and are clearly negative since 2014.
Earnings momentum, PEAD, insider buying, spin-offs and carry were not tested (no free data).

## Best risk-adjusted candidates (`batch10.py`, 1994-2026, net of costs)

Components: **A** levered trend stock + Treasury (12-month trend, 15% target volatility, up to 3x), **C** 49-industry
momentum top 10, **D** quality mix, **E** 10-month market trend. S&P 500 total return: 10.9%/yr, Sharpe 0.61, drawdown -51%.

| Mix | Return/yr | Sharpe | Alpha t | Worst drawdown |
|---|---|---|---|---|
| A + C | 12.6% | 0.84 | 3.3 | -25% |
| A + C + E | 11.8% | 0.85 | 3.3 | -17% |
| A + C + D + E | 11.5% | 0.82 | 3.2 | -25% |
| A alone | 11.5% | 0.81 | 3.2 | -11% |
| A + D + E | 10.9% | 0.86 | 3.1 | -15% |

A + C earned 13.0% vs 7.5% in 1994-2011 but 12.0% vs 15.1% in 2012-2026. The edge is entirely before 2012.

## How the code works (for studying)

**Run order.** Every script runs on its own from the repo root (`PYTHONPATH=. python strategies/<file>.py`) except these:
`batch02` reads `output/batch1.csv` (written by `batch01`), `batch04` reads `output/winners3.pkl` (written by `batch03`), and
`batch09` and `batch10` reuse the functions of `batch08`. Results go to the git-ignored `strategies/output/`.

**Building blocks used in almost every script** (read these first, they repeat):

| Piece | What it does |
|---|---|
| `lp._french_csv(zipname)` | Downloads a Ken French file; returns monthly returns as decimals, one column per portfolio, indexed by month |
| `lp.french_factors()` | Market minus T-bill (`Mkt-RF`), `RF` (T-bill), `SMB`, `HML`, `MOM`; market return = `Mkt-RF + RF` |
| `lp.daily_adjclose(ticker)` | Yahoo prices adjusted for dividends and splits; `.resample("ME").last()` makes them monthly |
| `.shift(1)` | **No look-ahead:** a signal known at the end of month t is traded in month t+1. Look for it on every signal |
| Annual return | `(1 + r).prod() ** (12 / n) - 1` (compounded, not the average) |
| Sharpe | mean monthly excess return times 12, divided by volatility times sqrt(12) |
| Alpha and t | `lp.ols_hac(strategy - rf, market - rf)`: regress on the market; the intercept times 1200 is alpha in %/yr; the t uses Newey-West standard errors (robust to autocorrelation) |
| Drawdown | `cum / cum.cummax() - 1`, then `.min()` |
| Cost | `TC * 0.5 * (sum of absolute weight changes)`: 10 bps per unit traded one way |
| Financing | `FIN * (leverage - 1)` when leverage is above 1: T-bill + 0.5%/yr on borrowed money |
| `lever(g)` | Scales a return series so its volatility matches the market's, using only the trailing 120 months, capped at 0.5x-2x |
| Top-k rotation loop | Each month rank industries by past return (`nlargest(k)`), give each winner weight 1/k, multiply weights by next-month returns |
| Trend filter | `price > price.rolling(n).mean()`, shifted one month: 1 = hold stocks, 0 = hold T-bills or bonds |

**Script by script**

1. **Factor, industry and timing strategies (`batch01`).** Loads about 15 Ken French portfolios (value, momentum, quality,
   low risk, size...), builds them as single sorts and 2-3 way mixes, builds industry momentum (rank 49 or 10 industries on
   past return, hold the top k) and market timing (trend, 10-month rule, calendar), and registers each through `add()`, which
   also adds a copy levered to market volatility. `evaluate()` computes everything. At the end come three flags:
   `beats_raw`, `suggestive`, `solid` (the pre-declared bar). The Bonferroni cut-off is
   `NormalDist().inv_cdf(1 - 0.05 / (2N))` for N variants (a stricter t when many are tried).
2. **Overlays, big caps, costs, real ETFs (`batch02`).** (A) "Market + factor" adds a long-short factor (momentum, value,
   profitability, investment, reversal) on top of the market. (B) Big-cap momentum from Ken French's 6 size-momentum
   portfolios. (C) Reads `batch1.csv`, takes the `solid` strategies and subtracts a cost haircut (3%/yr for momentum sorts,
   1% for others), re-estimating t as `alpha_after / (alpha / t)`. (D) Downloads 12 real ETFs and computes their alpha against SPY.
3. **500 variants with a train/test split (`batch03`).** Builds a dict `strategies` of every Ken French decile and 25-portfolio
   sort, 10/49 single industries, an industry-rotation grid (lookback x top-k x winners/losers), a timing grid (trend 3-15
   months, time-series momentum, volatility-managed market, calendar) and all 2-way mixes of 11 base portfolios. `stats()` runs
   twice: 1963-99 (`selected` = Sharpe above market and t >= 2) and 2000-26 (`test_win`). Then it clusters the winners by the
   correlation of their active returns (above 0.8 = same idea), which shows the winners are a few ideas, not 500.
4. **Realism and new mixes (`batch04`).** Part A reloads the batch 3 winners (`winners3.pkl`), subtracts the cost haircut and
   re-measures 2000+ and 2014+. Part B builds 3-way mixes and trend-filtered mixes
   (`g = trend * mix + (1 - trend) * rf`, with turnover cost on each switch) and repeats the train/test rule.
5. **Sector ETFs (`batch05`).** Nine SPDR sector ETFs. Score = sum of log returns over L months, shifted 2 months; hold the top k
   at 1/k each; optionally go to T-bills when SPY is below its 10-month average. Grid: L in (3, 6, 9, 12), k in (1-4).
6. **Daily leveraged trend, volatility targeting, calendar (`batch06`).** Uses Ken French's daily market file (1926-).
   `levered_return(w)` is the core: `rf + w * (mkt - rf) - financing * (w - 1) - cost * |change in w|`. Strategies are just
   different weight series `w`: `on * m` for trend (m = 1, 1.5, 2, 3x), `on * (0.15 / 20-day vol)` for trend + vol target,
   `tgt / vol` for pure vol targeting, and 0/1 masks for turn-of-month and weekday rules. Selected on 1927-99, tested on 2000-26.
7. **Multi-asset trend (`batch07`).** Monthly ETF prices (SPY, EFA, IEF, GLD, VNQ, AGG...). `sma_on(asset, n)` is the trend flag;
   `run_weights(w, name)` turns a weight table into returns (cash earns T-bills, costs on weight changes). Variants: equal 1/N
   with trend (Faber), dual momentum (SPY vs EFA vs bonds, 6/9/12 months), top-k asset momentum with a trend filter, and risk
   parity with trend (inverse-volatility weights). It forgot borrowing costs, which `batch08` fixes.
8. **Risk parity with financing (`batch08`).** `strat(px, ret, assets, n_trend, tvol, cap)` is the engine reused later: each
   month, weights = inverse trailing volatility among the assets whose trend flag is on; scale the whole portfolio so its
   volatility (from the trailing 12-month covariance) equals `tvol`, capped at `cap`; the left-over weight earns T-bills;
   borrowing is charged. `metrics()` gives return, Sharpe, alpha, t and drawdown for the whole sample and 2012+. Part 1 loops
   asset sets x trend length x target volatility x cap on real ETFs (2005+); Part 2 uses S&P 500 total return plus a Treasury
   fund from 1991.
9. **Levered stock + Treasury trend (`batch09`).** Imports `strat` and `metrics` from `batch08` and loops trend length x target
   volatility x leverage cap (up to 5x) x borrowing spread (0.5% or 1.5%), then reports which beat the S&P 500 overall, in
   1993-2011, and in 2012-2026.
10. **Blends A-E (`batch10`).** Builds five monthly return series: A (`strat` with a 12-month trend, 15% target volatility, 3x
    cap), B (trend-filtered momentum + profitability + low-variance mix), C (top 10 of 49 industries), D (quality mix),
    E (10-month market trend). Then `itertools.combinations` makes all 31 equal-weight blends
    (`sum(components) / len(components)`) and compares each with the S&P 500 in the full sample and in both halves.
11. **Twelve textbook strategies (`batch11`).** Builds each as a monthly series (a decile or 25-sort portfolio, a mix, the
    industry rotation loop, the trend rule), subtracts a flat haircut (`g - h/1200`), then `st()` reports the difference vs the
    market since 1963, 2000, 2014 and 2020. Real ETFs and dual momentum come after that.
12. **Ideas 13-28 (`batch12`).** Same structure as `batch11`. New: `aqr()` reads AQR's QMJ and BAB Excel files (the USA column),
    and each long-short factor is added on top of the market (`mkt + factor - 3%/yr cost - 0.5% financing`), because a
    long-short series has no meaningful return on its own. The Piotroski, NOA and shareholder-yield proxies are just averages
    of the closest Ken French deciles.

**Things to remember when you study or modify the code**
- Paper portfolios have no trading costs except the haircuts I apply by hand.
- The selection rules (t >= 2, Sharpe above market) are applied on old data and judged on new data; never tune on the test period.
- Fixed settings (12-month trend, 15% target volatility, 3x cap) were chosen after seeing the sample, so treat them as optimistic.
- Several scripts print only the top rows; the full tables are saved as CSVs in `output/`.

## Verdict

- Return edge over the S&P 500 is gone for published strategies in recent data and for real ETFs.
- Trend filters and bond mixes keep similar returns with drawdowns of -11% to -25% instead of -51%.
- Caveats: settings picked after seeing the sample, leverage up to 3x needs futures or margin (not modelled),
  paper portfolios are not tradable, 2022 (stocks and bonds both fell) is the worst case for the stock + bond mix.
