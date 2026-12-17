"""
Proof for the tools/rolling_watchlist.py print fix (D-TRADE-049 dispatch, CCL-035).

Three scanner functions printed `{e}` when their Massive request failed:
_massive_aggs (OHLCV, behind load_daily/load_intraday), lookup_recent_catalyst
(news) and lookup_short_interest. A requests error message carries the request
URL, and the key rides in its query string, so any HTTP error printed the key.
The D-TRADE-023 dashboard runs these live. They now print the exception's class
name only; the ticker stays in the line.

What this binds, for EACH of the three sites:
  1. NO LEAK    -- a PLANTED fake key in os.environ (inside patch.dict; the scanner
                   reads it through _resolve_massive_api_key) plus a mocked failure
                   whose message carries it: neither stdout nor stderr contains the
                   key, "apiKey" or the provider host. Each test first asserts the
                   planted message really does carry the key. Failure points: the
                   request raising, a 401 from raise_for_status(), a bad JSON body.
  2. UNCHANGED  -- the rest of the site: the failure return value, the success
                   return value, silence on success, the URL, the exact params,
                   the timeout, redirects left at requests' default (no
                   allow_redirects argument), and the missing-key path (same return,
                   no request).

The scanner imports `requests` inside each function, so the mock is applied to
requests.get on the requests module itself. No network: requests' transport
(HTTPAdapter.send) is stubbed to raise, so a bypassed mock fails instead of
sending (GuardIsArmed proves it). Importing the scanner starts nothing (its only
top-level statements are imports, defs, one constant and the __main__ guard).

stdlib unittest; run as a file:

    python -I tests/test_scanner_fetch_no_leak.py     # exit 0 pass / 1 fail
"""
import io
import os
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import MagicMock, patch

# Keep matplotlib headless: importing the scanner pulls in pyplot.
os.environ.setdefault("MPLBACKEND", "Agg")
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

import pandas as pd  # noqa: E402
import requests  # noqa: E402

from tools import rolling_watchlist as rw  # noqa: E402

# Dots keep this from looking like a real Massive key (and keep leg K quiet).
PLANTED = "FAKE.KEY.PLANTED.0003"
HOST = "api.massive.com"
LEAKY_URL = "https://" + HOST + "/v2/reference/news?ticker=AAPL&apiKey=" + PLANTED
BAR = {"t": 1762059600000, "o": 1.0, "h": 2.0, "l": 0.5, "c": 1.5, "v": 100}


def _no_network(*args, **kwargs):
    raise AssertionError("a real HTTP send was attempted -- the request mock was bypassed")


def _ok_response(payload):
    resp = MagicMock()
    resp.status_code = 200
    resp.raise_for_status.return_value = None
    resp.json.return_value = payload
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
    resp = _ok_response({})
    resp.json.side_effect = ValueError(f"Expecting value: body was {PLANTED}")
    return resp


