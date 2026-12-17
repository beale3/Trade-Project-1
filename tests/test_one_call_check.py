"""
Proof for helm/ingest/one_call_check.py (D-TRADE-049 dispatch, CCD-041).

What this binds:
  1. OK        -- a mocked 200 with one bar prints exactly `ok 200 1`, exit 0.
  2. ONE CALL  -- every path that reaches the network makes exactly one request:
                  15 s timeout, redirects not followed, HTTPS, the key only in the
                  query params.
  3. NO LEAK   -- a PLANTED fake key in the environment plus a mocked failure whose
                  message (or response URL/body) contains that key: neither stdout
                  nor stderr contains it. Each leak test first asserts the planted
                  message really does carry the key, so "absent from the output"
                  is not vacuous.
  4. NO KEY    -- missing or empty MASSIVE_API_KEY prints `fail RuntimeError`,
                  exit 1, and no request is made.
  5. NO FILE / NO ENVIRONMENT ACCESS in the script itself -- runtime (filesystem
                  calls rigged to raise) and source checks.

No network, no provider call, no real key. setUp removes any inherited
MASSIVE_API_KEY inside patch.dict (a developer shell can hold the real one; its
presence is never printed), and replaces requests' transport
(HTTPAdapter.send) with one that raises -- so even if the requests.get mock were
bypassed, nothing could leave this process. GuardIsArmed proves that guard bites.

stdlib unittest (pytest is not installed); self-runs:

    python -I tests/test_one_call_check.py     # exit 0 pass / 1 fail
"""
import ast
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

import requests  # noqa: E402

from helm.ingest import one_call_check as occ  # noqa: E402

# Dots keep this from looking like a real Massive key (and keep leg K quiet).
PLANTED = "FAKE.KEY.PLANTED.0001"
LEAKY_URL = ("https://api.massive.com/v2/aggs/ticker/AAPL/range/1/day/2026-11-02/2026-11-02"
             "?adjusted=false&apiKey=" + PLANTED)


def _no_network(*args, **kwargs):
    raise AssertionError("a real HTTP send was attempted -- the request mock was bypassed")


def _no_files(*args, **kwargs):
    raise AssertionError("one_call_check touched the filesystem")


def code_violations(src):
    """
    Static check over the CODE (AST), not substrings -- the docstring legitimately
    says 'environment'. Returns a list of violations; empty means clean.
    """
    tree = ast.parse(src)
    found = []
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add((node.module or "").split(".")[0])
    found += [f"import {m}" for m in ("os", "logging", "io", "shutil", "tempfile", "dotenv") if m in imported]

    names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    attrs = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    found += [f"name {x}" for x in ("environ", "getenv", "putenv", "open") if x in names | attrs]
    # Never even reads the parts of a response that can echo the key back.
    found += [f"attribute {x}" for x in ("text", "content", "url", "headers", "raise_for_status", "write")
              if x in attrs]

    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
    gets = [c for c in calls if isinstance(c.func, ast.Attribute) and c.func.attr == "get"
            and isinstance(c.func.value, ast.Name) and c.func.value.id == "requests"]
    readers = [c for c in calls if isinstance(c.func, ast.Name) and c.func.id == "require_massive_api_key"]
    if len(gets) != 1:
        found.append(f"requests.get x{len(gets)}")
    if len(readers) != 1:
        found.append(f"require_massive_api_key() x{len(readers)}")
    if "massive_api_key.txt" in src:
        found.append("key-file name")
    return found


def _response(status, payload=None, json_error=None):
    resp = MagicMock()
    resp.status_code = status
    resp.url = LEAKY_URL
    resp.text = '{"echo": "' + PLANTED + '"}'
    if json_error is not None:
        resp.json.side_effect = json_error
    else:
        resp.json.return_value = payload
    resp.raise_for_status.side_effect = requests.exceptions.HTTPError(
        f"{status} Client Error: Unauthorized for url: {LEAKY_URL}")
    return resp


