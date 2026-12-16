# QA closing check -- ledger item 28 (leg 3 binds to its engine files, not just to the manifest)

**Verified at:** `8f5dfe3801b693c2b6c28ce551b80c4409d4723a`, tree `7e0d426c3f51506db082776fe6b72f89a21a97d3`
**Dispatched by:** CCL (D-TRADE-049 rule 1), agreed in CCD-032. Defect raised as CCD-024 (SEV4).
**Seat:** QA (VERIFIER tier). Own clone, own credential, exit codes only. Builder != judge: DevOps wrote
the fix, QA ran it. QA planted every control in this clone and reverted every one.

## Verdict

**Item 28's fix holds.** Every dispatched control reproduced with the expected exit code and the
expected transcript lines. Three controls beyond the dispatch also hold. Nothing to stop on.

## Result table

| # | Control | Expected | Exit | Leg 3 line |
|---|---------|----------|------|------------|
| 0 | clean tree | 0 | **0** | `ARMED  -> PASS`, 10 `PASS:` lines incl. `PASS: outlier` |
| A | manifest key `"3"`->`"3x"` + `leg_b.py` un-indexed | 1, ARMED->FAIL naming `leg_b.py`, no `PASS: outlier` | **1** | `ARMED  -> FAIL`, reason names `leg_b.py`, **no `PASS: outlier` line** |
| A-restore | revert both | 0, clean | **0** | transcript byte-identical to #0 |
| C | `leg_b.py` un-indexed only | 1, ABSENT->FAIL | **1** | `ABSENT -> FAIL` (runner, not leg-side) |
| C-restore | re-index | 0, clean | **0** | transcript byte-identical to #0 |
| B (not dispatched to QA) | manifest key `"3"`->`"3x"` only | 0 | **0** | `ARMED  -> PASS` |
| D (QA's own) | key renamed + `bar.py` un-indexed | RED naming `bar.py` | **1** | `ARMED  -> FAIL` naming `bar.py`, **no `PASS: clearance_verdict` lines at all** |
| QA-1 | control A + `leg_b.py` poisoned to raise on import | clean FAIL, no traceback | **1** | `ARMED  -> FAIL`, **no RuntimeError, no traceback** |
| QA-2 | poison alone, index healthy (liveness) | CRASH | **1** | `CRASH: RuntimeError: QA ORDERING CONTROL...` |
| QA-3 | `leg_b.py` un-indexed, manifest intact, **standalone** entry | one de-duplicated path | **1** | reason names `leg_b.py` exactly **once** |

Verbatim leg-3 lines, control A:

```
leg 3 (CV reproducibility): RED -- required engine file(s) not tracked: helm/validation/engine/leg_b.py.
  A leg whose target has shipped must arm or FAIL, never SKIP (ledger items 27, 28).
  leg 3    [QA VERIFIER / DevOps wires  ] ARMED  -> FAIL  (CV reproducibility -- shipped helm/validation/engine reproduces QA's audited numbers)
```

Control C, for contrast -- the two fault types are in fact distinguishable in the transcript:

```
  leg 3    [QA VERIFIER / DevOps wires  ] ABSENT -> FAIL  (CV reproducibility -- shipped helm/validation/engine reproduces QA's audited numbers)
```

Under every control, legs K, T, G, lint/type-check, unit tests and C all still reported. F-3's
crash-isolation is still holding.

## The three checks QA added, and why

**QA-1 / QA-2 -- "checked before the import" proved positively, not by absence.** The commit message
rests the no-execution claim on absence: "confirmed by absence: under the control the `PASS: outlier`
line is gone." A missing line is weak evidence -- it is equally consistent with the engine having been
imported and the check firing afterwards. So QA ran control A again with `leg_b.py` additionally
poisoned to `raise RuntimeError` at module scope. Result: the same clean `required engine file(s) not
tracked` FAIL, **no traceback** -- the import did not happen.

That control is worthless unless it can fire (LL-48), so QA-2 ran the poison alone on a healthy index:
the gate imported `leg_b.py` and reported `CRASH: RuntimeError: QA ORDERING CONTROL: leg_b.py was
IMPORTED`. The poison is live. The pair is the proof; QA-1 on its own would not have been.

**D -- the `bar.py` half, which CCD left to DevOps's judgement.** No seat other than its author had run
it. It is RED, and the stronger signal is what is *missing* from the transcript: all eight
`PASS: clearance_verdict` lines are gone, so D-029's and D-044's floor cases did not run against an
untracked `bar.py`. Including `bar.py` was the right call and it earns its one line of tuple.

**QA-3 -- the de-duplication claim, which is only reachable standalone.** `main_check` de-duplicates
`missing_shipped_targets(LEG_ID) + missing_own_targets()` via `dict.fromkeys`. Under `run.py` that
branch is unreachable: the runner's own shipped-target check fires first and `continue`s, so
`main_check` is never called with a non-empty manifest result. The only reachable path is the
standalone entry point, where QA confirmed the path is printed exactly once. Not a defect -- the
de-dup is correct and it is needed exactly where it is reachable -- but worth recording that `run.py`
alone cannot exercise it.

## Mechanical checks re-run on this revision (LL-51)

- `python -I scripts/gate/run.py` -- exit 0, transcript byte-identical to the pre-control baseline
- `python -I scripts/gate/legs/cv_reproducibility.py --selftest` -- exit 0, tree clean afterwards
- `python -I scripts/gate/legs/secret_scan.py --selftest` -- exit 0
- `python -I -m unittest discover -s tests -q` -- 9 tests, OK, exit 0 (see residual 3)
- leg 3 standalone under control A -- identical RED, **exit 1 not 2**; both entry points still agree
- Provider pre-check -- **zero provider calls.** `tests/test_massive_key_resolution.py` only exercises
  env-var resolution through `tools.rolling_watchlist`; `helm/ingest/massive.py`'s `requests.get`
  fetchers are not reachable from any armed leg, and leg T is still SKIP
- Restoration proved past `git status`: after every control, index blob
  `9d04959ee8b1564f2a3643260cc6f077f84600df` == `HEAD:helm/validation/engine/leg_b.py`, and
  `git write-tree` == `7e0d426c...` exactly

## NOT COVERED (LL-35)

1. **Renaming the manifest key is itself undetected.** Control B is exit 0. After a rename, leg 3's
   `SHIPPED_TARGETS` entry is orphaned and the runner's `ABSENT -> FAIL` path for leg 3 is dead, with
   no signal of any kind. The leg-side list still guards the import, which is the point of item 28 --
   but the doubling is a *conjunction*: the first of the two edits is silent, and only the second
   produces RED. Noted, not pressed: a mechanism that detected an orphaned key would be the harness
   reasoning about its own coverage, which is the circularity item 27 was about. This is why the
   reviewer line in harness-design.md B.1 is load-bearing rather than decorative.
2. **Manifest completeness is still unchecked, and now has named instances.** `helm/ingest/` is
   tracked and `docs/guardrail-v2.1/analysis/sub2_backfill_test.py` plus
   `tests/test_massive_key_resolution.py` are tracked, while leg T and the unit-tests leg are both
   still SKIP. Those SKIPs are honest and exit-visible -- they say "not yet wired -- next DevOps task",
   which is accurate: the legs have not armed, so the B.1 reviewer line is not violated. Recorded only
   so that the residual QA and DevOps raised on item 27 is no longer hypothetical.
3. **A shipped test suite that no gate leg runs.** `tests/test_massive_key_resolution.py` is a real
   9-test suite and nothing in the gate executes it; QA ran it by hand (exit 0). Not item 28's
   business and the SKIP reason declares it, but the gate's green does not cover those 9 tests.
4. **Only leg 3 was examined for this defect class.** QA probed leg K, the other armed leg, by
   un-indexing its rule-set doc `docs/security/key-denylist.md`: the gate stayed green AND leg K's
   self-test still reported "every positive control bites". Leg K's K0-K6 patterns live in the module,
   not in the doc, so there is no item-28-class hole there -- verified by running the self-test, not
   inferred. One cosmetic note: leg K's PASS line still names the doc as its authority while the doc is
   untracked. Provenance only; the rules still bite. The unarmed legs were not probed.
5. **The full real-data reproducibility mandate stays open.** Unchanged from Stage 3: leg 3 reproduces
   QA's audited numbers from fixtures. No real CV run exists until SDE1's helm/ingest lane is
   dispatched. Named, not QA's to fix.
6. Nothing of `breakout_model`, the folder `Trade`, Momentum Watcher, any key file, any other seat's
   folder or any other session's history was opened. No subagents. QA did not modify the code under
   test outside reverted working-tree controls, and staged no defect at any point -- the one `git add`
   of `leg_b.py` under QA-1 restored HEAD's bytes first, so the poison never entered the index.

Authored by: Mähnbach <noreply@mahnbach.com>
