"""Tests + one summary dashboard for lazy_prices.py.

Universe: 200 large US firms, 10-K AND 10-Q filings, quintiles, standard errors clustered by firm.

Run:
    python lazy_prices_test.py             # checks + full 200-stock run (first run: hours, then cached), dashboard pops up
    python lazy_prices_test.py --small     # same pipeline on only 20 stocks (quick sanity run)
    python lazy_prices_test.py --insurance # insurance companies only (~45 insurers)
    python lazy_prices_test.py --industries --from 2008   # "$1 invested" chart: Tech vs Insurance & banks
    (--from YEAR starts the sample earlier; earlier years need more downloads)
    python lazy_prices_test.py --no-show   # only save the dashboard (output/test_summary.png)
    python lazy_prices_test.py --offline   # offline checks only (no network)

Set SEC_USER_AGENT to your email first, or the script will ask for it.
"""
import sys
from collections import Counter
from pathlib import Path

import matplotlib
if "--no-show" in sys.argv:
    matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import lazy_prices.lazy_prices as lp

INS = "--insurance" in sys.argv
TAG = "_insurance" if INS else ""          # output file suffix, so runs don't overwrite each other
TICKERS = (lp.UNIVERSE_INSURANCE if INS else lp.UNIVERSE_200[:20] if "--small" in sys.argv else lp.UNIVERSE_200)
FORMS = ("10-K", "10-Q")
START = int(sys.argv[sys.argv.index("--from") + 1]) if "--from" in sys.argv else 2016   # e.g. --from 2008
END = 2024
FWD_MONTHS = 3        # return measured over the 3 months after a filing (the paper's holding period)
N_GROUPS = 5          # quintiles
MEASURES = ["cosine_tf", "cosine_tfidf", "jaccard", "simple"]
OUT = Path(__file__).parent / "output"


def check(ok, msg):
    print(("PASS  " if ok else "FAIL  ") + msg)
    return ok


# --------------------------------------------------------------------------- #
# Offline checks
# --------------------------------------------------------------------------- #
def offline_tests():
    ok = True
    t = lp.tokenize("The firm sells widgets and 12% of the gadgets, in 2024.")
    ok &= check(t == ["firm", "sells", "widgets", "gadgets"], f"tokenize drops stopwords/numbers -> {t}")
    ok &= check("the" in lp.tokenize("the firm", drop_stopwords=False), "drop_stopwords=False keeps them")
    a, b = Counter("firm sells widgets widgets".split()), Counter("firm sells gadgets".split())
    for name, f in [("cosine_tf", lp.cosine_tf), ("jaccard", lp.jaccard), ("simple", lp.sim_simple)]:
        ok &= check(abs(f(a, a) - 1) < 1e-9, f"{name}: identical docs -> 1")
        ok &= check(0 <= f(a, b) < 1, f"{name}: different docs in [0, 1)")

    # clustered standard errors
    rng = np.random.default_rng(0)
    n = 300
    d = pd.DataFrame({"x": rng.normal(size=n)})
    d["y"] = 0.5 * d.x + rng.normal(size=n)
    d["id"] = range(n)
    b1, se1, _ = lp.ols_cluster(d, "y", ["x"], ["id"])
    A = np.column_stack([np.ones(n), d.x]); e = d.y - A @ b1.to_numpy()
    bread = np.linalg.inv(A.T @ A)
    hc1 = np.sqrt(np.diag(n / (n - 2) * bread @ (A.T * e.to_numpy() ** 2) @ A @ bread))
    ok &= check(np.allclose(se1.to_numpy(), hc1), "cluster SE with one obs per cluster == textbook HC1")
    _, th = lp.ols_hac(d["y"], d[["x"]], lags=0)
    ok &= check(np.allclose(th.to_numpy(), (b1 / se1).to_numpy()), "Newey-West with 0 lags == HC1")

    g = np.repeat(np.arange(40), 25)                                 # 40 firms x 25 filings
    d2 = pd.DataFrame({"firm": g, "x": rng.normal(size=40)[g]})      # a firm-level regressor...
    d2["y"] = rng.normal(size=40)[g] + 0.3 * rng.normal(size=1000)   # ...and a firm-level shock shared by all its filings
    _, se_c, _ = lp.ols_cluster(d2, "y", ["x"], ["firm"])
    _, t_naive = lp.ols(d2["y"], d2[["x"]])
    se_naive = abs(lp.ols(d2["y"], d2[["x"]])[0]["x"] / t_naive["x"])
    ok &= check(se_c["x"] > 1.5 * se_naive, f"correlated firms: clustered SE {se_c['x']:.3f} >> naive SE {se_naive:.3f}")
    # quarterly sort: the lowest-score third must be the 'changers'
    qc, qq = run_groups(np.array([3, 1, 2, 6, 5, 4.0]), [(np.arange(6), np.array([.1, .2, .3, .4, .5, .6]))])
    ok &= check(abs(qc[0] - .25) < 1e-9 and abs(qq[0] - .45) < 1e-9, "run_groups: lowest scores -> changers, highest -> quiet")
    return ok


