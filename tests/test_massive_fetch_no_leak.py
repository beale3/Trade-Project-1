"""
Proof for the helm/ingest/massive.py print fix (D-TRADE-049 dispatch, CCL-032 finding).

fetch_daily_ohlcv and fetch_intraday_ohlcv used to print `{e}` on failure. A
requests error message carries the request URL, and Massive takes the key in the
query string, so any HTTP error printed the key (it did, 2026-08-31, with a
revoked key). They now print the exception's class name only.

What this binds, for EACH function:
  1. NO LEAK    -- a PLANTED fake key in os.environ (inside patch.dict) plus a
                   mocked failure whose message carries it: neither stdout nor
                   stderr contains it, nor the URL or `apiKey`. Each test first
                   asserts the planted message really does carry the key.
                   Covered failure points: the request itself raising, a 401 from
                   raise_for_status() (the 2026-08-31 path), and a bad JSON body.
                   Also end-to-end through the real callers (fetch_universe_daily,
                   fetch_sampled_intraday), which read the key from the environment
                   via require_massive_api_key().
  2. UNCHANGED  -- everything else the dispatch said to keep: empty DataFrame on
                   failure, the OHLCV frame on success, 20 s timeout, the same
                   params, redirects left at requests' default (no allow_redirects
                   argument), the same URL templates.

No network: requests.get is mocked, and requests' transport (HTTPAdapter.send) is
stubbed to raise, so a bypassed mock fails instead of sending (GuardIsArmed proves
it). Any inherited real MASSIVE_API_KEY is removed inside patch.dict first.

stdlib unittest; run as a file:

    python -I tests/test_massive_fetch_no_leak.py     # exit 0 pass / 1 fail
"""
import io
import os
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from unittest.mock import MagicMock, patch

# Keep matplotlib headless: importing the scanner pulls in pyplot.
os.environ.setdefault("MPLBACKEND", "Agg")
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

import pandas as pd  # noqa: E402
import requests  # noqa: E402

from helm.ingest import massive  # noqa: E402

# Dots keep this from looking like a real Massive key (and keep leg K quiet).
PLANTED = "FAKE.KEY.PLANTED.0002"
DAY = date(2026, 11, 2)
LEAKY_URL = ("https://api.massive.com/v2/aggs/ticker/AAPL/range/1/day/2026-11-02/2026-11-02"
             "?adjusted=false&sort=asc&limit=50000&apiKey=" + PLANTED)
# One bar ON the requested day, inside the session (09:30 New York). An earlier version used
# t=1762059600000, which is 2025-11-02 01:00 New York -- a year before DAY and in the overnight
# hours; it only passed while nothing windowed the intraday frame (ledger item 35).
BAR = {"t": int(pd.Timestamp("2026-11-02 09:30", tz="America/New_York").timestamp() * 1000),
       "o": 1.0, "h": 2.0, "l": 0.5, "c": 1.5, "v": 100}


def _no_network(*args, **kwargs):
    raise AssertionError("a real HTTP send was attempted -- the request mock was bypassed")


def _ok_response(results):
    resp = MagicMock()
    resp.status_code = 200
    resp.raise_for_status.return_value = None
    resp.json.return_value = {"results": results}
    return resp


def _http_401_response():
    resp = MagicMock()
    resp.status_code = 401
    resp.url = LEAKY_URL
    resp.text = '{"echo": "' + PLANTED + '"}'
    resp.raise_for_status.side_effect = requests.exceptions.HTTPError(
        f"401 Client Error: Unauthorized for url: {LEAKY_URL}")
    return resp


def _bad_json_response():
    resp = _ok_response([])
    resp.json.side_effect = ValueError(f"Expecting value: body was {PLANTED}")
    return resp


# Each target: (label, call(get_mock) -> return value, expected text in the printed line)
def _daily(get):
    with patch.object(massive.requests, "get", get):
        return massive.fetch_daily_ohlcv("AAPL", DAY, DAY, PLANTED)


def _intraday(get):
    with patch.object(massive.requests, "get", get):
        return massive.fetch_intraday_ohlcv("AAPL", DAY, PLANTED)


