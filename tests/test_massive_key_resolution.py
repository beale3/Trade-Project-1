"""
Proof for the HELM key-reader change (ledger item 20 / CCD-025 sec-2, Dec 2026).

What this binds:
  1. PRESENT   -- with MASSIVE_API_KEY set, _resolve_massive_api_key() and
                  require_massive_api_key() both return exactly that value.
  2. ABSENT    -- with the variable removed, the soft resolver returns None and
                  the strict reader raises RuntimeError naming MASSIVE_API_KEY.
  3. NO VALUE  -- the raised message never contains a key value.
  4. NO FILE   -- with builtins.open and os.path.isfile rigged to fail loudly if
                  anything calls them, (1) and (2) still hold. This is the real
                  point of the change: the key-file read path is gone, not merely
                  unreachable because a file happens to be absent in this clone.
  5. EMPTY     -- MASSIVE_API_KEY="" is treated as absent, not as a valid key.

No network, no provider call, no real key. Every test removes the inherited
MASSIVE_API_KEY from a COPY of the environment first (patch.dict snapshots and
restores it), because a developer shell legitimately has the real one exported
by the launcher -- a test that passed only because the real key was present
would be exactly the vacuous green LL-48 is about.

Written with stdlib unittest rather than pytest's monkeypatch: pytest is not
installed in the validated environment (sec-A of harness-design.md) and adding a
dependency is a toolchain change for the Lead to approve, not a side effect of a
key-reader fix. unittest.mock.patch.dict gives the same isolation. The file is
named test_*.py so pytest discovers it unchanged once the unit-test gate leg is
wired, and it self-runs today:

    python -I tests/test_massive_key_resolution.py     # exit 0 pass / 1 fail
"""
import os
import sys
import unittest
from unittest.mock import patch

# Keep matplotlib headless: importing the scanner pulls in pyplot.
os.environ.setdefault("MPLBACKEND", "Agg")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.rolling_watchlist import (  # noqa: E402
    _resolve_massive_api_key,
    require_massive_api_key,
)

DUMMY = "DUMMY-NOT-A-KEY"


def _boom(*args, **kwargs):  # pragma: no cover - only runs if the test fails
    raise AssertionError(
        "key resolution touched the filesystem -- the key-file read path is supposed "
        "to be deleted (ledger item 20)"
    )


class KeyPresent(unittest.TestCase):
    def test_soft_resolver_returns_the_env_value(self):
        with patch.dict(os.environ, {"MASSIVE_API_KEY": DUMMY}):
            self.assertEqual(_resolve_massive_api_key(), DUMMY)

    def test_strict_reader_returns_the_env_value(self):
        with patch.dict(os.environ, {"MASSIVE_API_KEY": DUMMY}):
            self.assertEqual(require_massive_api_key(), DUMMY)


class KeyAbsent(unittest.TestCase):
    def setUp(self):
        # patch.dict restores on exit; pop the inherited real value inside the copy.
        self._env = patch.dict(os.environ)
        self._env.start()
        self.addCleanup(self._env.stop)
        os.environ.pop("MASSIVE_API_KEY", None)

    def test_soft_resolver_returns_none(self):
        self.assertIsNone(_resolve_massive_api_key())

    def test_strict_reader_raises_naming_the_variable(self):
        with self.assertRaises(RuntimeError) as ctx:
            require_massive_api_key()
        self.assertIn("MASSIVE_API_KEY", str(ctx.exception))

    def test_raised_message_carries_no_key_value(self):
        with self.assertRaises(RuntimeError) as ctx:
            require_massive_api_key()
        msg = str(ctx.exception)
        self.assertNotIn(DUMMY, msg)
        # Also guard the regression where a caller interpolates the value it just
        # failed to read: the message must name the variable, not assign it.
        self.assertNotIn("MASSIVE_API_KEY=", msg)

    def test_empty_string_counts_as_absent(self):
        os.environ["MASSIVE_API_KEY"] = ""
        self.assertIsNone(_resolve_massive_api_key())
        with self.assertRaises(RuntimeError):
            require_massive_api_key()


class NeverReadsAFile(unittest.TestCase):
    """The load-bearing one: no filesystem access on either path, present or absent."""

    def setUp(self):
        self._env = patch.dict(os.environ)
        self._env.start()
        self.addCleanup(self._env.stop)
        os.environ.pop("MASSIVE_API_KEY", None)
        for target in ("builtins.open", "os.path.isfile", "os.path.exists", "io.open"):
            p = patch(target, side_effect=_boom)
            p.start()
            self.addCleanup(p.stop)

    def test_absent_case_does_not_touch_the_filesystem(self):
        self.assertIsNone(_resolve_massive_api_key())
        with self.assertRaises(RuntimeError) as ctx:
            require_massive_api_key()
        self.assertIn("MASSIVE_API_KEY", str(ctx.exception))

    def test_present_case_does_not_touch_the_filesystem(self):
        os.environ["MASSIVE_API_KEY"] = DUMMY
        self.assertEqual(_resolve_massive_api_key(), DUMMY)
        self.assertEqual(require_massive_api_key(), DUMMY)


class StrictReaderIsWhatIngestUses(unittest.TestCase):
    """helm/ingest/massive.py's hard paths must bind to the STRICT reader, not the
    soft one -- a real-data pull that silently skips is the failure mode here."""

    def test_ingest_imports_the_strict_reader(self):
        path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "helm", "ingest", "massive.py",
        )
        with open(path, encoding="utf-8") as f:  # our own source, not a key file
            src = f.read()
        self.assertIn("from tools.rolling_watchlist import require_massive_api_key", src)
        self.assertNotIn("_resolve_massive_api_key()", src)
        self.assertNotIn("massive_api_key.txt", src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
