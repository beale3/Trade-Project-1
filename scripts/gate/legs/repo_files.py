"""
Repo-state helpers for the gate, computed from TRACKED files only (DevOps VERIFIER tier).

Why tracked-only, and not the working tree (CCL's SEV4, CCD agreed, Dec 2026): several legs report
"this surface does not exist yet" as their exit-visible SKIP reason, and those reasons used to be
computed by walking the working tree. A working tree is per-clone -- it carries each seat's untracked
scratch files, and git-excluded paths -- so the same commit produced a DIFFERENT gate transcript in
every clone. CCL's clone named `ccl_judge/test0/test_rebuild_synthetic.py` in the unit-tests SKIP
reason; DevOps's named `docs/guardrail-v2.1/analysis/sub2_backfill_test.py`, with Windows
backslashes on top. Two seats reading "the same" gate output could not compare them line for line,
which is exactly what a VERIFIER-tier artifact exists to allow.

`git ls-files` is the repo's own answer to "what is in this commit's tree", so every clone at the
same commit computes the same reasons, and an untracked file can no longer change what the gate
says. Results are sorted, forward-slashed and cached per process, so the output is also stable
against filesystem walk order, not just against clone contents.

This module also holds SHIPPED_TARGETS, the harness's DECLARED list of paths whose leg has already
shipped (ledger item 27). That one is a statement, not a measurement -- see the comment on it.

Deliberately NO filesystem fallback: if `git ls-files` cannot run, these helpers raise. The gate
runner turns a raising checker into that leg's visible FAIL (never a PASS, never a silent skip), so
a broken git is loud. Falling back to os.walk here would quietly reintroduce the very bug above.
"""
import functools
import os
import re
import subprocess

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

# pytest's default discovery convention (test_*.py / *_test.py), applied to the basename.
PYTEST_DISCOVERY_RE = re.compile(r"^(test_.*\.py|.*_test\.py)$")

# --- Shipped-target manifest (ledger item 27 / CCD-019 follow-up 2, Dec 2026) ---------------------
# A fixed, reviewed list of the paths whose leg has already shipped: leg id -> required paths. If any
# declared path is not tracked, that leg FAILS. It never falls back to SKIP.
#
# Why this is a DECLARATION and not something computed. Item 27's bug was circular: leg 3 decided
# whether to arm by asking whether the engine was there, so removing the engine also removed the check
# on the engine, and the gate still reported PASS at exit 0 -- on leg K alone, with leg_b.py merely
# un-indexed and still sitting on disk, fully working. Any rule the harness derives about itself from
# its own current contents has that same shape and can be disarmed the same way. "Has this target
# shipped?" is a fact about decisions already taken, not about which bytes happen to be present now,
# so the harness states it outright and the statement is reviewed in the diff that adds it.
#
# Deliberately NOT derived from git history (CCL's constraint, and the right one): history is
# rewritable and clone-dependent -- `--depth=1`, a rebase or a filter would each change the answer,
# which is precisely the per-clone variance the SEV4 fix above just removed. A constant carried in the
# commit reads the same in every clone.
#
# Entering a leg here is deliberate and one-way: once its target is declared shipped, the only way back
# to a green gate is to restore the target, never to let the leg quietly stand down. Legs whose target
# has NOT shipped (T, G, lint/type-check) are absent from this map on purpose and keep their computed,
# tracked-only SKIP reasons.
SHIPPED_TARGETS = {
    # leg 3 -- CV reproducibility. The engine shipped at Stage 4 and leg 3 armed on 2026-08-31.
    "3": (
        "helm/validation/engine/leg_b.py",
        "helm/validation/engine/bar.py",
    ),
    # unit tests -- the item-20 key-reader suite, armed on 2026-12-16 (ledger item 30), and the abcd
    # causal suite, added on 2026-12-22 (CCD-085/086). Each entered here in the same commit that put it
    # in legs/unit_tests.py SUITES (harness-design.md B.1).
    "unit tests": (
        "tests/test_massive_key_resolution.py",
        "tests/test_abcd_causal.py",
    ),
}


@functools.lru_cache(maxsize=1)
def tracked_files():
    """Every path tracked at HEAD's index, repo-relative, forward-slashed, sorted. Cached per process.

    -z + explicit utf-8 decode on purpose: without -z git quotes non-ASCII paths, and text=True would
    decode them with the Windows locale codepage instead of git's UTF-8.
    """
    proc = subprocess.run(["git", "ls-files", "-z"], cwd=REPO_ROOT, capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError(
            f"`git ls-files` failed (exit {proc.returncode}) in {REPO_ROOT} -- the gate computes every "
            f"file-existence reason from tracked files and will not guess from the working tree: "
            f"{proc.stderr.decode('utf-8', 'replace').strip()}"
        )
    paths = proc.stdout.decode("utf-8").split("\0")
    return tuple(sorted(p.replace("\\", "/") for p in paths if p))


def tracked(relpath):
    """True iff this exact repo-relative path is tracked."""
    return relpath.replace("\\", "/") in tracked_files()


def tracked_any(*relpaths):
    """True iff any of these exact repo-relative paths is tracked."""
    return any(tracked(p) for p in relpaths)


def tracked_under(prefix):
    """True iff any tracked file lives under this repo-relative directory prefix.

    Git tracks files, not directories, so "does helm/spend/ exist in the repo" can only mean "does the
    repo track anything inside it" -- an empty directory in a working tree is not part of any commit.
    """
    prefix = prefix.replace("\\", "/").rstrip("/") + "/"
    return any(p.startswith(prefix) for p in tracked_files())


def first_tracked_matching(basename_re):
    """The lexicographically first tracked path whose BASENAME matches, or None.

    First-of-sorted, not first-of-walk: two clones at the same commit must name the same file.
    """
    for p in tracked_files():
        if basename_re.match(p.rsplit("/", 1)[-1]):
            return p
    return None


def missing_shipped_targets(leg_id):
    """Declared shipped paths for this leg that are NOT tracked; empty tuple when every one is present.

    Raises (via tracked_files) when git cannot answer. The runner turns that into the leg's visible
    FAIL, which is the correct verdict for a leg whose shipped target cannot be confirmed either way.
    """
    return tuple(p for p in SHIPPED_TARGETS.get(leg_id, ()) if not tracked(p))