# label -> (call, failure line prefix, value returned on failure)
SITES = {
    "ohlcv": (lambda: rw.load_daily("AAPL", period="5d"),
              "Massive OHLCV lookup failed for AAPL", "empty frame"),
    "catalyst": (lambda: rw.lookup_recent_catalyst("AAPL"),
                 "catalyst lookup failed for AAPL", None),
    "short_interest": (lambda: rw.lookup_short_interest("AAPL"),
                       "short-interest lookup failed for AAPL", None),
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

    def call(self, label, get):
        fn = SITES[label][0]
        out, err = io.StringIO(), io.StringIO()
        with patch("requests.get", get), redirect_stdout(out), redirect_stderr(err):
            value = fn()
        return value, out.getvalue(), err.getvalue()

    def assert_no_leak(self, out, err):
        for needle in (PLANTED, "apiKey", HOST):
            self.assertNotIn(needle, out)
            self.assertNotIn(needle, err)

    def assert_failure_value(self, label, value):
        expected = SITES[label][2]
        if expected == "empty frame":
            self.assertIsInstance(value, pd.DataFrame)
            self.assertTrue(value.empty)
        else:
            self.assertIs(value, expected)


class _NoLeakMixin:
    """Concrete subclasses set SITE to a key of SITES."""
    SITE = None

    def _check(self, get, planted_message, expected_class):
        self.assertIn(PLANTED, planted_message)  # the planted failure really carries the key
        value, out, err = self.call(self.SITE, get)
        self.assert_no_leak(out, err)
        self.assertEqual(out, f"  [{SITES[self.SITE][1]}: {expected_class}]\n")
        self.assertEqual(err, "")
        self.assert_failure_value(self.SITE, value)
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


class OhlcvNoLeak(_NoLeakMixin, Base):
    SITE = "ohlcv"


class CatalystNoLeak(_NoLeakMixin, Base):
    SITE = "catalyst"


class ShortInterestNoLeak(_NoLeakMixin, Base):
    SITE = "short_interest"


class OhlcvUnchanged(Base):
    def test_request_shape_and_success_frame(self):
        get = MagicMock(return_value=_ok_response({"results": [BAR]}))
        value, out, err = self.call("ohlcv", get)
        self.assertEqual((out, err), ("", ""))
        self.assertEqual(get.call_count, 1)
        args, kwargs = get.call_args
        self.assertTrue(args[0].startswith("https://api.massive.com/v2/aggs/ticker/AAPL/range/1/day/"))
        self.assertEqual(kwargs["params"], {"adjusted": "true", "sort": "asc", "limit": 50000, "apiKey": PLANTED})
        self.assertEqual(kwargs["timeout"], 15)
        self.assertNotIn("allow_redirects", kwargs)
        self.assertEqual(list(value.columns), ["Open", "High", "Low", "Close", "Volume"])
        self.assertEqual(len(value), 1)

    def test_empty_results_return_an_empty_frame_silently(self):
        value, out, err = self.call("ohlcv", MagicMock(return_value=_ok_response({"results": []})))
        self.assertTrue(value.empty)
        self.assertEqual((out, err), ("", ""))

    def test_missing_key_skips_without_a_request(self):
        os.environ.pop("MASSIVE_API_KEY")
        get = MagicMock()
        value, out, err = self.call("ohlcv", get)
        self.assertTrue(value.empty)
        get.assert_not_called()
        self.assertIn("skipped for AAPL", out)


class CatalystUnchanged(Base):
    def test_request_shape_and_keyword_hit(self):
        get = MagicMock(return_value=_ok_response({"results": [{"title": "AAPL beats earnings"}]}))
        value, out, err = self.call("catalyst", get)
        self.assertIs(value, True)
        self.assertEqual((out, err), ("", ""))
        self.assertEqual(get.call_count, 1)
        args, kwargs = get.call_args
        self.assertEqual(args[0], "https://api.massive.com/v2/reference/news")
        params = dict(kwargs["params"])
        self.assertIn("published_utc.gte", params)
        params.pop("published_utc.gte")
        self.assertEqual(params, {"ticker": "AAPL", "limit": 50, "sort": "published_utc",
                                  "order": "desc", "apiKey": PLANTED})
        self.assertEqual(kwargs["timeout"], 10)
        self.assertNotIn("allow_redirects", kwargs)

    def test_no_articles_is_false_not_none(self):
        value, out, err = self.call("catalyst", MagicMock(return_value=_ok_response({"results": []})))
        self.assertIs(value, False)
        self.assertEqual((out, err), ("", ""))

    def test_missing_key_returns_none_without_a_request(self):
        os.environ.pop("MASSIVE_API_KEY")
        get = MagicMock()
        value, out, err = self.call("catalyst", get)
        self.assertIsNone(value)
        get.assert_not_called()


class ShortInterestUnchanged(Base):
    def test_request_shape_and_success_dict(self):
        row = {"short_interest": 1000, "avg_daily_volume": 500, "days_to_cover": 2.0,
               "settlement_date": "2026-10-31", "ignored": "x"}
        get = MagicMock(return_value=_ok_response({"results": [row]}))
        value, out, err = self.call("short_interest", get)
        self.assertEqual(value, {"short_interest": 1000, "avg_daily_volume": 500,
                                 "days_to_cover": 2.0, "settlement_date": "2026-10-31"})
        self.assertEqual((out, err), ("", ""))
        self.assertEqual(get.call_count, 1)
        args, kwargs = get.call_args
        self.assertEqual(args[0], "https://api.massive.com/stocks/v1/short-interest")
        self.assertEqual(kwargs["params"], {"ticker": "AAPL", "limit": 1, "sort": "settlement_date",
                                            "order": "desc", "apiKey": PLANTED})
        self.assertEqual(kwargs["timeout"], 10)
        self.assertNotIn("allow_redirects", kwargs)

    def test_no_results_is_none(self):
        value, out, err = self.call("short_interest", MagicMock(return_value=_ok_response({"results": []})))
        self.assertIsNone(value)
        self.assertEqual((out, err), ("", ""))

    def test_missing_key_returns_none_without_a_request(self):
        os.environ.pop("MASSIVE_API_KEY")
        get = MagicMock()
        value, out, err = self.call("short_interest", get)
        self.assertIsNone(value)
        get.assert_not_called()


class GuardIsArmed(Base):
    """Planted control for the harness itself: the transport guard must bite."""

    def test_unmocked_request_hits_the_guard_not_the_network(self):
        with self.assertRaises(AssertionError) as ctx:
            requests.get("https://example.invalid/never-sent", timeout=1)
        self.assertIn("mock was bypassed", str(ctx.exception))


if __name__ == "__main__":
    unittest.main(verbosity=2)
