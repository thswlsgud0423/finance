"""Tests + charts for lazy_prices.py.

Run (PowerShell):
    $env:SEC_USER_AGENT = "you@example.com"
    python lazy_prices_test.py             # offline checks + live run on 30 stocks, charts pop up
    python lazy_prices_test.py --no-show   # same, but only save the PNGs (no windows)
    python lazy_prices_test.py --offline   # offline checks only (no network)

Charts are always saved to ./output/test_*.png
"""
import sys
from pathlib import Path

import matplotlib
if "--no-show" in sys.argv:
    matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from collections import Counter

import lazy_prices as lp

TICKERS = [
    "AAPL", "MSFT", "PG", "JNJ", "KO", "WMT", "PFE", "INTC", "CSCO", "JPM",
    "AMZN", "GOOGL", "META", "HD", "MRK", "PEP", "ORCL", "IBM", "BA", "CAT",
    "MMM", "GE", "MCD", "NKE", "DIS", "VZ", "T", "UNH", "CVX", "ABT",
]  # XOM left out: its current CIK has no filings on EDGAR
MEASURES = ["cosine_tf", "cosine_tfidf", "jaccard", "simple"]
OUT = Path(__file__).parent / "output"
N_GROUPS = 3


def check(ok, msg):
    print(("PASS  " if ok else "FAIL  ") + msg)
    return ok


def offline_tests():
    ok = True
    t = lp.tokenize("The firm sells widgets and 12% of the gadgets, in 2024.")
    ok &= check(t == ["firm", "sells", "widgets", "gadgets"], f"tokenize drops stopwords/numbers -> {t}")
    t2 = lp.tokenize("The firm and the rest", drop_stopwords=False)
    ok &= check("the" in t2 and "and" in t2, "drop_stopwords=False keeps them")

    a, b = Counter("firm sells widgets widgets".split()), Counter("firm sells gadgets".split())
    for name, f in [("cosine_tf", lp.cosine_tf), ("jaccard", lp.jaccard), ("simple", lp.sim_simple)]:
        ok &= check(abs(f(a, a) - 1) < 1e-9, f"{name}: identical docs -> 1")
        ok &= check(0 <= f(a, b) < 1, f"{name}: different docs in [0, 1) -> {f(a, b):.3f}")
    ok &= check(abs(lp.jaccard(a, b) - 0.5) < 1e-9, "jaccard(a, b) = 2 shared / 4 total = 0.5")
    return ok


# --------------------------------------------------------------------------- #
# Charts
# --------------------------------------------------------------------------- #
def save(fig, name, caption=""):
    OUT.mkdir(exist_ok=True)
    if caption:
        fig.text(0.5, -0.04, caption, ha="center", va="top", fontsize=10, style="italic", wrap=True)
    path = OUT / name
    fig.savefig(path, dpi=130, bbox_inches="tight")
    print(f"  saved {path}")


def chart_similarity(sims):
    """Who changes their filings most, and when."""
    fig, ax = plt.subplots(1, 2, figsize=(14, 5))
    avg = sims.groupby("ticker")["cosine_tfidf"].mean().sort_values()
    ax[0].barh(avg.index, avg.values, color="#3b6ea5")
    ax[0].set_xlim(max(0, avg.min() - 0.03), 1)
    ax[0].set_title("Average similarity to last year's 10-K\n(shorter bar = changes more)")
    ax[0].set_xlabel("cosine tf-idf similarity")

    by_year = sims.groupby(sims.filing_date.dt.year)[MEASURES].mean()
    by_year.plot(ax=ax[1], marker="o")
    ax[1].set_title("Average similarity by filing year (all 30 firms)")
    ax[1].set_ylabel("similarity (1 = identical)")
    ax[1].grid(alpha=.3)
    fig.tight_layout()
    save(fig, "test_1_similarity.png",
         "READ IT: left = which firms rewrite their 10-K most (short bar). Right = similarity is near 1 almost every year: "
         "filings are mostly copy-paste, so the rare big drop is the signal.")


