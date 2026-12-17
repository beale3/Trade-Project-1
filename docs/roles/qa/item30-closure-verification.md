# QA closing check -- ledger item 30 (the unit-tests leg is armed on one named suite)

**Verified at:** `d950e1009f9f30844b53df63955178ee7b6b432b`, tree `9b4037d2cb5dd958b2fe2e7b66b91f6b99381768`
**Dispatched by:** CCL (D-TRADE-049 rule 1), agreed in CCD-042.
**Seat:** QA (VERIFIER tier). Own clone, own credential, exit codes only, every gate run under
`python -I`. Builder != judge: DevOps wrote the leg, QA ran it. QA planted every control in this clone
and reverted every one.

## Verdict

**Item 30 holds.** Baseline, Control A and Control G reproduced with the expected exit codes and the
expected transcript lines. Five controls beyond the dispatch also behave as the leg's docstring says.
Nothing to stop on. One design question is raised for CCL below (QA-4b); it is not a finding.

## Provider calls: zero (CCD-038)

- **Through code: zero.** QA read the whole suite before anything executed it. Every test reads the
  environment, or reads the *source text* of `helm/ingest/massive.py`; none calls a fetcher. The
  `requests.get` sites in `tools/rolling_watchlist.py` (three) are all inside functions, none at module
  level, and none is reached by the suite. The leg's child process runs with `MASSIVE_API_KEY` removed
  (verified by QA-3 below, not inferred).
- **Through any connector: zero.** A Massive connector appears in this session's tool list. It was never
  loaded and never called. No other data-provider tool was called.
- `MASSIVE_API_KEY` is **present** in QA's shell. Checked for presence only; its value was never read
  or printed. For QA-3 it was overridden with a dummy for that one run, so the real value never entered
  any control.
- Calls made in error: none.

## Result table

