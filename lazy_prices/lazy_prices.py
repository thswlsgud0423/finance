"""
Lazy Prices replication (Cohen, Malloy & Nguyen, NBER WP 25084, 2018).

Idea: firms that change the language of their 10-K/10-Q a lot relative to last year
perform worse than firms that barely change it. Investors are "lazy" and do not read the changes.

Pipeline:
  1. ticker -> CIK, list of 10-K / 10-Q filings          (SEC EDGAR)
  2. download + clean each filing to a list of words
  3. similarity between a filing and the same-type filing a year earlier
  4. monthly stock returns (Yahoo) + Fama-French factors (Ken French)
  5. sort into similarity quintiles, hold 3 months, long Q5 / short Q1
  6. regress the long-short return on FF3 + momentum -> alpha

Usage:
  set SEC_USER_AGENT=Your Name your@email      (PowerShell: $env:SEC_USER_AGENT="Your Name your@email")
  python lazy_prices.py --start 2005 --end 2024 --forms 10-K
  python lazy_prices.py --tickers AAPL MSFT XOM --groups 3
"""
from __future__ import annotations

import argparse
import gzip
import html
import json
import math
import os
import pickle
import re
import threading
import time
import zipfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path

import numpy as np
import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
CACHE = HERE / "cache"
SEC_UA = os.environ.get("SEC_USER_AGENT", "")
SEC_PAUSE = 0.15

DEFAULT_TICKERS = (
    "AAPL MSFT XOM JNJ JPM WMT PG KO PFE CVX INTC CSCO ORCL IBM MRK T VZ PEP "
    "HD MCD BA CAT GE MMM UNH ABT AMGN TXN HON LOW MDT BMY COP SLB DIS NKE "
    "F GM DE LMT UPS FDX CL KMB GIS SBUX TGT CVS WBA MO BAX EMR DD DOW HAL "
    "AXP USB WFC BAC C GS MS"
).split()

# --------------------------------------------------------------------------- #
# 1. EDGAR: tickers, filing lists, downloads
# --------------------------------------------------------------------------- #
_rate_lock = threading.Lock()
_last_request = [0.0]

def _throttle():
    """Global rate limit shared by all threads: at most one SEC request per SEC_PAUSE seconds."""
    with _rate_lock:
        wait = SEC_PAUSE - (time.time() - _last_request[0])
        if wait > 0:
            time.sleep(wait)
        _last_request[0] = time.time()


def _get(url: str, headers: dict | None = None, retries: int = 3) -> requests.Response:
    if headers is None and not SEC_UA:
        raise SystemExit("Set SEC_USER_AGENT first, e.g.  set SEC_USER_AGENT=Jane Doe jane@example.com\n"
                         "(the SEC requires a real contact string in the User-Agent header).")
    last = None
    for i in range(retries):
        try:
            r = requests.get(url, headers=headers or {"User-Agent": SEC_UA}, timeout=60)
            if r.status_code == 200:
                return r
            last = RuntimeError(f"HTTP {r.status_code} for {url}")
        except requests.RequestException as e:
            last = e
        time.sleep(1 + 2 * i)
    raise last

# downloads a JSON file from a URL and saves it in the cache
def _cached_json(name: str, url: str):
    path = CACHE / name
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    path.parent.mkdir(parents=True, exist_ok=True)
    _throttle()
    data = _get(url).json()
    path.write_text(json.dumps(data), encoding="utf-8")
    return data


def ticker_to_cik() -> dict[str, int]:
    data = _cached_json("company_tickers.json", "https://www.sec.gov/files/company_tickers.json")
    return {v["ticker"].upper(): int(v["cik_str"]) for v in data.values()}


