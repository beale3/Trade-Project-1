"""
Gate leg 3 -- CV reproducibility (QA VERIFIER tier; DevOps wires per Stage-4, F-1).

QA's Stage-3 report (docs/roles/qa/stage3-reproducibility-report.md S3) proved that no armed check in
this repo actually imports and exercises the shipped `helm/validation/engine/` code: AIQ's Stage-2
audit deliberately never imports it (NN-3, builder != judge -- correct for AIQ). QA showed this
concretely by reverting AI/ML's Finding-1 fix in `leg_b.py`, working tree only, and re-running the
audit -- it still reported 8/8 PASS, exit 0. The fixes are real and correct in the shipped code (QA
independently confirmed that too, S4); the gap is coverage, not correctness.

This leg closes that gap. It is the one place in the chain allowed to import the real engine: DevOps
is neither the builder (AI/ML) nor the judge (AIQ) of the engine's correctness, so importing it here
does not violate NN-3 -- this leg is a mechanical regression trip-wire, not a second independent audit.
The fixture values below are QA's OWN already-independently-reproduced numbers (S4), not re-derived
here; re-deriving them would just be a second audit, which is AIQ's job and already done twice
(AIQ's original + QA's reproduction).

What this leg binds: the engine's OUTPUT on QA's fixtures, the 4-state verdict enum, the floor's
shape (either side can trip it -- D-TRADE-044) and the floor's exact VALUE (29 is below it, 30 is on
it, and on it clears -- added for F-4, which showed the value itself was unbound).

Leg 3 has no SKIP state (ledger item 27, Dec 2026). It used to decide its own arming by asking whether
the engine was present, so un-indexing `leg_b.py` disarmed the one check on the engine and the gate
still passed. Its targets are now declared shipped in legs/repo_files.py and a missing one is RED.

That declaration is no longer the ONLY binding (ledger item 28 / CCD-024, Dec 2026): leg 3 also checks
REQUIRED_TRACKED, its own list of the files it imports, so renaming its key in the manifest cannot
switch the check off. Both are verified before the engine is imported, never after.

Usage:
    python scripts/gate/legs/cv_reproducibility.py            # exit 0 (PASS) / 1 (FAIL -- incl. engine absent)
    python scripts/gate/legs/cv_reproducibility.py --selftest  # negative control: reproduces exactly what
                                                                 # QA did by hand (S3) -- temporarily reintroduce
                                                                 # the pre-fix Finding-1 bug in leg_b.py (working
                                                                 # tree only, via `git checkout --` to revert),
                                                                 # prove this leg goes RED, then prove GREEN again.
"""
import importlib
import os
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
LEG_ID = "3"
LEG_B_RELPATH = "helm/validation/engine/leg_b.py"   # also the self-test's patch target
BAR_RELPATH = "helm/validation/engine/bar.py"

# The files THIS leg imports and therefore must verify against the committed tree. Checked leg-side,
# deliberately NOT read from repo_files.SHIPPED_TARGETS (ledger item 28 / CCD-024, SEV4).
#
# Item 27 bound leg 3 to its targets through the manifest alone, which made the manifest a single point
# of failure: CCD showed that renaming leg 3's key in SHIPPED_TARGETS and un-indexing leg_b.py left the
# gate reporting `leg 3 ARMED -> PASS` at exit 0 -- an AFFIRMATIVE green produced by importing and
# executing a file that is not in the commit. That is worse than the SKIP item 27 fixed, because a SKIP
# is at least exit-visible. One line of manifest edit silenced the only check on the engine.
#
# So the binding is doubled on purpose, and the two halves fail for different reasons: the manifest
# answers "has this leg's target shipped?" (a project-level declaration, enforced in the runner for
# every leg), and this list answers "is the code I am about to import the code this commit ships?" (a
# question only this leg can ask, because only this leg knows what it imports). Disarming leg 3 now
# takes edits in two files instead of one, and both are code review surfaces.
#
# bar.py is included, which CCD left to me: leg 3 imports it and calls clearance_verdict on it in every
# verdict case, so "the file I verify must be the file the commit ships" applies to it exactly as it
# does to leg_b.py. Leaving it out would close half the hole -- rename the key, un-index bar.py, and
# the leg would still run its floor cases against an untracked engine file.
REQUIRED_TRACKED = (LEG_B_RELPATH, BAR_RELPATH)

if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

try:  # imported as legs.cv_reproducibility by scripts/gate/run.py
    from . import repo_files
