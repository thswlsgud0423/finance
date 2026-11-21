# Phase 3: The Fed vs. The Market

**Question:** do stocks move with the Fed's actual rate decision, or with the **surprise** (decision minus what the market expected)?
And does that depend on the economy (inflation, unemployment, recession vs expansion)?

**Status:** backbone. The data steps work and are tested (FRED + Yahoo 1994-2026; futures-based surprises 1994-2023); the analysis steps are stubs with the plan in `fed/fed.py`.

**Key idea:** the *expected* rate matters at least as much as the actual one, so the surprise (decision minus expectation, including the expected path over the next year) is the main explanatory variable, not the rate change itself.

## First result (RQ2, 218 announcements 1994-2023)

S&P 500 futures return in the 30 minutes around the announcement, regressed on the actual rate change and on the surprise (`mps`):

| Regression | Variable | Coefficient | t-stat |
|---|---|---|---|
| Decision alone | rate change | -0.60 | -1.6 |
| Surprise alone | surprise | -5.8 | **-6.4** |
| Both | rate change | +0.14 | 0.4 |
| Both | surprise | -6.0 | **-6.6** |

| Tone of the announcement | Avg S&P 500 move in 30 min | n |
|---|---|---|
| Dovish surprise | +0.40% | 56 |
| Inline | -0.01% | 95 |
| Hawkish surprise | -0.26% | 68 |

**Reading:** the surprise explains the stock reaction, the rate change itself adds nothing once the surprise is in (t = 0.4). A hawkish surprise of typical size (0.06) goes with about -0.35% in half an hour. This supports the idea that expectations matter more than the decision. Not yet checked: results by regime (RQ4), outliers (unscheduled meetings in 2001 and 2008 have big moves), 2024-2026, and whether stocks keep drifting after the announcement.

## Second result (RQ4): does it depend on the economy?

Same regression (30-minute S&P 500 move on the surprise), split by what the economy looked like at the meeting
(inflation and unemployment as published at that date; recession per NBER, known only afterwards).

| Subsample | n | Coefficient | t-stat | Avg move, hawkish | Avg move, dovish |
|---|---|---|---|---|---|
| All announcements | 218 | -5.8 | -6.4 | -0.26% | +0.40% |
| Scheduled meetings only | 208 | -4.6 | -6.4 | -0.28% | +0.20% |
| Expansion | 197 | -6.0 | -5.1 | -0.28% | +0.37% |
| Recession | 21 | -5.0 | -2.5 | -0.04% | +0.49% |
| High inflation (>= 3%) | 51 | -5.6 | -1.8 | -0.32% | +0.41% |
| Low inflation | 167 | -5.8 | -8.3 | -0.24% | +0.39% |
| High unemployment (above median 5.1%) | 119 | -3.5 | -3.7 | -0.20% | +0.18% |
| Low unemployment | 99 | -7.9 | -6.2 | -0.34% | +0.63% |

**Reading:** a hawkish surprise lowers stocks in every economic state. Inflation and recession make no reliable difference
(interaction t = 0.1 and 0.5; the recession group has only 21 meetings). **Unemployment does:** the reaction is about half
as strong when unemployment is high (interaction t = 2.8), perhaps because tighter policy then also signals a stronger
economy, but we have not tested that explanation. The result stays the same without the 2008-09 and 2020 crisis months (t = -5.5).
The unemployment split is a median split, our choice. Several splits were tried, so one t of 2.8 should be read as suggestive.

## Third result: can we invest on the rate cycle?

Idea: own stocks while the Fed is cutting, hold cash while it is hiking. A cycle is defined two ways, both using only
yesterday's information: **last move** (direction of the latest rate change) and **6-month change** (rate now vs 6 months ago).
S&P 500 total return (dividends in), cash = 3-month T-bill, no trading costs, Feb 1994 - Nov 2026.

| Strategy | Cycle rule | Time in stocks | Return/yr | Sharpe | Worst drawdown |
|---|---|---|---|---|---|
| Buy and hold | - | 100% | **10.6%** | 0.50 | -55% |
| Stocks unless hiking | last move | 57% | 7.3% | 0.37 | -55% |
| Stocks only if easing | last move | 57% | 7.3% | 0.37 | -55% |
| Stocks unless hiking | 6-month | 68% | 8.1% | 0.40 | -55% |
| Stocks only if easing | 6-month | 25% | 2.3% | 0.05 | -55% |

