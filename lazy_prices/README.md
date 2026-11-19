# Phase 1: Lazy Prices

([Project overview](../README.md))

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

## How we did it

1. **Filings:** ticker -> CIK (SEC's `company_tickers.json`) -> list of every 10-K and 10-Q from SEC EDGAR.
2. **Clean:** download each filing, strip the HTML, keep lowercase letters only (numbers and about 1,000 filler words like "the" are
   dropped, so a new revenue figure doesn't count as a language change). Save only the word counts to `cache/`.
3. **Change:** pair each filing with the same form filed 300-430 days earlier. Similarity = cosine of the two word-count
   vectors, with rare words weighted more (tf-idf). `change = (1 - similarity) x 100`. The average filing is 4.8% different.
   In the industry tests: change divided by that company's own average change (needs 3 earlier filings), so 2.0 means
   "changed twice as much as usual".
4. **Returns:** monthly stock returns from Yahoo (adjusted close) and the Fama-French factors plus momentum from Ken French's site.
5. **Portfolios:** each month, the filings released 1-3 months ago are "in play". Sort them into groups by change
   (5 groups in the whole sample, 3 in the industry tests), equal-weight each group, long Q5 (quiet) / short Q1 (changers).
6. **Test:** regress the monthly long-short return on market, size, value and momentum. The intercept is alpha, with
   Newey-West standard errors. For individual filings we cluster standard errors by firm. |t| above 2 counts as reliable.
   Extra checks: shuffled scores (500 random sorts), time halves, dropping the top-5 winners, 18-month horizon.

| Test | Data | Gap: rewriters minus quiet | We expected |
|---|---|---|---|
| Whole sample | 195 firms, 2016-24 | -0.3 pp over 3 months (t = -0.5) | negative (paper) |
| Tech | 105 firms, 2009-25 | **+4.8% a year** (alpha t = 2.9), gone after about 9 months | not negative (H1) |
| Insurance & banks | 63 firms, 2009-25 | +1.6% a year (t = 1.0), time halves disagree | negative (H2) |

**Verdict: H1 supported, H2 not supported.** In tech, rewriters did not underperform; they did modestly better (+4.8% a year,
mostly in the first 6 months). In insurance & banks we found no reliable negative reaction. The paper's own prediction
(changers do worse) was not reproduced in any group. This does not prove the paper wrong. Caveats: today's survivors only
(survivorship bias), fewer and larger stocks, cruder word-count measure, many tests run.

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

## References

- Cohen, L., Malloy, C., & Nguyen, Q. (2018). *Lazy Prices*. NBER Working Paper 25084.
- Stopword list: <https://countwordsfree.com/stopwords> (saved as `stopwords_long.txt`). A shorter list gave almost the same results.
- Data: SEC EDGAR (filings), Yahoo Finance (prices), Kenneth French data library (factors).