# --------------------------------------------------------------------------- #
# Analysis
# --------------------------------------------------------------------------- #
def add_forward_returns(sims, rets, months=FWD_MONTHS):
    """For every filing: how much it changed, and the stock's return over the next `months` months,
    both raw and relative to the average stock in our sample over the same months."""
    s = sims.copy()
    s["change"] = (1 - s["cosine_tfidf"]) * 100          # % of the text that is "different"
    s["is10q"] = (s.form == "10-Q").astype(float)
    s["month"] = s.filing_date.dt.to_period("M").astype(str)
    s["quint"] = s.groupby("form")["cosine_tfidf"].transform(
        lambda x: pd.qcut(x.rank(method="first"), N_GROUPS, labels=False) + 1)   # 1 = biggest changers, within form
    idx = set(rets.index)
    fwd, mkt = [], []
    for t, m in zip(s.ticker, s.filing_date.dt.to_period("M")):
        win = [m + k for k in range(1, months + 1)]
        if t not in rets.columns or not all(w in idx for w in win):
            fwd.append(np.nan); mkt.append(np.nan); continue
        w = rets.loc[win]
        fwd.append((1 + w[t]).prod() - 1 if w[t].notna().all() else np.nan)
        mkt.append((1 + w.mean(axis=1)).prod() - 1)       # equal-weight average of our stocks
    s["fwd_ret"] = np.array(fwd) * 100
    s["avg_ret"] = np.array(mkt) * 100
    s["excess"] = s.fwd_ret - s.avg_ret
    return s.dropna(subset=["fwd_ret"]).reset_index(drop=True)


def company_table(d):
    return d.groupby("ticker").agg(avg_change=("change", "mean"), avg_return=("fwd_ret", "mean"),
                                   avg_excess=("excess", "mean"), n=("change", "size")).sort_values("avg_change", ascending=False)


def analyse(d, rets, fac, sims):
    """All the statistics, with firm-clustered standard errors."""
    r = {}
    xs = ["change", "is10q"]
    _, t_naive = lp.ols(d["excess"], d[xs])
    b, se1, t1 = lp.ols_cluster(d, "excess", xs, ["ticker"])
    _, _, t2 = lp.ols_cluster(d, "excess", xs, ["ticker", "month"])
    r["slope"], r["se_firm"] = b["change"], se1["change"]
    r["t_naive"], r["t_firm"], r["t_two"] = t_naive["change"], t1["change"], t2["change"]
    r["r2"] = np.corrcoef(d["change"], d["excess"])[0, 1] ** 2

    q = []
    for g in range(1, N_GROUPS + 1):
        sub = d[d.quint == g]
        bb, ss, _ = lp.ols_cluster(sub, "excess", [], ["ticker"])
        q.append({"q": g, "excess": bb["alpha"], "se": ss["alpha"], "ret": sub.fwd_ret.mean(),
                  "change": sub.change.mean(), "n": len(sub)})
    r["quint"] = pd.DataFrame(q).set_index("q")
    sub = d[d.quint.isin([1, N_GROUPS])].assign(is_top=lambda x: (x.quint == N_GROUPS).astype(float))
    bb, ss, tt = lp.ols_cluster(sub, "excess", ["is_top"], ["ticker"])
    r["spread"], r["spread_se"], r["spread_t"] = bb["is_top"], ss["is_top"], tt["is_top"]

    s2 = sims.assign(rank_sim=sims.groupby("form")["cosine_tfidf"].rank(pct=True))   # rank within form
    port = lp.form_portfolios(s2, rets, "rank_sim", n_groups=N_GROUPS, hold=FWD_MONTHS, skip=0,
                              min_stocks=max(N_GROUPS * 2, int(0.5 * sims.ticker.nunique())))
    x = port[["LS"]].join(fac[["Mkt-RF", "SMB", "HML", "MOM"]]).dropna()
    pb, pt = lp.ols_hac(x["LS"], x[["Mkt-RF", "SMB", "HML", "MOM"]], lags=6)
    r["port"], r["ls_mean"], r["alpha"], r["alpha_t"] = port, port["LS"].mean() * 100, pb["alpha"] * 100, pt["alpha"]
    return r


HORIZONS = [3, 6, 12, 24, 36]


def horizon_scan(sims, rets):
    """Do changers lag more the longer you wait? For each horizon h: average cumulative return of
    changers (Q1) and non-changers (Q5) over the h months after the filing, and the gap between them."""
    rows = []
    for h in HORIZONS:
        dh = add_forward_returns(sims, rets, h)
        sub = dh[dh.quint.isin([1, N_GROUPS])].assign(is_top=lambda x: (x.quint == N_GROUPS).astype(float))
        b, se, t = lp.ols_cluster(sub, "excess", ["is_top"], ["ticker"])
        rows.append({"h": h, "gap": b["is_top"], "se": se["is_top"], "t": t["is_top"], "n": len(sub),
                     "q1": dh[dh.quint == 1].fwd_ret.mean(), "q5": dh[dh.quint == N_GROUPS].fwd_ret.mean()})
    return pd.DataFrame(rows).set_index("h")


