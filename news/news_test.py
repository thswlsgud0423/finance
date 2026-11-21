"""Checks for the news backbone. Run from the repo root:  python -m news.news_test

Right now it only checks that the skeleton is in place. As each step gets built, add a real check here
(for example: a tiny made-up price series where we know the abnormal return by hand)."""
import sys

import numpy as np
import pandas as pd

import news.news as nw

STEPS = ["fetch_news", "score_negativity", "build_events", "event_returns", "summarize"]


def skeleton_tests() -> bool:
    ok = True
    for name in STEPS:
        found = callable(getattr(nw, name, None))
        print(("PASS" if found else "FAIL"), f" step exists: {name}")
        ok &= found
    return ok


def fetch_tests() -> bool:
    ok = True

    def check(cond, msg):
        nonlocal ok
        print(("PASS" if cond else "FAIL"), " " + msg)
        ok &= bool(cond)

    # 1700000000 = 2023-11-14 22:13:20 UTC = 17:13:20 in New York = AFTER the 4pm close
    items = [{"datetime": 1700000000, "headline": " Apple wins big ", "source": "x", "url": "u"},
             {"datetime": 1700000100, "headline": "", "source": "x", "url": "u"}]
    d = nw._parse_finnhub(items, "AAPL")
    check(list(d.columns) == ["ticker", "published", "headline", "source", "url"], "parse: columns")
    check(len(d) == 1, "parse: empty headline dropped")
    check(d.headline.iloc[0] == "Apple wins big", "parse: headline trimmed")
    check(d.published.iloc[0].hour == 17, "parse: unix time -> New York time (17:13, after the close)")
    check(nw._parse_finnhub([], "AAPL").empty, "parse: empty answer gives an empty table")

    def exercise(n, title, run):
        """Run one exercise's checks; if it is not written yet, say TODO instead of crashing."""
        print(f"--- exercise {n}: {title}")
        try:
            run()
        except (NotImplementedError, NameError):      # NameError = a ___ blank is still there
            print(f"TODO  exercise {n} is not finished yet (fill in the ___ blanks, see its docstring in news/news.py)")

    # ---- exercise 3: splitting a range that hits the 250 cap
    # a fake Finnhub that, like the real one, returns only the 250 NEWEST of 400 headlines (one per hour) in the range
    day0 = pd.Timestamp("2025-01-01")
    allnews = [{"datetime": int((day0 + pd.Timedelta(hours=h)).timestamp()), "headline": f"h{h}"} for h in range(400)]

    def fake_call(ticker, d0, d1, key):
        inside = [x for x in allnews if d0 <= pd.Timestamp(x["datetime"], unit="s").normalize() <= d1]
        return sorted(inside, key=lambda x: -x["datetime"])[:250]

    def splitting():
        real, nw._call = nw._call, fake_call
        try:
            # 17 days wide: halving gives odd gaps, and 1-day gaps appear on the way down (this once looped forever)
            got = nw._news_between("X", day0, day0 + pd.Timedelta(days=17), "k")
        finally:
            nw._call = real
        check(len({x["headline"] for x in got}) == 400, "splitting: all 400 headlines recovered, none cut off by the 250 cap")
        check(len(got) == 400, "splitting: no headline counted twice")

    # ---- company names (already written)
    sec = {"0": {"ticker": "AAPL", "title": "Apple Inc."}, "1": {"ticker": "CSCO", "title": "CISCO SYSTEMS, INC."},
           "2": {"ticker": "AMD", "title": "ADVANCED MICRO DEVICES INC"}}
    names = nw.company_names(sec)
    check(names["AAPL"] == ["apple"], "names: 'Apple Inc.' -> ['apple']")
    check("cisco" in names["CSCO"], "names: first word accepted ('cisco' for 'Cisco Systems')")
    check("advanced" not in names["AMD"], "names: generic first word 'advanced' is not used")

    # ---- exercise 1: is the headline about the company?
    def about():
        m = nw.mentions_company
        check(m("Apple unveils new iPhone", "AAPL", names) is True, "about: name in headline -> True")
        check(m("Dow falls 400 points as banks report", "AAPL", names) is False, "about: market chatter -> False")
        check(m("AAPL shares rise ahead of launch", "AAPL", names) is True, "about: uppercase ticker -> True")
        check(m("Stock C rallies", "C", {"C": ["citigroup"]}) is False, "about: 1-letter ticker is NOT matched")
        check(m("Pineapple prices rise", "AAPL", names) is False, "about (stretch): 'pineapple' is not 'apple'")

    # ---- exercise 2: does the headline only report a price move?
    def move():
        r = nw.reports_price_move
        check(r("Apple stock jumps 5% after earnings") is True, "move: 'stock jumps 5%' -> True")
        check(r("Shares surged on the news") is True, "move: move word alone -> True")
        check(r("Apple stock falls 3%") is True, "move: % plus 'stock' -> True")
        check(r("Apple's home segment is down 14% since 2022") is False, "move: % without price talk -> False")
        check(r("Cisco beats estimates") is False, "move: plain news -> False")
        check(r("Surgery robot maker launches new device") is False, "move (bonus): 'surgery' is not 'surge'")

    # ---- both together
    def tagged():
        rows = [("AAPL", "Apple unveils new iPhone"), ("AAPL", "Hyperliquid won perpetuals after $5M of options"),
                ("AAPL", "Apple stock jumps 5% after earnings"), ("CSCO", "Cisco beats estimates"),
                ("AMD", "AMD launches new chip"), ("AAPL", "Analyst raises Apple price target")]
        t = nw.tag_headlines(pd.DataFrame(rows, columns=["ticker", "headline"]), names)
        check(list(t.about_company) == [True, False, True, True, True, True], "tag: about_company on 6 headlines")
        check(list(t.quotes_move) == [False, False, True, False, False, False], "tag: quotes_move on 6 headlines")

    exercise(1, "mentions_company", about)
    exercise(2, "reports_price_move", move)
    exercise(3, "_news_between (recursion)", splitting)
    exercise("1+2", "tag_headlines uses both", tagged)
    return ok


