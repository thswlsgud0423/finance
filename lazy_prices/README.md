# Phase 1: Lazy Prices

([Project overview](../README.md))

**Paper:** Cohen, Malloy & Nguyen (2018), *Lazy Prices*. Firms copy-paste their 10-K / 10-Q year to year, so a filing that
*changes a lot* signals news that investors react to slowly. Buying "non-changers" and shorting "changers" earned up to
188 bp a month (Risk Factors section; whole filing about 18-58 bp), building over 6-18 months. US firms, 1995-2014.

**Our hypothesis:** changers earn worse returns afterwards, also on today's large US firms (tech especially).

**Method:** change = 1 - cosine similarity (tf-idf) between a filing and last year's. In the industry tests a "changer" is a
filing that changed more than that company usually does. Equal-weighted, 3-month holds, no trading costs.

## How we did it

1. ticker -> CIK, list of 10-K / 10-Q filings (SEC EDGAR)
2. download + clean each filing to a list of words
3. similarity between a filing and the same-type filing a year earlier
4. monthly stock returns (Yahoo) + Fama-French factors (Ken French)
5. sort into similarity quintiles, hold 3 months, long Q5 / short Q1
6. regress the long-short return on FF3 + momentum -> alpha

| Test | Data | Gap: rewriters minus quiet | Paper says |
|---|---|---|---|
| Whole sample | 195 firms, 2016-24 | -0.4 pp over 3 months (t = -0.8) | negative |
| Tech | 105 firms, 2009-25 | **+5.3% a year** (alpha t = 3.1), gone after about 9 months | negative |
| Insurance & banks | 63 firms, 2009-25 | +1.7% a year (t = 1.1), time halves disagree | negative |

**Verdict: not supported.** No sign that changers do worse; in tech they did modestly better. This does not prove the paper
wrong. Caveats: today's survivors only (survivorship bias), fewer and larger stocks, cruder word-count measure, many tests run.

## Run

From the repo root. The SEC needs a contact email (`set SEC_USER_AGENT=you@example.com`; the script asks if unset).

```
pip install numpy pandas requests matplotlib
python -m lazy_prices.lazy_prices_test --offline      # checks only, no network
python -m lazy_prices.lazy_prices_test --small        # quick run, 20 stocks
python -m lazy_prices.lazy_prices_test --industries   # tech vs insurance & banks
python -m lazy_prices.lazy_prices_test --robust       # wider tech list, halves, factors (add --fin, --horizon)
```

First full run downloads thousands of filings (30-90 minutes); word counts are cached in `lazy_prices/cache/`.
Code: `lazy_prices.py` (pipeline, regressions) and `lazy_prices_test.py` (checks and analysis).