def list_filings(cik: int, forms=("10-K",), start_year=2000, end_year=2100) -> pd.DataFrame:
    """All filings of the given form types for one company."""
    sub = _cached_json(f"sub_{cik}.json", f"https://data.sec.gov/submissions/CIK{cik:010d}.json")
    frames = [pd.DataFrame(sub["filings"]["recent"])]
    for f in sub["filings"].get("files", []):  # older filings live in extra files
        extra = _cached_json(f"sub_{cik}_{f['name']}", f"https://data.sec.gov/submissions/{f['name']}")
        frames.append(pd.DataFrame(extra))
    df = pd.concat(frames, ignore_index=True)
    df = df[df["form"].isin(forms)].copy()
    df["filing_date"] = pd.to_datetime(df["filingDate"])
    df = df[(df.filing_date.dt.year >= start_year) & (df.filing_date.dt.year <= end_year)]
    df["cik"] = cik
    cols = ["cik", "form", "filing_date", "reportDate", "accessionNumber", "primaryDocument"]
    return df[cols].sort_values("filing_date").reset_index(drop=True)


def sic_of(cik: int) -> tuple[int, str]:
    """(SIC industry code, its description) from the company's SEC submissions record."""
    sub = _cached_json(f"sub_{cik}.json", f"https://data.sec.gov/submissions/CIK{cik:010d}.json")
    return int(sub.get("sic") or 0), sub.get("sicDescription", "")


# Broad sectors from SIC code ranges. Order matters: the first matching rule wins.
SECTOR_RULES = [
    ("Health care", [(3841, 3851), (8000, 8099), (5912, 5912), (5122, 5122), (6324, 6324)]),
    ("Insurance", [(6300, 6499)]),
    ("Banks & finance", [(6000, 6299), (6700, 6797), (6799, 6799)]),
    ("Real estate", [(6500, 6599), (6798, 6798)]),
    ("Pharma & biotech", [(2830, 2836), (8731, 8731)]),
    ("Tech", [(3570, 3579), (3660, 3679), (3690, 3699), (7370, 7379), (3825, 3829)]),
    ("Telecom & media", [(4800, 4899), (7800, 7999)]),
    ("Energy", [(1300, 1399), (2900, 2999), (4610, 4619)]),
    ("Utilities", [(4900, 4999)]),
    ("Materials", [(1000, 1099), (1400, 1499), (2800, 2829), (2860, 2899), (3300, 3399)]),
    ("Consumer", [(2000, 2199), (2300, 2399), (2840, 2844), (3021, 3021), (3711, 3716), (5000, 5999), (7000, 7099)]),
    ("Industrials", [(1500, 1799), (3400, 3569), (3580, 3659), (3680, 3689), (3700, 3799), (3800, 3999),
                     (4000, 4799), (7300, 7399)]),
]


# Hand fixes where the SIC code gives a misleading sector (3M's SIC is "surgical instruments", etc.)
SECTOR_OVERRIDES = {
    "MMM": "Industrials", "TMO": "Health care", "DHR": "Health care", "LRCX": "Tech",
    "V": "Banks & finance", "MA": "Banks & finance", "SPGI": "Banks & finance", "MCO": "Banks & finance",
    "FIS": "Tech", "ACN": "Tech", "PAYX": "Tech", "EBAY": "Consumer", "BKNG": "Consumer",
    "KMB": "Consumer", "PPG": "Materials", "ECL": "Materials", "SHW": "Materials",
    "PCAR": "Industrials", "CTAS": "Industrials", "KMI": "Energy", "WMB": "Energy", "WM": "Industrials",
}


def sector_of(sic: int, ticker: str = "") -> str:
    if ticker in SECTOR_OVERRIDES:
        return SECTOR_OVERRIDES[ticker]
    for name, ranges in SECTOR_RULES:
        if any(lo <= sic <= hi for lo, hi in ranges):
            return name
    return "Other"


def filing_url(cik: int, accession: str, doc: str) -> str:
    return f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-', '')}/{doc}"


def download_filing(cik: int, accession: str, doc: str) -> str:
    """Raw HTML/text of one filing (cached on disk)."""
    path = CACHE / "filings" / f"{cik}_{accession}.html"
    if path.exists():
        return path.read_text(encoding="utf-8", errors="ignore")
    path.parent.mkdir(parents=True, exist_ok=True)
    _throttle()
    text = _get(filing_url(cik, accession, doc)).text
    path.write_text(text, encoding="utf-8")
    return text