def chart_heatmap(sims):
    """Ticker x year grid: dark = big change."""
    sims = sims.assign(year=sims.filing_date.dt.year)
    grid = sims.pivot_table(index="ticker", columns="year", values="cosine_tfidf", aggfunc="last")
    fig, ax = plt.subplots(figsize=(12, 8))
    im = ax.imshow(grid.values, aspect="auto", cmap="RdYlGn", vmin=max(0.6, np.nanmin(grid.values)), vmax=1)
    ax.set_xticks(range(len(grid.columns)), grid.columns, rotation=45)
    ax.set_yticks(range(len(grid.index)), grid.index)
    ax.set_title("Filing similarity by firm and year (red = rewritten a lot, green = copy-paste)")
    fig.colorbar(im, ax=ax, label="cosine tf-idf similarity")
    fig.tight_layout()
    save(fig, "test_2_heatmap.png",
         "READ IT: each square is one firm's 10-K vs. its prior year. Red/orange squares = heavy rewrite (the 'changers' "
         "the paper says underperform). Mostly green = business as usual.")


def chart_measures(sims):
    """Do the 4 measures agree?"""
    fig, ax = plt.subplots(1, 2, figsize=(13, 5))
    ax[0].scatter(sims.cosine_tfidf, sims.jaccard, s=18, alpha=.6)
    ax[0].set_xlabel("cosine tf-idf"); ax[0].set_ylabel("jaccard")
    ax[0].set_title("Two measures of the same thing")
    ax[0].grid(alpha=.3)
    ax[1].hist(sims.cosine_tfidf, bins=25, color="#3b6ea5")
    ax[1].set_title("How similar are 10-Ks to last year's? (tf-idf)")
    ax[1].set_xlabel("similarity"); ax[1].set_ylabel("# filings")
    fig.tight_layout()
    save(fig, "test_3_measures.png",
         "READ IT: points hugging a rising line = the two measures agree, so the result doesn't depend on which one we pick. "
         "The histogram shows most filings are >0.95 similar; the left tail is the changers.")


def chart_portfolio(port, alpha, t):
    """What the strategy did."""
    groups = [c for c in port.columns if c.startswith("Q")]
    fig, ax = plt.subplots(1, 3, figsize=(17, 5))
    (port[groups].mean() * 100).plot.bar(ax=ax[0], color=["#c0392b", "#95a5a6", "#27ae60"][:len(groups)])
    ax[0].set_title(f"Mean monthly return (%) by group\nQ1 = changers, Q{N_GROUPS} = non-changers")
    ax[0].tick_params(axis="x", rotation=0)
    (1 + port[groups]).cumprod().plot(ax=ax[1])
    ax[1].set_title("Growth of $1 per group")
    ax[1].grid(alpha=.3)
    (1 + port["LS"]).cumprod().plot(ax=ax[2], color="black")
    ax[2].axhline(1, color="gray", lw=.8)
    ax[2].set_title(f"Long non-changers / short changers\nalpha {alpha * 100:.2f}%/month (t={t:.2f})")
    ax[2].grid(alpha=.3)
    fig.tight_layout()
    save(fig, "test_4_portfolio.png",
         "READ IT: the paper's claim is Q1 (changers) earns LESS than Q3 (non-changers), i.e. the black line rises. "
         "Alpha = return left after removing market/size/value/momentum; |t| < 2 means it could be luck.")


def interpret(sims, port, alpha, t):
    """Plain-English summary of what the numbers mean."""
    avg = sims.groupby("ticker")["cosine_tfidf"].mean().sort_values()
    groups = [c for c in port.columns if c.startswith("Q")]
    q1, qn = port["Q1"].mean() * 100, port[groups[-1]].mean() * 100
    print("\n" + "=" * 70 + "\nINTERPRETATION\n" + "=" * 70)
    print(f"1. Filings barely change: {(sims.cosine_tfidf > 0.95).mean():.0%} of 10-Ks are >95% similar to last year's.")
    print(f"   So a big change is rare and stands out.")
    print(f"2. Most-rewriting firms: {', '.join(avg.index[:3])}.  Most copy-paste: {', '.join(avg.index[-3:])}.")
    print(f"3. Strategy: changers (Q1) earned {q1:.2f}%/month, non-changers ({groups[-1]}) {qn:.2f}%/month.")
    print(f"   Long non-changers / short changers: {port['LS'].mean() * 100:.2f}%/month, alpha {alpha * 100:.2f}%/month (t = {t:.2f}).")
    if abs(t) >= 2:
        verdict = "statistically significant" + (" and in the direction the paper predicts." if alpha > 0 else ", but in the OPPOSITE direction to the paper.")
    else:
        verdict = "NOT statistically significant (|t| < 2): indistinguishable from luck."
    print(f"   -> {verdict}")
    print("4. Don't over-read it: the paper uses thousands of stocks; we use ~30 survivors, which is far too few")
    print("   (and today's big companies are survivors, a bias). Use this to check the code works, not to test the theory.")


