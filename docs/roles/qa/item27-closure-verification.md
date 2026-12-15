# Item 27 closing check -- a shipped leg arms or FAILs, never SKIPs

**Seat:** QA (VERIFIER tier). **Dispatched by:** CCL (Lead 4) direct, send-only. **Date:** 2026-12-15.
**Clone:** `Trade - QA`, independent, own credential. Ledger item 27, per CCD-024.

**HEAD verified: `b4fec2aabcd512a8d9197c8e9fdb1d88efd41f67`**, tree `d68ad9315e183eb35ffc6a9e8bd01992c36d691a`
(`git pull --rebase` exit 0, tree clean). Matches the pushed commit CCL named. My `b66cf1d` confirmed
an unmodified ancestor. All runs under `python -I`.

Fix under test: `b4fec2a` (DevOps) -- leg 3's shipped targets are now DECLARED in
`repo_files.SHIPPED_TARGETS` and checked in the runner loop before each leg's checker, so leg 3 has no
SKIP state at all. Previously leg 3 decided its own arming from the presence of the engine it exists to
check, which is what let an un-indexed `leg_b.py` disarm the only check on the engine while the gate
still reported PASS.

## Results

| Step | Action | Exit | Outcome |
|---|---|---|---|
| 1 | `git pull --rebase` | 0 | HEAD + tree match, clean |
| 2 | `python -I scripts/gate/run.py` | **0** | GATE: PASS, leg 3 ARMED -> PASS |
| 3 | `git rm --cached -q helm/validation/engine/leg_b.py`, re-run | **1** | **leg 3 ABSENT -> FAIL**, all other legs still reported |
| 4 | `git add helm/validation/engine/leg_b.py`, re-run | **0** | `git status` clean, GATE: PASS |

**Step 3 leg-3 lines, verbatim:**
```
  leg 3    [QA VERIFIER / DevOps wires  ] ABSENT -> FAIL  (CV reproducibility -- shipped helm/validation/engine reproduces QA's audited numbers)
    declared shipped target(s) not tracked: helm/validation/engine/leg_b.py
```
The file stayed on disk throughout (10000 bytes, present, working) and `git ls-files --error-unmatch`
confirmed it was untracked at the moment of the run -- so the gate failed on the *index*, which is what
a commit actually ships, not on a missing file. That is the point of the fix: an engine present in one
seat's working tree but absent from the commit must not be able to turn the gate green for anyone else.

**Step 4 restoration, verified beyond `git status`:** the restored index blob for `leg_b.py` is
`9d04959ee8b1564f2a3643260cc6f077f84600df`, identical to `HEAD:helm/validation/engine/leg_b.py`, and
`git write-tree` returns `d68ad9315e183eb35ffc6a9e8bd01992c36d691a` -- byte-identical to HEAD's tree.
The whole index is restored, not merely the one path I touched.

## One check beyond the dispatch

The fix's own comment claims leg 3 standalone and leg 3 under `run.py` "can never return different
verdicts about the same tree", and that the exit-2/SKIP path is gone. Both are checkable, and a stale
standalone path would be the same defect class as F-3 (a second entry point drifting from the armed
one), so I ran it rather than reading it (LL-10). With the control still planted:

```
$ python -I scripts/gate/legs/cv_reproducibility.py
leg 3 (CV reproducibility): RED -- declared shipped target(s) not tracked: helm/validation/engine/leg_b.py.
  A leg whose target has shipped must arm or FAIL, never SKIP (ledger item 27).
exit 1
```
Same verdict, same reason, **exit 1 not 2**. The two entry points agree, and there is no SKIP exit left
in this leg.

## NOT COVERED (LL-35)

- **Only leg 3's declaration was exercised.** I un-indexed one declared target (`leg_b.py`). I did not
  test `bar.py`'s entry, nor whether `SHIPPED_TARGETS` is *complete* -- a shipped target that nobody
  declared is still silent, and that completeness is a judgment about what has shipped, which is
  DevOps's and CCL's to make, not a thing the gate can compute about itself.
- **Legs T, G, lint/type-check, unit tests and C still SKIP in every branch**, correctly -- their
  targets have not shipped. The armed surface is still **{K, 3}**: exit 0 means two legs passed.
- **The real-data NN-9 mandate stays OPEN** -- fixture CSVs only, no provider calls, still blocked on
  SDE1's `helm/ingest` lane. Unchanged by this item.
- I did not re-run the Phase 1 headline for this item; `b4fec2a` touches only `scripts/gate/` and docs,
  and the engine is untouched (verified by the diff's file list).
- I did not reproduce CCD-024 or CCL's own verification of `b4fec2a` -- I ran the code they landed.
- Scope honoured (D-TRADE-049 rule 2): own clone and GitHub only; nothing of `breakout_model`, the
  folder `Trade`, Momentum Watcher, any key file, or any other seat's folder or history. No subagents.

## Verdict

**Item 27's closing check passes at `b4fec2a`.** Un-indexing a declared shipped target now produces
`ABSENT -> FAIL` and exit 1 with the path named, the rest of the gate still reports, restoration is
exact to HEAD's tree, and the standalone and runner entry points agree. The disarm-by-un-indexing hole
is closed.