def filing_bag(cik: int, accession: str, doc: str, keep_raw: bool = False) -> Counter:
    """Word counts of one filing. Cached (gzipped) on disk, so reruns are instant and the big
    raw HTML file can be deleted after tokenizing (keep_raw=False) to save disk space."""
    p = CACHE / "bags" / f"{cik}_{accession}.pkl.gz"
    if p.exists():
        with gzip.open(p, "rb") as f:
            return _drop_extra(pickle.load(f))
    bag = Counter(tokenize(html_to_text(download_filing(cik, accession, doc))))
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + f".{threading.get_ident()}.tmp")
    with gzip.open(tmp, "wb") as f:
        pickle.dump(bag, f)
    tmp.replace(p)
    if not keep_raw:
        (CACHE / "filings" / f"{cik}_{accession}.html").unlink(missing_ok=True)
    return _drop_extra(bag)



def _drop_extra(bag: Counter) -> Counter:
    """Word counts cached earlier were made with a shorter stopword list: drop the rest of STOPWORDS when reading them."""
    return Counter({w: c for w, c in bag.items() if w not in STOPWORDS})


# --------------------------------------------------------------------------- #
# 2. Cleaning: HTML -> list of lowercase words
# --------------------------------------------------------------------------- #
class _TextExtractor(HTMLParser):
    SKIP = {"script", "style", "head", "ix:header"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip_depth += 1

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skip_depth > 0:
            self.skip_depth -= 1

    def handle_data(self, data):
        if not self.skip_depth:
            self.parts.append(data)


def html_to_text(raw: str) -> str:
    p = _TextExtractor()
    p.feed(raw)
    return html.unescape(" ".join(p.parts))


_WORD = re.compile(r"[a-z]{2,}")


STOPWORDS = frozenset("""
a about above after again against all also am an and any are as at be because been before
being below between both but by can could did do does doing down during each few for from
further had has have having he her here hers him his how i if in into is it its itself may
me more most my no nor not of off on once only or other our out over own same she should
so some such than that the their them then there these they this those through to too
under until up upon very was we were what when where which while who whom why will with
would you your
""".split())
# Longer list (~1,000 English words) from https://countwordsfree.com/stopwords, saved in stopwords_long.txt
STOPWORDS = STOPWORDS | frozenset((Path(__file__).parent / "stopwords_long.txt").read_text(encoding="utf-8").split())


def tokenize(text: str, drop_stopwords: bool = True) -> list[str]:
    """Lowercase alphabetic words only. Numbers and punctuation are dropped. Stopwords are dropped by default."""
    words = _WORD.findall(text.lower())
    return [w for w in words if w not in STOPWORDS] if drop_stopwords else words


# --------------------------------------------------------------------------- #
# 3. Similarity measures (paper section 2): all are 1 = identical, 0 = disjoint
# --------------------------------------------------------------------------- #
def cosine_tf(a: Counter, b: Counter) -> float:
    dot = sum(c * b[w] for w, c in a.items() if w in b)
    na = math.sqrt(sum(c * c for c in a.values()))
    nb = math.sqrt(sum(c * c for c in b.values()))
    return dot / (na * nb) if na and nb else float("nan")


def idf_weights(docs: list[Counter]) -> dict[str, float]:
    n = len(docs)
    df = Counter(w for d in docs for w in d)
    return {w: math.log(n / c) + 1.0 for w, c in df.items()}  # +1 keeps common words > 0


def cosine_tfidf(a: Counter, b: Counter, idf: dict[str, float]) -> float:
    wa = {w: c * idf.get(w, 1.0) for w, c in a.items()}
    wb = {w: c * idf.get(w, 1.0) for w, c in b.items()}
    return cosine_tf(Counter(wa), Counter(wb))


def jaccard(a: Counter, b: Counter) -> float:
    sa, sb = set(a), set(b)
    u = len(sa | sb)
    return len(sa & sb) / u if u else float("nan")


def sim_simple(a: Counter, b: Counter) -> float:
    """Bag-of-words approximation of the paper's 'simple' (edit-distance) measure:
    1 - (words added + words deleted) / (total words in both documents)."""
    added = sum((b - a).values())
    deleted = sum((a - b).values())
    total = sum(a.values()) + sum(b.values())
    return 1 - (added + deleted) / total if total else float("nan")


# --------------------------------------------------------------------------- #
# 3b. Build the similarity table: one row per (firm, filing) vs. last year
# --------------------------------------------------------------------------- #
def pair_with_prior(filings: pd.DataFrame, lo=300, hi=430) -> pd.DataFrame:
    """For every filing find the same-form filing filed 300-430 days earlier."""
    rows = []
    for form, g in filings.groupby("form"):
        g = g.sort_values("filing_date").reset_index(drop=True)
        for i, r in g.iterrows():
            gap = (r.filing_date - g.filing_date).dt.days
            cand = g[(gap >= lo) & (gap <= hi)]
            if len(cand):
                prev = cand.iloc[(gap[cand.index] - 365).abs().argmin()]
                rows.append({**r.to_dict(), "prev_accession": prev.accessionNumber,
                             "prev_doc": prev.primaryDocument, "prev_date": prev.filing_date})
    return pd.DataFrame(rows)


def build_similarity_table(tickers, forms=("10-K",), start_year=2005, end_year=2024,
                           verbose=True, workers=4) -> pd.DataFrame:
    """One row per (firm, filing) with its similarity to the filing a year earlier.
    Memory-safe for hundreds of firms: word counts live on disk, never all in RAM at once."""
    cik_map = ticker_to_cik()
    pairs = []
    for t in tickers:
        if t not in cik_map:
            print(f"  ! {t}: no CIK found, skipped")
            continue
        cik = cik_map[t]
        try:
            f = list_filings(cik, forms, start_year - 2, end_year)  # -2: need the prior year
            p = pair_with_prior(f)
        except Exception as e:  # network or parsing trouble for one firm should not kill the run
            print(f"  ! {t}: {e}")
            continue
        if p.empty:
            print(f"  ! {t}: no comparable filing pairs")
            continue
        p = p[p.filing_date.dt.year >= start_year]
        p["ticker"] = t
        pairs.append(p)
        if verbose:
            print(f"  {t}: {len(p)} filing pairs")
    if not pairs:
        raise RuntimeError("no filings found")
    pairs = pd.concat(pairs, ignore_index=True)

    # every distinct filing we need (one filing is the 'current' one in a pair and the 'prior' one in the next)
    docs = {}
    for r in pairs.itertuples():
        docs[(int(r.cik), r.accessionNumber)] = r.primaryDocument
        docs[(int(r.cik), r.prev_accession)] = r.prev_doc

    def words_of(key):
        try:
            return key, set(filing_bag(key[0], key[1], docs[key]))
        except Exception as e:  # one bad filing should not kill a multi-hour run
            return key, e

    # pass 1: download + tokenize every filing once (parallel); count in how many filings each word occurs
    df, failed = Counter(), set()
    with ThreadPoolExecutor(workers) as ex:
        for n_done, (key, res) in enumerate(ex.map(words_of, docs), 1):
            if isinstance(res, Exception):
                failed.add(key)
                print(f"  ! filing {key} failed: {res}")
            else:
                df.update(res)
            if verbose and n_done % 250 == 0:
                print(f"  processed {n_done}/{len(docs)} filings", flush=True)
    n_docs = len(docs) - len(failed)
    idf = {w: math.log(n_docs / c) + 1.0 for w, c in df.items()}  # same formula as idf_weights()

    # pass 2: the four similarity measures for each pair, reading the cached word counts back
    recs = []
    for r in pairs.itertuples():
        k1, k2 = (int(r.cik), r.accessionNumber), (int(r.cik), r.prev_accession)
        if k1 in failed or k2 in failed:
            continue
        cur, prev = filing_bag(*k1, docs[k1]), filing_bag(*k2, docs[k2])
        recs.append({"ticker": r.ticker, "form": r.form, "filing_date": r.filing_date,
                     "n_words": sum(cur.values()),
                     "cosine_tf": cosine_tf(cur, prev),
                     "cosine_tfidf": cosine_tfidf(cur, prev, idf),
                     "jaccard": jaccard(cur, prev),
                     "simple": sim_simple(cur, prev)})
    return pd.DataFrame(recs).dropna().sort_values(["filing_date", "ticker"]).reset_index(drop=True)


# --------------------------------------------------------------------------- #
# 4. Returns and factors
# --------------------------------------------------------------------------- #
def daily_adjclose(ticker: str, start="2002-01-01", end=None) -> pd.Series:
    path = CACHE / "prices" / f"{ticker}.csv"
    if path.exists():
        s = pd.read_csv(path, index_col=0, parse_dates=True).iloc[:, 0]
        return s
    path.parent.mkdir(parents=True, exist_ok=True)
    p1 = int(pd.Timestamp(start).timestamp())
    p2 = int(pd.Timestamp(end or pd.Timestamp.today()).timestamp())
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
           f"?period1={p1}&period2={p2}&interval=1d&events=div%2Csplit")
    res = _get(url, headers={"User-Agent": "Mozilla/5.0"}).json()["chart"]["result"][0]
    idx = pd.to_datetime(res["timestamp"], unit="s").normalize()
    s = pd.Series(res["indicators"]["adjclose"][0]["adjclose"], index=idx, name=ticker).dropna()
    s = s[~s.index.duplicated()]
    s.to_csv(path)
    return s