# --------------------------------------------------------------------------- #
# The one dashboard
# --------------------------------------------------------------------------- #
def dashboard(d, tab, r, hz):
    q = r["quint"]
    fig = plt.figure(figsize=(17.5, 11))
    gs = fig.add_gridspec(2, 2, hspace=0.33, wspace=0.2)
    fig.suptitle(f"{'INSURERS ONLY - ' if INS else ''}Do firms that rewrite their filings earn lower returns afterwards?   "
                 f"({d.ticker.nunique()} firms, {len(d):,} filings, 10-K + 10-Q)", fontsize=15, fontweight="bold")

    # 1. change vs. return (binned means: 20 equal-size bins), regression line
    ax = fig.add_subplot(gs[0, 0])
    bins = pd.qcut(d.change.rank(method="first"), 20, labels=False)
    bm = d.groupby(bins).agg(x=("change", "mean"), y=("excess", "mean"))
    ax.scatter(d.change, d.excess, s=8, alpha=.2, color="#7f8c8d", label="each filing")
    ax.scatter(bm.x, bm.y, s=70, color="#3b6ea5", edgecolor="white", zorder=3, label="average of each 5% of filings")
    ax.set_xlim(-0.3, d.change.quantile(.99) * 1.05)
    ax.set_ylim(d.excess.quantile(.01) * 1.05, d.excess.quantile(.99) * 1.05)
    xs = np.linspace(0, d.change.quantile(.99), 50)
    ax.plot(xs, d.excess.mean() - r["slope"] * d.change.mean() + r["slope"] * xs, color="#c0392b", lw=2.5, label="regression line")
    ax.axhline(0, color="gray", lw=.8)
    ax.set_xlabel("How much the filing changed vs last year (%)")
    ax.set_ylabel(f"Next {FWD_MONTHS}-month return minus average stock (pp)")
    ax.set_title(f"Change vs. later return: every filing (grey) and 20-bin averages (blue)\n"
                 f"correlation r = {np.corrcoef(d.change, d.excess)[0, 1]:+.3f}, slope {r['slope']:+.3f} pp per 1% change, "
                 f"t = {r['t_firm']:.2f} (firm-clustered)", fontsize=11)
    ax.legend(loc="upper right"); ax.grid(alpha=.3)

    # 2. quintiles with 95% confidence intervals (clustered by firm)
    ax = fig.add_subplot(gs[0, 1])
    colors = ["#c0392b", "#e08e79", "#95a5a6", "#7fc08f", "#27ae60"]
    ax.bar(q.index, q.excess, yerr=1.96 * q.se, capsize=6, color=colors)
    ax.axhline(0, color="black", lw=.8)
    ax.set_xticks(q.index, [f"Q{i}\n{'changers' if i == 1 else 'non-changers' if i == N_GROUPS else ''}\nchange {c:.1f}%"
                            for i, c in zip(q.index, q.change)])
    ax.set_ylabel(f"Next {FWD_MONTHS}-month return vs average stock (pp)")
    ax.set_title(f"Quintiles (sorted within 10-K / 10-Q), bars = 95% confidence interval\n"
                 f"non-changers minus changers: {r['spread']:+.2f} pp (t = {r['spread_t']:.2f}, clustered by firm)")
    ax.grid(axis="y", alpha=.3)

    # 3. does the gap build up over the following years?
    ax = fig.add_subplot(gs[1, 0])
    xs = np.arange(len(hz))
    ax.bar(xs, hz.gap, yerr=1.96 * hz.se, capsize=6, color=["#27ae60" if v > 0 else "#c0392b" for v in hz.gap])
    ax.axhline(0, color="black", lw=.8)
    ax.set_xticks(xs, [f"{h} mo\nQ1 {row.q1:.0f}%\nQ5 {row.q5:.0f}%" for h, row in hz.iterrows()])
    ax.set_xlabel("months after the filing  (Q1 / Q5 = cumulative return of changers / non-changers)")
    ax.set_ylabel("Q5 minus Q1 return (pp)")
    ax.set_title("Do changers fall behind over time? Gap by horizon\n"
                 "green = non-changers better (paper), red = changers better; whiskers 95% CI", fontsize=11)
    ax.grid(axis="y", alpha=.3)

    # 4. text summary
    ax = fig.add_subplot(gs[1, 1]); ax.axis("off")
    # three tests; +1 = significant (|t| >= 2) in the paper's direction, -1 = significant the other way
    votes = [(-r["slope"], r["t_firm"]), (r["spread"], r["spread_t"]), (r["alpha"], r["alpha_t"])]
    votes = [int(np.sign(v)) if abs(t) >= 2 else 0 for v, t in votes]
    if all(v == 1 for v in votes):
        verdict = "SUPPORTS the paper: more change -> lower later returns (all 3 tests)."
    elif 1 in votes and -1 in votes:
        verdict = "MIXED: the three tests disagree."
    elif 1 in votes:
        verdict = f"WEAK SUPPORT: {votes.count(1)} of 3 tests significant in the paper's direction."
    elif -1 in votes:
        verdict = f"OPPOSITE to the paper: {votes.count(-1)} of 3 tests significant the other way."
    else:
        verdict = "NOT SUPPORTED here: no test is significant (|t| < 2)."
    top, bot = tab.head(3), tab.tail(3)
    lines = [
        "SUMMARY",
        f"* {len(d):,} filings ({int(d.is10q.sum()):,} 10-Q, {int((1 - d.is10q).sum()):,} 10-K), {d.ticker.nunique()} firms, {START}-{END}.",
        f"* Average filing changed {d.change.mean():.1f}%; average {FWD_MONTHS}-month return afterwards {d.fwd_ret.mean():.1f}%.",
        "",
        "REGRESSION: later excess return on change (controls for 10-Q)",
        f"  slope {r['slope']:+.3f} pp per 1% change",
        f"  t-stat: naive {r['t_naive']:.2f} | by firm {r['t_firm']:.2f} | by firm+month {r['t_two']:.2f}",
        f"  monthly long-short portfolio: alpha {r['alpha']:+.2f}%/month (Newey-West t = {r['alpha_t']:.2f})",
        "",
        "QUINTILES (avg return vs avg stock, pp, +/- 95% CI)",
        *[f"  Q{i}: {row.excess:+5.2f} +/- {1.96 * row.se:.2f}   (avg change {row.change:.1f}%, n={int(row.n):,})" for i, row in q.iterrows()],
        f"  Q5 - Q1 = {r['spread']:+.2f} pp, t = {r['spread_t']:.2f}",
        "",
        "GAP BY HORIZON (non-changers minus changers, pp [t])",
        "  " + "   ".join(f"{h}m {row.gap:+.1f} [{row.t:.1f}]" for h, row in hz.iloc[:3].iterrows()),
        "  " + "   ".join(f"{h}m {row.gap:+.1f} [{row.t:.1f}]" for h, row in hz.iloc[3:].iterrows()),
        "",
        f"Most-changing firms: {', '.join(top.index)}.  Least: {', '.join(bot.index)}.",
        "",
        "VERDICT (slope, Q5-Q1 spread, portfolio alpha): " + verdict,
        f"Caveat: today's survivors only (bias), equal-weight, {d.ticker.nunique()} big firms.",
    ]
    ax.text(0, 1, "\n".join(lines), va="top", ha="left", fontsize=9.8, family="monospace",
            bbox=dict(boxstyle="round", facecolor="#f4f6f8", edgecolor="#c8d0d8"))
    OUT.mkdir(exist_ok=True)
    fig.savefig(OUT / f"test_summary{TAG}.png", dpi=130, bbox_inches="tight")
    print(f"  saved {OUT / f'test_summary{TAG}.png'}")
    return verdict


