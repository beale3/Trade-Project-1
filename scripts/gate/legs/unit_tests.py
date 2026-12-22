"""
Unit-tests leg (DevOps/B3, ledger item 30, Dec 2026) -- runs exactly the suites NAMED in SUITES below,
with stdlib unittest. Since CCD-085/086 (2026-12-22) that is two:

  * tests/test_massive_key_resolution.py -- the 9-test key-reader proof from ledger item 20;
  * tests/test_abcd_causal.py -- the 6-test proof that tools/rolling_watchlist.py detect_abcd_pattern
    does not look ahead (CCD-085).

Nothing else is run: not the other files under tests/, not any file found by a pattern. The suites are
NAMED, not discovered, for the same reason leg 3's targets are declared rather than computed (item 27):
discovery would let a new file -- or a renamed one -- change what the gate runs without anyone deciding
it. Each suite runs in its own child, and every suite runs even when an earlier one is RED. Adding a
suite to this leg is a reviewed edit to SUITES below, and its path goes into
repo_files.SHIPPED_TARGETS in the same commit (harness-design.md B.1).

pytest is not used. It is not installed; whether to install it is a separate toolchain decision, not
yet taken. unittest is in the standard library.

DEPENDENCY (CCD-086): BOTH suites import tools/rolling_watchlist.py, which imports numpy, pandas and
matplotlib at module level. So this leg needs all three in the interpreter that runs the gate. That is
not new with the abcd suite: the key suite has imported the scanner since item 20, so the leg has needed
them since it armed (item 30); it was not written down until CCD-086. Without any of them a suite cannot
be imported and the leg is RED ("cannot be imported -- ModuleNotFoundError ..."), never a SKIP: there is
no code path here that turns a missing dependency into a skip, and neither suite guards its imports
(shown by planting an unimportable pandas: both suites RED, exit 1). The child sets MPLBACKEND=Agg
unless the caller set it, so no display is needed.

Verdict -- RED (exit 1) on any of:
  * a suite cannot be imported (syntax error, failing import -- including a missing numpy, pandas or
    matplotlib -- or an error at module level);
  * any test fails or errors, or a test marked expectedFailure unexpectedly passes;
  * no test executed: zero tests collected, or every collected test skipped (LL-48);
  * the executed count is not EXACTLY the suite's expected count in SUITES, or any test is skipped
    (ledger item 32, CCD-044 sec. 5);
  * any test is marked @unittest.expectedFailure and fails. unittest reports that as a success that
    counts as executed and not as skipped, so without this rule one decorator line plus a broken code
    path would satisfy the count -- the same one-line disarm as a skip, found while closing item 32;
  * the child process dies, times out, or does not report a result.

ADDING OR REMOVING A TEST IN A NAMED SUITE MEANS EDITING ITS COUNT IN SUITES BELOW, in the same commit.
A SKIPPED or EXPECTED-FAILURE test is RED whatever the count says: no count makes either green. That is
deliberate, not friction. Item 30 shipped with "one skip stays green", and QA's closing
check (QA-4b) showed what that costs: a one-line @unittest.skip on NeverReadsAFile -- the two tests that
are the whole point of the item-20 change -- left the gate at exit 0, "7 executed, 2 skipped". A deleted
test stayed green the same way. The signal was a number in the transcript, not the exit code. Now the
count is the contract, so dropping a load-bearing test is a visible, reviewed edit to this file instead
of a silent change to the suite.

How it runs: in a CHILD process, always under `python -I`, whatever mode the gate itself runs in. So
run.py and standalone, normal and -I, all execute each suite the same way and reach the same verdict.
The child also keeps the key suite's patches of builtins.open / os.environ out of the gate's own process.

The child's environment is a copy of the gate's with MASSIVE_API_KEY REMOVED (popped by name; the value
is never read or printed). The key suite already clears the key inside patch.dict for every test; this is
the second layer, so a future test that forgets to cannot pass off the developer's real key (LL-48) and
cannot reach the provider with it (CCD-038).

Usage:
    python scripts/gate/legs/unit_tests.py      # exit 0 GREEN / 1 RED
"""

import json
import os
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
LEG_ID = "unit tests"

# Named suite -> the EXACT number of tests it must execute, with none skipped (ledger item 32). Change a
# count only in the same commit that changes the suite, and say why in that commit.
SUITES = {
    "tests/test_massive_key_resolution.py": 9,  # KeyPresent 2, KeyAbsent 4, NeverReadsAFile 2,
                                                # StrictReaderIsWhatIngestUses 1
    "tests/test_abcd_causal.py": 6,             # AbcdCausal 6 (CCD-085/086)
}

# This leg's own binding to the committed tree, checked before the child is started and independent of
# repo_files.SHIPPED_TARGETS -- the REQUIRED_TRACKED pattern from leg 3 (ledger item 28). It fits for
# the same reason: this leg EXECUTES a file, so "is the code I am about to run the code this commit
# ships?" is its question too. Without it, renaming this leg's manifest key and un-indexing the suite
# would let the gate run an untracked suite and print PASS -- item 28's defect, one leg over.
REQUIRED_TRACKED = tuple(SUITES)

CHILD_TIMEOUT_S = 300
RESULT_TAG = "GATE-UNIT-RESULT "

try:  # imported as legs.unit_tests by scripts/gate/run.py
    from . import repo_files