def monthly_returns(tickers) -> pd.DataFrame:
    """Month x ticker table of total returns (from dividend-adjusted closes)."""
    cols = {}
    for t in tickers:
        for attempt in range(3):  # Yahoo sometimes fails once (DNS, rate limit): retry
            try:
                m = daily_adjclose(t).resample("ME").last()
                cols[t] = m.pct_change()
                break
            except Exception as e:
                if attempt == 2:
                    print(f"  ! prices for {t}: {e}")
                else:
                    time.sleep(3)
    df = pd.DataFrame(cols)
    df.index = df.index.to_period("M")
    return df


def _french_csv(name: str) -> pd.DataFrame:
    url = f"https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/{name}"
    path = CACHE / name
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(_get(url, headers={"User-Agent": "Mozilla/5.0"}).content)
    with zipfile.ZipFile(path) as z:
        raw = z.read(z.namelist()[0]).decode("latin-1").splitlines()
    rows, header = [], None
    for line in raw:
        parts = [x.strip() for x in line.split(",")]
        if re.fullmatch(r"\d{6}", parts[0]):  # monthly rows look like 202401
            rows.append(parts)
        elif rows:  # first non-monthly line after data = end of monthly block
            break
        elif len(parts) > 1 and parts[0] == "":
            header = parts[1:]
    df = pd.DataFrame(rows).set_index(0)
    df.columns = header[: df.shape[1]]
    df.index = pd.PeriodIndex(pd.to_datetime(df.index, format="%Y%m"), freq="M")
    return df.astype(float) / 100  # percent -> decimal


