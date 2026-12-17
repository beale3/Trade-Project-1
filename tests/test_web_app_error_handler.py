"""
Proof for tools/web/app.py's error handler (ledger item 34, sweep residual 3).

Without a handler of its own, Flask's default logs an unhandled exception's full
traceback -- message included -- and a provider error's message can carry the
request URL with the key in its query string. The handler logs and answers with
the exception's class name only.

What this binds:
  1. NO LEAK    -- a real route (POST /api/scan, GET /api/health) is made to raise
                   an exception whose message carries a PLANTED fake key, through
                   Flask's test client. The key, "apiKey" and the provider host
                   appear in neither the response (body or headers), the captured
                   log records, nor the default log handler's stderr output. The
                   answer is 500 {"error": "<ClassName>"} and the log names the
                   class and the path. Each test first asserts the planted message
                   carries the key.
  2. UNCHANGED  -- normal responses: /api/health 200 + presence flag, /api/scan
                   400 on no tickers, /api/scan 200 passthrough of the serializer's
                   payload, 404 on an unknown path and 405 on a wrong method (HTTP
                   errors are not turned into 500s).

No network, no scan: scan_service.run_scan / the key resolver are mocked, the
server is never started (app.py only starts it under __main__), and requests'
transport (HTTPAdapter.send) is stubbed to raise. Any inherited real
MASSIVE_API_KEY is removed inside patch.dict first.

stdlib unittest; run as a file:

    python -I tests/test_web_app_error_handler.py     # exit 0 pass / 1 fail
"""
import io
import os
import sys
import unittest
from contextlib import redirect_stderr
from unittest.mock import patch

# Keep matplotlib headless: the app imports the scanner, which pulls in pyplot.
os.environ.setdefault("MPLBACKEND", "Agg")
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

from tools.web import app as web  # noqa: E402

# Dots keep this from looking like a real Massive key (and keep leg K quiet).
PLANTED = "FAKE.KEY.PLANTED.0004"
HOST = "api.massive.com"
LEAKY = "Massive request failed for url: https://" + HOST + "/v2/aggs/ticker/AAPL?apiKey=" + PLANTED


def _no_network(*args, **kwargs):
    raise AssertionError("a real HTTP send was attempted -- the request mock was bypassed")


class Base(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("MASSIVE_API_KEY", None)
        guard = patch("requests.adapters.HTTPAdapter.send", side_effect=_no_network)
        guard.start()
        self.addCleanup(guard.stop)
        self.assertFalse(web.app.testing)  # exceptions must reach the handler, not propagate to the test
        self.client = web.app.test_client()

    def assert_clean(self, *texts):
        for text in texts:
            for needle in (PLANTED, "apiKey", HOST):
                self.assertNotIn(needle, text)


class NoLeak(Base):
    def _raise_through(self, target, method, path, **kwargs):
        exc = RuntimeError(LEAKY)
        self.assertIn(PLANTED, str(exc))  # the planted failure really carries the key
        with patch(target, side_effect=exc):
            err = io.StringIO()
            with redirect_stderr(err), self.assertLogs(web.app.logger, level="DEBUG") as logs:
                resp = getattr(self.client, method)(path, **kwargs)
        return resp, logs, err.getvalue()

    def _check(self, resp, logs, err, path):
        self.assertEqual(resp.status_code, 500)
        self.assertEqual(resp.get_json(), {"error": "RuntimeError"})
        headers = "\n".join(f"{k}: {v}" for k, v in resp.headers.items())
        self.assert_clean(resp.get_data(as_text=True), headers, "\n".join(logs.output), err)
        self.assertTrue(any("RuntimeError" in line and path in line for line in logs.output),
                        "the handler must log the class name and the path")

    def test_scan_route_raising(self):
        resp, logs, err = self._raise_through("tools.web.scan_service.run_scan", "post", "/api/scan",
                                              json={"tickers": ["AAPL"]})
        self._check(resp, logs, err, "/api/scan")

    def test_health_route_raising(self):
        resp, logs, err = self._raise_through("tools.web.app._resolve_massive_api_key", "get", "/api/health")
        self._check(resp, logs, err, "/api/health")

    def test_default_log_handler_output_is_clean(self):
        """Without assertLogs swapping handlers: what Flask's own stderr handler actually writes."""
        exc = RuntimeError(LEAKY)
        err = io.StringIO()
        with patch("tools.web.scan_service.run_scan", side_effect=exc), redirect_stderr(err):
            resp = self.client.post("/api/scan", json={"tickers": ["AAPL"]})
        self.assertEqual(resp.status_code, 500)
        self.assertIn("RuntimeError", err.getvalue())
        self.assert_clean(err.getvalue())
        self.assertNotIn("Traceback", err.getvalue())


class NormalResponsesUnchanged(Base):
    def test_health_reports_presence_only(self):
        resp = self.client.get("/api/health")
        self.assertEqual((resp.status_code, resp.get_json()), (200, {"ok": True, "massiveKeyPresent": False}))
        os.environ["MASSIVE_API_KEY"] = PLANTED
        resp = self.client.get("/api/health")
        self.assertEqual((resp.status_code, resp.get_json()), (200, {"ok": True, "massiveKeyPresent": True}))
        self.assert_clean(resp.get_data(as_text=True))

    def test_scan_without_tickers_is_400(self):
        resp = self.client.post("/api/scan", json={})
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.get_json(), {"error": "tickers is required and must be a non-empty array of strings"})

    def test_scan_success_passes_the_serializer_payload_through(self):
        with patch("tools.web.scan_service.run_scan", return_value=[]) as run, \
                patch("tools.web.serialize.build_scan_response", return_value={"sentinel": 1}):
            resp = self.client.post("/api/scan", json={"tickers": ["AAPL"]})
        self.assertEqual((resp.status_code, resp.get_json()), (200, {"sentinel": 1}))
        self.assertEqual(run.call_args.kwargs["tickers"], ["AAPL"])

    def test_unknown_path_stays_404(self):
        resp = self.client.get("/no-such-route")
        self.assertEqual(resp.status_code, 404)
        self.assertNotEqual(resp.get_json(silent=True), {"error": "NotFound"})

    def test_wrong_method_stays_405(self):
        self.assertEqual(self.client.put("/api/health").status_code, 405)
        self.assertEqual(self.client.delete("/api/scan").status_code, 405)

    def test_get_on_post_route_stays_404(self):
        # Pre-existing: static_url_path="" gives a catch-all GET static route, so GET /api/scan
        # is a missing static file (404), not a 405 -- same codes before and after the handler.
        self.assertEqual(self.client.get("/api/scan").status_code, 404)


class GuardIsArmed(Base):
    """Planted control for the harness itself: the transport guard must bite."""

    def test_unmocked_request_hits_the_guard_not_the_network(self):
        import requests
        with self.assertRaises(AssertionError) as ctx:
            requests.get("https://example.invalid/never-sent", timeout=1)
        self.assertIn("mock was bypassed", str(ctx.exception))


if __name__ == "__main__":
    unittest.main(verbosity=2)
