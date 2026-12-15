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