def french_factors() -> pd.DataFrame:
    ff3 = _french_csv("F-F_Research_Data_Factors_CSV.zip")
    mom = _french_csv("F-F_Momentum_Factor_CSV.zip")
    mom.columns = ["MOM"]
    return ff3.join(mom, how="inner")


# --------------------------------------------------------------------------- #
# 5. Portfolios
# --------------------------------------------------------------------------- #
def form_portfolios(sims: pd.DataFrame, rets: pd.DataFrame, col="cosine_tfidf",
                    n_groups=5, hold=3, skip=0, min_stocks=None) -> pd.DataFrame:
    """Calendar-time portfolios.
    A filing made in month m is held in months m+1+skip ... m+skip+hold.
    In each month the active filings are ranked on `col` and cut into n_groups;
    group 1 = biggest changers (lowest similarity), group n = non-changers.
    Equal-weighted. 'LS' = long non-changers, short changers."""
    s = sims.copy()
    s["fm"] = s.filing_date.dt.to_period("M")
    min_stocks = min_stocks or n_groups * 2
    out = {}
    for t in rets.index:
        win = s[(s.fm >= t - skip - hold) & (s.fm <= t - 1 - skip)]
        win = win.sort_values("filing_date").drop_duplicates("ticker", keep="last")
        win = win[win.ticker.isin(rets.columns)]  # drop firms whose prices failed to download
        win = win[rets.loc[t, win.ticker.values].notna().values]
        if len(win) < min_stocks:
            continue
        win = win.assign(g=pd.qcut(win[col].rank(method="first"), n_groups, labels=False) + 1)
        r = win.groupby("g").apply(lambda d: rets.loc[t, d.ticker].mean(), include_groups=False)
        out[t] = r
    port = pd.DataFrame(out).T
    port.columns = [f"Q{int(c)}" for c in port.columns]
    port["LS"] = port[f"Q{n_groups}"] - port["Q1"]
    return port


