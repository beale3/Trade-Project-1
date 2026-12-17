"""
Proof for the timeout on docs/guardrail-v2.1/code/massive_ingestion.py's request
(ledger item 34, sweep residual 1).

What this binds: MassiveClient.get_filings passes timeout=15 to its one request,
and nothing else about the request changed -- the URL, the Authorization/Accept
headers and the params are pinned as they were. The file lives under docs/ (not
a package), so it is loaded by path; it has no import side effects.

No network: requests.get is mocked, and requests' transport (HTTPAdapter.send) is
stubbed to raise. The key is a planted fake passed in directly.

stdlib unittest; run as a file:

    python -I tests/test_massive_ingestion_timeout.py     # exit 0 pass / 1 fail
"""
import importlib.util
import os
import sys
import unittest
from unittest.mock import MagicMock, patch

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(REPO_ROOT, "docs", "guardrail-v2.1", "code", "massive_ingestion.py")

PLANTED = "FAKE.KEY.PLANTED.0005"


def _load():
    spec = importlib.util.spec_from_file_location("massive_ingestion_under_test", PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _no_network(*args, **kwargs):
    raise AssertionError("a real HTTP send was attempted -- the request mock was bypassed")


class RequestShape(unittest.TestCase):
    def setUp(self):
        guard = patch("requests.adapters.HTTPAdapter.send", side_effect=_no_network)
        guard.start()
        self.addCleanup(guard.stop)
        self.mod = _load()

    def _call(self):
        resp = MagicMock()
        resp.raise_for_status.return_value = None
        resp.json.return_value = []
        get = MagicMock(return_value=resp)
        client = self.mod.MassiveClient(self.mod.MassiveConfig(api_key=PLANTED, base_url="https://api.massive.com"))
        with patch.object(self.mod.requests, "get", get):
            result = client.get_filings("AAPL", limit=3)
        self.assertEqual(result, [])
        self.assertEqual(get.call_count, 1)
        return get.call_args

    def test_timeout_is_passed(self):
        _, kwargs = self._call()
        self.assertEqual(kwargs.get("timeout"), 15)

    def test_rest_of_the_request_unchanged(self):
        args, kwargs = self._call()
        self.assertEqual(args, ("https://api.massive.com/filings",))
        self.assertEqual(kwargs["headers"], {"Authorization": f"Bearer {PLANTED}", "Accept": "application/json"})
        self.assertEqual(kwargs["params"], {"symbol": "AAPL", "limit": 3})
        self.assertEqual(set(kwargs), {"headers", "params", "timeout"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