# --------------------------------------------------------------------------- #
def attach_sector(d):
    ciks = lp.ticker_to_cik()
    sec = {t: lp.sector_of(lp.sic_of(ciks[t])[0], t) for t in d.ticker.unique()}
    return d.assign(sector=d.ticker.map(sec))


def industry_analysis(d, sims, rets):
    """(1) Which sectors rewrite their filings most?  (2) Does 'changers earn less' hold once a filing's
    change is measured against its own industry's / firm's normal level of change?"""
    d = attach_sector(d)
    rows = []
    for s, g in d.groupby("sector"):
        b, se, _ = lp.ols_cluster(g, "change", [], ["ticker"])
        rows.append({"sector": s, "firms": g.ticker.nunique(), "filings": len(g), "mean": b["alpha"], "ci": 1.96 * se["alpha"],
                     "median": g.change.median(), "p90": g.change.quantile(.9), "big": (g.change > 10).mean() * 100})
    tab = pd.DataFrame(rows).set_index("sector").sort_values("mean", ascending=False)
    tab.round(2).to_csv(OUT / "test_sectors.csv")
    print("\nHow much do sectors change their filings? (change in %, vs. the same form a year earlier)")
    print(tab.drop(columns="ci").round(1).rename(columns={"big": "% filings >10% change"}).to_string())

    sub = d[d.sector.isin(["Tech", "Insurance"])].assign(is_tech=lambda x: (x.sector == "Tech").astype(float))
    b, se, t = lp.ols_cluster(sub, "change", ["is_tech", "is10q"], ["ticker"])
    tech_gap, tech_t = b["is_tech"], t["is_tech"]
    print(f"\nTech vs Insurance: tech changes {tech_gap:+.2f} pp more per filing (t = {tech_t:.2f}, clustered by firm)")

    res = {}
    for h in (3, 12):
        dh = attach_sector(add_forward_returns(sims, rets, h))
        dh["chg_ind"] = dh.change - dh.groupby(["sector", "form"]).change.transform("mean")   # vs industry norm
        dh["chg_firm"] = dh.change - dh.groupby(["ticker", "form"]).change.transform("mean")  # vs the firm's own norm
        for name, col in [("raw change", "change"), ("vs industry norm", "chg_ind"), ("vs firm's own norm", "chg_firm")]:
            bb, _, tt = lp.ols_cluster(dh, "excess", [col, "is10q"], ["ticker"])
            res[(name, h)] = (bb[col], tt[col])
    print("\nSlope of later excess return on change (pp per 1 pp more change), [t]:")
    for name in ["raw change", "vs industry norm", "vs firm's own norm"]:
        print(f"  {name:20s} 3 months {res[(name, 3)][0]:+.3f} [{res[(name, 3)][1]:.2f}]   "
              f"12 months {res[(name, 12)][0]:+.3f} [{res[(name, 12)][1]:.2f}]")

    fig, (ax, tx) = plt.subplots(1, 2, figsize=(17, 7.5), gridspec_kw={"width_ratios": [1.1, 1]})
    fig.suptitle("Do some industries rewrite their filings more than others?", fontsize=15, fontweight="bold")
    tt_ = tab.iloc[::-1]
    ax.barh(tt_.index, tt_["mean"], xerr=tt_["ci"], capsize=4, color="#3b6ea5", label="average change (95% CI)")
    ax.scatter(tt_.p90, tt_.index, marker="D", color="#c0392b", zorder=3, label="90th percentile (the big rewrites)")
    ax.set_xlabel("Change vs. last year's filing (%)")
    ax.set_title("Average change per filing, by sector")
    ax.legend(loc="lower right"); ax.grid(axis="x", alpha=.3)

    tx.axis("off")
    lines = ["SECTOR             firms  mean  median  p90   % >10%"]
    lines += [f"{s[:18]:18s} {int(r.firms):3d}  {r['mean']:5.1f}  {r['median']:5.1f}  {r.p90:5.1f}  {r.big:5.1f}" for s, r in tab.iterrows()]
    lines += ["", f"TECH vs INSURANCE: tech changes {tech_gap:+.1f} pp more per filing",
              f"  (t = {tech_t:.1f}, clustered by firm, controls for 10-Q)", "",
              "DOES 'CHANGERS EARN LESS' SURVIVE? slope [t]", "  (later excess return per 1 pp more change)"]
    for name in ["raw change", "vs industry norm", "vs firm's own norm"]:
        lines.append(f"  {name:19s} 3m {res[(name, 3)][0]:+.3f} [{res[(name, 3)][1]:5.2f}]  12m {res[(name, 12)][0]:+.3f} [{res[(name, 12)][1]:5.2f}]")
    tx.text(0, 1, "\n".join(lines), va="top", ha="left", fontsize=10, family="monospace",
            bbox=dict(boxstyle="round", facecolor="#f4f6f8", edgecolor="#c8d0d8"))
    fig.tight_layout()
    fig.savefig(OUT / "test_industry.png", dpi=130, bbox_inches="tight")
    print(f"  saved {OUT / 'test_industry.png'}")
    return tab, tech_gap, tech_t, res