def show_diff(sims):
    """Print some sentences that are NEW in the filing that changed the most."""
    r = sims.sort_values("cosine_tfidf").iloc[0]
    print(f"\nWhat changed? {r.ticker} 10-K filed {r.filing_date.date()} (similarity {r.cosine_tfidf:.3f})")
    cik = lp.ticker_to_cik()[r.ticker]
    f = lp.list_filings(cik, ("10-K",), r.filing_date.year - 3, r.filing_date.year)
    p = lp.pair_with_prior(f)
    row = p[p.filing_date == r.filing_date].iloc[0]
    cur = lp.html_to_text(lp.download_filing(cik, row.accessionNumber, row.primaryDocument))
    prev = lp.html_to_text(lp.download_filing(cik, row.prev_accession, row.prev_doc))
    split = lambda s: [x.strip() for x in s.split(". ") if len(x.strip()) >= 40]
    old = set(split(prev))
    new = [s for s in split(cur) if s not in old]
    print(f"  {len(new)} sentences are new out of {len(split(cur))}. A few of them:")
    for s in new[:6]:
        print("   -", s[:220])
    cw, pw = Counter(lp.tokenize(cur)), Counter(lp.tokenize(prev))
    print("  Words used much more than last year:", ", ".join(w for w, _ in (cw - pw).most_common(12)))
    print("  Words that nearly vanished:        ", ", ".join(w for w, _ in (pw - cw).most_common(12)))


# --------------------------------------------------------------------------- #
def live_test():
    if not lp.SEC_UA:
        ua = input("The SEC requires a contact email in every request. Enter yours: ").strip()
        if not ua:
            print("SKIP  live test: no email given")
            return False
        lp.SEC_UA = ua
    print(f"\nBuilding similarity table for {len(TICKERS)} stocks (first run downloads filings, be patient)...")
    sims = lp.build_similarity_table(TICKERS, ("10-K",), 2012, 2024, verbose=False)
    got = sorted(sims.ticker.unique())
    missing = sorted(set(TICKERS) - set(got))
    ok = check(len(sims) >= 100, f"got {len(sims)} filing pairs from {len(got)} stocks")
    check(not missing, f"missing tickers: {missing or 'none'}")  # informational, not fatal
    ok &= check(sims[MEASURES].apply(lambda c: c.between(0, 1)).all().all(), "all similarities are in [0, 1]")
    ok &= check(sims.cosine_tfidf.mean() > 0.5, f"mean tf-idf similarity {sims.cosine_tfidf.mean():.3f} (10-Ks mostly repeat)")

    print("\nBiggest changers:")
    print(sims.sort_values("cosine_tfidf").head(8)[["ticker", "filing_date", "cosine_tfidf", "jaccard"]].to_string(index=False))

    print("\nDrawing charts...")
    chart_similarity(sims)
    chart_heatmap(sims)
    chart_measures(sims)

    print(f"\nPortfolio test ({N_GROUPS} groups, hold 12 months)...")
    rets = lp.monthly_returns(got)
    fac = lp.french_factors()
    port = lp.form_portfolios(sims, rets, "cosine_tfidf", n_groups=N_GROUPS, hold=12, skip=0, min_stocks=9)
    ok &= check(len(port) > 12, f"{len(port)} months of long-short returns")
    d = port[["LS"]].join(fac[["Mkt-RF", "SMB", "HML", "MOM"]]).dropna()
    beta, t = lp.ols(d["LS"], d[["Mkt-RF", "SMB", "HML", "MOM"]])
    print(f"LS mean {port['LS'].mean() * 100:.2f}%/month, alpha {beta['alpha'] * 100:.2f}% (t={t['alpha']:.2f})")
    chart_portfolio(port, beta["alpha"], t["alpha"])
    interpret(sims, port, beta["alpha"], t["alpha"])

    try:
        show_diff(sims)
    except Exception as e:  # the text diff is a bonus, never fail the test over it
        print(f"  (could not show text diff: {e})")
    return ok


if __name__ == "__main__":
    ok = offline_tests()
    if "--offline" not in sys.argv:
        ok &= live_test()
        if "--no-show" not in sys.argv:
            print("\nShowing charts (close the windows to finish)...")
            plt.show()
    print("\nALL PASSED" if ok else "\nSOME CHECKS FAILED / SKIPPED")
    sys.exit(0 if ok else 1)