except ImportError:  # run directly; -I keeps the script's own folder off sys.path (see leg 3, CCD-019)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import repo_files


# Runs inside the child. Loads the suite BY PATH (no discovery), runs it, and reports counts as one
# tagged JSON line on stdout. Test chatter goes to stderr. Any failure to import is reported as such,
# not as a crash, so the parent can name the cause.
#
# The module is registered in sys.modules BEFORE it executes. unittest finds setUpModule/tearDownModule
# through sys.modules[test.__module__] and silently skips them when the lookup misses -- found by this
# leg's own control (f): without the registration a suite whose setUpModule raised SkipTest ran all
# nine tests anyway, and a suite that needed module-level setup would have run without it.
_CHILD = r"""
import importlib.util, json, sys, traceback, unittest
path, root = sys.argv[1], sys.argv[2]
sys.path.insert(0, root)
tag = sys.argv[3]
try:
    spec = importlib.util.spec_from_file_location("_gate_unit_suite", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
except BaseException as e:
    traceback.print_exc()
    print(tag + json.dumps({"import_error": type(e).__name__ + ": " + str(e)}), flush=True)
    sys.exit(0)
loader = unittest.TestLoader()
suite = loader.loadTestsFromModule(mod)
r = unittest.TextTestRunner(stream=sys.stderr, verbosity=2).run(suite)
print(tag + json.dumps({
    "run": r.testsRun, "skipped": len(r.skipped), "failures": len(r.failures),
    "errors": len(r.errors), "unexpected_successes": len(r.unexpectedSuccesses),
    "expected_failures": len(r.expectedFailures), "loader_errors": len(loader.errors),
}), flush=True)
"""


def missing_own_targets():
    """Files from REQUIRED_TRACKED that are not tracked. Independent of SHIPPED_TARGETS by design."""
    return tuple(p for p in REQUIRED_TRACKED if not repo_files.tracked(p))


def run_suite(relpath, expected):
    """Run one suite in an isolated child; it must execute exactly `expected` tests. Returns (ok, lines)."""
    env = dict(os.environ)
    env.pop("MASSIVE_API_KEY", None)  # removed by name; the value is never read
    env.setdefault("MPLBACKEND", "Agg")
    try:
        proc = subprocess.run(
            [sys.executable, "-I", "-c", _CHILD, os.path.join(REPO_ROOT, relpath), REPO_ROOT, RESULT_TAG],
            cwd=REPO_ROOT, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=CHILD_TIMEOUT_S,
        )
    except subprocess.TimeoutExpired:
        return False, [f"FAIL: {relpath}: timed out after {CHILD_TIMEOUT_S}s"]

    tail = [ln for ln in proc.stderr.splitlines() if ln.strip()][-15:]
    results = [ln[len(RESULT_TAG):] for ln in proc.stdout.splitlines() if ln.startswith(RESULT_TAG)]
    if proc.returncode != 0 or len(results) != 1:
        return False, [f"FAIL: {relpath}: child exited {proc.returncode} without a result"] + tail
    res = json.loads(results[0])

    if "import_error" in res:
        return False, [f"FAIL: {relpath}: cannot be imported -- {res['import_error']}"] + tail
    # Clamped at 0: a setUpModule SkipTest is reported as one skip with zero tests run, which would
    # otherwise print as "-1 executed" -- a number the transcript must never show.
    executed = max(0, res["run"] - res["skipped"])
    bad = res["failures"] + res["errors"] + res["unexpected_successes"] + res["loader_errors"]
    summary = (f"{res['run']} collected, {executed} executed, {res['skipped']} skipped, "
               f"{res['failures']} failed, {res['errors']} errors, "
               f"{res['unexpected_successes']} unexpected successes, {res['expected_failures']} expected failures, "
               f"{res['loader_errors']} loader errors")
    if bad:
        return False, [f"FAIL: {relpath}: {summary}"] + tail
    if executed == 0:
        return False, [f"FAIL: {relpath}: no test executed ({summary}) -- a suite that ran nothing proved nothing"]
    if executed != expected or res["skipped"] != 0 or res["expected_failures"] != 0:
        return False, [f"FAIL: {relpath}: expected exactly {expected} executed, 0 skipped and 0 expected "
                       f"failures, got {summary} -- a changed test count needs a reviewed edit to SUITES "
                       f"(ledger item 32)"]
    return True, [f"PASS: {relpath}: {summary} (expected {expected})"]


def main_check():
    # Both bindings BEFORE the child starts, so an untracked suite is never executed (items 27, 28).
    missing = tuple(dict.fromkeys(repo_files.missing_shipped_targets(LEG_ID) + missing_own_targets()))
    if missing:
        print(f"unit-tests leg: RED -- required suite(s) not tracked: {', '.join(missing)}.")
        print("  A leg whose target has shipped must arm or FAIL, never SKIP (ledger items 27, 28, 30).")
        return 1
    ok = True
    for relpath, expected in SUITES.items():
        suite_ok, lines = run_suite(relpath, expected)
        ok = ok and suite_ok
        for line in lines:
            print(f"  {line}")
    if ok:
        print("unit-tests leg: GREEN -- every named suite ran and passed (stdlib unittest, child under -I).")
        return 0
    print("unit-tests leg: RED -- see above.")
    return 1


if __name__ == "__main__":
    sys.exit(main_check())