def live_test():
    if not lp.SEC_UA:
        ua = input("The SEC requires a contact email in every request. Enter yours: ").strip()
        if not ua:
            print("SKIP  live test: no email given")
            return False
        lp.SEC_UA = ua
    print(f"\nBuilding similarity table: {len(TICKERS)} stocks, forms {FORMS}, {START}-{END}.")
    print("First run downloads thousands of filings (hours); everything is cached, so reruns take minutes.\n", flush=True)
    sims = lp.build_similarity_table(TICKERS, FORMS, START, END, verbose=True)
    OUT.mkdir(exist_ok=True)
    sims.to_csv(OUT / f"test_similarities{TAG}.csv", index=False)
    got = sorted(sims.ticker.unique())
    ok = check(len(sims) >= 15 * len(TICKERS) * 0.7, f"got {len(sims):,} filing pairs from {len(got)} stocks")
    check(not set(TICKERS) - set(got), f"missing tickers: {sorted(set(TICKERS) - set(got)) or 'none'}")
    ok &= check(sims[MEASURES].apply(lambda c: c.between(0, 1)).all().all(), "all similarities are in [0, 1]")
    ok &= check(sims.cosine_tfidf.mean() > 0.5, f"mean tf-idf similarity {sims.cosine_tfidf.mean():.3f}")

    print("\nDownloading prices and factors...", flush=True)
    rets = lp.monthly_returns(got)
    fac = lp.french_factors()
    d = add_forward_returns(sims, rets)
    ok &= check(len(d) > 100, f"{len(d):,} filings have a full {FWD_MONTHS}-month return after them")

    r = analyse(d, rets, fac, sims)
    tab = company_table(d)
    tab.round(2).to_csv(OUT / f"test_companies{TAG}.csv")
    print("\nMost-changing firms (avg change per filing -> avg later return):")
    print(tab.head(8).round(2).to_string())
    print("\nLeast-changing firms:")
    print(tab.tail(8).round(2).to_string())
    print(f"\n(full table for all {len(tab)} firms: output/test_companies.csv)")
    print("\nHorizon scan (filings with a full h-month window only)...")
    hz = horizon_scan(sims, rets)
    print(hz.round(2).to_string())
    print("\nDrawing the dashboard...")
    print("VERDICT:", dashboard(d, tab, r, hz))
    if not INS:   # the industry comparison needs several sectors
        industry_analysis(d, sims, rets)
    return ok