The market itself earned about the same above cash while the Fed was easing (10.2%/yr) and tightening (8.5%/yr);
difference t = -0.3. **Reading:** the cycle does not time the market. Every rule loses to buy and hold, and the worst
drawdown is identical (the 2008 crash came during an easing cycle, so "easing" is no safe signal).

**By industry** (Ken French 10 industries, monthly, relative to the S&P 500, last-move rule; the 6-month rule agrees):

| Industry | Easing, %/yr vs S&P | Tightening, %/yr vs S&P | Gap | t |
|---|---|---|---|---|
| Consumer durables | +9.1 | -9.0 | -18.1 | **-2.5** |
| Utilities | -4.6 | +2.0 | +6.6 | 1.3 |
| High tech | +3.1 | +6.5 | +3.4 | 0.7 |
| Consumer non-durables | +0.4 | -4.2 | -4.6 | -1.2 |
| Other 6 industries | | | small | all \|t\| < 1.1 |

Only consumer durables (cars, appliances, furniture) differ reliably: they beat the market while rates fall and lag while
they rise. That is 1 industry out of 10 in each of 2 rules, about what chance alone gives, so treat it as a hint.

**Rotation test (out of sample).** Each month, pick the 3 industries that did best relative to the S&P 500 in EARLIER months
of the same state, hold them equal-weight, compare with the S&P 500 (Feb 1994 start; first picks need 24 months of history):

| Strategy (last-move rule, 343 months) | Return/yr | Sharpe | Alpha vs S&P/yr | t |
|---|---|---|---|---|
| S&P 500 | 8.8% | 0.49 | | |
| Equal mix of all 10 industries | 9.4% | 0.54 | +1.0% | 1.3 |
| **Rotation: best 3** | 9.8% | 0.51 | +1.4% | 1.0 |
| Worst 3 | 8.4% | 0.44 | +0.6% | 0.3 |

With the 6-month rule: rotation 6.5% vs S&P 3.7%/yr (alpha +3.3%, t = 1.4, 177 months). **Reading:** the rotation beats the
S&P 500 on paper, but not reliably (|t| < 2), and an equal mix of all industries gets most of the gain, so it is
mostly "not being cap-weighted", not picking by cycle. Today's state is tightening; the rule would buy high tech,
utilities and energy and avoid durables, non-durables and telecom. That is a description of the past, not advice.

## Rate-sensitivity long-short (industries)

Measure how each industry's return (minus the S&P 500) moves when the 2-year Treasury yield rises (monthly, full sample):

| Strong when yields rise | %/1pt rise | t | Weak when yields rise | %/1pt rise | t |
|---|---|---|---|---|---|
| Durables | +3.3 | 3.0 | Utilities | -2.3 | -2.4 |
| Energy | +2.7 | 2.2 | Health | -2.2 | -3.0 |
| High tech | +2.4 | 2.6 | Non-durables | -1.9 | -2.7 |

Strategy: each month, using only the previous 60 months, buy the 3 strongest and short the 3 weakest while the Fed is
tightening; flip the signs while easing. No costs. Feb 1999 - Nov 2026, 332 months (last-move cycle rule):

| Strategy | Return/yr | Sharpe | Alpha vs S&P/yr | t |
|---|---|---|---|---|
| S&P 500 | 8.6% | 0.49 | | |
| Long leg (best 3) | 8.5% | 0.49 | +1.5% | 0.9 |
| **Long-short** | **-2.6%** | -0.22 | +0.9% | 0.3 |

With the 6-month rule: long-short -2.5%/yr. **It does not work.** The sensitivities are real in hindsight, but the Fed's
state does not predict the direction of next month's yield change (the 2-year yield moved the way the state implied in only
50-55% of months), so "buy what likes rising rates during tightening" is a coin flip. Markets already price in the cycle.

## Banks and insurance when rates rise, big companies when they fall

