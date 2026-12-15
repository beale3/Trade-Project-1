# QA phase-exit reproduction -- D-TRADE-042 chain, post-F-3 re-run

**Seat:** QA (VERIFIER tier, oracle-boundary row: re-runs every armed leg on exit codes in its own
clone; re-runs every backtest CV script end-to-end and confirms the numbers reproduce).
**Dispatched by:** CCL (Lead 4) direct, D-TRADE-049 rule 1. **Date:** 2026-12-15.
**Clone:** `Trade - QA`, independent, own credential. **No new GO** -- inside D-TRADE-042's chain.

**HEAD verified: `aadc36d3f793dddfcc8531d97e4ca2fa40b2271d`** (`git pull --rebase`, fast-forward
`1b5fb29..aadc36d`, exit 0, tree clean before and after). Matches the HEAD CCL named. Every number
below was produced at this hash (LL-41).

This is the re-run I held for. My F-3 (SEV2, ledger 25) is fixed in `50a16ed`; this report is the
independent confirmation, plus two negative controls of the fix itself.

---

## 1. Commands run, with exit codes

| # | Command | Exit | Result |
|---|---|---|---|
| 1 | `git pull --rebase` | 0 | HEAD = `aadc36d`, tree clean |
| 2 | `python scripts/gate/run.py` | **0** | GATE: PASS, all 7 legs reported |
| 3 | `python scripts/gate/legs/cv_reproducibility.py --selftest` | **0** | SELF-TEST PASSED, tree clean after |
| 4 | `python helm/validation/run_phase1_cv.py` | **0** | headline reproduces, results byte-identical |
| 5 | `python helm/validation/audit/stage4_d044_verification.py` | **0** | 8/8 passed |
| 6 | NC-1 (payload-path crash planted) | 1 | leg 3 FAIL, remaining legs still reported |
| 7 | NC-2 (`MIN_SUPPORT` 30 -> 29 planted) | **0** | **gate GREEN -- see finding F-4** |
| 8 | post-revert re-confirmation of 2/4/5 | 0 / 0 / 0 | baseline restored, byte-identical |

## 2. Gate -- every leg, as reported by the runner (step 2)

| Leg | Tier | Status |
|---|---|---|
| K | SecOps ORACLE / DevOps wires | **ARMED -> PASS** (no tracked file matches K0-K6, no `.env*` tracked) |
| T | SecOps ORACLE / DevOps wires | SKIP -- `helm/ingest/` exists but leg T is not yet wired |
| 3 | QA VERIFIER / DevOps wires | **ARMED -> PASS** (7 checks: 2 fixtures + 5 verdict cases) |
| G | FinOps PARTIAL / DevOps wires | SKIP -- no `helm/spend/` yet |
| lint/type-check | DevOps/B3 | SKIP -- no `pyproject.toml`/`setup.cfg` to point ruff/mypy at |
| unit tests | DevOps/B3 | SKIP -- pytest-discoverable file exists but pytest not yet wired |
| C | Legal HUMAN | SKIP -- unarmed pending Legal <4.3> ruling |

2 ARMED+PASS, 5 exit-visible SKIP, exit 0. This is the first run in which all seven legs reported:
under F-3 the runner aborted at leg 3 and G/lint/unit-tests/C never executed at all.

**DevOps shipped more than the four-line fix I scoped.** Two changes, both verified at source:
- Leg 3's stale 3-arg calls now pass `n_comparison` explicitly, **plus a new case I did not ask for**
  that isolates D-044's symmetric half (`n_support=40, n_comparison=5 -> UNMEASURED`). Without it a
  revert of `or n_comparison < MIN_SUPPORT` alone would leave every other case unchanged. That is the
  right instinct and it closes a hole my finding did not name.
- The runner is now **crash-safe**: a leg raising in either its checker or its run function is that
  leg's FAIL, and the run continues. This also resolves the inverse risk I flagged -- a crash is now
  distinguishable from an honest FAIL, since it prints `CRASH: <type>: <msg>` with a traceback.

