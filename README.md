# Finance projects

| Phase | Folder | Question | Status |
|---|---|---|---|
| 1 | `lazy_prices/` | Do companies that rewrite their filings earn worse returns afterwards? | done (below) |
| 2 | `news/` | How do recent good or bad news really affect stock prices? | backbone only, see `news/README.md` |

# Phase 1: Lazy Prices

## Paper review

Cohen, Malloy & Nguyen (2018), *Lazy Prices*, NBER 25084. Sample: US firms, 1995-2014.

| | |
|---|---|
| **Idea** | Firms copy-paste their 10-K / 10-Q year to year. When a firm changes its report, that is a signal about future operations, and investors react to it slowly. |
| **Method** | Measure how much each filing differs from last year's. Buy "non-changers", short "changers", hold 3 months. |
| **Main result** | The long-short portfolio earns up to 188 bp a month (over 22% a year) in alpha. 188 bp is for the Risk Factors section; the whole filing gives about 18-58 bp. |
| **Sections** | Changes in MD&A wording predict returns, and Risk Factors changes are even more informative. |
| **Tone** | 86% of the changes are negative in tone. The 14% positive ones predict positive returns. |
| **Robustness** | The paper says firm size, time period, industry and firm events do not explain it. |
| **Catch** | The reaction is slow: gaps build over 6-18 months. Prices do move on document changes, but with a lag. |

## Our hypothesis and result

**Hypothesis:** changers earn worse returns than non-changers in the following months (the paper's claim), also on today's
large US firms and especially in tech, where reports should change more.

| Test | Data | Result | Matches paper? |
|---|---|---|---|
| Whole sample, 3-36 months | 195 firms, 2016-2024 | Changers slightly ahead, not reliable (3 months: -0.4 pp, t = -0.8) | No effect |
| Tech, vs the firm's own history | 105 firms, 2009-2025 | Rewriters ahead by +5.3% a year (alpha t = 3.1), mostly in the first 6-9 months | Opposite |
| Insurance & banks | 63 firms, 2009-2025 | +1.7% a year (t = 1.1), halves disagree | No effect |
| 18-month horizon | tech, insurance & banks | No build-up over 6-18 months; tech gap gone after about 9 months | No |

**Verdict: not supported.** We found no sign that changers do worse. This does not prove the paper wrong: we used only today's
large survivors, far fewer stocks, and a cruder word-count measure. Details and caveats are below.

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

**Question:** do companies that rewrite their reports more than usual do worse afterwards?
Each quarter, split an industry into "rewriters" and "quiet" companies, hold 3 months. $1 at the start:

| | Tech | Insurance & banks |
|---|---|---|
| Buy only quiet companies | $11.92 | $9.68 |
| Buy only rewriters | $79.79 | $12.30 |
| Buy everything | $33.12 | $11.54 |

- **Insurance & banks:** all about the same. Rewriting made no difference.
- **Tech:** rewriters did *better* - the opposite of the paper.
- **Caution:** only 28 of today's tech winners (e.g. NVDA) during a tech boom, so don't trust this yet.


### Robustness checks (`python lazy_prices_test.py --robust` for tech, add `--fin` for insurance & banks)

Does the tech result survive tougher tests? "Gap" = rewriters minus quiet, % per year (the paper predicts negative).
"Alpha t" = is the gap still there after removing market, size, value and momentum effects? (above 2 = reliable)

| Test | Firms | Rewriters | Quiet | Gap/yr | Alpha t |
|---|---|---|---|---|---|
| **Tech**, original list | 28 | 31.1% | 18.1% | +13.0% | 4.1 |
| Tech, wider list | 105 | 26.0% | 20.7% | +5.3% | 3.1 |
| Tech wider, 2009-2016 | 105 | 27.1% | 24.3% | +2.7% | 1.3 |
| Tech wider, 2017-2025 | 105 | 25.1% | 17.4% | +7.7% | 2.6 |
| Tech wider, without top-5 winners | 100 | 24.7% | 20.8% | +3.9% | 2.4 |
| **Insurance & banks** | 63 | 17.5% | 15.9% | +1.7% | 1.1 |
| Insurance & banks, 2009-2016 | 63 | 17.6% | 19.9% | -2.4% | -0.2 |
| Insurance & banks, 2017-2025 | 63 | 17.5% | 12.3% | +5.2% | 2.4 |
| Insurance & banks, without top-5 winners | 58 | 17.3% | 16.0% | +1.3% | 0.9 |

- **Tech:** rewriters beat quiet companies in every row, but the gap shrinks from +13% (28 firms) to about +4-5%
  with a wider list. It is not just growth/momentum stocks and not just a few stars. Weaker in 2009-2016.
- **Insurance & banks:** no reliable effect, and the two time halves disagree (negative, then positive).
- **Neither industry shows what the paper predicted** (rewriters doing worse).
- **Not solved:** survivorship bias (today's survivors only, delisted firms are missing). A few tickers
  (ANSS, EA, JNPR, NCR, QRVO) had no SEC filings under their current name and were skipped.

Results are saved to `output/robust_tech.csv` and `output/robust_fin.csv`.

### Over 18 months (`--robust --horizon`, add `--fin` for insurance & banks)

Gap = rewriters minus quiet, % per year, in each 3-month window after the filing. "vs avg" = rewriters minus the industry average.

| After filing | Tech gap | Tech vs avg | Ins. & banks gap | Ins. & banks vs avg |
|---|---|---|---|---|
| 1-3 months | +5.3 | +2.2 | +1.7 | +0.4 |
| 4-6 | +6.8 | +4.2 | +2.8 | +0.7 |
| 7-9 | +3.5 | +2.2 | +0.7 | -0.2 |
| 10-12 | +0.6 | -0.7 | +1.5 | +0.8 |
| 13-15 | -0.3 | -0.4 | +1.1 | +0.8 |
| 16-18 | -0.2 | -1.1 | +0.8 | +0.6 |

Tech: rewriters lead for about 6-9 months, then the gap is gone (no reversal). Insurance & banks: small gaps, mostly not
reliable. The paper's "gap builds over 6-18 months" does not show up in either.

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
python lazy_prices_test.py --robust      # tougher checks on tech (add --fin for insurance & banks)
```

The first full run downloads ~8,000 filings (SEC rate limit + HTML parsing: 30-90 minutes).
Word counts are cached in `cache/bags/`, so reruns take minutes.
Outputs go to `output/` (charts and CSVs).

## Ideas to extend

- Small caps, and split results by period (1995-2005 vs 2016-2024) to test whether the effect decayed
- Compare only specific sections (e.g. risk factors); the paper's exact similarity measures
- Value-weighted portfolios; Fama-MacBeth regressions; placebo/shuffle tests
- Include delisted firms (needs a price database like CRSP)