except ImportError:  # run directly: python scripts/gate/legs/cv_reproducibility.py
    # This leg's own folder must go on sys.path explicitly. Python puts the script's directory there
    # automatically, but NOT under isolated mode (`python -I`), and this repo's own operating guidance
    # calls for `-I` when running Python over untrusted input -- so the isolated case is a real one,
    # not a curiosity (CCD's follow-up 1, SEV4, Dec 2026). Without it the fallback raised
    # ModuleNotFoundError and `--selftest` exited 1 BEFORE testing anything: at the exit-code level
    # that is indistinguishable from a negative control that failed to bite, which is precisely the
    # confusion a VERIFIER-tier leg exists to prevent. run.py was never affected (it sets its own path).
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import repo_files


def _import_fresh(module_name):
    """Import, or reload if already imported this process (needed for --selftest, which edits leg_b.py
    on disk mid-process and must re-read it, not serve a stale cached module)."""
    if module_name in sys.modules:
        importlib.reload(sys.modules[module_name])
    else:
        importlib.import_module(module_name)
    return sys.modules[module_name]


def run_checks():
    """Import the real shipped engine and re-run QA's own reproduced fixtures against it.
    Returns (ok: bool, lines: list[str]). Never raises -- every check is caught and reported."""
    import numpy as np

    leg_b = _import_fresh("helm.validation.engine.leg_b")
    bar_mod = _import_fresh("helm.validation.engine.bar")

    lines = []
    ok = True

    # QA S4 fixture 1: 35 trades, one dominant outlier -- must NOT clear (post Finding-1 fix).
    n = 35
    y_t = np.full(n, 0.0)
    y_f = np.full(n, 0.001)
    y_t[-1] = 0.10
    y_f[-1] = 0.0
    r1 = leg_b._loo_paired(y_t, y_f)
    exp1 = {"full_sample_diff": 0.001886, "pct_loo_estimates_agreeing": 97.1, "beats_naive_baseline": False}
    if (
        abs(r1["full_sample_diff"] - exp1["full_sample_diff"]) < 1e-6
        and abs(r1["pct_loo_estimates_agreeing"] - exp1["pct_loo_estimates_agreeing"]) < 0.05
        and r1["beats_naive_baseline"] == exp1["beats_naive_baseline"]
    ):
        lines.append(f"PASS: outlier fixture reproduces QA's numbers ({r1})")
    else:
        ok = False
        lines.append(f"FAIL: outlier fixture MISMATCH -- expected {exp1}, shipped engine returned {r1}")

    # QA S4 fixture 2: 40 trades, uniform outlier-free advantage -- must still clear (fix doesn't overcorrect).
    rng = np.random.RandomState(999)
    y_f2 = rng.normal(0.0, 0.01, 40)
    y_t2 = y_f2 + 0.005
    r2 = leg_b._loo_paired(y_t2, y_f2)
    if (
        abs(r2["full_sample_diff"] - 0.005) < 1e-3
        and r2["pct_loo_estimates_agreeing"] == 100.0
        and r2["beats_naive_baseline"] is True
    ):
        lines.append(f"PASS: no-outlier fixture still clears ({r2})")
    else:
        ok = False
        lines.append(f"FAIL: no-outlier fixture MISMATCH -- expected clear (100.0%, True), shipped engine returned {r2}")

    # bar.clearance_verdict's ratified 4-state enum shape (QA S4), updated for D-TRADE-044's
    # SYMMETRIC floor (2026-09-06): n_comparison is a REQUIRED argument and the floor trips when
    # EITHER side carries < MIN_SUPPORT. Every case below passes n_comparison explicitly; the two
    # UNMEASURED cases deliberately isolate one side each, so a revert of either half of the floor
    # trips this leg instead of passing silently.
    cases = [
        # n_support BELOW the floor, n_comparison above it -- isolates the D-029 firing-side floor
        # (this is the original case, unchanged in intent: it still tests the n_support side).
        ("UNMEASURED via n_support (D-029 floor)",
         bar_mod.clearance_verdict({"beats_naive_baseline": True}, {"pct_seeds_beating_naive": 100.0},
                                   n_support=5, n_comparison=40), "UNMEASURED"),
        # n_comparison BELOW the floor, n_support above it, CLEARED-shaped otherwise -- isolates
        # D-TRADE-044's symmetric half. Without this case leg 3 could not trip if D-044's
        # `or n_comparison < MIN_SUPPORT` were reverted: every other case here has both sides
        # above the floor, so dropping that clause would leave them all unchanged.
        ("UNMEASURED via n_comparison (D-044 symmetric floor)",
         bar_mod.clearance_verdict({"beats_naive_baseline": True}, {"pct_seeds_beating_naive": 100.0},
                                   n_support=40, n_comparison=5), "UNMEASURED"),
        ("DROPPED (fails LOO)",
         bar_mod.clearance_verdict({"beats_naive_baseline": False}, {"pct_seeds_beating_naive": 50.0},
                                   n_support=40, n_comparison=40), "DROPPED"),
        ("DROPPED (fails k-fold seed agreement)",
         bar_mod.clearance_verdict({"beats_naive_baseline": True}, {"pct_seeds_beating_naive": 80.0},
                                   n_support=40, n_comparison=40), "DROPPED"),
        ("CLEARED (passes both, both sides above floor)",
         bar_mod.clearance_verdict({"beats_naive_baseline": True}, {"pct_seeds_beating_naive": 95.0},
                                   n_support=40, n_comparison=40), "CLEARED"),
        # --- Boundary cases: bind the floor's VALUE, not just its shape (CCL/QA's F-4, SEV3, Dec
        # 2026). The five cases above use 5 and 40, which sit far either side of MIN_SUPPORT, so any
        # threshold in 6..39 satisfies all of them -- QA showed MIN_SUPPORT = 30 could be edited to 29
        # in bar.py and leg 3 stayed GREEN, gate exit 0. DevOps reproduced that in both directions (29
        # and 31 both slipped through). These three pin the exact ratified number: 29 is below the
        # floor, 30 is on it, and "on it" clears. CLEARED-shaped in every other respect, so the only
        # thing each one can be reporting is the floor's position.
        ("UNMEASURED at n_support = MIN_SUPPORT - 1 (D-029 floor's exact value)",
         bar_mod.clearance_verdict({"beats_naive_baseline": True}, {"pct_seeds_beating_naive": 95.0},
                                   n_support=29, n_comparison=40), "UNMEASURED"),
        ("UNMEASURED at n_comparison = MIN_SUPPORT - 1 (D-044 floor's exact value)",
         bar_mod.clearance_verdict({"beats_naive_baseline": True}, {"pct_seeds_beating_naive": 95.0},
                                   n_support=40, n_comparison=29), "UNMEASURED"),
        ("CLEARED exactly ON the floor, both sides (>= MIN_SUPPORT, not >)",
         bar_mod.clearance_verdict({"beats_naive_baseline": True}, {"pct_seeds_beating_naive": 95.0},
                                   n_support=30, n_comparison=30), "CLEARED"),
    ]
    for label, actual, expected in cases:
        if actual == expected:
            lines.append(f"PASS: clearance_verdict -> {expected}  [{label}]")
        else:
            ok = False
            lines.append(f"FAIL: clearance_verdict expected {expected}, got {actual}  [{label}]")

    return ok, lines