def analysis_tests() -> bool:
    """Steps 2-5 (Tetlock-style): negativity score, event day, events table, market-model returns, regression."""
    ok = True

    def check(cond, msg):
        nonlocal ok
        print(("PASS" if cond else "FAIL"), " " + msg)
        ok &= bool(cond)

    # ---- step 2: share of negative words
    check(abs(nw.negativity("Apple faces lawsuit and fraud probe") - 2 / 6) < 1e-9, "negativity: 2 negative words of 6 -> 0.333")
    check(nw.negativity("Apple wins big award") == 0, "negativity: no negative words -> 0")
    check(nw.negativity("") == 0, "negativity: empty headline -> 0 (no crash)")
    check(list(nw.score_negativity(["fraud", "great news"])) == [1.0, 0.0], "score_negativity: one number per headline")

    # ---- step 3: which trading day can react?  (Thu 2025-01-02, Fri 01-03, Mon 01-06; no trading on the weekend)
    days = pd.DatetimeIndex(["2025-01-02", "2025-01-03", "2025-01-06"])
    ts = lambda s: pd.Timestamp(s, tz=nw.NY)
    check(nw.event_day(ts("2025-01-02 10:00"), days) == pd.Timestamp("2025-01-02"), "event_day: Thursday 10am -> Thursday")
    check(nw.event_day(ts("2025-01-02 17:00"), days) == pd.Timestamp("2025-01-03"), "event_day: Thursday 5pm (after close) -> Friday")
    check(nw.event_day(ts("2025-01-03 17:00"), days) == pd.Timestamp("2025-01-06"), "event_day: Friday 5pm -> Monday (weekend skipped)")
    check(nw.event_day(ts("2025-01-04 11:00"), days) == pd.Timestamp("2025-01-06"), "event_day: Saturday -> Monday")
    check(pd.isna(nw.event_day(ts("2025-01-06 17:00"), days)), "event_day: after our last trading day -> NaT")

    news = pd.DataFrame({
        "ticker": ["AAPL"] * 4,
        "published": [ts("2025-01-02 10:00"), ts("2025-01-02 11:00"), ts("2025-01-02 12:00"), ts("2025-01-02 13:00")],
        "headline": ["Apple faces lawsuit and fraud probe", "Apple wins big award", "Market chatter", "Apple stock jumps 5%"],
        "about_company": [True, True, False, True], "quotes_move": [False, False, False, True]})
    ev = nw.build_events(news, days)
    check(len(ev) == 1 and ev.n_headlines.iloc[0] == 2, "build_events: chatter and price-move headlines dropped, 2 kept")
    check(abs(ev.negativity.iloc[0] - (2 / 6 + 0) / 2) < 1e-9, "build_events: negativity = average of the day's headlines")

    news2 = news.copy()
    news2["headline"] = ["Apple faces lawsuit and fraud probe", "Apple reports record quarterly results", "x", "y"]
    check(len(nw.build_events(news2, days)) == 0, "build_events: a day with an earnings headline is dropped")
    check(len(nw.build_events(news2, days, drop_earnings=False)) == 1, "build_events: ...unless drop_earnings=False")

    # ---- step 4: market model on made-up prices. Stock = 1.5 x market exactly, plus a +5% shock on the event day.
    rng = np.random.default_rng(0)
    dates = pd.bdate_range("2023-01-02", periods=400)
    m = rng.normal(0, 0.01, 400)
    s = 1.5 * m
    s[300] += 0.05                                           # the "news" move, on day index 300
    prices = {"SPY": pd.Series(100 * np.cumprod(1 + m), dates), "X": pd.Series(100 * np.cumprod(1 + s), dates)}
    events = pd.DataFrame({"ticker": ["X"], "event_date": [dates[300]], "n_headlines": [1], "negativity": [0.2]})
    r = nw.event_returns(events, prices=prices)
    check(len(r) == 1, "event_returns: one event in, one row out")
    check(abs(r.ar_0.iloc[0] - 0.05) < 1e-6, "event_returns: day-0 abnormal return = the 5% shock (beta removed)")
    check(abs(r.ar_20.iloc[0] - 0.05) < 1e-6, "event_returns: later days add nothing more")
    check(abs(r.ar_before.iloc[0]) < 1e-6, "event_returns: nothing moved before the event")
    late = pd.DataFrame({"ticker": ["X"], "event_date": [dates[395]], "n_headlines": [1], "negativity": [0.2]})
    check(nw.event_returns(late, prices=prices).empty, "event_returns: event too close to the end of the data is skipped")

    # ---- step 5: planted effect: more negativity -> lower day-0 return. The regression should find it.
    n = 300
    d = pd.DataFrame({"ticker": rng.choice(list("ABCDEFGHIJ"), n), "event_date": dates[:n],
                      "negativity": rng.choice([0, 0, 0, 0.1, 0.2], n)})
    d["ar_before"] = rng.normal(0, 0.01, n)
    d["n_headlines"] = rng.integers(1, 30, n)
    d["ar_0"] = -0.05 * d.negativity + rng.normal(0, 0.002, n)
    for k in (1, 5, 20):
        d[f"ar_{k}"] = rng.normal(0, 0.01, n)
    t = nw.summarize(d)
    check(len(t) == 4, "summarize: one row per window (0, 1, 5, 20)")
    check(t.coef_negativity.iloc[0] < 0 and t.t_negativity.iloc[0] < -2, "summarize: finds the planted negative effect on day 0")
    check(t["gap_%"].iloc[0] < 0, "summarize: events with negative words did worse than events without")
    return ok


if __name__ == "__main__":
    ok = skeleton_tests() & fetch_tests() & analysis_tests()
    print("\nExercise 3 (_news_between) is still yours to write if it says TODO above.")
    sys.exit(0 if ok else 1)