# --------------------------------------------------------------------------- #
# "$1 invested" comparison for two industries
# A filing is a "changer" if it changed much MORE THAN USUAL FOR THAT COMPANY (judged on its own past only).
# Every stock gets a fresh decision after each filing: held for 3 months, then re-sorted at its next filing.
# --------------------------------------------------------------------------- #
N_SHUFFLES = 500
MIN_PAST = 3          # a company needs 3 earlier filings of the same form before we can say "unusual for it"


def industry_universes():
    ciks = lp.ticker_to_cik()
    sector = {t: lp.sector_of(lp.sic_of(ciks[t])[0], t) for t in lp.UNIVERSE_200 if t in ciks}
    tech = sorted(t for t, s in sector.items() if s == "Tech")
    fin = sorted(set(lp.UNIVERSE_INSURANCE) | {t for t, s in sector.items() if s == "Banks & finance"})
    return {"Tech": tech, "Insurance & banks": fin}


def add_own_history_score(sims):
    """score = -(change / the company's average change in its earlier filings of the same form).
    Uses only earlier filings, so there is no peeking at the future. Lowest score = most unusual rewrite."""
    f = sims.sort_values(["ticker", "form", "filing_date"]).copy()
    f["change"] = (1 - f["cosine_tfidf"]) * 100
    g = f.groupby(["ticker", "form"])["change"]
    f["past_mean"] = g.transform(lambda s: s.expanding().mean().shift(1))
    f["n_past"] = g.cumcount()
    f = f[(f.n_past >= MIN_PAST) & (f.past_mean > 0)].copy()
    f["usual_x"] = f["change"] / f["past_mean"]          # 2.0 = changed twice as much as usual
    f["score"] = -f["usual_x"]
    return f.reset_index(drop=True)


def active_sets(f, rets, hold=3, min_stocks=6, skip=0):
    """For each month: the filings whose stock is 'in play' = its latest filing was released 1..hold months ago.
    (Which stocks are in play never depends on the scores, so we compute it once.)"""
    fm = (f.filing_date.dt.year * 12 + f.filing_date.dt.month).to_numpy()
    months, act = [], []
    for per in rets.index:
        m = per.year * 12 + per.month
        sub = f.iloc[np.where((fm >= m - skip - hold) & (fm <= m - 1 - skip))[0]]
        if sub.empty:
            continue
        sub = sub.sort_values("filing_date").drop_duplicates("ticker", keep="last")
        sub = sub[sub.ticker.isin(rets.columns)]
        r = rets.loc[per, sub.ticker.values].to_numpy(float)
        ok = ~np.isnan(r)
        if ok.sum() < min_stocks:
            continue
        months.append(per)
        act.append((sub.index.to_numpy()[ok], r[ok]))
    return months, act


def run_groups(score, act, n=3):
    """Each month split the in-play stocks into n groups by score. Returns monthly average return of the
    changers (lowest-score third) and of the quiet ones (highest-score third)."""
    changers, quiet = [], []
    for idx, r in act:
        order = np.argsort(score[idx], kind="stable")
        parts = np.array_split(order, n)
        changers.append(r[parts[0]].mean())
        quiet.append(r[parts[-1]].mean())
    return np.array(changers), np.array(quiet)


def growth(monthly):
    return np.concatenate([[1.0], np.cumprod(1 + monthly)])


def per_year(final, months):
    return (final ** (12 / months) - 1) * 100


def industries_test():
    if not lp.SEC_UA:
        ua = input("The SEC requires a contact email in every request. Enter yours: ").strip()
        if not ua:
            print("SKIP: no email given")
            return False
        lp.SEC_UA = ua
    groups = industry_universes()
    tickers = sorted(set().union(*groups.values()))
    print(f"\nTech: {len(groups['Tech'])} firms, Insurance & banks: {len(groups['Insurance & banks'])} firms, {START}-{END}.")
    print("Downloading filings that are not cached yet (can take an hour or more the first time)...\n", flush=True)
    sims = lp.build_similarity_table(tickers, FORMS, START, END, verbose=True)
    print("\nDownloading prices...", flush=True)
    rets = lp.monthly_returns(sorted(sims.ticker.unique()))

    results, rng = {}, np.random.default_rng(0)
    for name, tick in groups.items():
        f = add_own_history_score(sims[sims.ticker.isin(tick)])
        months, act = active_sets(f, rets, hold=3, min_stocks=max(6, int(0.3 * len(tick))))
        score = f["score"].to_numpy()
        qc, qq = run_groups(score, act)
        ls = qq - qc                                                   # strategy A: long quiet, short changers
        keep = rets.loc[months, [t for t in tick if t in rets.columns]].mean(axis=1).to_numpy()
        paths = []                                                     # random sorting: 500 shuffled tries
        for _ in range(N_SHUFFLES):
            c, q = run_groups(rng.permutation(score), act)             # ONE shuffle decides both sides
            paths.append(growth(q - c))
        paths = np.array(paths)
        pidx = pd.PeriodIndex(months)
        x = pd.DatetimeIndex([pidx[0].start_time]).append(pidx.to_timestamp(how="end"))
        A = growth(ls)
        results[name] = dict(x=x, A=A, B=growth(-ls), quiet=growth(qq), changers=growth(qc), keep=growth(keep),
                             lo=np.percentile(paths, 5, axis=0), hi=np.percentile(paths, 95, axis=0),
                             pct=(paths[:, -1] < A[-1]).mean() * 100, n=len(months), firms=f.ticker.nunique(),
                             filings=len(f))
        r = results[name]
        print(f"\n{name}: {r['firms']} firms, {r['filings']:,} filings judged, {len(months)} months "
              f"({months[0]} to {months[-1]})")
        for label, key in [("A  long quiet / short changers", "A"), ("B  long changers / short quiet", "B"),
                           ("long quiet only", "quiet"), ("long changers only", "changers"), ("keep (industry average)", "keep")]:
            print(f"  {label:34s} $1 -> ${r[key][-1]:.2f}   {per_year(r[key][-1], len(months)):+.1f}%/year")
        print(f"  random sorting: strategy A beat {r['pct']:.0f}% of {N_SHUFFLES} shuffled tries")
    industry_figure(results)
    return True