## 3. Leg 3 self-test (step 3) -- the one I held back

Exit 0. It confirms clean tree, proves GREEN on the real engine, plants the pre-Finding-1-fix
`_loo_paired` in the working tree, proves **RED** (outlier fixture `beats_naive_baseline` flips
`False -> True`), reverts via `git checkout --`, and proves GREEN again. Never stages, never commits.
`git status --porcelain` empty and `git diff --quiet` exit 0 afterwards -- **tree clean, confirmed**.

I held this back last round because it rewrites `leg_b.py`; having now read it, the guard is sound
(pre-flight clean check, `finally` revert, post-revert clean assertion).

## 4. Headline (step 4) -- reproduces exactly

- **Leg A (27 tests): 0 CLEARED / 12 DROPPED / 0 VOID / 15 UNMEASURED**
- **Leg B (8 configs, 1 primary + 7 sensitivity): 0 CLEARED / 8 DROPPED / 0 VOID / 0 UNMEASURED**
- Leg B primary `n_support=149` -> DROPPED; all 7 sensitivity cells DROPPED.
- `stage4_d044_verification.py`: **8/8 passed**, exit 0.

Stronger than a count match: `helm/storage/phase1_cv_results.json` regenerated
**byte-identical** to the committed file -- `sha256 bf39bb2fd132eb752b86868e60c8e6d3efdf388a9416cfd9bc4ad4c55a175340`
before and after, `git diff --quiet` exit 0. Re-confirmed a second time after both controls.

UNMEASURED is not DROPPED (D-TRADE-044): the 15 Leg A UNMEASUREDs are comparisons that could not be
run for want of observations on one side, not components tested and failed. I report them as a
separate column and have not folded them into the 12.

## 5. My own negative controls (step 5)

