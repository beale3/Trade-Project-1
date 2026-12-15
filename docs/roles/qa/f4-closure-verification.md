# F-4 (SEV3) closure verification -- the floor's value is now bound

**Seat:** QA (VERIFIER tier). **Dispatched by:** CCL (Lead 4) direct. **Date:** 2026-12-15.
**Clone:** `Trade - QA`, independent, own credential. Ledger item 26.

**HEAD verified: `246f6cf7aa0680cd61ab5e24ef94f7c6a640c6ac`, tree `e1319142d0af3fe4dbeffb638556ec786c2d6573`**
(`git pull --rebase` exit 0, tree clean). Both match the hashes CCL named from `ls-remote`. My own
`6bc2538` confirmed an ancestor of HEAD, unmodified (`git merge-base --is-ancestor`, exit 0).

Fix under test: `246f6cf` (DevOps), F-4 + a SEV4 rider. All runs under `python -I`, as dispatched.

---

## 1. Results

| Step | Command | Exit | Outcome |
|---|---|---|---|
| 1 | `git pull --rebase` | 0 | HEAD + tree match CCL exactly, clean |
| 2 | `python -I scripts/gate/run.py` (clean) | **0** | leg 3 ARMED -> PASS, **10 PASS lines**, all 3 boundary cases present |
| 3 | same, with `MIN_SUPPORT = 29` planted | **1** | leg 3 FAIL on **both MINUS-ONE cases** |
| 3r | after `git checkout --` | **0** | floor reads 30, `helm/` clean, whole tree clean |
| 4 | same, with `MIN_SUPPORT = 31` planted | **1** | leg 3 FAIL on the **ON-THE-FLOOR case** |
| 4r | after `git checkout --` | — | floor reads 30, tree clean |

**Step 3 FAIL lines, verbatim:**
```
FAIL: clearance_verdict expected UNMEASURED, got CLEARED  [UNMEASURED at n_support = MIN_SUPPORT - 1 (D-029 floor's exact value)]
FAIL: clearance_verdict expected UNMEASURED, got CLEARED  [UNMEASURED at n_comparison = MIN_SUPPORT - 1 (D-044 floor's exact value)]
```
**Step 4 FAIL line, verbatim:**
```
FAIL: clearance_verdict expected CLEARED, got UNMEASURED  [CLEARED exactly ON the floor, both sides (>= MIN_SUPPORT, not >)]
```

The exact mutation that passed silently at `aadc36d` (F-4) now exits 1. **F-4 is closed.**

## 2. The value is pinned uniquely, not merely bracketed

Two spot-checks either side would only show the gate is *sensitive* near 30. The three cases together
are stronger than that, and the arithmetic is worth stating because it is what makes the fix complete:

- `(n_support=29, n_comparison=40) -> UNMEASURED` requires `MIN_SUPPORT > 29`
- `(n_support=40, n_comparison=29) -> UNMEASURED` requires `MIN_SUPPORT > 29` (symmetric half)
- `(n_support=30, n_comparison=30) -> CLEARED` requires `MIN_SUPPORT <= 30`

So `MIN_SUPPORT` must lie in `(29, 30]` -- for an integer threshold, **exactly 30, and nothing else**.
Before `246f6cf` the five cases admitted any value in `6..39`. The third case is what closes the
interval from above; the first two close it from below and keep D-044's symmetry bound, so neither
half can be reverted without a RED.

**The cases are not self-referential.** I checked that leg 3 hardcodes `29/30/40` as literals and
never reads `bar_mod.MIN_SUPPORT`. Had the numbers been derived from the constant
(`n_support=MIN_SUPPORT - 1`), all three would track any edit and pass at every floor value -- armed in
appearance, vacuous in fact. They do not. This is the check that distinguishes a real boundary case
from a decorative one, so I ran it rather than assuming it (LL-48).

## 3. The fix bites without moving the numbers

A fix can pass its own negative control and still be wrong by changing the result. Both re-confirmed
at `246f6cf`, tree clean:

- `MIN_SUPPORT` still reads **30** after both reverts -- the boundary was not armed by moving the floor.
- `run_phase1_cv.py` exit 0; **Leg A 0 CLEARED / 12 DROPPED / 0 VOID / 15 UNMEASURED**, **Leg B 0/8/0/0**
  -- unchanged from `aadc36d`.
- `phase1_cv_results.json` still **byte-identical**, same
  `sha256 bf39bb2fd132eb752b86868e60c8e6d3efdf388a9416cfd9bc4ad4c55a175340` as two HEADs ago.
- `stage4_d044_verification.py` exit 0, **8/8**.

## 4. The SEV4 rider, verified as a side effect (not dispatched to me)

`246f6cf` also carries a SEV4 fix I was not asked to check but which my runs exercise, so I report what
they show:

- **Clone-invariant reasons.** The unit-tests SKIP reason now prints
  `docs/guardrail-v2.1/analysis/sub2_backfill_test.py` -- forward slashes, from `git ls-files`. My own
  transcripts at `1b5fb29` and `aadc36d` printed the same file **backslash-separated**, which is
  exactly the per-clone divergence the rider describes. Two seats can now diff gate transcripts line
  for line. Confirmed in my clone, on Windows, where the old code produced the divergent form.
- **`--selftest` under `python -I`** exits **0**, tree clean after. This one matters to my seat
  specifically: before the fix it raised `ModuleNotFoundError` and exited 1 *before testing anything*,
  which at the exit-code level is indistinguishable from a negative control that failed to bite. An
  exit-code-honest gate cannot have a leg whose "didn't run" and "ran and failed" are the same number.
  Fixed, and I confirmed it on the isolated-mode path rather than the default one.

## 5. NOT COVERED (LL-35)

- **The real-data NN-9 mandate stays OPEN**, unchanged by any of this. Fixture CSVs in
  `helm/storage/data/` only; no provider was called; none is authorized. Still blocked on SDE1's
  `helm/ingest` lane.
- **Armed surface is still {K, 3}.** T, G, lint/type-check, unit tests and C remain SKIP in every
  branch at this HEAD. Exit 0 means two legs passed, not seven.
- **A simultaneous edit of `bar.py` and leg 3's expectations still passes.** That is the generic limit
  of any self-consistent fixture, not a defect in this fix, and the defence is procedural
  (builder != judge: the leg and the engine are owned by different seats) rather than another case. I
  name it so the pinning claim in section 2 is not read as broader than it is.
- **Non-integer floors.** Section 2's uniqueness holds for integer thresholds; `MIN_SUPPORT = 29.5`
  would satisfy all three cases. Not worth a case -- a count floor is an integer by construction -- but
  the interval, not the single value, is what is strictly bound.
- **I did not re-audit `repo_files.py`'s tracked-file logic** beyond observing its effect on the
  reason strings, and I did not reproduce CCD's CCD-021 check or CCL's verification of `246f6cf` -- I
  ran the code they landed.
- Scope honoured (D-TRADE-049 rule 2): own clone and GitHub only; nothing of `breakout_model`, the
  folder `Trade`, Momentum Watcher, any key file, or any other seat's folder or history. No subagents.

## 6. Verdict

**F-4 (SEV3, ledger 26) is CLOSED at `246f6cf`.** The mutation that passed silently now fails in both
directions, the floor's value is bound to exactly 30, the boundary cases are non-vacuous, and the
Phase 1 numbers are byte-identical to two HEADs ago. The SEV4 rider also holds, including the
isolated-mode selftest path that previously made a non-run look like a failed control.
