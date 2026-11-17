"""
Lazy Prices replication (Cohen, Malloy & Nguyen, NBER WP 25084, 2018).

Idea: firms that *change* the language of their 10-K/10-Q a lot relative to last
year's filing ("changers") underperform firms that barely change it
("non-changers"). Investors are "lazy" and do not read the changes.

Pipeline (each step is a function you also rebuild in the notebook):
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

Everything downloaded is cached in ./cache, so reruns are fast.
Dependencies: numpy, pandas, requests, matplotlib.
"""
from __future__ import annotations

import argparse
import html
import io
import json
import math
import os
import re
import time
import zipfile
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

import numpy as np
import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
CACHE = HERE / "cache"
SEC_UA = os.environ.get("SEC_USER_AGENT", "")  # you must set this, see docstring
SEC_PAUSE = 0.15  # SEC allows <= 10 requests/second; stay well below

DEFAULT_TICKERS = (
    "AAPL MSFT XOM JNJ JPM WMT PG KO PFE CVX INTC CSCO ORCL IBM MRK T VZ PEP "
    "HD MCD BA CAT GE MMM UNH ABT AMGN TXN HON LOW MDT BMY COP SLB DIS NKE "
    "F GM DE LMT UPS FDX CL KMB GIS SBUX TGT CVS WBA MO BAX EMR DD DOW HAL "
    "AXP USB WFC BAC C GS MS"
).split()


# --------------------------------------------------------------------------- #
# 1. EDGAR: tickers, filing lists, downloads
# --------------------------------------------------------------------------- #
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


def _cached_json(name: str, url: str):
    path = CACHE / name
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    path.parent.mkdir(parents=True, exist_ok=True)
    time.sleep(SEC_PAUSE)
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


def filing_url(cik: int, accession: str, doc: str) -> str:
    return f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-', '')}/{doc}"


def download_filing(cik: int, accession: str, doc: str) -> str:
    """Raw HTML/text of one filing (cached on disk)."""
    path = CACHE / "filings" / f"{cik}_{accession}.html"
    if path.exists():
        return path.read_text(encoding="utf-8", errors="ignore")
    path.parent.mkdir(parents=True, exist_ok=True)
    time.sleep(SEC_PAUSE)
    text = _get(filing_url(cik, accession, doc)).text
    path.write_text(text, encoding="utf-8")
    return text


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


def tokenize(text: str, drop_stopwords: bool = True) -> list[str]:
    """Lowercase alphabetic words only. Numbers and punctuation are dropped,
    so a changed revenue figure does not count as a language change.
    Common filler words (the, and, of ...) are removed unless drop_stopwords=False."""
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
    return cosine_tf(Counter(wa), Counter(wb))  # Counter just used as a dict here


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
                           verbose=True) -> pd.DataFrame:
    cik_map = ticker_to_cik()
    pairs, bags = [], {}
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

    def bag(cik, acc, doc):
        key = (cik, acc)
        if key not in bags:
            bags[key] = Counter(tokenize(html_to_text(download_filing(cik, acc, doc))))
        return bags[key]

    out, current_bags = [], []
    for i, r in pairs.iterrows():
        try:
            cur = bag(r.cik, r.accessionNumber, r.primaryDocument)
            prev = bag(r.cik, r.prev_accession, r.prev_doc)
        except Exception as e:
            print(f"  ! download failed {r.ticker} {r.accessionNumber}: {e}")
            continue
        out.append((i, cur, prev))
        if verbose and (len(out) % 25 == 0):
            print(f"  processed {len(out)}/{len(pairs)} filings")
    idf = idf_weights([c for _, c, _ in out] + [p for _, _, p in out])
    recs = []
    for i, cur, prev in out:
        r = pairs.loc[i]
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
        try:
            m = daily_adjclose(t).resample("ME").last()
            cols[t] = m.pct_change()
        except Exception as e:
            print(f"  ! prices for {t}: {e}")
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
