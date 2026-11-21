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

## Batch by batch, in short

| Batch | What I did | Lesson |
|---|---|---|
| 1 | Famous strategies, pass/fail rules written before looking | a few beat the market, almost none passed the strict bar |
| 2 | Trend overlays, big-stock momentum, real ETFs | edges shrink after costs; ETFs lose to SPY |
| 3 | ~500 variants, pick on 1963-99, test on 2000-26 | much of the "winning" was luck; winners were a few ideas repeated |
| 4 | Subtract realistic costs, look only at 2014+, new mixes | gains shrink a lot; trend-filtered mixes hold up best |
| 5 | Industry momentum with real sector ETFs | no reliable win over SPY |
| 6 | Daily leveraged trend, volatility targeting, calendar rules | 42 looked good before 2000, none won after |
| 7 | Multi-asset trend with real ETFs (stocks, bonds, gold, REITs) | smooth but lower return (forgot borrowing cost, fixed in 8) |
| 8 | Same with borrowing costs, 180 variants | 18 beat SPY over 2005-26, none since 2012 |
| 9 | Lever the stock + bond trend mix to market-like risk | 28 of 96 beat the S&P 500, all in 1993-2011 |
| 10 | Blend the survivors (A-E, 31 mixes) | better risk, not better return in 2012+ |
| 11 | Your 12 textbook strategies | edges real before 2014, gone since; ETFs lose to SPY |
| 12 | 16 more ideas (low vol, BAB, QMJ, accruals, buybacks...) | only the BAB overlay is significant; the rest flat or negative |

Batch 12 notes: QMJ and BAB are long-short factors, shown as "market + 1x factor" with 3%/yr extra cost. PEAD, insider
buying and spin-offs could not be tested for free, and currency carry failed because the DBV fund is gone from Yahoo.

## Results of the 12 textbook strategies (`batch11.py`)

Market: 10.9%/yr, Sharpe 0.47 (1963-2026). Difference = strategy minus market, points per year.

| Strategy | Since 1963 | Since 2000 | Since 2014 | Alpha t |
|---|---|---|---|---|
| Sector rotation (top 5 of 49 industries) | +4.6 | +3.4 | -0.1 | 2.8 |
| Small-cap value | +3.3 | +2.9 | -2.9 | 1.8 |
| Momentum | +2.9 | -0.9 | +0.6 | 1.7 |
| Value | +2.4 | +1.1 | -1.4 | 1.2 |
| Multi-factor (value + momentum + quality) | +1.9 | +0.9 | +0.6 | 1.8 |
| Magic Formula* | +1.2 | +1.8 | -1.3 | 1.6 |
| GARP* | +0.4 | +1.7 | 0.0 | 1.0 |
| Quality | +0.1 | +1.7 | +1.7 | 0.5 |
| Trend following (10-month) | -1.2 | -0.3 | -4.7 | 1.5 |

\* rough proxies (Magic Formula = cheap E/P + profitability, GARP = profitability + mid B/M).
Earnings momentum: not tested (needs earnings data).

**Real ETFs vs SPY (since launch):** MTUM +0.2, QUAL -0.3, VLUE -1.2, IJS -1.1, IWN -1.8, VIG -0.7, DGRO -0.9, NOBL -2.9,
SPHQ -1.1, COWZ -1.4, RPV -1.5. Dual momentum (SPY/EFA/AGG, from 2004): -1.8 (t 0.6).

## Ranking of every strategy (batches 11 and 12)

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

## Results of ideas 13-28 (`batch12.py`)

Difference vs the market, points per year (market 10.9%/yr, Sharpe 0.47, since 1963). `*` = rough proxy.

| Idea | Since 1963 | Since 2000 | Since 2014 | Alpha t (1963) |
|---|---|---|---|---|
| 14 BAB overlay (market + 1x AQR factor) | **+5.5** | +5.0 | +1.3 | **3.1** |
| 15 Low asset growth | +0.9 | +0.6 | -1.8 | 0.7 |
| 23 Operating cash flow yield | +1.5 | -0.1 | -8.6 | 1.2 |
| 18 QMJ overlay (market + 1x AQR factor) | +0.9 | +1.1 | -0.3 | 2.5 |
| 22 Piotroski proxy* | +0.8 | +1.1 | -0.7 | 1.0 |
| 24 NOA proxy* | +0.7 | +0.3 | -0.9 | 0.4 |
| 19 Gross-profit proxy | +0.1 | +1.7 | +1.7 | 0.5 |
| 17 Low accruals | +0.2 | -0.4 | -0.5 | -0.1 |
| 21 Long-term reversal | +0.1 | -0.9 | -6.9 | 0.0 |
| 27 Shareholder yield + quality proxy* | -0.3 | +1.2 | -0.4 | 0.8 |
| 16 Buyback / low issuance proxy | -1.4 | -0.6 | -3.3 | -0.5 |
| 14 Low volatility (lowest beta) | -1.1 | -0.9 | -4.1 | 1.5 |
| 14 Low volatility (lowest variance) | -1.9 | -0.8 | -4.3 | 0.6 |

**Real ETFs vs SPY (since launch):** USMV -3.5, SPLV -4.6, PKW -0.5, SYLD -3.6, FDVV -2.2, QUAL -0.5, COWZ -2.2.

- **BAB:** the only significant one (t 3.1, Sharpe 0.70 vs 0.47). It is a theoretical long-short factor with 3%/yr extra cost
  assumed; the market + factor mix fell 68% at worst, and no ETF delivers it, so treat it as unproven.
- **Low-risk stocks, buybacks, cash-flow yield, reversal:** no edge, and clearly negative since 2014. Low-vol ETFs lost to SPY by 3-5 points a year.
- **Not tested:** PEAD, insider buying, spin-offs (data), currency carry (DBV unavailable).

## Verdict

- Return edge over the S&P 500 is gone for published strategies in recent data and for real ETFs.
- Trend filters and bond mixes keep similar returns with drawdowns of -11% to -25% instead of -51%.
- Caveats: settings picked after seeing the sample, leverage up to 3x needs futures or margin (not modelled),
  paper portfolios are not tradable, 2022 (stocks and bonds both fell) is the worst case for the stock + bond mix.
