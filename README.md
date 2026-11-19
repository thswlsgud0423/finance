# Finance projects

Small replication-style projects on how information reaches stock prices.

| Phase | Folder | Question | Status |
|---|---|---|---|
| 1 | [`lazy_prices/`](lazy_prices/README.md) | Do companies that rewrite their filings earn worse returns afterwards? | done: **not supported** in our data |
| 2 | [`news/`](news/README.md) | How do recent good or bad news really affect stock prices? | backbone only |

## Phase 1 summary: Lazy Prices

**Paper:** Cohen, Malloy & Nguyen (2018), *Lazy Prices*. Firms copy-paste their 10-K / 10-Q year to year, so a filing that
*changes a lot* signals news that investors react to slowly. Buying "non-changers" and shorting "changers" earned up to
188 bp a month (Risk Factors section; whole filing about 18-58 bp), building over 6-18 months. US firms, 1995-2014.

**Our hypothesis:** changers earn worse returns afterwards, also on today's large US firms (tech especially).

**Method:** change = 1 - cosine similarity (tf-idf) between a filing and last year's. In the industry tests a "changer" is a
filing that changed more than that company usually does. Equal-weighted, 3-month holds, no trading costs.

| Test | Data | Gap: rewriters minus quiet | Paper says |
|---|---|---|---|
| Whole sample | 195 firms, 2016-24 | -0.4 pp over 3 months (t = -0.8) | negative |
| Tech | 105 firms, 2009-25 | **+5.3% a year** (alpha t = 3.1), gone after about 9 months | negative |
| Insurance & banks | 63 firms, 2009-25 | +1.7% a year (t = 1.1), time halves disagree | negative |

**Verdict: not supported.** No sign that changers do worse; in tech they did modestly better. This does not prove the paper
wrong. Caveats: today's survivors only (survivorship bias), fewer and larger stocks, cruder word-count measure, many tests run.

## Layout

```
lazy_prices/   SEC filings -> similarity -> portfolios and tests
news/          news -> sentiment -> event study (skeleton)
```

Each folder has its own README with method, results and run commands. Run commands from this folder, for example
`python -m lazy_prices.lazy_prices_test --offline` or `python -m news.news_test`.
Downloads and charts go to each folder's git-ignored `cache/` and `output/`.
