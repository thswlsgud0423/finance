# Finance projects

Small replication-style projects on how information reaches stock prices.

| Phase | Folder | Question | Status |
|---|---|---|---|
| 1 | [`lazy_prices/`](lazy_prices/README.md) | Do companies that rewrite their filings earn worse returns afterwards? | done: **not supported** in our data |
| 2 | [`news/`](news/README.md) | How do recent good or bad news really affect stock prices? | backbone only |

## Phase 1 in one line

Replicating *Lazy Prices* (Cohen, Malloy & Nguyen 2018) on today's large US firms found no sign that changers do worse;
in tech, rewriters did modestly better. Not enough to prove the paper wrong (survivors only, smaller sample).

## Layout

```
lazy_prices/   SEC filings -> similarity -> portfolios and tests
news/          news -> sentiment -> event study (skeleton)
```

Each folder has its own README with method, results and run commands. Run commands from this folder, for example
`python -m lazy_prices.lazy_prices_test --offline` or `python -m news.news_test`.
Downloads and charts go to each folder's git-ignored `cache/` and `output/`.