Own an equal mix of Ken French's Banks and Insurance portfolios while the Fed is tightening, the biggest companies while it is
easing (largest 10% of US stocks, about the top 150; there is no free history of "the top 50 at the time"). Monthly, no
costs, Feb 1994 - Sep 2026 (392 months), last-move cycle rule:

| Strategy | Return/yr | Sharpe | Alpha vs S&P/yr | t |
|---|---|---|---|---|
| S&P 500 | 10.9% | 0.61 | | |
| Banks + insurance, always | 10.1% | 0.48 | -0.2% | -0.1 |
| Large companies, always | 11.0% | 0.61 | +0.2% | 0.5 |
| **Switch (your idea)** | 10.8% | 0.56 | +0.5% | 0.3 |
| Reverse switch | 10.3% | 0.51 | -0.4% | -0.3 |

Banks+insurance minus large companies: +0.05%/yr while tightening, -0.4%/yr while easing (difference +0.4%, t = 0.1).
With the 6-month cycle rule the difference is +4.0%/yr (t = 0.7), and with the S&P 100 ETF (from 2000) as the large-company
proxy it is +0.5% (t = 0.1) and +3.3% (t = 0.5). **Reading:** the sign is as you expected in all four versions (banks and
insurance do relatively better when rates rise, and the reverse switch is worse every time), but it is far from reliable
and the switch only matches the S&P 500.

## Fourth result (RQ1): after the first cut of a cutting cycle

S&P 500 total return from the close of the day the first cut took effect (the first cut after a hike). Only 6 cycles.

| First cut | 1 month | 3 months | 6 months | 12 months | Recession within 12 months? |
|---|---|---|---|---|---|
| Jul 1995 | +1.0% | +5.6% | +12.8% | +24.2% | no |
| Sep 1998 | +1.9% | +18.8% | +23.5% | +22.5% | no |
| Jan 2001 | +0.2% | -17.9% | -9.0% | -13.1% | yes |
| Sep 2007 | +1.5% | -4.4% | -13.7% | -22.3% | yes |
| Aug 2019 | -0.7% | +3.7% | +10.3% | +13.0% | yes (Covid, not caused by the cut) |
| Sep 2024 | +2.7% | +3.1% | +1.6% | +18.1% | no |
| **Average, soft landings (3)** | +1.9% | +9.2% | +12.6% | +21.6% | |
| **Average, recession followed (3)** | +0.4% | -6.2% | -4.1% | -7.5% | |
| Any day (benchmark) | +1.0% | +2.9% | +6.0% | +12.5% | |

**Reading:** a first cut is not a buy signal by itself. It is good when the economy keeps growing and bad when a recession is
coming, and the cut does not tell you which. With 3 cycles in each group this is a description, not a test.

## Fifth result: does the market keep moving after the announcement, and can we trade it?

Regression of the S&P 500 return on the futures-based surprise (`mps`), 1994-2023. From the close of the announcement day;
t-stats clustered by year.

| Window | Coefficient | t | After dovish | After hawkish |
|---|---|---|---|---|
| Announcement day itself | -5.8 | -3.4 | +0.50% | +0.17% |
| Next day | -4.0 | **-3.2** | +0.35% | -0.27% |
| Next 5 days | -3.6 | -1.5 | +0.62% | -0.23% |
| Next 21 days | -5.4 | -1.6 | +1.55% | +0.45% |
| Next 63 days | -3.3 | -0.4 | +2.95% | +2.19% |

**Reading:** the market keeps moving in the direction of the surprise on the next day (t = -3.2, also without emergency
meetings), then the effect fades and is no longer reliable. No reversal, so no sign of overreaction.

Trading it (stocks vs cash, no costs, 1994-2023, S&P 500 total return):

| Strategy | Time in stocks | Return/yr | Sharpe | Worst drawdown |
|---|---|---|---|---|
| Buy and hold | 100% | 10.2% | 0.49 | -55% |
| Stocks except 5 days after a hawkish surprise | 95% | 11.1% | 0.54 | -53% |
| Stocks except 21 days after a hawkish surprise | 79% | 10.0% | 0.52 | -40% |
| Stocks only 5 days after a dovish surprise | 4% | 2.5% | 0.05 | -24% |
| Stocks only 21 days after a dovish surprise | 17% | 3.9% | 0.20 | -28% |

