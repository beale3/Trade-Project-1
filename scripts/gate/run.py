"""
Gate runner (DevOps VERIFIER tier -- exit-code-honest, never a piped-tail grep; oracle-boundary.md).

Every leg is ARMED (proven to fail on a planted negative control) or exit-visible SKIP (its surface
doesn't exist yet). A leg is never green from an unarmed state (gate-spec "rule of green"). The runner
exits non-zero iff any ARMED leg fails; SKIPs never fail it.

Stage-4 fix (QA's Stage-3 report, F-2): SKIP reasons used to be hardcoded strings that could go stale
the moment the underlying repo state changed (caught live: `helm/validation/engine/` had existed since
Stage 1, but the table still read "no validation engine yet"). Every leg below now computes its own
status/reason from the actual repo state at run time -- a stale reason is now a class of bug this file
cannot have, not a specific string that has to be remembered and updated by hand.

SEV4 fix (CCL, CCD agreed, Dec 2026): those computed reasons are now read from TRACKED files only
(`git ls-files`, via legs/repo_files.py), never from the working tree. Walking the working tree made
the gate transcript per-clone -- the unit-tests SKIP reason named a git-excluded scratch file in CCL's
clone and a different, backslash-separated path in DevOps's. Same commit now means the same gate
output in every clone, so two seats can compare transcripts line for line.

Item-27 fix (CCD-019 follow-up 2, Dec 2026): a leg whose target has already SHIPPED must arm or FAIL,
never SKIP. Leg 3 used to decide its own arming from the presence of the engine it exists to check, so
un-indexing `helm/validation/engine/leg_b.py` turned leg 3 into a SKIP and the gate reported PASS on
leg K alone -- with the engine still on disk and working. The shipped targets are now DECLARED in
legs/repo_files.py (SHIPPED_TARGETS) and checked in the loop below for every leg, before its checker
runs. Legs whose target has not shipped keep their computed, tracked-only SKIP reasons.

Item-30 (Dec 2026): the unit-tests leg is ARMED on named stdlib-unittest suites (legs/unit_tests.py),
declared in SHIPPED_TARGETS like leg 3. It armed on one suite, the item-20 key reader; CCD-085/086
(2026-12-22) added tests/test_abcd_causal.py. Both suites import the scanner, so the leg needs numpy,
pandas and matplotlib (true since item 30, written down in CCD-086) and is RED without them.
Leg K's description no longer names docs/security/key-denylist.md as its authority: the K0-K6 rules it
enforces are the ones coded in legs/secret_scan.py.

Usage:
    python scripts/gate/run.py
"""

import os
import sys
import traceback

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

import legs.secret_scan as secret_scan  # noqa: E402
import legs.cv_reproducibility as cv_reproducibility  # noqa: E402
import legs.repo_files as repo_files  # noqa: E402
import legs.unit_tests as unit_tests  # noqa: E402


# --- Per-leg checkers: each returns ("ARMED", run_fn) or ("SKIP", computed_reason_string). ---
# Every file-existence question below goes through legs/repo_files.py (tracked files only), so the
# reason strings are identical in every clone at the same commit -- see the SEV4 note above.

def check_leg_k():
    return "ARMED", secret_scan.main_scan


def check_leg_t():
    if not repo_files.tracked_under("helm/ingest"):
        return "SKIP", "no tracked helm/ingest/ yet (leg T's target -- provider-taint static check has nothing to scan)"
    return "SKIP", "helm/ingest/ is tracked but leg T is not yet wired -- next DevOps task"


def check_leg_g():
    if not repo_files.tracked_under("helm/spend"):
        return "SKIP", "no tracked helm/spend/ yet (leg G's target -- spend-guard block-on-breach check)"
    return "SKIP", "helm/spend/ is tracked but leg G is not yet wired -- next DevOps task"


def check_lint_typecheck():
    if not repo_files.tracked_any("pyproject.toml", "setup.cfg"):
        return "SKIP", "no tracked pyproject.toml/setup.cfg yet -- nothing to point ruff/mypy at"
    return "SKIP", "pyproject.toml/setup.cfg is tracked but ruff/mypy are not yet wired -- next DevOps task"


def check_unit_tests():
    # ARMED since ledger item 30, with no SKIP path -- the same shape as leg 3. Its suites are declared in
    # repo_files.SHIPPED_TARGETS, so an untracked suite is ABSENT -> FAIL from the loop in main(), and
    # unit_tests.main_check also verifies its own REQUIRED_TRACKED before running anything, so a
    # manifest edit alone cannot disarm it. It runs the suites named in unit_tests.SUITES (the key
    # reader and, since CCD-085/086, the abcd causal suite), never discovered files.
    return "ARMED", unit_tests.main_check


def check_leg_3():
    # Leg 3 has no SKIP state any more (ledger item 27). Its targets are declared shipped in
    # repo_files.SHIPPED_TARGETS, so if the engine is not tracked the shipped-target check in main()
    # has already failed this leg before the checker is reached. It used to answer that question
    # itself, via engine_present(), which is what let an un-indexed engine turn the check on the
    # engine off. Always ARMED.
    #
    # The manifest is not the only binding (ledger item 28): leg 3's main_check also verifies its own
    # REQUIRED_TRACKED list before importing anything, so renaming its key here cannot disarm it. If
    # that leg-side check fires, this leg reports ARMED -> FAIL from main_check's return, not
    # ABSENT -> FAIL from the runner -- two different faults, deliberately distinguishable.
    return "ARMED", cv_reproducibility.main_check


