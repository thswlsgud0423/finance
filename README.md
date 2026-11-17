# Lazy Prices

A small replication of Cohen, Malloy & Nguyen (2018), *Lazy Prices* (NBER 25084).

**Idea:** companies mostly copy-paste their 10-K from year to year. A filing that
*changes a lot* carries news that lazy investors miss, and the paper finds those
"changers" earn lower future returns than "non-changers".

**Pipeline:** download 10-Ks from SEC EDGAR → clean to words (stopwords removed) →
compare with last year's filing (4 similarity measures) → sort stocks into groups →
long non-changers / short changers → factor regression for alpha.

## Files

| file | what it is |
|---|---|
| `lazy_prices.py` | the full pipeline (download, similarity, portfolios, regression) |
| `lazy_prices_test.py` | unit checks + a live run on 30 stocks that saves charts and prints an interpretation |

## Setup

```
python -m venv .venv
.venv\Scripts\activate
pip install numpy pandas requests matplotlib
```

The SEC requires a contact email in every request:

```
set SEC_USER_AGENT=you@example.com        (cmd)
$env:SEC_USER_AGENT="you@example.com"     (PowerShell)
```

## Run

```
python lazy_prices_test.py             # checks + 30-stock run, charts pop up
python lazy_prices_test.py --no-show   # save charts only
python lazy_prices_test.py --offline   # no network
python lazy_prices.py --start 2005 --end 2024   # full backtest
```

Charts are saved to `output/test_*.png`; downloaded filings are cached in `cache/`.

## Caveats

- Small universe of large caps and today's tickers (survivorship bias): results are noisy
  and won't match the paper's 188 bps/month.
- The similarity measures are bag-of-words approximations of the paper's.
- Prices come from Yahoo and may occasionally fail to download.

## Ideas to extend

- Add 10-Qs, vary hold/skip months, use quintiles on a bigger universe
- Compare only specific sections (e.g. risk factors)
- Value-weight portfolios; placebo/shuffle tests