class Base(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("MASSIVE_API_KEY", None)
        guard = patch("requests.adapters.HTTPAdapter.send", side_effect=_no_network)
        guard.start()
        self.addCleanup(guard.stop)

    def run_main(self, get_mock):
        out, err = io.StringIO(), io.StringIO()
        with patch.object(occ.requests, "get", get_mock), redirect_stdout(out), redirect_stderr(err):
            code = occ.main()
        return code, out.getvalue(), err.getvalue()

    def assert_no_leak(self, out, err):
        self.assertNotIn(PLANTED, out)
        self.assertNotIn(PLANTED, err)
        self.assertNotIn("apiKey", out + err)
        self.assertNotIn("api.massive.com", out + err)


class OkPath(Base):
    def setUp(self):
        super().setUp()
        os.environ["MASSIVE_API_KEY"] = PLANTED
        self.get = MagicMock(return_value=_response(200, {"resultsCount": 1, "results": [{"c": 1.0}]}))
        self.code, self.out, self.err = self.run_main(self.get)

    def test_prints_exactly_one_ok_line_and_exits_0(self):
        self.assertEqual(self.code, 0)
        self.assertEqual(self.out, "ok 200 1\n")
        self.assertEqual(self.err, "")

    def test_never_prints_the_key(self):
        self.assert_no_leak(self.out, self.err)

    def test_exactly_one_request_with_the_dispatched_shape(self):
        self.assertEqual(self.get.call_count, 1)
        args, kwargs = self.get.call_args
        url = args[0]
        self.assertTrue(url.startswith("https://api.massive.com/"))
        self.assertIn(f"/ticker/{occ.TICKER}/range/1/day/{occ.DAY}/{occ.DAY}", url)
        self.assertEqual(kwargs["timeout"], 15)
        self.assertIs(kwargs["allow_redirects"], False)
        self.assertEqual(kwargs["params"]["apiKey"], PLANTED)  # the key goes only here

    def test_zero_rows_is_reported_not_hidden(self):
        get = MagicMock(return_value=_response(200, {"resultsCount": 0}))
        code, out, err = self.run_main(get)
        self.assertEqual((code, out), (0, "ok 200 0\n"))
        self.assertEqual(get.call_count, 1)


class NoLeakOnFailure(Base):
    def setUp(self):
        super().setUp()
        os.environ["MASSIVE_API_KEY"] = PLANTED

    def _check_exception(self, exc, expected_name):
        self.assertIn(PLANTED, str(exc))  # the planted message really carries the key
        get = MagicMock(side_effect=exc)
        code, out, err = self.run_main(get)
        self.assertEqual(code, 1)
        self.assertEqual(out, f"fail {expected_name}\n")
        self.assertEqual(get.call_count, 1)
        self.assert_no_leak(out, err)

    def test_connection_error_message_with_key(self):
        self._check_exception(
            requests.exceptions.ConnectionError(f"Max retries exceeded with url: {LEAKY_URL}"),
            "ConnectionError")

    def test_http_error_message_with_key(self):
        self._check_exception(
            requests.exceptions.HTTPError(f"401 Client Error: Unauthorized for url: {LEAKY_URL}"),
            "HTTPError")

    def test_timeout_message_with_key(self):
        self._check_exception(
            requests.exceptions.ReadTimeout(f"Read timed out. (url: {LEAKY_URL})"), "ReadTimeout")

    def test_non_200_prints_status_only(self):
        for status in (401, 403, 429, 500, 301):
            with self.subTest(status=status):
                get = MagicMock(return_value=_response(status))
                code, out, err = self.run_main(get)
                self.assertEqual((code, out), (1, f"fail {status}\n"))
                self.assertEqual(get.call_count, 1)
                self.assert_no_leak(out, err)

    def test_unparseable_body_prints_class_only(self):
        bad = ValueError(f"Expecting value: body was {PLANTED}")
        self.assertIn(PLANTED, str(bad))
        get = MagicMock(return_value=_response(200, json_error=bad))
        code, out, err = self.run_main(get)
        self.assertEqual((code, out), (1, "fail ValueError\n"))
        self.assertEqual(get.call_count, 1)
        self.assert_no_leak(out, err)


class NoKey(Base):
    def test_missing_key_fails_without_a_request(self):
        get = MagicMock()
        code, out, err = self.run_main(get)
        self.assertEqual((code, out, err), (1, "fail RuntimeError\n", ""))
        get.assert_not_called()

    def test_empty_key_fails_without_a_request(self):
        os.environ["MASSIVE_API_KEY"] = ""
        get = MagicMock()
        code, out, err = self.run_main(get)
        self.assertEqual((code, out), (1, "fail RuntimeError\n"))
        get.assert_not_called()


class NoFileNoEnvironmentAccess(Base):
    def test_runtime_never_touches_the_filesystem(self):
        os.environ["MASSIVE_API_KEY"] = PLANTED
        get = MagicMock(return_value=_response(200, {"results": [{"c": 1.0}]}))
        with patch("builtins.open", side_effect=_no_files), patch("io.open", side_effect=_no_files), \
                patch("os.path.isfile", side_effect=_no_files), patch("os.path.exists", side_effect=_no_files):
            code, out, err = self.run_main(get)
        self.assertEqual((code, out), (0, "ok 200 1\n"))

    def test_code_reads_no_file_and_never_touches_the_environment(self):
        with open(occ.__file__, encoding="utf-8") as f:  # our own source, not a key file
            src = f.read()
        self.assertEqual(code_violations(src), [])

    def test_checker_bites_on_a_planted_bad_script(self):
        """LL-48: the static check must fail on the defects it claims to catch."""
        planted = (
            "import os\nimport requests\n"
            "key = os.environ['MASSIVE_API_KEY']\n"
            "open('k.txt').read()\n"
            "r = requests.get('u', params={'apiKey': key})\n"
            "print(r.text)\n"
            "requests.get('u2')\n"
        )
        found = code_violations(planted)
        for expected in ("import os", "name environ", "name open", "attribute text",
                         "requests.get x2", "require_massive_api_key() x0"):
            with self.subTest(expected=expected):
                self.assertIn(expected, found)


class GuardIsArmed(Base):
    """Planted control for the harness itself: the transport guard must bite."""

    def test_unmocked_request_hits_the_guard_not_the_network(self):
        with self.assertRaises(AssertionError) as ctx:
            requests.get("https://example.invalid/never-sent", timeout=1)
        self.assertIn("mock was bypassed", str(ctx.exception))


if __name__ == "__main__":
    unittest.main(verbosity=2)