def missing_own_targets():
    """Files from REQUIRED_TRACKED that are not tracked -- leg 3's own binding to the committed tree.

    Independent of repo_files.SHIPPED_TARGETS by design (ledger item 28): a manifest edit must not be
    able to switch this off. Raises (via repo_files) if git cannot answer, which the runner turns into
    this leg's visible FAIL -- the correct verdict when the question cannot be answered.
    """
    return tuple(p for p in REQUIRED_TRACKED if not repo_files.tracked(p))


def main_check():
    # BOTH bindings, before anything is imported (ledger items 27 and 28). Checked here rather than in
    # run_checks() because run_checks() imports the engine: the point of item 28 is that the gate must
    # not execute an untracked engine file at all, so the check has to come first.
    #
    # Item 27: leg 3's targets are DECLARED shipped, so "the engine is not in the repo" is this leg's
    # RED, not its SKIP, and there is no exit-2/SKIP path out of this leg.
    # Item 28: the leg ALSO checks its own imports, so renaming its manifest key cannot disarm it.
    # Both read through repo_files -- the same helpers the runner consults -- so leg 3 standalone and
    # leg 3 under run.py can never return different verdicts about the same tree.
    #
    # dict.fromkeys de-duplicates while preserving order: on a healthy tree both checks name the same
    # two files, and a doubled path in the reason string would read like two separate faults.
    missing = tuple(dict.fromkeys(repo_files.missing_shipped_targets(LEG_ID) + missing_own_targets()))
    if missing:
        print(f"leg 3 (CV reproducibility): RED -- required engine file(s) not tracked: {', '.join(missing)}.")
        print("  A leg whose target has shipped must arm or FAIL, never SKIP (ledger items 27, 28).")
        return 1
    ok, lines = run_checks()
    for line in lines:
        print(f"  {line}")
    if ok:
        print("leg 3 (CV reproducibility): GREEN -- shipped engine reproduces QA's independently-verified numbers.")
        return 0
    print("leg 3 (CV reproducibility): RED -- shipped engine output diverges from QA's reproduced numbers.")
    return 1