| # | Control | Expected | Exit | Unit-tests leg |
|---|---------|----------|------|----------------|
| 0 | clean tree | 0, ARMED->PASS, 9/9/0 | **0** | `ARMED  -> PASS`, `9 collected, 9 executed, 0 skipped` |
| A | planted failing test class appended (working tree) | 1, ARMED->FAIL, 10 collected, 1 failed | **1** | `10 collected, 10 executed, 0 skipped, 1 failed`, `ARMED  -> FAIL` |
| A-restore | `git checkout --` | 0 | **0** | transcript byte-identical to #0, write-tree == `9b4037d2` |
| G | manifest key `"unit tests"`->`"unit testsx"` + suite un-indexed | 1, "required suite(s) not tracked", suite never ran | **1** | `RED -- required suite(s) not tracked: tests/test_massive_key_resolution.py.`, no `collected` line |
| G standalone | same tree, `legs/unit_tests.py` directly | same | **1** | identical RED |
| G-restore | clean bytes, re-index, revert manifest | 0, clean, `9b4037d2` | **0** | byte-identical to #0; index blob `60dce189...` == HEAD's |
| QA-1 | G + suite poisoned to raise at module scope | clean RED, no import error | **1** | identical RED, **no `cannot be imported` line** |
| QA-2 | poison alone, index healthy (liveness) | import-error FAIL | **1** | `FAIL: ...: cannot be imported -- RuntimeError: QA ORDERING CONTROL...` |
| QA-3 | test asserting the key is absent; gate run with a dummy key exported | 0, 10 executed | **0** | `10 collected, 10 executed, 0 skipped` |
| QA-3 liveness | same test run directly, no gate, dummy set | FAIL | **1** (unittest) | `AssertionError: True is not false : QA CONTROL 3: MASSIVE_API_KEY reached the test process` |
| QA-4a | every class skipped via `unittest.skip` class decorators | RED, "no test executed" | **1** | `no test executed (10 collected, 0 executed, 10 skipped ...)` -- see note |
| QA-4b | only `NeverReadsAFile` skipped (2 tests) | per docstring: GREEN, skips visible | **0** | `9 collected, 7 executed, 2 skipped`, `ARMED  -> PASS` |
| QA-5 | manifest key renamed ONLY (item 28's Control B shape) | 0 | **0** | `9 collected, 9 executed, 0 skipped`, `ARMED  -> PASS` |

Verbatim, Control A:

```
  FAIL: tests/test_massive_key_resolution.py: 10 collected, 10 executed, 0 skipped, 1 failed, 0 errors, 0 unexpected successes, 0 loader errors
unit-tests leg: RED -- see above.
  leg unit tests [DevOps/B3                   ] ARMED  -> FAIL  (stdlib unittest -- tests/test_massive_key_resolution.py only)
```

Verbatim, Control G:

```
unit-tests leg: RED -- required suite(s) not tracked: tests/test_massive_key_resolution.py.
  A leg whose target has shipped must arm or FAIL, never SKIP (ledger items 27, 28, 30).
  leg unit tests [DevOps/B3                   ] ARMED  -> FAIL  (stdlib unittest -- tests/test_massive_key_resolution.py only)
```

Under every control, every other leg still reported.

## The checks QA added, and why

**QA-1 / QA-2 -- "the suite never ran" proved positively.** The dispatch's evidence for G is absence:
"no line showing the suite ran". As on item 28, absence is weak. QA re-ran G with the suite poisoned to
raise at module scope: the same clean RED, no import-error line -- the child never executed the suite.
Then, because a control that cannot fire proves nothing (LL-48), QA ran the poison alone on a healthy
index and got `cannot be imported -- RuntimeError: QA ORDERING CONTROL`. The pair is the proof. The poison
never entered the index: G was restored with clean bytes before `git add`.

**QA-3 -- the key-stripping claim (CCD-038).** The leg says the child's environment has
`MASSIVE_API_KEY` removed, "so a future test that forgets to cannot pass off the developer's real key".
That is a safety claim, so QA tested it rather than reading it. A planted test asserts the key is absent;
through the gate, with a dummy key exported, it passes. On its own that is vacuous, so the same test was
run directly, outside the gate, with the dummy set: it fails. The assertion is live, and the gate's
stripping is what made it pass. QA used `assertFalse(... in os.environ)` deliberately: `assertNotIn`'s
failure message prints the whole container, which here would have been the entire environment.

**QA-4a -- "a suite that ran nothing proved nothing".** DevOps's own control for this used `setUpModule`.
QA used a different mechanism, class decorators on every class, which is the likelier accidental path:
RED, exit 1. *Note on the count:* it reads `10 collected` from a 9-test suite. That is QA's control, not
the leg: the control's loop variable stays bound at module level to the last class it touched, and
`loadTestsFromModule` collects every `TestCase` subclass bound in the module, so that one-test class was
collected twice. QA confirmed it by listing test ids (`DUPLICATE x2:
StrictReaderIsWhatIngestUses.test_ingest_imports_the_strict_reader`). The verdict is unaffected.

**QA-4b -- the design question.** The suite's own docstring calls `NeverReadsAFile` "the load-bearing
one". One line, `unittest.skip(...)(NeverReadsAFile)`, takes both of its tests out and the gate stays
**exit 0**, `ARMED -> PASS`, with `7 executed, 2 skipped` in the PASS line. That is exactly what the leg
documents -- a skip is visible, never silent, and only an all-skipped suite is RED -- and it matches the
runner's semantics for leg-level SKIPs. So it is not a defect. It is raised because it has the shape of
items 27 and 28: one line of edit removes the check that matters, and the only signal is a number a
reader must notice, not an exit code. Whether a named suite should pin its expected executed count, or
treat any skip as RED, is a policy call for CCL and CCD, not QA's.

## Mechanical checks re-run on this revision (LL-51)

- `python -I scripts/gate/run.py` -- exit 0, transcript byte-identical to baseline after every restore
- `python scripts/gate/run.py` (not isolated) -- exit 0
- `python -I scripts/gate/legs/cv_reproducibility.py --selftest` -- exit 0
- `python -I scripts/gate/legs/secret_scan.py --selftest` -- exit 0
- Restoration proved past `git status` after every control: `git write-tree` == `9b4037d2...` exactly

## NOT COVERED (LL-35)

1. **The leg trusts the suite's content.** A vacuous test (`pass`) counts as executed and passing, and
   suite code runs in the child that reports its own counts. Not probed; true of every test runner, and
   outside the defect class items 27, 28 and 30 address.
2. **RED transcripts are clone-variant.** Control A's FAIL tail carries the clone's absolute Windows path,
   including the local user-profile directory, so two seats' RED transcripts will not diff line for line
   (the property item 26's rider established for reasons). GREEN transcripts are unaffected. Leg 3's CRASH
   tracebacks already behaved this way, so this is not new in item 30. Also worth knowing before pasting a
   RED transcript anywhere outside the team.
3. **Renaming the manifest key alone is undetected on this leg too** (QA-5, exit 0) -- item 28's Control B
   residual, now measured on a second leg rather than assumed. The doubled binding is a conjunction whose
   first edit is silent; the B.1 reviewer line carries it, as before. Not pressed, for item 28's reason.
4. **Only one suite is armed.** `docs/guardrail-v2.1/analysis/sub2_backfill_test.py` and
   `helm/validation/audit/stage2_audit.py` are still not run by any leg -- by design: the suite is named,
   not discovered. Leg T is still SKIP with `helm/ingest/` tracked.
5. **Real-data reproducibility stays open** pending SDE1's helm/ingest lane. Named, not QA's to fix.
6. Nothing of `breakout_model`, the folder `Trade`, Momentum Watcher, any key file, any other seat's folder
   or any other session's history was opened. No subagents. No code under test was modified outside
   reverted working-tree controls, and no defect was staged at any point.

Authored by: Mähnbach <noreply@mahnbach.com>