def ols(y: pd.Series, X: pd.DataFrame):
    """OLS with intercept. Returns (coefs, tstats) as Series."""
    d = pd.concat([y, X], axis=1).dropna()
    Y = d.iloc[:, 0].values
    A = np.column_stack([np.ones(len(d)), d.iloc[:, 1:].values])
    beta, *_ = np.linalg.lstsq(A, Y, rcond=None)
    resid = Y - A @ beta
    dof = len(Y) - A.shape[1]
    cov = (resid @ resid / dof) * np.linalg.inv(A.T @ A)
    names = ["alpha"] + list(X.columns)
    return pd.Series(beta, names), pd.Series(beta / np.sqrt(np.diag(cov)), names)


def ols_cluster(df: pd.DataFrame, ycol: str, xcols: list[str], cluster_cols: list[str]):
    """OLS with intercept and CLUSTER-ROBUST standard errors.
    Filings of the same firm (or the same month) are not independent, so classical standard errors
    are too small. Pass one cluster column (e.g. ['ticker']) or two for two-way clustering
    (e.g. ['ticker', 'month'], Cameron-Gelbach-Miller). Returns (coefs, std_errs, tstats) as Series."""
    d = df[[ycol, *xcols, *cluster_cols]].dropna()
    Y = d[ycol].to_numpy(float)
    A = np.column_stack([np.ones(len(d)), d[list(xcols)].to_numpy(float)])
    n, k = A.shape
    beta, *_ = np.linalg.lstsq(A, Y, rcond=None)
    scores = A * (Y - A @ beta)[:, None]          # each row: x_i * residual_i
    bread = np.linalg.inv(A.T @ A)

    def cov(codes):
        S = pd.DataFrame(scores).groupby(np.asarray(codes)).sum().to_numpy()  # sum scores inside each cluster
        g = S.shape[0]
        return (g / (g - 1)) * ((n - 1) / (n - k)) * bread @ (S.T @ S) @ bread

    if len(cluster_cols) == 1:
        V = cov(d[cluster_cols[0]].to_numpy())
    elif len(cluster_cols) == 2:
        a, b = (d[c].astype(str).to_numpy() for c in cluster_cols)
        V = cov(a) + cov(b) - cov(np.char.add(np.char.add(a, "|"), b))
    else:
        raise ValueError("give one or two cluster columns")
    se = np.sqrt(np.where(np.diag(V) > 0, np.diag(V), np.nan))
    names = ["alpha"] + list(xcols)
    return pd.Series(beta, names), pd.Series(se, names), pd.Series(beta / se, names)


