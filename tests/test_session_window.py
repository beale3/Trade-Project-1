"""
Proof for the per-date session window (ledger item 35, CCD-agreed rule; CCD-048 /
LC's DIR_LC_024).

Since 2026-12-06 Massive also returns the overnight session (21:00-04:00 New York).
Intraday bars now keep only 04:00 to before 20:00 America/New_York on EVERY date --
the pre-12/6 extended session -- compared on New York local time after conversion,
applied where bars enter each site:
  - helm/ingest/massive.py fetch_intraday_ohlcv
  - tools/rolling_watchlist.py _massive_aggs, for minute and hour bars (behind
    load_intraday); daily bars (load_daily) are stamped 00:00 and are not windowed.

What this binds, per site:
  1. BOTH ENDS  -- overnight bars at both ends of a day (00:00-03:55 and 21:00-23:55)
                   are trimmed; for the scanner, on every day of the 5-day window,
                   interior days included.
  2. EDGES      -- 03:55 dropped, 04:00 kept, 19:55 kept, 20:00 dropped.
  3. UNCHANGED  -- a pre-12/6-style response (04:00-19:55 only) comes back frame-
                   equal to the plain conversion, nothing dropped.
  4. DST        -- bars generated on the UTC clock across the 2026-11-01 change keep
                   exactly 04:00-19:55 LOCAL on each date. The same UTC clock time
                   (08:00Z) is 04:00 local on 2026-10-30 (kept) and 03:00 local on
                   2026-11-02 (dropped), so a UTC-clock window would fail here.
  Plus, scanner only: hourly bars are windowed too; the daily path is untouched; and
  the window keys on the TIMESPAN, not on bar times -- the same bar times (00:00,
  03:00, 04:00, 19:55, 20:00, 21:00) come back whole as "day" and trimmed to 04:00
  and 19:55 as "minute", so no daily bar at 00:00 can ever be dropped (CCD).

No network: requests.get is mocked; requests' transport (HTTPAdapter.send) is stubbed
to raise. A planted fake key is set inside patch.dict (any real key removed first).

stdlib unittest; run as a file:

    python -I tests/test_session_window.py     # exit 0 pass / 1 fail
"""
import os
import sys
import unittest
from datetime import date, timedelta
from unittest.mock import MagicMock, patch

# Keep matplotlib headless: importing the scanner pulls in pyplot.
os.environ.setdefault("MPLBACKEND", "Agg")
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

import pandas as pd  # noqa: E402

from helm.ingest import massive  # noqa: E402
from tools import rolling_watchlist as rw  # noqa: E402

PLANTED = "FAKE.KEY.PLANTED.0006"
NY = "America/New_York"
COLS = ["Open", "High", "Low", "Close", "Volume"]
SESSION_BARS_5M = 16 * 12  # 04:00..19:55 at 5-minute spacing


def _no_network(*args, **kwargs):
    raise AssertionError("a real HTTP send was attempted -- the request mock was bypassed")


def _rows(index):
    return [{"t": int(ts.tz_convert("UTC").timestamp() * 1000),
             "o": 1.0 + i, "h": 2.0 + i, "l": 0.5 + i, "c": 1.5 + i, "v": 100 + i}
            for i, ts in enumerate(index)]


def bars(day: date, start: str, end: str, freq: str = "5min"):
    """Mocked Massive aggregate rows at New York local times [start, end] on `day`."""
    return _rows(pd.date_range(f"{day} {start}", f"{day} {end}", freq=freq, tz=NY))


def utc_bars(start: str, end: str, freq: str = "5min"):
    """Rows generated on the UTC clock (for the DST case)."""
    return _rows(pd.date_range(start, end, freq=freq, tz="UTC"))


def plain(rows):
    """The fetchers' conversion with NO window: epoch ms -> New York local naive index."""
    df = pd.DataFrame(rows)
    df.index = pd.to_datetime(df["t"], unit="ms", utc=True).dt.tz_convert(NY).dt.tz_localize(None)
    df.index.name = "date"
    df = df.sort_index().rename(columns={"o": "Open", "h": "High", "l": "Low", "c": "Close", "v": "Volume"})
    return df[COLS]


def _response(rows):
    resp = MagicMock()
    resp.raise_for_status.return_value = None
    resp.json.return_value = {"results": rows}
    return resp