def industry_figure(results):
    fig, axes = plt.subplots(2, 2, figsize=(16.5, 10.5))
    first = min(r["x"][0] for r in results.values()).year
    fig.suptitle(f"If you traded on 'who rewrote their reports more than usual', would you have made money?   "
                 f"({first}-{END})", fontsize=14.5, fontweight="bold")
    for col, (name, r) in enumerate(results.items()):
        x, n = r["x"], r["n"]
        ax = axes[0, col]
        ax.fill_between(x, r["lo"], r["hi"], color="#d5d8dc", label="where RANDOM sorting ends up (90% of 500 tries)")
        ax.plot(x, r["A"], color="#1a5276", lw=2.8, label="A: buy quiet companies, short rewriters")
        ax.plot(x, r["B"], color="#c0392b", lw=1.6, ls="--", label="B: the opposite bet (buy rewriters, short quiet)")
        ax.axhline(1, color="gray", lw=.8)
        ax.annotate(f"${r['A'][-1]:.2f}", (x[-1], r["A"][-1]), xytext=(6, 0), textcoords="offset points", va="center",
                    color="#1a5276", fontweight="bold")
        ax.annotate(f"${r['B'][-1]:.2f}", (x[-1], r["B"][-1]), xytext=(6, 0), textcoords="offset points", va="center",
                    color="#c0392b", fontweight="bold")
        ax.set_title(f"{name} ({r['firms']} companies): trading both sides, every quarter", fontsize=12)
        ax.set_ylabel("What $1 turns into" if col == 0 else "")
        ax.legend(loc="upper left", fontsize=9); ax.grid(alpha=.3); ax.margins(x=.07)
        ax.set_xlabel(f"A ended at ${r['A'][-1]:.2f} ({per_year(r['A'][-1], n):+.1f}% a year). Better than {r['pct']:.0f}% of random sorts "
                      f"(50% = no better than chance).", fontsize=10, loc="left")

        ax = axes[1, col]
        ax.plot(x, r["quiet"], color="#27ae60", lw=2.4, label=f"buy only quiet companies: {per_year(r['quiet'][-1], n):+.1f}%/yr")
        ax.plot(x, r["changers"], color="#c0392b", lw=2.4, label=f"buy only rewriters: {per_year(r['changers'][-1], n):+.1f}%/yr")
        ax.plot(x, r["keep"], color="#2c3e50", lw=2, ls=":", label=f"keep everything (industry average): {per_year(r['keep'][-1], n):+.1f}%/yr")
        for key, c in [("quiet", "#27ae60"), ("changers", "#c0392b"), ("keep", "#2c3e50")]:
            ax.annotate(f"${r[key][-1]:.2f}", (x[-1], r[key][-1]), xytext=(6, 0), textcoords="offset points", va="center", color=c,
                        fontweight="bold")
        ax.set_title(f"{name}: buying only, no shorting", fontsize=12)
        ax.set_ylabel("What $1 turns into" if col == 0 else "")
        ax.legend(loc="upper left", fontsize=9); ax.grid(alpha=.3); ax.margins(x=.07)
    fig.text(0.5, 0.005,
             "How to read: a 'rewriter' is a filing that changed much more than that company usually does (compared with its own earlier filings). "
             "After each filing the stock is bought/shorted for 3 months, then re-judged at its next filing, so no company is permanently a 'rewriter'.\n"
             "Equal amounts in every stock, no trading costs or shorting fees. Today's surviving companies only. Grey band = what random sorting would give.",
             ha="center", va="bottom", fontsize=9.5, style="italic")
    fig.tight_layout(rect=(0, 0.05, 1, 0.96))
    OUT.mkdir(exist_ok=True)
    fig.savefig(OUT / "test_two_industries.png", dpi=130, bbox_inches="tight")
    print(f"  saved {OUT / 'test_two_industries.png'}")


