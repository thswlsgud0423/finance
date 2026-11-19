# Phase 2: News & events

**Question:** how do recent news, good or bad, really affect stock prices?

**Status:** backbone only. The five steps exist as empty functions in `news.py`; nothing is built yet.

## Plan (an "event study")

1. **Fetch** headlines for each stock, with the time they were published.
2. **Score** each headline from -1 (bad) to +1 (good).
3. **Group** headlines into events: one stock on one trading day. News after the 4pm close counts for the next day.
4. **Measure** the stock's return minus the market's return (the "abnormal return") over 0, 1, 5 and 20 days after the event.
5. **Compare** good-news events with bad-news events: average abnormal return and a t-stat
   (standard errors clustered by stock and by day, reusing `ols_cluster` from Phase 1).

## Open decisions

- **News source:** free options are limited. Candidates: Finnhub company news (free key, about 1 year back),
  Alpha Vantage news sentiment (free key, few calls a day), GDELT (free, noisy), SEC 8-K filings (free, long history,
  reuses Phase 1 download code, but only company-reported events).
- **Sentiment method:** start with a finance word list (Loughran-McDonald), then compare with VADER and FinBERT.
- **Universe:** reuse the Phase 1 tech and insurance & banks lists so results can be compared.

## Traps to design around

- **Timing:** if the price moved before the headline, the news is not the cause. We check returns on days -5 to -1 too.
- **Reverse causality:** many headlines just report a price move ("stock jumps 5%"). Skip headlines that quote a move.
- **Earnings days:** earnings drown out everything else. Mark and split them.
- **Overlapping events:** the same story is repeated across outlets. Merge into one event per stock per day.
- **Survivorship:** like Phase 1, today's surviving companies only.

## Run

From the repo root (one level above this folder):

```
python -m news.news_test
```