DST_ROWS = utc_bars("2026-10-30 00:00", "2026-11-03 05:00")  # crosses 2026-11-01 06:00Z (02:00 EDT -> 01:00 EST)
DST_DATES = [date(2026, 10, 30), date(2026, 10, 31), date(2026, 11, 1), date(2026, 11, 2)]


class Base(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("MASSIVE_API_KEY", None)
        os.environ["MASSIVE_API_KEY"] = PLANTED
        guard = patch("requests.adapters.HTTPAdapter.send", side_effect=_no_network)
        guard.start()
        self.addCleanup(guard.stop)

    def assert_in_session(self, df):
        self.assertTrue(((df.index.hour >= 4) & (df.index.hour < 20)).all())

    def assert_dst_case(self, df):
        self.assert_in_session(df)
        self.assertEqual(sorted(set(df.index.date)), DST_DATES)
        for d in DST_DATES:
            day = df[df.index.date == d]
            self.assertEqual(len(day), SESSION_BARS_5M, d)
            self.assertEqual((day.index[0], day.index[-1]),
                             (pd.Timestamp(f"{d} 04:00"), pd.Timestamp(f"{d} 19:55")), d)
        # Same UTC clock time, opposite verdicts on either side of the change:
        self.assertIn(pd.Timestamp("2026-10-30 04:00"), df.index)      # 08:00Z, EDT -> 04:00 local, kept
        self.assertNotIn(pd.Timestamp("2026-11-02 03:00"), df.index)   # 08:00Z, EST -> 03:00 local, dropped
        self.assertIn(pd.Timestamp("2026-11-02 04:00"), df.index)      # 09:00Z, EST -> 04:00 local, kept


# --------------------------------------------------------------------------- HELM fetch_intraday_ohlcv
D = date(2026, 12, 8)          # after the 2026-12-06 change
EVE = D - timedelta(days=1)


class IngestIntradayWindow(Base):
    def _fetch(self, rows, day=D):
        get = MagicMock(return_value=_response(rows))
        with patch.object(massive.requests, "get", get):
            df = massive.fetch_intraday_ohlcv("AAPL", day, PLANTED)
        self.assertEqual(get.call_count, 1)
        return df

    def test_overnight_bars_at_both_ends_of_the_day_are_trimmed(self):
        session = bars(D, "04:00", "19:55")
        rows = bars(EVE, "21:00", "23:55") + bars(D, "00:00", "03:55") + session + bars(D, "21:00", "23:55")
        df = self._fetch(rows)
        self.assertEqual(len(df), SESSION_BARS_5M)
        pd.testing.assert_frame_equal(df, plain(session))

    def test_window_edges(self):
        df = self._fetch(bars(D, "03:55", "03:55") + bars(D, "04:00", "04:00")
                         + bars(D, "19:55", "19:55") + bars(D, "20:00", "20:00"))
        self.assertEqual(list(df.index), [pd.Timestamp(f"{D} 04:00"), pd.Timestamp(f"{D} 19:55")])

    def test_pre_dec6_style_response_unchanged(self):
        rows = bars(D, "04:00", "19:55")
        pd.testing.assert_frame_equal(self._fetch(rows), plain(rows))

    def test_dst_crossing_is_windowed_on_local_time(self):
        self.assert_dst_case(self._fetch(DST_ROWS, day=date(2026, 11, 2)))


# --------------------------------------------------------------------------- scanner _massive_aggs
def _scanner_get(build):
    """Mock that reads from_date/to_date out of the aggs URL and returns build(from_date, to_date)."""
    seen = {}

    def get(url, params=None, timeout=None):
        parts = url.rstrip("/").split("/")
        from_d, to_d = date.fromisoformat(parts[-2]), date.fromisoformat(parts[-1])
        seen.update(from_date=from_d, to_date=to_d, rows=build(from_d, to_d))
        return _response(seen["rows"])

    return MagicMock(side_effect=get), seen


def _days(f, t):
    return [f + timedelta(days=i) for i in range((t - f).days + 1)]


class ScannerIntradayWindow(Base):
    def _load(self, build, interval="5m"):
        get, seen = _scanner_get(build)
        with patch("requests.get", get):
            df = rw.load_intraday("AAPL", period="5d", interval=interval)
        self.assertEqual(get.call_count, 1)
        return df, seen

    def test_overnight_trimmed_at_both_ends_on_every_day_including_interior_days(self):
        def build(f, t):
            rows = bars(f - timedelta(days=1), "21:00", "23:55")  # the evening before the window
            for d in _days(f, t):
                rows += bars(d, "00:00", "03:55") + bars(d, "04:00", "19:55") + bars(d, "21:00", "23:55")
            return rows

        df, seen = self._load(build)
        days = _days(seen["from_date"], seen["to_date"])
        self.assertGreaterEqual(len(days), 5)  # interior days exist
        self.assert_in_session(df)
        self.assertEqual(sorted(set(df.index.date)), days)
        for d in days:
            self.assertEqual(int((df.index.date == d).sum()), SESSION_BARS_5M, d)
        expected = plain([r for d in days for r in bars(d, "04:00", "19:55")])
        pd.testing.assert_frame_equal(df, expected)

    def test_window_edges(self):
        df, seen = self._load(lambda f, t: bars(f, "03:55", "03:55") + bars(f, "04:00", "04:00")
                              + bars(f, "19:55", "19:55") + bars(f, "20:00", "20:00"))
        f = seen["from_date"]
        self.assertEqual(list(df.index), [pd.Timestamp(f"{f} 04:00"), pd.Timestamp(f"{f} 19:55")])

    def test_pre_dec6_style_response_unchanged(self):
        df, seen = self._load(lambda f, t: [r for d in _days(f, t) for r in bars(d, "04:00", "19:55")])
        pd.testing.assert_frame_equal(df, plain(seen["rows"]))

    def test_dst_crossing_is_windowed_on_local_time(self):
        df, _ = self._load(lambda f, t: DST_ROWS)
        self.assert_dst_case(df)

    def test_hourly_bars_are_windowed_too(self):
        df, seen = self._load(lambda f, t: bars(f, "00:00", "23:00", freq="1h"), interval="1h")
        f = seen["from_date"]
        self.assertEqual(list(df.index), list(pd.date_range(f"{f} 04:00", f"{f} 19:00", freq="1h")))


class ScannerDailyPathUnchanged(Base):
    def test_daily_bars_stamped_midnight_are_not_windowed(self):
        get, seen = _scanner_get(lambda f, t: [r for d in _days(f, t) for r in bars(d, "00:00", "00:00", freq="1D")])
        with patch("requests.get", get):
            df = rw.load_daily("AAPL", period="5d")
        self.assertEqual(len(df), len(seen["rows"]))
        pd.testing.assert_frame_equal(df, plain(seen["rows"]))


class ScannerWindowKeysOnTimespan(Base):
    """CCD: the window keys on the TIMESPAN, not on the bar times."""
    TIMES = ("00:00", "03:00", "04:00", "19:55", "20:00", "21:00")

    def _aggs(self, multiplier, timespan):
        get, seen = _scanner_get(lambda f, t: [r for hm in self.TIMES for r in bars(f, hm, hm)])
        with patch("requests.get", get):
            df = rw._massive_aggs("AAPL", 5, multiplier, timespan)
        self.assertEqual(get.call_count, 1)
        return df, seen

    def test_same_bar_times_come_back_whole_as_day_and_trimmed_as_minute(self):
        day_df, seen = self._aggs(1, "day")
        f = seen["from_date"]
        self.assertEqual(list(day_df.index), [pd.Timestamp(f"{f} {hm}") for hm in self.TIMES])
        pd.testing.assert_frame_equal(day_df, plain(seen["rows"]))

        minute_df, seen = self._aggs(5, "minute")
        f = seen["from_date"]
        self.assertEqual(list(minute_df.index), [pd.Timestamp(f"{f} 04:00"), pd.Timestamp(f"{f} 19:55")])


class GuardIsArmed(Base):
    """Planted control for the harness itself: the transport guard must bite."""

    def test_unmocked_request_hits_the_guard_not_the_network(self):
        import requests
        with self.assertRaises(AssertionError) as ctx:
            requests.get("https://example.invalid/never-sent", timeout=1)
        self.assertIn("mock was bypassed", str(ctx.exception))


if __name__ == "__main__":
    unittest.main(verbosity=2)