# ---------------------------------------------------------------------------
# Self-test / negative control: reproduce QA's own manual finding (S3) --
# reintroduce the pre-Finding-1-fix bug in leg_b.py (working tree only),
# prove this leg goes RED, `git checkout --` to revert, prove GREEN again.
# Never stages, never commits (LL-48 done-bar, same discipline as leg K).
# ---------------------------------------------------------------------------

_BUGGY_LOO_PAIRED = '''def _loo_paired(y_treatment, y_baseline):
    """SELFTEST-INJECTED pre-fix version (mean-of-diffs, not unanimous agreement) -- Finding-1's bug."""
    n = len(y_treatment)
    full_sample_diff = float(y_treatment.mean() - y_baseline.mean())
    diffs = np.empty(n)
    for i in range(n):
        mask = np.ones(n, dtype=bool)
        mask[i] = False
        diffs[i] = y_treatment[mask].mean() - y_baseline[mask].mean()
    return {
        "n": n,
        "full_sample_diff": round(full_sample_diff, 6),
        "pct_loo_estimates_agreeing": round(float(np.mean(diffs > 0)) * 100 if full_sample_diff > 0 else float(np.mean(diffs < 0)) * 100, 1),
        "beats_naive_baseline": bool(full_sample_diff > 0),
    }
'''


def run_selftest():
    leg_b_path = os.path.join(REPO_ROOT, LEG_B_RELPATH)

    print("leg 3 self-test: confirming clean tree before planting anything...")
    status = subprocess.run(["git", "status", "--porcelain", LEG_B_RELPATH], cwd=REPO_ROOT, capture_output=True, text=True).stdout
    if status.strip():
        print(f"  ABORT: {LEG_B_RELPATH} is not clean before self-test -- refusing to overwrite uncommitted work:\n{status}")
        return 1

    print("leg 3 self-test: confirming GREEN on the real shipped engine first...")
    ok_before = main_check() == 0
    if not ok_before:
        print("  ABORT: leg 3 is not GREEN on the unmodified tree -- can't prove a negative control from a red baseline.")
        return 1

    print(f"leg 3 self-test: reintroducing the pre-Finding-1-fix bug into {LEG_B_RELPATH} (working tree only)...")
    with open(leg_b_path, "r", encoding="utf-8") as f:
        original = f.read()
    import re
    pattern = re.compile(r"def _loo_paired\(y_treatment, y_baseline\):.*?\n\n\n", re.DOTALL)
    patched, n_subs = pattern.subn(_BUGGY_LOO_PAIRED + "\n\n", original, count=1)
    if n_subs != 1:
        print("  ABORT: could not locate _loo_paired to patch -- leg_b.py's shape may have changed; aborting without writing anything.")
        return 1
    with open(leg_b_path, "w", encoding="utf-8") as f:
        f.write(patched)

    try:
        print("leg 3 self-test: re-running against the planted regression, expecting RED...")
        rc = main_check()
        ok = rc == 1
        if ok:
            print("  [PASS] leg 3 correctly went RED on the reintroduced Finding-1 bug (reproduces QA's S3 finding).")
        else:
            print(f"  [FAIL] leg 3 did NOT go RED on the reintroduced bug (exit {rc}) -- the leg is not armed.")
    finally:
        print(f"leg 3 self-test: reverting {LEG_B_RELPATH} via `git checkout --` (never staged, never committed)...")
        subprocess.run(["git", "checkout", "--", LEG_B_RELPATH], cwd=REPO_ROOT, check=True)
        status_after = subprocess.run(["git", "status", "--porcelain", LEG_B_RELPATH], cwd=REPO_ROOT, capture_output=True, text=True).stdout
        if status_after.strip():
            print(f"  WARNING: {LEG_B_RELPATH} not clean after revert:\n{status_after}")
            ok = False

    print("leg 3 self-test: confirming GREEN again after revert...")
    ok_after = main_check() == 0
    if not ok_after:
        print("  [FAIL] leg 3 is not GREEN after reverting the planted bug -- revert or engine state is broken.")
        ok = False

    if ok and ok_after:
        print("\nSELF-TEST PASSED: leg 3 catches the exact regression QA found by hand, and reverts cleanly.")
        return 0
    print("\nSELF-TEST FAILED: see above.")
    return 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(run_selftest())
    sys.exit(main_check())
