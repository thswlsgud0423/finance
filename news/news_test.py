"""Checks for the news backbone. Run from the repo root:  python -m news.news_test

Right now it only checks that the skeleton is in place. As each step gets built, add a real check here
(for example: a tiny made-up price series where we know the abnormal return by hand)."""
import sys

import news.news as nw

STEPS = ["fetch_news", "score_sentiment", "build_events", "event_returns", "summarize"]


def skeleton_tests() -> bool:
    ok = True
    for name in STEPS:
        found = callable(getattr(nw, name, None))
        print(("PASS" if found else "FAIL"), f" step exists: {name}")
        ok &= found
    return ok


if __name__ == "__main__":
    ok = skeleton_tests()
    print("\nBACKBONE ONLY: steps 1-5 are not built yet (they raise NotImplementedError).")
    sys.exit(0 if ok else 1)