def ols_hac(y: pd.Series, X: pd.DataFrame, lags: int = 6):
    """OLS with intercept and Newey-West (HAC) standard errors for a monthly time series
    (month-to-month returns of overlapping portfolios are correlated). Returns (coefs, tstats)."""
    d = pd.concat([y, X], axis=1).dropna()
    Y = d.iloc[:, 0].to_numpy(float)
    A = np.column_stack([np.ones(len(d)), d.iloc[:, 1:].to_numpy(float)])
    n, k = A.shape
    beta, *_ = np.linalg.lstsq(A, Y, rcond=None)
    u = A * (Y - A @ beta)[:, None]
    M = u.T @ u
    for l in range(1, lags + 1):
        G = u[l:].T @ u[:-l]
        M += (1 - l / (lags + 1)) * (G + G.T)
    bread = np.linalg.inv(A.T @ A)
    V = (n / (n - k)) * bread @ M @ bread
    names = ["alpha"] + list(X.columns)
    return pd.Series(beta, names), pd.Series(beta / np.sqrt(np.diag(V)), names)


# 200 large, long-lived US companies (today's names -> survivorship bias, see README).
# Tickers with no EDGAR CIK or filings are skipped and reported by build_similarity_table.
UNIVERSE_200 = (
    "AAPL MSFT AMZN GOOGL META NVDA JNJ JPM V MA PG UNH HD XOM CVX KO PEP WMT COST MRK "
    "PFE ABBV LLY TMO ABT DHR BMY AMGN GILD MDT SYK ISRG ZTS CI ELV CVS MCK CAH BDX BSX "
    "DIS NFLX CMCSA T VZ TMUS CHTR NKE SBUX MCD YUM LOW TGT TJX ROST DG KR SYY GIS KHC "
    "MDLZ CL KMB CLX HSY MO PM STZ ADM GE HON MMM CAT DE BA LMT RTX NOC GD UPS FDX UNP "
    "CSX NSC DAL LUV EMR ETN ITW PH CMI PCAR WM ORCL IBM INTC CSCO QCOM TXN AVGO AMD ADBE "
    "CRM INTU ACN ADP PAYX FIS MU AMAT LRCX ADI HPQ BAC WFC C GS MS AXP USB PNC TFC SCHW "
    "BLK SPGI MCO CME ICE AIG MET PRU ALL TRV CB PGR AFL BK STT COF MMC AON COP SLB EOG "
    "OXY PSX VLO MPC HAL KMI WMB NEE DUK SO D AEP EXC SRE XEL ED PEG WEC LIN APD SHW ECL "
    "DD DOW NEM FCX NUE PPG AMT PLD CCI SPG PSA O GM F BKNG MAR EBAY HCA BIIB VRTX REGN "
    "LHX CTAS GWW ORLY AZO EL MNST DHI LEN WBA WDC STX KLAC"
).split()


# ~45 US insurers (life, P&C, brokers, reinsurers, title). Some may lack filings and are skipped.
UNIVERSE_INSURANCE = (
    "AIG MET PRU ALL TRV CB PGR AFL AON AJG BRO WRB CINF L HIG LNC GL UNM PFG AIZ ERIE RNR EG "
    "ACGL MKL CNA AFG ORI THG KMPR RLI SIGI PRI EQH VOYA FNF FAF WTM AXS GNW BHF AMSF HMN KNSL SKWD"
).split()