**Reading:** avoiding stocks right after hawkish surprises adds about 1%/yr for 5 days, or lowers risk without changing return
for 21 days. Being in stocks only after dovish surprises is clearly worse (too much time in cash). We tried three holding periods
and did not test the difference for significance, so this is a hint. The surprise data ends in 2023.

## Research questions

| | Question |
|---|---|
| RQ1 | How does the S&P 500 do 1, 3, 6, 12 months after the first cut of a cutting cycle? Recession vs expansion? |
| RQ2 | Expected vs unexpected decisions: how accurate is the market, and do surprises move stocks (cuts up, hikes down)? |
| RQ3 | Forward guidance: does a hawkish or dovish change in the Dot Plot move stocks beyond the decision itself? |
| RQ4 | Do inflation, unemployment and regime (soft landing vs recession) change the reaction? |
| RQ5 | Do surprises and macro data improve a return forecast over market history alone (out of sample)? |

## Plan

1. **Data** (works): S&P 500 (Yahoo `^GSPC`), fed funds target, 2y and 10y yields, VIX, CPI, unemployment, GDP, NBER recessions (FRED, no key).
2. **FOMC meetings** (works): announcement date and time, surprise from futures, target before and after, actual change, hike / cut / hold, hawkish / dovish / inline.
3. **Surprise** (works to 2023): actual minus expected, from futures. To do: extend to 2024-2026 (see data table).
4. **Meeting table** (works): surprise, S&P 500 move at the announcement, VIX, inflation, unemployment, regime, each as known at the date. To add: returns 1-12 months later (RQ1).
5. **Tests:** surprise vs decision (done, RQ2) and by regime (done, RQ4). To do: RQ1 (returns after the first cut), hawkish vs dovish asymmetry, drift after the announcement. Robust t-stats.
6. **Prediction:** expanding-window, out-of-sample comparison: history only vs history + surprises.

## Data and its limits

| Variable | Source | Limit |
|---|---|---|
| S&P 500 | Yahoo `^GSPC` (price index, no dividends) | FRED's own series only covers 10 years |
| Fed funds target, yields, VIX, CPI, unemployment, GDP, recessions | FRED | Daily / monthly / quarterly mix; target is one number before Dec 2008 and a range after (we use its upper bound) |
| FOMC dates + **expected vs actual (surprise)** | **Bauer & Swanson (2023)**, SF Fed Excel file (`load_surprises`) | 256 announcements, Feb 1994 - **Dec 2023** (17 unscheduled). Surprise = change in futures rates in the 30 minutes around the announcement, so it is "what the market expected vs what it heard". Includes the next 4 quarters, so it also captures the guidance about the **expected path of rates**. Also gives the S&P 500 futures move in that same window. Needs `openpyxl`. |
| 2024-2026 surprise | Fed funds futures (Yahoo `ZQ=F`, since 2000) | Not built. Kuttner (2001) method on daily closes, noisier; or the 2-year yield proxy. Must be checked against Bauer-Swanson on 2010-2023 first. |
| Dot Plot | Fed Summary of Economic Projections | Only since 2012, 4 times a year: RQ3 has about 60 observations. The futures path (ED4 minus FF1) is the main guidance measure. |

Raw CME fed funds futures are paid data and current CME FedWatch probabilities are never used for the past, so the published futures-based series stands in for them.

## Traps to design around

- **Few observations:** about 250 meetings since 1994; subsample splits get thin. Say so.
- **Proxy surprise:** the 2-year yield also moves on other news that day. Always label which surprise a result uses.
- **Look-ahead:** CPI and unemployment are published weeks late; use only what was known at the meeting.
- **Reverse causality:** the Fed cuts because stocks or the economy are weak. Cuts during recessions are not "cuts cause falls".
- **Same-day events:** data releases and other news on meeting day; use a tight window (day of the decision).

## Run

```
python -m fed.fed_test
```

FRED downloads are cached in `fed/cache/` (git-ignored). No API key needed.
