# Finance projects

Small replication-style projects on how information reaches stock prices.

| Phase | Folder | Question | Status |
|---|---|---|---|
| 1 | [`lazy_prices/`](lazy_prices/README.md) | Do companies that rewrite their filings earn worse returns afterwards? | done: **not supported** in our data |
| 2 | [`news/`](news/README.md) | How do recent good or bad news really affect stock prices? | built and run on 10 tech stocks (1 year): negative-news effect on days 0-1 fades once earnings days are removed |
| 3 | [`fed/`](fed/README.md) | Do stocks react to the Fed's decision or to the surprise? | the futures-based surprise explains the S&P 500's 30-minute reaction (t = -6.4), the rate change itself does not; the effect is weaker when unemployment is high |
| 4 | [`strategies/`](strategies/README.md) | Can well-known strategies beat the S&P 500? | about 1,500 variants tested: none reliably beat it on return; trend + bond mixes give similar return with a much smaller drawdown |

## Phase 1 summary: Lazy Prices

**Paper:** Cohen, Malloy & Nguyen (2018), *Lazy Prices*. Firms copy-paste their 10-K / 10-Q year to year, so a filing that
*changes a lot* signals news that investors react to slowly. Buying "non-changers" and shorting "changers" earned up to
188 bp a month (Risk Factors section; whole filing about 18-58 bp), building over 6-18 months. US firms, 1995-2014.

**Hypotheses.** The paper predicts that filing changes are news the market under-reacts to, so changers earn lower returns.
We expect the sign to depend on how fast an industry normally changes:

- **H1 (fast-changing industries, e.g. tech):** frequent product and technology updates make filing changes routine, often a
  sign of growth rather than distress, so changes should *not* predict lower returns (they may predict higher ones).
- **H2 (stable industries, e.g. insurance & banks):** filings rarely change, so an unusually large change signals a material
  event and should predict lower returns, as in the paper.

**Method:** change = 1 - cosine similarity (tf-idf) between a filing and last year's. In the industry tests a "changer" is a
filing that changed more than that company usually does. Equal-weighted, 3-month holds, no trading costs.

| Test | Data | Gap: rewriters minus quiet | We expected |
|---|---|---|---|
| Whole sample | 195 firms, 2016-24 | -0.3 pp over 3 months (t = -0.5) | negative (paper) |
| Tech | 105 firms, 2009-25 | **+4.8% a year** (alpha t = 2.9), gone after about 9 months | not negative (H1) |
| Insurance & banks | 63 firms, 2009-25 | +1.6% a year (t = 1.0), time halves disagree | negative (H2) |

**Verdict: H1 supported, H2 not supported.** In tech, rewriters did not underperform; they did modestly better (+4.8% a year,
mostly in the first 6 months). In insurance & banks we found no reliable negative reaction. The paper's own prediction
(changers do worse) was not reproduced in any group. This does not prove the paper wrong. Caveats: today's survivors only
(survivorship bias), fewer and larger stocks, cruder word-count measure, many tests run.

## Layout

```
lazy_prices/   SEC filings -> similarity -> portfolios and tests
news/          news -> negativity score -> event study (built, run on 10 stocks)
fed/           Fed decisions vs surprises vs S&P 500 (backbone)
strategies/    strategy search vs the S&P 500 (batch01-11 scripts)
```

Each folder has its own README with method, results and run commands. Run commands from this folder, for example
`python -m lazy_prices.lazy_prices_test --offline` or `python -m news.news_test`.
Downloads and charts go to each folder's git-ignored `cache/` and `output/`.