def check_leg_c():
    return "SKIP", "unarmed pending Legal <4.3> ruling -- a policy gate, not a repo-file signal this runner can compute"


LEG_TABLE = [
    ("K", "SecOps ORACLE / DevOps wires", "no-secret -- rules K0-K6 as coded in legs/secret_scan.py", check_leg_k),
    ("T", "SecOps ORACLE / DevOps wires", "provider-taint, static", check_leg_t),
    ("3", "QA VERIFIER / DevOps wires", "CV reproducibility -- shipped helm/validation/engine reproduces QA's audited numbers", check_leg_3),
    ("G", "FinOps PARTIAL / DevOps wires", "spend guard block-on-breach", check_leg_g),
    ("lint/type-check", "DevOps/B3", "ruff+mypy", check_lint_typecheck),
    ("unit tests", "DevOps/B3", "stdlib unittest -- the 2 suites named in legs/unit_tests.py SUITES", check_unit_tests),
    ("C", "Legal HUMAN", "compliance", check_leg_c),
]


def main():
    print("=" * 78)
    print("GATE RUN -- exit-code-honest, no piped tails")
    print("=" * 78)

    failed = False
    ran_something = False

    for leg_id, tier, desc, checker in LEG_TABLE:
        # A leg that raises -- in its own checker or its run function -- is that leg's FAIL, never a
        # PASS and never the end of the run. Found live (QA's F-3, Dec 2026): D-TRADE-044 made
        # `n_comparison` a required argument of clearance_verdict, leg 3's stale 3-arg calls raised
        # TypeError, and the unhandled exception took down the whole runner -- legs G, lint, unit
        # tests and C never ran at all, and the gate reported nothing about them either way. An
        # armed leg that cannot run is RED (it is not proven green), and the rest of the gate still
        # owes its report.
        #
        # Status tokens are padded to a common width ("ARMED  ", "CRASH  ", "ABSENT ") so the leg
        # lines stay column-aligned and two clones' transcripts can be diffed line for line (SEV4).
        try:
            # Shipped-target check FIRST (ledger item 27): a leg whose target has already shipped
            # must arm or FAIL and may never fall back to SKIP. It lives here in the loop rather than
            # inside each leg's checker so that no leg can forget it and no future leg has to
            # remember it -- the bug it fixes was precisely a leg deciding its own arming from the
            # presence of the thing it exists to check. Inside the try on purpose: it queries
            # `git ls-files` and is allowed to raise, and an unhandled raise out here would kill the
            # runner mid-table, which is the exact F-3 regression this loop was rewritten to prevent.
            missing = repo_files.missing_shipped_targets(leg_id)
            if missing:
                failed = True
                print(f"  leg {leg_id:4s} [{tier:28s}] ABSENT -> FAIL  ({desc})")
                print(f"    declared shipped target(s) not tracked: {', '.join(missing)}")
                print("    a leg whose target has shipped must arm or FAIL, never SKIP (ledger item 27).")
                continue
            status, payload = checker()
        except Exception as e:
            failed = True
            # CRASH, not ARMED (ledger item 27, rider (a)): the checker is the thing that decides
            # whether this leg arms, so when IT raises we never found out. Legs that can never arm
            # (T, G, lint/type-check, unit tests) used to print "ARMED -> FAIL" on this path, which
            # asserted something the run had not established. The verdict was always right -- it
            # fails closed -- but the label claimed evidence the gate did not have.
            print(f"  leg {leg_id:4s} [{tier:28s}] CRASH  -> FAIL  ({desc})")
            print(f"    CRASH in leg checker: {type(e).__name__}: {e}")
            traceback.print_exc()
            continue

        if status == "ARMED":
            ran_something = True
            try:
                rc = payload()  # payload is the run function when ARMED
            except Exception as e:
                failed = True
                # Still ARMED here, and deliberately so (rider (a) covers the checker path only):
                # the checker already returned ARMED, so this leg demonstrably did arm and then its
                # run function failed. "ARMED -> FAIL" is the accurate reading; the "CRASH:" detail
                # line below is what distinguishes a crash from a failed assertion. Do not
                # "harmonise" this with the CRASH label above -- that would discard a true fact.
                print(f"  leg {leg_id:4s} [{tier:28s}] ARMED  -> FAIL  ({desc})")
                print(f"    CRASH: {type(e).__name__}: {e}")
                traceback.print_exc()
                continue
            result = "PASS" if rc == 0 else "FAIL"
            if rc != 0:
                failed = True
            print(f"  leg {leg_id:4s} [{tier:28s}] ARMED  -> {result:4s}  ({desc})")
        else:
            reason = payload  # payload is the computed reason string when SKIP
            print(f"  leg {leg_id:4s} [{tier:28s}] SKIP ({reason})  ({desc})")

    print("=" * 78)
    # LL-48's warning is about VACUOUS GREEN: a gate reporting PASS with nothing armed proves nothing.
    # It is therefore suppressed when the gate is already failing -- printing "no ARMED legs ran"
    # directly above "GATE: FAIL (an armed leg reported RED)" reads as self-contradictory, and the
    # case that produces it is a checker that crashed before it could hand back its run function
    # (CCD's note, Dec 2026). The FAIL and its CRASH traceback above are the honest signal there.
    if not ran_something and not failed:
        print("WARNING: no ARMED legs ran -- a gate with nothing armed is not proven (LL-48).")
    if failed:
        print("GATE: FAIL (an armed leg reported RED -- see above)")
        return 1
    print("GATE: PASS (every armed leg green; SKIPs are exit-visible, not counted as green)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