# ~110 US tech names (large and small, winners and laggards) for the wider tech check. Missing ones are skipped.
UNIVERSE_TECH = (
    "AAPL MSFT GOOGL META NVDA ORCL IBM CSCO INTC AMD QCOM TXN AVGO ADBE CRM INTU ACN ADI AMAT LRCX KLAC MU "
    "HPQ WDC STX ADP PAYX FIS AKAM ANET ANSS APH CDNS CDW CTSH DELL EPAM FFIV FTNT GLW GDDY HPE JNPR KEYS MCHP "
    "MPWR MSI NTAP NOW PANW PTC SNPS SWKS TER TYL VRSN WDAY ZBRA TRMB TDY JKHY CRUS CGNX MANH ENTG LSCC MKSI "
    "OLED POWI SLAB SMCI SYNA TTWO EA ADSK FICO BR CACI LDOS DXC XRX NCR PBI CVLT NTGR PRGS QRVO CIEN VIAV "
    "FSLR ENPH ON NXPI IPGP COHR FORM AMKR DIOD VECO ACLS PLXS SANM JBL FLEX TTMI BHE OSIS NSIT CNXN SAIC"
).split()


# --------------------------------------------------------------------------- #
# 6. Run everything
# --------------------------------------------------------------------------- #
def report(port: pd.DataFrame, factors: pd.DataFrame, outdir: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    n = len(port)
    print(f"\nMonths in backtest: {n}  ({port.index.min()} to {port.index.max()})")
    q = port.drop(columns="LS")
    print("\nAverage monthly return by group (1 = changers ... last = non-changers):")
    print((q.mean() * 100).round(3).to_string())
    ls = port["LS"]
    t = ls.mean() / (ls.std() / np.sqrt(n))
    print(f"\nLong-short mean: {ls.mean()*100:.3f}%/month  (t = {t:.2f}),"
          f"  annualised ~{((1+ls.mean())**12-1)*100:.1f}%")
    # Excess returns for the quintiles, raw for self-financing LS
    for label, y, X in [
        ("CAPM  ", ls, factors[["Mkt-RF"]]),
        ("FF3   ", ls, factors[["Mkt-RF", "SMB", "HML"]]),
        ("FF3+MOM", ls, factors[["Mkt-RF", "SMB", "HML", "MOM"]]),
    ]:
        b, tt = ols(y, X)
        print(f"{label} alpha: {b['alpha']*100:.3f}%/month (t = {tt['alpha']:.2f})")

    outdir.mkdir(exist_ok=True)
    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    (q.mean() * 100).plot.bar(ax=ax[0], color="#4a6fa5")
    ax[0].set_title("Mean monthly return by similarity group")
    ax[0].set_ylabel("%")
    ((1 + ls).cumprod()).plot(ax=ax[1], color="#c0392b")
    ax[1].set_title("Growth of $1: long non-changers, short changers")
    fig.tight_layout()
    fig.savefig(outdir / "lazy_prices.png", dpi=130)
    print(f"\nSaved chart to {outdir / 'lazy_prices.png'}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tickers", nargs="+", default=DEFAULT_TICKERS)
    ap.add_argument("--forms", nargs="+", default=["10-K"], help="10-K and/or 10-Q")
    ap.add_argument("--start", type=int, default=2005)
    ap.add_argument("--end", type=int, default=2024)
    ap.add_argument("--measure", default="cosine_tfidf",
                    choices=["cosine_tf", "cosine_tfidf", "jaccard", "simple"])
    ap.add_argument("--groups", type=int, default=5)
    ap.add_argument("--hold", type=int, default=3)
    ap.add_argument("--skip", type=int, default=0)
    ap.add_argument("--out", default=str(HERE / "output"))
    a = ap.parse_args()

    out = Path(a.out)
    out.mkdir(exist_ok=True)
    print("1) Building similarity table from EDGAR ...")
    sims = build_similarity_table(a.tickers, tuple(a.forms), a.start, a.end)
    sims.to_csv(out / "similarity.csv", index=False)
    print(f"   {len(sims)} filing pairs saved to {out / 'similarity.csv'}")
    print("2) Downloading prices and factors ...")
    rets = monthly_returns(sorted(sims.ticker.unique()))
    fac = french_factors()
    print("3) Forming portfolios ...")
    port = form_portfolios(sims, rets, a.measure, a.groups, a.hold, a.skip)
    port.to_csv(out / "portfolios.csv")
    report(port, fac, out)


if __name__ == "__main__":
    main()