# --------------------------------------------------------------------------- #
# Robustness checks on the tech result (--robust)
# 1 wider universe, 2 two time halves, 3 growth/momentum factors, 4 drop the biggest winners
# --------------------------------------------------------------------------- #
def robust_row(label, f, rets, fac, tick, period=None, skip=0):
    months, act = active_sets(f, rets, hold=3, min_stocks=max(6, int(0.3 * f.ticker.nunique())), skip=skip)
    qc, qq = run_groups(f["score"].to_numpy(), act)
    keep_ok = [t for t in tick if t in rets.columns]
    keep = rets.loc[months, keep_ok].mean(axis=1).to_numpy()
    m = pd.Series(months)
    mask = np.ones(len(m), bool) if period is None else ((m.dt.year >= period[0]) & (m.dt.year <= period[1])).to_numpy()
    qc, qq, keep, mm = qc[mask], qq[mask], keep[mask], pd.PeriodIndex(m[mask])
    if len(mm) < 24:
        return None
    gap = pd.Series(qc - qq, index=mm)                       # rewriters minus quiet, per month
    X = fac.reindex(mm)[["Mkt-RF", "SMB", "HML", "MOM"]]
    beta, t = lp.ols_hac(gap, X)
    n = len(mm)
    return {"test": label, "firms": f.ticker.nunique(), "months": n,
            "rewriters_%yr": per_year(growth(qc)[-1], n), "quiet_%yr": per_year(growth(qq)[-1], n),
            "all_%yr": per_year(growth(keep)[-1], n),
            "gap_%yr": per_year(growth(qc)[-1], n) - per_year(growth(qq)[-1], n),
            "alpha_%mo": beta["alpha"] * 100, "alpha_t": t["alpha"], "MOM_t": t["MOM"]}


def robust_test():
    if not lp.SEC_UA:
        ua = input("The SEC requires a contact email in every request. Enter yours: ").strip()
        if not ua:
            print("SKIP: no email given")
            return False
        lp.SEC_UA = ua
    fin = "--fin" in sys.argv                     # --fin: same checks on Insurance & banks
    orig = industry_universes()["Insurance & banks" if fin else "Tech"]
    wide = sorted(orig if fin else set(orig) | set(lp.UNIVERSE_TECH))
    print(f"\nTech check: {len(orig)} original firms, {len(wide)} in the wider list, {START}-{END}.")
    print("Downloading filings that are not cached yet (the new firms take a while the first time)...\n", flush=True)
    sims = lp.build_similarity_table(wide, FORMS, START, END, verbose=False)
    print("Downloading prices and factors...", flush=True)
    rets = lp.monthly_returns(sorted(sims.ticker.unique()))
    fac = lp.french_factors()
    have = set(sims.ticker.unique())
    print(f"Wider list: {len(have)} firms had filings; {len(set(rets.columns))} had prices.\n")

    if "--horizon" in sys.argv:                  # when does the gap build up? delay entry by 0..15 months
        f = add_own_history_score(sims[sims.ticker.isin(wide)])
        rows = []
        for skip in range(0, 18, 3):
            r = robust_row(f"months {skip + 1}-{skip + 3} after the filing", f, rets, fac, wide, None, skip)
            if r:
                rows.append(r)
        df = pd.DataFrame(rows)
        pd.set_option("display.width", 250)
        print(df[["test", "firms", "months", "rewriters_%yr", "quiet_%yr", "gap_%yr", "alpha_%mo", "alpha_t"]].round(2).to_string(index=False))
        print(f"\ntotal gap over 18 months (six 3-month windows added) = about {df['gap_%yr'].sum() / 4:.1f}%")
        df.to_csv(OUT / ("horizon_fin.csv" if fin else "horizon_tech.csv"), index=False)
        return True

    total = (1 + rets.fillna(0)).prod()
    top5 = list(total.sort_values(ascending=False).index[:5])
    rows = []
    for name, tick, drop in [("Insurance & banks" if fin else "Original 28", orig, [])] + ([] if fin else [("Wider list", wide, [])]) + [
                            (f"{'Insurance & banks' if fin else 'Wider'}, without top-5 winners ({' '.join(top5)})", wide, top5)]:
        tick = [t for t in tick if t not in drop]
        f = add_own_history_score(sims[sims.ticker.isin(tick)])
        for label, per in [("all years", None), ("2009-2016", (2009, 2016)), ("2017-2025", (2017, 2025))]:
            r = robust_row(f"{name} | {label}", f, rets, fac, tick, per)
            if r:
                rows.append(r)
    df = pd.DataFrame(rows)
    pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 70)
    print(df.round(2).to_string(index=False))
    OUT.mkdir(exist_ok=True)
    df.to_csv(OUT / ("robust_fin" if fin else "robust_tech") + ".csv", index=False)
    print("\ngap_%yr = rewriters minus quiet, per year (paper says negative). alpha = same gap after removing "
          "market/size/value/momentum (|t| > 2 = reliable).")
    return True



if __name__ == "__main__":
    ok = offline_tests()
    if "--offline" not in sys.argv:
        ok &= robust_test() if "--robust" in sys.argv else industries_test() if "--industries" in sys.argv else live_test()
        if "--no-show" not in sys.argv:
            print("\nShowing the dashboard (close the window to finish)...")
            plt.show()
    print("\nALL PASSED" if ok else "\nSOME CHECKS FAILED / SKIPPED")
    sys.exit(0 if ok else 1)
