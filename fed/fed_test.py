"""Checks for the Fed project backbone. Run from the repo root:  python -m fed.fed_test
Step 1 (data) is tested against the real FRED / Yahoo downloads (cached after the first run)."""
import sys

import pandas as pd

import fed.fed as fd

STEPS = ["load_data", "load_surprises", "fomc_meetings", "policy_surprise", "build_dataset", "reaction_tests", "predict"]


def main() -> bool:
    ok = True

    def check(cond, msg):
        nonlocal ok
        print(("PASS" if cond else "FAIL"), " " + msg)
        ok &= bool(cond)

    for name in STEPS:
        check(callable(getattr(fd, name, None)), f"step exists: {name}")

    d = fd.load_data()
    check(set(d) >= {"target", "ffr", "y2", "y10", "vix", "cpi", "unrate", "gdp", "recession", "sp500"},
          "load_data: all series present")
    check(d["target"].index.min() <= pd.Timestamp("1994-02-01"), "target: starts in 1994")
    check(d["sp500"].index.min() <= pd.Timestamp("1994-02-01"), "sp500: starts in 1994")
    check(d["target"].index.is_monotonic_increasing and d["target"].index.is_unique, "target: one value per day, in order")
    check(d["target"].between(0, 10).all(), "target: values look like percent rates (0-10)")
    check(d["recession"].isin([0, 1]).all(), "recession: only 0 / 1")
    for k, v in d.items():
        print(f"      {k:10s} {v.index.min().date()} .. {v.index.max().date()}  n={len(v)}")

    s = fd.load_surprises()
    check(s.date.min() >= pd.Timestamp("1994-01-01"), "surprises: cut to 1994 onward")
    check(200 < len(s) < 320, f"surprises: a plausible number of FOMC announcements ({len(s)})")
    check(s.date.is_monotonic_increasing and s.date.is_unique, "surprises: one row per date, in order")
    check(abs(s.mps.mean()) < 0.01 and 0.03 < s.mps.std() < 0.1, "surprises: mps centred near 0, typical size 0.03-0.1 pp")
    check(s.unscheduled.dtype == bool and s.unscheduled.any(), "surprises: unscheduled meetings are flagged")
    check(s.date.isin(d["target"].index).mean() > 0.95, "surprises: announcement dates are days we have a target rate for")
    # ---- step 2: the actual decision, checked against dates everyone knows
    m = fd.fomc_meetings(d)
    chg = lambda day: float(m.loc[m.date == day, "change"].iloc[0])
    check(abs(chg("2008-12-16") + 0.75) < 1e-9, "meetings: 2008-12-16 cut the target from 1.00 to 0.25 (-0.75)")
    check(abs(chg("2022-03-16") - 0.25) < 1e-9, "meetings: 2022-03-16 first hike of the cycle (+0.25, takes effect next day)")
    check(abs(chg("2022-06-15") - 0.75) < 1e-9, "meetings: 2022-06-15 hiked 0.75")
    check(abs(chg("2020-03-15") + 1.0) < 1e-9, "meetings: Sunday 2020-03-15 emergency cut to 0-0.25 (-1.00)")
    check(abs(chg("2001-01-03") + 0.5) < 1e-9, "meetings: 2001-01-03 emergency cut (-0.50, same-day effect pre-2008)")
    check(set(m.decision) == {"hike", "cut", "hold"} and set(m.tone) == {"hawkish", "dovish", "inline"}, "meetings: labels present")
    check((m.decision.eq("hold") == m.change.eq(0)).all(), "meetings: 'hold' exactly when the target did not change")

    # ---- first test of RQ2 (real data): the surprise should matter more than the decision itself
    r = fd.surprise_regression(m).set_index(["spec", "variable"])
    print(r.round(3).to_string())
    check(r.loc[("2: surprise only", "mps"), "coef"] < 0 and r.loc[("2: surprise only", "mps"), "t"] < -2,
          "regression: hawkish surprise -> S&P 500 falls (t < -2)")

    # ---- step 4: macro data as it was KNOWN at each meeting, plus regimes
    ds = fd.build_dataset(m, d)
    row = ds[ds.date == "2022-06-15"].iloc[0]
    check(7.5 < row.inflation < 9.0, f"dataset: inflation known at 2022-06-15 is about 8% ({row.inflation:.1f})")
    check(3.0 < row.unemployment < 4.5, f"dataset: unemployment known at 2022-06-15 is about 3.6% ({row.unemployment:.1f})")
    check(bool(ds[ds.date == "2009-03-18"].recession.iloc[0]) and not bool(row.recession), "dataset: Mar 2009 is a recession, Jun 2022 is not")
    check(ds.vix.between(8, 90).all(), "dataset: VIX before each meeting looks right (8-90)")
    check(set(ds.regime) == {"recession", "expansion"}, "dataset: regime labels present")
    check(ds[["inflation", "unemployment"]].isna().sum().sum() == 0, "dataset: no missing macro values")

    # ---- RQ4: the surprise effect by regime
    rt = fd.reaction_tests(ds).set_index("subsample")
    print(rt.round(3).to_string())
    check((rt.coef_mps < 0).all(), "reaction_tests: hawkish surprise -> stocks fall in EVERY subsample")
    check(rt.loc["all announcements", "t"] < -2, "reaction_tests: all announcements significant (t < -2)")

    # ---- strategy: is the Fed easing or tightening? (known dates; state uses only the PREVIOUS day's information)
    for rule in ("last_move", "6m_change"):
        st = fd.rate_state(d["target"], rule)
        at = lambda day: int(st.asof(pd.Timestamp(day)))
        check(at("2005-06-01") == 1 and at("2022-06-01") == 1, f"state[{rule}]: 2005 and mid-2022 = tightening")
        check(at("2008-06-01") == -1 and at("2019-12-01") == -1, f"state[{rule}]: mid-2008 and end-2019 = easing")
    st = fd.rate_state(d["target"], "last_move")
    check(int(st.asof(pd.Timestamp("2022-03-16"))) == -1 and int(st.asof(pd.Timestamp("2022-03-18"))) == 1,
          "state: the 2022-03-17 hike changes the state only AFTER it happened (no look-ahead)")
    summ, reg = fd.cycle_strategy(d)
    check(summ.loc[0, "strategy"] == "buy and hold" and summ.loc[0, "time_in_stocks_%"] == 100, "cycle_strategy: benchmark row first")
    check(summ["time_in_stocks_%"].between(0, 100).all() and (summ["worst_drawdown_%"] < 0).all(), "cycle_strategy: sensible exposure and drawdowns")
    print(summ.round(2).to_string())
    print(reg.round(2).to_string())

    # ---- industries: out-of-sample rotation
    by_ind, rot, now = fd.industry_rotation(d)
    check(len(by_ind) == 10, "industries: 10 industries in the table")
    check(rot["months"].nunique() == 1 and rot["months"].iloc[0] < 360, "rotation: every strategy compared on the same months (needs history first)")
    check(set(now) == {"state", "buy", "avoid"} and len(now["buy"]) == 3 and not set(now["buy"]) & set(now["avoid"]), "rotation: picks for today")
    print(by_ind.round(2).to_string()); print(rot.round(2).to_string()); print(now)

    # ---- long-short on rate sensitivity
    betas, rs, rnow = fd.rate_sensitivity_strategy(d)
    check(len(betas) == 10 and betas.index[0] == "Durbl" and betas.loc["Utils", "pct_per_1pt_rise_in_2y"] < 0,
          "sensitivity: durables gain and utilities lose when yields rise")
    check(rs["months"].nunique() == 1 and rs["months"].iloc[0] < 340, "sensitivity: all strategies compared on the same months (60 months of history first)")
    check(set(rnow) == {"state", "buy", "short"} and not set(rnow["buy"]) & set(rnow["short"]), "sensitivity: picks for today")
    print(betas.round(2).to_string()); print(rs.round(2).to_string())

    # ---- banks + insurance when tightening, big companies when easing
    bs, brel = fd.banks_vs_largecaps(d)
    check(bs["months"].nunique() == 1 and bs["months"].iloc[0] > 300, "banks switch: all strategies on the same 300+ months")
    check(bs.index[0] == "S&P 500" and bs.index[3].startswith("SWITCH") and bs.index[4].startswith("reverse"), "banks switch: rows are benchmark, parts, switch, reverse")
    check(brel["months easing"] + brel["months tightening"] > 380, "banks switch: nearly every month has a clear state")
    print(bs.round(2).to_string()); print(brel.round(2).to_dict())

    # ---- RQ1: first cut of each cutting cycle (a cut right after a hike)
    cyc, csum = fd.first_cut_returns(d)
    starts = [str(x) for x in cyc.first_cut]
    check(all(x in starts for x in ["1995-07-06", "1998-09-29", "2001-01-03", "2007-09-18"]), "first cuts: 1995, 1998, 2001, 2007 found")
    check(not any(x.startswith("2008-1") for x in starts), "first cuts: Dec 2008 is mid-cycle, not a start")
    check(bool(cyc.loc[cyc.first_cut.astype(str) == "2001-01-03", "recession_followed"].iloc[0]), "first cuts: 2001 was followed by a recession")
    check(csum.loc["all cycles", "n_cycles"] == len(cyc) and len(cyc) >= 5, f"first cuts: {len(cyc)} cycles")
    print(cyc.round(1).to_string()); print(csum.round(1).to_string())

    # ---- does the market keep moving after the announcement day? and can we trade it?
    dr = fd.surprise_drift(m, d)
    check(dr.loc[0, "coef_mps"] < 0 and dr.loc[0, "t"] < -2, "drift: announcement-day move follows the surprise (hawkish -> down)")
    check(list(dr.index) == [0, 1, 5, 21, 63], "drift: horizons 0, 1, 5, 21, 63")
    print(dr.round(2).to_string())
    ss = fd.surprise_strategy(m, d, 5)
    check(ss.index[0] == "buy and hold" and ss.loc["buy and hold", "time_in_stocks_%"] == 100, "surprise strategy: benchmark first")
    check(ss.loc["stocks except after hawkish", "time_in_stocks_%"] < 100 and ss.loc["stocks only after dovish", "time_in_stocks_%"] < 50, "surprise strategy: exposure reduced as designed")
    print(ss.round(2).to_string())

    print(f"      surprises  {s.date.min().date()} .. {s.date.max().date()}  n={len(s)}  unscheduled={int(s.unscheduled.sum())}")
    return ok


if __name__ == "__main__":
    good = main()
    print("\nNot built yet: RQ1 (returns after the first cut), RQ3 (dot plot), RQ5 (prediction), 2024-2026 surprises.")
    sys.exit(0 if good else 1)
