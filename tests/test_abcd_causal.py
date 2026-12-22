"""
Proof that tools/rolling_watchlist.py detect_abcd_pattern does not look ahead.

A swing low at bar c is only known once bar c + order has closed. The detector used
to start its search for D (the close above B) at c + 1, so on a full frame it could
fire 1 to order-1 bars before C was knowable. It now starts at c + order.

What this binds:
  1. CAUSAL     -- for every trigger at bar i on a full frame, the same detector on
                   frame[:i+1] also fires at i. Checked on the planted cases below
                   and on 8 seeded random walks per order (2, 3 and 4). Every planted
                   case, and every order's set of walks, must produce at least one
                   trigger, so the check cannot pass on nothing.
  2. STILL UP   -- first close above B comes 1 or 2 bars after C and price is still
                   above B when C is confirmed: exactly one trigger, at c + order.
  3. FELL BACK  -- first close above B comes 2 bars after C, price is back AT B when
                   C is confirmed, then breaks out again later: exactly one trigger,
                   at the later breakout (the pattern is not discarded).
  4. NO RETRY   -- as 3, but price never closes above B again: no trigger.
  5. LATE D     -- first close above B comes after C is confirmed: unchanged, exactly
                   one trigger, at that bar.

Synthetic bars only; no network, no key, no data file. stdlib unittest; run as a file:

    python -I tests/test_abcd_causal.py     # exit 0 pass / 1 fail
"""
import os
import random
import sys
import unittest

# Keep matplotlib headless: importing the scanner pulls in pyplot.
os.environ.setdefault("MPLBACKEND", "Agg")
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

import pandas as pd  # noqa: E402

from tools.rolling_watchlist import detect_abcd_pattern  # noqa: E402

ORDER = 3
A, B, C = 3, 6, 9          # bar positions shared by every planted case
CONFIRMED = C + ORDER      # bar 12: the first bar at which C is knowable
B_PRICE = 10.5

#          0     1    2    3=A  4    5     6=B   7     8     9=C
TO_C = [10.0, 9.6, 9.3, 9.0, 9.5, 10.0, 10.5, 10.3, 10.1, 9.8]

#                              10    11    12    13    14    15    16
STILL_UP_1_BAR = TO_C + [10.6, 10.8, 11.0, 11.2, 11.4, 11.6, 11.8]
STILL_UP_2_BARS = TO_C + [10.2, 10.6, 11.0, 11.2, 11.4, 11.6, 11.8]
FELL_BACK = TO_C + [10.2, 10.6, 10.5, 10.3, 10.8, 11.0, 11.2]
NO_RETRY = TO_C + [10.2, 10.6, 10.5, 10.3, 10.2, 10.1, 10.0]
LATE_D = TO_C + [10.0, 10.1, 10.2, 10.3, 10.6, 10.8, 11.0]


def frame(closes):
    index = pd.date_range("2026-01-05 09:30", periods=len(closes), freq="5min")
    return pd.DataFrame({"Open": closes, "High": closes, "Low": closes,
                         "Close": closes, "Volume": 1000}, index=index)


def triggers(df, order=ORDER):
    fired = detect_abcd_pattern(df, order=order).to_numpy()
    return [i for i, hit in enumerate(fired) if hit]


def random_walk(seed, bars=150):
    rng = random.Random(seed)
    closes = [10.0]
    for _ in range(bars - 1):
        closes.append(closes[-1] * (1 + rng.uniform(-0.02, 0.02)))
    return frame(closes)


class AbcdCausal(unittest.TestCase):
    def lookahead_bars(self, df, order=ORDER):
        """Triggers on the full frame that do NOT fire at the same bar on frame[:i+1]."""
        return [i for i in triggers(df, order) if i not in triggers(df.iloc[:i + 1], order)]

    def test_planted_cases_fire_only_when_knowable(self):
        for name, closes in (("still up, 1 bar", STILL_UP_1_BAR),
                             ("still up, 2 bars", STILL_UP_2_BARS),
                             ("fell back", FELL_BACK),
                             ("late D", LATE_D)):
            with self.subTest(case=name):
                df = frame(closes)
                self.assertTrue(triggers(df), "no trigger: the causal check would be vacuous")
                self.assertEqual(self.lookahead_bars(df), [])

    def test_random_walks_fire_only_when_knowable(self):
        for order in (2, 3, 4):
            with self.subTest(order=order):
                walks = [random_walk(seed) for seed in range(8)]
                self.assertTrue(any(triggers(df, order) for df in walks),
                                "no trigger: the causal check would be vacuous")
                self.assertEqual({seed: bars for seed, df in enumerate(walks)
                                  if (bars := self.lookahead_bars(df, order))}, {})

    def test_breakout_before_confirmation_still_above_b_fires_at_confirming_bar(self):
        for name, closes, first_above in (("1 bar after C", STILL_UP_1_BAR, C + 1),
                                          ("2 bars after C", STILL_UP_2_BARS, C + 2)):
            with self.subTest(case=name):
                self.assertEqual([i for i in range(C, CONFIRMED + 1) if closes[i] > B_PRICE],
                                 list(range(first_above, CONFIRMED + 1)))
                self.assertEqual(triggers(frame(closes)), [CONFIRMED])

    def test_breakout_that_fell_back_fires_at_the_next_breakout(self):
        self.assertGreater(FELL_BACK[C + 2], B_PRICE)
        self.assertEqual(FELL_BACK[CONFIRMED], B_PRICE)
        self.assertEqual(triggers(frame(FELL_BACK)), [14])

    def test_breakout_that_fell_back_and_never_returned_does_not_fire(self):
        self.assertGreater(NO_RETRY[C + 2], B_PRICE)
        self.assertEqual(triggers(frame(NO_RETRY)), [])

    def test_breakout_after_confirmation_is_unchanged(self):
        self.assertEqual(triggers(frame(LATE_D)), [14])


if __name__ == "__main__":
    unittest.main(verbosity=2)
