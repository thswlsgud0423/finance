# Phase 2: News & events

**Question:** how do recent news, good or bad, really affect stock prices?

**Status:** all 5 steps are written, tested on made-up data (`python -m news.news_test`) and run on real news
(10 tech stocks, Dec 2025 - Oct 2026: 147,111 headlines, 42,355 about the company, 1,913 stock-day events).

## Result (first run)

Abnormal return after the news, in percent. "Gap" = events with negative words minus events without. The t-stat is for the
negativity coefficient in the regression (controls: the stock's own return in days -5..-1, and log number of headlines).

| Window | All days: gap | t | Earnings days removed: gap | t |
|---|---|---|---|---|
| Day 0 | -0.22 pp | -2.6 | -0.14 pp | -1.6 |
| Days 0-1 | -0.30 pp | -2.7 | -0.20 pp | -0.7 |
| Days 0-5 | -0.06 pp | -1.1 | +0.04 pp | -0.2 |
| Days 0-20 | -1.06 pp | 0.4 | -0.45 pp | 1.1 |
| Events | 1,836 | | 1,186 | |

**Reading:** on all days, negative headlines go with slightly lower returns on days 0-1 (Tetlock's pattern), but the
effect shrinks and is no longer reliable (|t| < 2) once earnings days are removed. So most of it comes from earnings
news, not the tone of ordinary headlines. Caveats: 10 stocks, one year, small stand-in word list, earnings days found by a
rough keyword filter (it removed 37% of events), today's surviving firms only.

## Plan: imitate Tetlock, Saar-Tsechansky & Macskassy (2008), "More Than Words", *Journal of Finance*

| Step | What | Paper it follows |
|---|---|---|
| 1. Fetch | Headlines per stock with publish time (Finnhub) | |
| 2. Score | **Negativity** = negative words / all words in the headline | Tetlock 2008 |
| 3. Events | One row per stock per trading day: average negativity. News after the 4pm close counts for the next day. | Tetlock 2008 |
| 4. Returns | Abnormal return = stock minus **market model** (alpha + beta x SPY, fitted on the 250 days ending 20 days before) | MacKinlay 1997 |
| 5. Test | Regress abnormal return on negativity, controlling for the stock's own return in days -5..-1; t-stats clustered by stock and day | Tetlock 2008 |

Expected (Tetlock): more negative news -> lower return on days 0-1, then a small reversal or nothing.
Not copied: Tetlock used years of Dow Jones / WSJ stories; we have about 1 year of Finnhub headlines, so a weak or empty result is likely and must be read as a short-sample result.

## Open decisions

- **News source:** decided: Finnhub company news (free key, about 1 year back). Alternatives we passed on: SEC 8-K filings
  (long history, but only company-reported events), GDELT (noisy).
- **Word list:** a small stand-in list for now; swap in the full Loughran-McDonald negative list (sraf.nd.edu).
  Later idea (Lopez-Lira & Tang 2023): LLM-labelled headlines.
- **No-news benchmark (Chan 2003):** compare with stock-days without news. Not built.
- **Universe:** reuse the Phase 1 tech and insurance & banks lists so results can be compared.

## Traps to design around

- **Timing:** if the price moved before the headline, the news is not the cause. We check returns on days -5 to -1 too.
- **Reverse causality:** many headlines just report a price move ("stock jumps 5%"). **Exercise 2:** write `reports_price_move` (about 7% of AAPL headlines get flagged); step 3 keeps them out.
- **Earnings days:** earnings drown out everything else. `build_events` drops stock-days whose headlines mention earnings (keyword filter).
- **Overlapping events:** the same story is repeated across outlets. Merge into one event per stock per day.
- **Loose tagging:** AAPL gets about 45 headlines a day, and over half are market chatter. **Exercise 1:** write
  `mentions_company`; only 48% of AAPL headlines pass it. Short tickers (under 3 letters) match by name only.
- **API cap:** one call returns only the ~250 newest headlines. **Exercise 3:** write `_news_between`, which splits busy ranges until nothing is cut off.
- **Survivorship:** like Phase 1, today's surviving companies only.

## Run

Get a free key at finnhub.io and set it (never paste it into code or chat):

```
set FINNHUB_API_KEY=your_key        (cmd)
$env:FINNHUB_API_KEY="your_key"     (PowerShell)
```

From the repo root (one level above this folder):

```
python -m news.news_test
python -c "import news.news as n; print(n.fetch_news(['AAPL'], '2025-09-01', '2025-10-31').head())"
```

Raw answers are cached in `news/cache/` (git-ignored), so reruns make no API calls.
