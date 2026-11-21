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

## Batches

| File | What was tested | Result |
|---|---|---|
| `batch01.py` | Famous published strategies, bar declared before running | none robust |
| `batch02.py` | Factor overlays, big-cap momentum, cost haircut, real ETFs | ETFs lose to SPY |
| `batch03.py` | ~500 variants, discover 1963-99, test 2000-26 | few survive; selection bias large |
| `batch04.py` | Realism check of the winners, 3-way mixes, trend-filtered mixes | gains shrink after costs |
| `batch05.py` | Industry momentum with real sector ETFs | no reliable win |
| `batch06.py` | Daily leveraged trend, vol targeting, calendar effects (1927-2026) | 42 picked in-sample, 0 won out of sample |
| `batch07.py` | Multi-asset trend, real ETFs (SPY, EFA, bonds, gold, REITs) | high Sharpe, lower return |
| `batch08.py` | Trend risk-parity with financing cost, many settings | 0 beat SPY since 2012 |
| `batch09.py` | Stocks + Treasuries, trend filter, levered to market vol | 28 of 96 beat 1993-2026, all before 2012 |
| `batch10.py` | Equal-weight mixes of the survivors (A-E) | best risk-adjusted results |
| `batch11.py` | 12 textbook strategies (momentum, value, quality, small-cap value, GARP, multi-factor, trend, Magic Formula, sector rotation, dividend growth, dual momentum) | see below |
| `batch12.py` | 16 more ideas (low volatility / BAB, asset growth, buybacks, accruals, QMJ, gross profitability, issuance, long-term reversal, Piotroski, cash-flow yield, NOA, shareholder yield, carry) | only BAB overlay is significant; see below |

Earlier scratch tests (S&P 500 additions/removals, Buffett-style quality, trend + buy-the-dip) are summarised in the
conversation only and are not in this folder.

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

## Batch by batch, in plain English

**Batch 1: famous strategies, strict bar set first.** I listed well-known strategies (value, momentum, quality,
low-risk, trend, industry rotation and so on) and wrote the pass/fail rules *before* looking at results, so I couldn't
move the goalposts. Three levels: "beats raw" (return and Sharpe above the market), "suggestive" (also t >= 2 and positive in both
halves of the sample), "solid" (also clears the multiple-testing bar and still works after 2014).
*Lesson:* a few passed the first level, almost none passed "solid".

**Batch 2: overlays, big stocks, costs, real ETFs.** Three checks on batch 1. (a) Add overlays such as "only
hold when the market trend is up". (b) Test momentum on big companies only, since small ones are costly to trade.
(c) Compare with *real* ETFs (MTUM, QUAL, VLUE...), whose prices include fees. *Lesson:* paper edges shrink
after costs, and real ETFs don't beat SPY.

**Batch 3: ~500 variants with a train/test split.** Many combinations (mixes of factors, industry momentum, levered
versions). Picked winners using only 1963-1999 (Sharpe above the market and t >= 2), then checked 2000-2026.
This shows how much of the "winning" was luck. *Lesson:* some held up, many did not, and the winners clustered
around a few ideas (momentum, profitability, low risk), not 500 independent discoveries.

**Batch 4: realism check and new mixes.** Took the batch 3 winners and subtracted a realistic extra trading cost
(3%/yr for momentum, 1%/yr for others), then looked only at 2014+. Also tried 3-way mixes and mixes that move to cash
when the market trend is down. *Lesson:* returns and t-stats shrink a lot; mixes with a trend filter hold up
better.

**Batch 5: industry momentum with real sector ETFs.** Each month buy the best-performing sector ETFs (SPDR XLK, XLE...)
and optionally stop when SPY's trend is down. Real funds, fees included, since 1998. *Lesson:* no reliable win over SPY.

**Batch 6: daily leveraged trend, vol targeting, calendar effects (1927-2026).** Three families. (1) Hold 1x-3x the market
while it is above its 50-250 day average. (2) "Volatility targeting": hold less when the market is jumpy, more when
calm. (3) Calendar rules such as turn of the month and skipping Mondays. 79 variants; 42 looked good before 2000;
none won significantly after 2000. *Lesson:* patterns found in old data didn't repeat, and calendar effects gave nothing.

**Batch 7: multi-asset trend with real ETFs.** Hold SPY, foreign stocks (EFA), Treasuries, gold, and real estate (VNQ),
each only while its own price is above its 6-12 month average; also "dual momentum" and risk-parity versions.
*Lesson:* very smooth (Sharpe about 0.9-1.0 vs SPY 0.67) but the return is lower than SPY. One flaw: this batch forgot
to charge borrowing cost, so its results were too good (fixed in batch 8).

**Batch 8: same idea with borrowing costs and many settings.** 180 variants (different asset sets, trend lengths,
volatility targets, leverage caps), borrowing charged. 18 beat SPY over 2005-2026, none since 2012. Also tested a
longer history (1991+) with just stocks + intermediate Treasuries. *Lesson:* good risk numbers but no return edge in the last 14 years.

**Batch 9: lever up the stock + bond trend mix.** Since batch 8 had low returns and low risk, scale it up to
market-like volatility. 28 of 96 variants beat the S&P 500 over 1993-2026 on return and Sharpe, all because of
1993-2011. *Lesson:* leverage turns a smooth strategy into a market-beater, but only in the era when bonds rose.

**Batch 10: mixes of the survivors.** Five components: A = levered trend stocks + bonds, B = trend-filtered
momentum/profitability/low-risk mix, C = industry momentum, D = quality, E = plain 10-month trend. Tried 31 equal-weight
blends. 13 beat the S&P 500 overall; none beat it on return in both 1994-2011 and 2012-2026; two had a higher
Sharpe in both halves (A+D+E, A+C+D+E). *Lesson:* blending improves risk, not the 2012+ return gap.

**Batch 11: your 12 textbook strategies.** Momentum, value, quality, small-cap value, GARP, multi-factor, trend
following, Magic Formula, sector rotation, dividend growth, dual momentum, tested as paper portfolios (1963-2026) and as
real ETFs. Earnings momentum was skipped (needs earnings data). *Lesson:* edges before 2014 are real on paper, gone
since; real ETFs lose to SPY.

**Batch 12: 16 more ideas (your list, numbers 13-28).** Same test as batch 11 but with different "factors":
low volatility / BAB, low asset growth, buybacks, accruals, QMJ, gross profitability, share issuance, long-term
reversal, a Piotroski-style mix, cash-flow yield, net operating assets and shareholder yield. Data are Ken French deciles,
AQR's published QMJ and BAB factors (USA), and a few real ETFs. Three ideas can't be tested for free (PEAD needs analyst
estimates, insider buying needs parsed SEC Form 4s, spin-offs need a list of spin-offs). Currency carry failed because
the DBV fund is gone from Yahoo. QMJ and BAB are long-short, so they are shown as "market + 1x the factor" with a 3%/yr
extra cost and 0.5% financing. *Lesson:* BAB looked good on paper, everything else was flat or negative.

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