TARGETS = {
    "daily": (_daily, "Massive daily pull failed for AAPL"),
    "intraday": (_intraday, "Massive intraday pull failed for AAPL 2026-11-02"),
}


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

    def capture(self, fn, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            value = fn(*args)
        return value, out.getvalue(), err.getvalue()

    def assert_no_leak(self, out, err):
        for needle in (PLANTED, "apiKey", "api.massive.com"):
            self.assertNotIn(needle, out)
            self.assertNotIn(needle, err)


class _NoLeakMixin:
    """Concrete subclasses set TARGET to a key of TARGETS."""
    TARGET = None

    def _check(self, get, planted_message, expected_class):
        self.assertIn(PLANTED, planted_message)  # the planted failure really carries the key
        call, prefix = TARGETS[self.TARGET]
        value, out, err = self.capture(call, get)
        self.assert_no_leak(out, err)
        self.assertEqual(out, f"  [{prefix}: {expected_class}]\n")
        self.assertIsInstance(value, pd.DataFrame)
        self.assertTrue(value.empty)
        self.assertEqual(get.call_count, 1)

    def test_request_raises_with_key_in_message(self):
        exc = requests.exceptions.ConnectionError(f"Max retries exceeded with url: {LEAKY_URL}")
        self._check(MagicMock(side_effect=exc), str(exc), "ConnectionError")

    def test_401_from_raise_for_status_with_key_in_message(self):
        resp = _http_401_response()
        self._check(MagicMock(return_value=resp), str(resp.raise_for_status.side_effect), "HTTPError")

    def test_bad_json_with_key_in_message(self):
        resp = _bad_json_response()
        self._check(MagicMock(return_value=resp), str(resp.json.side_effect), "ValueError")


class DailyNoLeak(_NoLeakMixin, Base):
    TARGET = "daily"


class IntradayNoLeak(_NoLeakMixin, Base):
    TARGET = "intraday"


class NoLeakThroughTheRealCallers(Base):
    """The callers read the planted key from os.environ via require_massive_api_key()."""

    def test_fetch_universe_daily(self):
        get = MagicMock(return_value=_http_401_response())
        with patch.object(massive.requests, "get", get):
            result, out, err = self.capture(massive.fetch_universe_daily, ["AAPL"], DAY, DAY)
        self.assertEqual(get.call_args.kwargs["params"]["apiKey"], PLANTED)  # the env key was used
        self.assert_no_leak(out, err)
        self.assertEqual(result["calls"], [{"ticker": "AAPL", "rows": 0, "ok": False}])

    def test_fetch_sampled_intraday(self):
        sample = pd.DataFrame({"ticker": ["AAPL"], "date": [pd.Timestamp(DAY)]})
        get = MagicMock(return_value=_http_401_response())
        with patch.object(massive.requests, "get", get):
            result, out, err = self.capture(massive.fetch_sampled_intraday, sample)
        self.assertEqual(get.call_args.kwargs["params"]["apiKey"], PLANTED)
        self.assert_no_leak(out, err)
        self.assertEqual(result["calls"], [{"ticker": "AAPL@2026-11-02", "rows": 0, "ok": False}])


class BehaviourUnchanged(Base):
    def _request_kwargs(self, call):
        get = MagicMock(return_value=_ok_response([BAR]))
        value, out, err = self.capture(call, get)
        self.assertEqual((out, err), ("", ""))
        self.assertEqual(get.call_count, 1)
        return value, get.call_args

    def test_daily_request_shape_and_success_frame(self):
        value, (args, kwargs) = self._request_kwargs(_daily)
        self.assertEqual(args[0], massive.MASSIVE_AGGS_URL.format(ticker="AAPL", start="2026-11-02", end="2026-11-02"))
        self.assertEqual(kwargs["timeout"], 20)
        self.assertNotIn("allow_redirects", kwargs)
        self.assertEqual(kwargs["params"], {"adjusted": "false", "sort": "asc", "limit": 50000, "apiKey": PLANTED})
        self.assertEqual(list(value.columns), ["Open", "High", "Low", "Close", "Volume"])
        self.assertEqual(len(value), 1)

    def test_intraday_request_shape_and_success_frame(self):
        value, (args, kwargs) = self._request_kwargs(_intraday)
        self.assertEqual(args[0], massive.MASSIVE_INTRADAY_URL.format(ticker="AAPL", start="2026-11-02", end="2026-11-02"))
        self.assertEqual(kwargs["timeout"], 20)
        self.assertNotIn("allow_redirects", kwargs)
        self.assertEqual(kwargs["params"], {"adjusted": "false", "sort": "asc", "limit": 50000, "apiKey": PLANTED})
        self.assertEqual(list(value.columns), ["Open", "High", "Low", "Close", "Volume"])
        self.assertEqual(len(value), 1)

    def test_empty_results_still_return_an_empty_frame_silently(self):
        for call in (_daily, _intraday):
            with self.subTest(call=call.__name__):
                value, out, err = self.capture(call, MagicMock(return_value=_ok_response([])))
                self.assertTrue(value.empty)
                self.assertEqual((out, err), ("", ""))


class GuardIsArmed(Base):
    """Planted control for the harness itself: the transport guard must bite."""

    def test_unmocked_request_hits_the_guard_not_the_network(self):
        with self.assertRaises(AssertionError) as ctx:
            requests.get("https://example.invalid/never-sent", timeout=1)
        self.assertIn("mock was bypassed", str(ctx.exception))


if __name__ == "__main__":
    unittest.main(verbosity=2)