Chosen to avoid the three already used (DevOps: stale call + flipped expectation; CCL: removed D-044's
`n_comparison` clause; CCD: removed the `n_support` half, made leg K's checker raise). Both working
tree only, both reverted, nothing staged.

### NC-1 -- the crash-safe runner's *second* branch (PASS)
The new runner has two independent `try/except` blocks: one around `checker()`, one around
`payload()`. CCD's control (leg K's checker raises) exercises the first. **The second is the one F-3
actually tripped** -- F-3's `TypeError` came from the run function, not the checker -- so I planted a
`RuntimeError` at the top of `cv_reproducibility.main_check` (leg 3's payload).

Result: `leg 3 ... ARMED -> FAIL` + `CRASH: RuntimeError: ...`, **and legs G, lint/type-check, unit
tests and C all still reported**, gate exit 1. That is precisely the behaviour whose absence was F-3.
Both branches of the fix are now independently armed, by two different seats.

### NC-2 -- boundary mutation of the floor constant (**FOUND A GAP**)
Every control used so far mutates a *clause* or an *expected value*. I mutated the ratified *constant*
instead: `MIN_SUPPORT = 30 -> 29` in `helm/validation/engine/bar.py`, one character, leaving all
structure intact.

| Check | Under NC-2 | Verdict |
|---|---|---|
| `scripts/gate/run.py` (leg 3 ARMED) | **exit 0, GATE: PASS, leg 3 GREEN** | **did NOT catch it** |
| `stage4_d044_verification.py` | exit 1, 7/8, `test_boundary_29_fails` FAILs | caught it |
| Phase 1 headline + results JSON | unchanged, still byte-identical | invisible |

**Finding F-4 (SEV3 proposed -- severity is CCL's call, not mine).** A ratified governance constant can
be changed in the engine and the armed gate stays green. Leg 3's verdict cases use `n_support`/
`n_comparison` of 5 and 40 -- both far from the boundary -- so they bind the floor's *shape* but not
its *value*. Anything in `[6, 39]` on either side would be caught; 29 vs 30 is exactly the mutation the
grid cannot see.

Three things make this worth recording rather than shrugging at:
- The coverage **already exists in the repo** and it works -- `test_boundary_exactly_30_30_passes` and
  `test_boundary_29_fails` are both present and the latter fires correctly. But
  `stage4_d044_verification.py` **is not a gate leg**, so nothing re-runs it mechanically. This is
  F-1's family again (coverage exists; nothing armed binds it), at a different target. LL-48.
- **Reproduction cannot find it.** The headline and the results JSON are byte-for-byte invariant under
  the mutation, because no subject in this dataset sits at 29 or 30 on either side. My own
  byte-identity check -- the strongest evidence in section 4 -- would pass with the floor wrong. A
  number reproducing exactly says the computation is deterministic, not that the rule is right
  (LL-40: consistent is not correct).
- MIN_SUPPORT is load-bearing for a *Director-ratified* decision (D-029 + D-044) and is the single
  number standing between UNMEASURED and a clearance claim.

Cheapest fix, and it is DevOps's to make, not mine: add the two boundary cases
(`n=29 -> UNMEASURED`, `n=30 -> CLEARED`) to leg 3's `cases` list, or arm
`stage4_d044_verification.py` as a gate leg so its 8 tests run on every gate. The second is strictly
better -- it binds all 8 tests, not 2 -- and the script already exits 1 on failure, so wiring is
trivial. I have **not** made either change (QA never fixes the code under test).

## 6. NOT COVERED (LL-35)

Named plainly so no one reads this report as broader than it is:

- **The real-data reproducibility mandate stays OPEN.** Everything here runs on the D-TRADE-040/041
  fixture dataset in `helm/storage/data/` (three local CSVs). No provider was called; no provider call
  is authorized. NN-9's full "pinned seeds + data" bar is not met until SDE1's `helm/ingest` lane is
  dispatched and a real CV run exists. Not mine to fix -- only to keep naming.
- **Five of seven legs are definitionally SKIP at this HEAD.** T, G, lint/type-check, unit tests and C
  return SKIP on every code path; none has a branch that can return ARMED (I read all five). The gate's
  armed surface is **{K, 3}** -- two legs. Exit 0 means two checks passed, not seven. Correcting my own
  earlier phrasing: under F-3 those four were *unreported*, not *unknown*; their status was knowable by
  inspection, and CCD was right to push back on "status unknown".
- **MIN_SUPPORT's value is not bound by the armed gate** (F-4 above). Until it is, gate-green does not
  attest that the ratified floor is 30.
- **Leg 3 binds two fixtures, not the engine's whole behaviour.** It proves the shipped engine
  reproduces the outlier/no-outlier numbers and five verdict-enum cases. It does not exercise
  `run_phase1_cv.py`'s construction choices (150-event intraday ceiling, daily-close forward-return
  target, same-entry-price fixed-N baseline) -- those remain AIQ's judgment call, flagged in that
  file's own header, not re-litigated here.
- **I did not verify `50a16ed`'s authorship chain or CCD's protocol-17 check** -- I verified the code it
  landed, at my own HEAD, by running it. CCL's verification and CCD's check are separate attestations I
  take as reported, not as reproduced.
- **No severity ruling.** F-4's severity and dispatch are CCL's as Lead 4. I propose SEV3 and nothing more.
- Scope honoured: own clone and GitHub only. Nothing of `breakout_model`, the folder `Trade`, Momentum
  Watcher, any key file, or any other seat's folder or session history was opened (D-TRADE-049 rule 2).
  No subagents.

## 7. Verdict

**The phase exit reproduces at `aadc36d`.** Gate exit 0 with all seven legs reporting; leg 3 armed and
self-test-proven; the Phase 1 headline reproduces byte-identically, twice, including after two planted
defects were reverted. F-3 is **closed** -- and its fix is armed in both of its branches, by two seats
independently.

One new finding, F-4, in the gate's coverage of a ratified constant -- not in the engine, whose floor
is correct at 30, and not a defect in anything DevOps just shipped. The Phase 1 numbers stand.
