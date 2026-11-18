# Lazy Prices

A replication of Cohen, Malloy & Nguyen (2018), *Lazy Prices* (NBER 25084), run on today's large US companies.

**Idea:** companies mostly copy-paste their 10-K / 10-Q from year to year. A filing that
*changes a lot* carries news that lazy investors miss, and the paper finds those
"changers" earn lower future returns than "non-changers".

**Question we ask:** do changers really earn worse returns afterwards, and how big is the effect?

## How it works

1. **Download** 10-K and 10-Q filings from SEC EDGAR for ~200 firms (2016-2024).
2. **Clean** each filing to lowercase words (numbers, punctuation and filler words like "the" removed).
3. **Change** = 1 - cosine similarity (tf-idf weighted) between a filing and the same form filed about a year earlier, in %.
   Average filing: 4.8% different.
4. **Changers** = the 20% of filings least similar to last year's (Q1); non-changers = the 20% most similar (Q5).
   Quintiles are formed separately for 10-Ks and 10-Qs. "Changer" is a label on a *filing*, not a company.
5. **Returns** after each filing (3 to 36 months), measured against the average stock in the sample.
6. **Tests** use standard errors clustered by firm (a firm's filings are not independent), and Newey-West for the monthly portfolio.

## Results (195 firms, 6,922 filings, 2016-2024)

**Main finding: changers did NOT earn worse returns here.** No test is significant (|t| < 2).

| after the filing | changers (Q1) | non-changers (Q5) | gap Q5-Q1 | t |
|---|---|---|---|---|
| 3 months | 4.7% | 3.6% | -0.4 pp | -0.8 |
| 6 months | 9.2% | 6.3% | -1.4 pp | -1.5 |
| 12 months | 18.2% | 12.4% | -2.8 pp | -1.5 |
| 24 months | 37.8% | 31.0% | -5.2 pp | -1.3 |
| 36 months | 61.9% | 46.5% | -14.3 pp | -2.0 |

The paper predicts a *positive* gap. We see a negative one at every horizon (changers slightly ahead), but it is not
reliable. Other tests: regression slope of later excess return on change -0.001 pp per 1% (t = -0.05);
long non-changers / short changers monthly portfolio alpha -0.01% (Newey-West t = -0.06).

![summary](output/test_summary.png)

### Do industries differ? (SIC sectors, avg change per filing)

| sector | firms | mean change | median | 90th pct | % filings >10% |
|---|---|---|---|---|---|
| Pharma & biotech | 13 | 7.0% | 6.1 | 13.8 | 19.2 |
| Telecom & media | 7 | 6.6% | 4.8 | 14.4 | 21.7 |
| Energy | 11 | 6.4% | 3.7 | 12.9 | 17.7 |
| Health care | 14 | 5.6% | 4.5 | 11.3 | 14.1 |
| Real estate | 6 | 5.6% | 2.6 | 14.6 | 19.0 |
| Tech | 28 | 5.0% | 3.5 | 10.8 | 12.2 |
| Industrials | 28 | 5.0% | 3.2 | 11.4 | 12.1 |
| Consumer | 39 | 4.9% | 3.6 | 10.3 | 11.2 |
| Materials | 10 | 4.5% | 2.9 | 9.3 | 8.2 |
| Banks & finance | 19 | 3.1% | 1.7 | 6.4 | 4.8 |
| Insurance | 9 | 2.5% | 1.5 | 4.6 | 1.2 |
| Utilities | 11 | 2.2% | 1.3 | 4.8 | 2.5 |

- **Hypothesis "tech changes a lot, insurance doesn't": half true.** Tech changes 2.5 pp more per filing than insurance
  (t = 3.9, clustered by firm), but tech is only mid-pack. Pharma/biotech, telecom/media and energy change most.
- **Insurance, utilities and banks are the most stable:** only 1-5% of their filings change by more than 10%,
  and even their 90th percentile is under 7%. There is no sign of frequent "huge" rewrites in insurance.
- **Does the return result survive once we judge change against the industry's or the firm's own normal?**
  Slope of later excess return on change (pp per 1 pp more change), [t]:

  | change measured as | 3 months | 12 months |
  |---|---|---|
  | raw | -0.001 [-0.05] | +0.038 [0.36] |
  | vs industry norm | +0.002 [0.09] | +0.052 [0.49] |
  | vs the firm's own norm | +0.052 [1.69] | +0.191 [1.72] |

  When a firm changes *more than it usually does*, later returns are, if anything, slightly **higher** (t about 1.7,
  borderline, opposite to the paper). So industry differences do not explain the null result.

### Experiment: Tech vs Insurance & banks, 2009-2025 (`python lazy_prices_test.py --industries`)

A filing counts as a "changer" when it changed **more than that company usually does** (vs its own earlier filings,
at least 3 prior). Each quarter we sort the industry into changers and quiet filers and hold for 3 months.
Equal-weighted, no trading costs or shorting fees. $1 invested at the start:

| strategy | Tech (28 firms) | Insurance & banks (63 firms) |
|---|---|---|
| A: long quiet / short changers (paper's idea) | $0.13 (-11.9%/yr) | $0.82 (-1.3%/yr) |
| B: long changers / short quiet | $5.73 (+11.5%/yr) | $1.05 (+0.3%/yr) |
| long quiet only | $11.92 (+16.7%/yr) | $9.68 (+15.8%/yr) |
| long changers only | $79.79 (+31.3%/yr) | $12.30 (+17.6%/yr) |
| keep (industry average) | $33.12 (+24.3%/yr) | $11.54 (+17.1%/yr) |
| luck test: A beat this share of 500 random sorts | 0% | 24% |

- **Insurance & banks:** all lines are close to the industry average, and A is within random noise. No effect.
- **Tech:** the opposite of the paper. Companies that rewrote their filings did better, not worse.
- **Be careful with the tech result:** only 28 of today's winners (survivorship bias, e.g. NVDA), a tech boom period,
  and the luck test only compares against random sorting, not against growth stocks rewriting more often.

Chart: `output/test_two_industries.png`.

### How to read this

- In large US firms, 2016-2024, how much a filing changed told us nothing reliable about later returns.
- It does **not** prove the paper wrong: the paper used thousands of stocks (incl. small caps) over 1995-2014.
  The effect may have faded after publication, or may live in small caps.
- Caveats: today's survivors only (survivorship bias), equal-weighted, bag-of-words similarity (cruder than the paper's),
  long horizons use overlapping windows and fewer filings, sectors come from SIC codes with a few hand fixes
  (`SECTOR_OVERRIDES` in `lazy_prices.py`).

## Files

| file | what it is |
|---|---|
| `lazy_prices.py` | the pipeline: EDGAR download, disk-cached word counts, similarity measures, portfolios, regressions (`ols`, `ols_cluster`, `ols_hac`), 200-firm universe, SIC sectors |
| `lazy_prices_test.py` | offline checks + the full analysis; saves the charts and CSVs to `output/` |

## Setup and run

```
python -m venv .venv
.venv\Scripts\activate
pip install numpy pandas requests matplotlib
```

The SEC requires a contact email in every request (the script asks if it isn't set):

```
set SEC_USER_AGENT=you@example.com        (cmd)
$env:SEC_USER_AGENT="you@example.com"     (PowerShell)
```

```
python lazy_prices_test.py             # checks + full run, dashboards pop up
python lazy_prices_test.py --small     # same on 20 stocks (quick)
python lazy_prices_test.py --no-show   # save charts only
python lazy_prices_test.py --offline   # no network
python lazy_prices_test.py --industries  # Tech vs Insurance & banks, 2008-2024
```

The first full run downloads ~8,000 filings (SEC rate limit + HTML parsing: 30-90 minutes).
Word counts are cached in `cache/bags/`, so reruns take minutes.
Outputs (in `output/`): `test_summary.png`, `test_two_industries.png` (with `--industries`), and CSVs.

## Ideas to extend

- Small caps, and split results by period (1995-2005 vs 2016-2024) to test whether the effect decayed
- Compare only specific sections (e.g. risk factors); the paper's exact similarity measures
- Value-weighted portfolios; Fama-MacBeth regressions; placebo/shuffle tests
- Include delisted firms (needs a price database like CRSP)
