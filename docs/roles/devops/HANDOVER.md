# Trade DevOps — handover note

Written 2026-12-16 by the DevOps seat, at CCL's request (D-TRADE-049), before this session compacts.
For a compacted or fresh DevOps session. Base when written: `origin/main` `ce3fa71`; updated for
ledger item 30 on base `2915174`.
This note is a pointer set, not a source of truth: where it and the repo disagree, the repo wins —
re-run the gate (LL-10) rather than trusting the states below.

## 1. Open work

The item-30 commit (the one that carries this line) was committed locally and reported to CCL; until
`git merge-base --is-ancestor <it> origin/main` succeeds, it is unpushed open work. Nothing half-done.
Earlier DevOps commits are on `origin/main`: `50a16ed` (25), `246f6cf` (26), `b4fec2a` (27),
`c282a2e` (20), `8f5dfe3` (28), `2915174` (this note).

## 2. Gate legs — state when written

Runner: `scripts/gate/run.py`. Exit 0 = every armed leg green; SKIPs print their reason and are not
counted as green. DevOps wires every leg; the authoring seat never wires its own.

| Leg | State | Why / what proves it |
|---|---|---|
| **K** no-secret (SecOps ORACLE) | **ARMED** | `scripts/gate/legs/secret_scan.py --selftest` plants positives and must catch each. Scans tracked files only. |
| **3** CV reproducibility (QA VERIFIER) | **ARMED**, no SKIP path | `scripts/gate/legs/cv_reproducibility.py --selftest` reintroduces QA's Finding-1 bug in `leg_b.py` (working tree only), must go RED, then restores and must go GREEN. Ten checks incl. the three `MIN_SUPPORT` boundary cases (29/40, 40/29 → UNMEASURED; 30/30 → CLEARED) that bind the floor's VALUE (item 26). |
| **T** provider-taint (SecOps ORACLE) | SKIP | `helm/ingest/` is tracked but the leg is not wired. Waits on SDE1's helm/ingest lane (ledger row 30). |
| **G** spend guard (FinOps PARTIAL) | SKIP | No tracked `helm/spend/` yet. |
| **lint/type-check** (DevOps/B3) | SKIP | No tracked `pyproject.toml`/`setup.cfg` to point ruff/mypy at. |
| **unit tests** (DevOps/B3) | **ARMED** (item 30), no SKIP path | `scripts/gate/legs/unit_tests.py` runs the named suites in `SUITES` — `tests/test_massive_key_resolution.py` (9) and, since CCD-085/086 (2026-12-22), `tests/test_abcd_causal.py` (6) — each with stdlib `unittest` in a child under `-I` with `MASSIVE_API_KEY` removed. RED on import failure, any failure/error, or no test executed — and, since item 32, unless each suite executes EXACTLY its count in `SUITES` with 0 skipped and 0 expected failures. **Adding or removing a test means editing that count in the same commit**; a skip or an `expectedFailure` is RED whatever the count. It runs no other file (not the other suites under `tests/`, not `docs/guardrail-v2.1/analysis/sub2_backfill_analysis.py`). Both suites import the scanner, so the leg needs numpy, pandas and matplotlib (true since item 30; written down in CCD-086); without them it is RED, never SKIP. pytest is not installed; whether to install it is a separate toolchain decision, not yet taken. |
| **C** compliance (Legal HUMAN) | SKIP | Unarmed pending Legal's <4.3> ruling — a policy gate, not a repo signal. |

**Clean-tree done-bar, all must exit 0, each normally AND under `python -I`:** `run.py`,
`cv_reproducibility.py --selftest`, `secret_scan.py --selftest`, `legs/unit_tests.py`,
`tests/test_massive_key_resolution.py`.
A self-test that cannot start under `-I` is not a passing self-test (harness-design §B.1).

**Planted controls on record (working tree only; revert each, then confirm the tree is clean):**
- Item 27 — `git rm --cached helm/validation/engine/leg_b.py` → exit 1, leg 3 `ABSENT -> FAIL`.
  Same for `bar.py`. `GIT_DIR` pointed nowhere → visible FAIL, runner survives.
- Item 28 — rename leg 3's `SHIPPED_TARGETS` key to `"3x"` + un-index `leg_b.py` → exit 1,
  `ARMED -> FAIL` naming it, and no `PASS: outlier` line (the engine was never imported).
  Key renamed only → exit 0. Key renamed + un-index `bar.py` → exit 1 naming `bar.py`.
- Item 26 — `MIN_SUPPORT = 29` in `bar.py` → leg 3 RED.
- Item 30 (unit tests) — planted failing test → `ARMED -> FAIL`; suite un-indexed → `ABSENT -> FAIL`;
  suite with zero tests → RED; failing import → RED; one skipped test → still green (**superseded by item 32: now RED**); every test skipped
  (`setUpModule` SkipTest) → RED; manifest key renamed + suite un-indexed → RED with the suite never run;
  planted `"MASSIVE_API_KEY" in os.environ` check → green as built, RED with the strip disabled.
- Item 32 (exact count) — one class `@unittest.skip`ped (QA-4b's case, `7 executed, 2 skipped`) → RED;
  one test deleted → RED; one extra test, count not bumped → RED; same extra test WITH the count bumped →
  green; `@unittest.expectedFailure` on a test that fails → RED. Prove restores with `git write-tree` on
  a throwaway index fed from the working tree (`GIT_INDEX_FILE=... git read-tree <base>; git add -u`),
  plus raw sha256 — write-tree alone only hashes the index, and autocrlf hides line-ending drift.
  Never use `assertNotIn(..., os.environ)` in a control: its failure message prints the environment.
- Restore with `git reset -q HEAD -- <path>`; back gate files up and `sha256sum -c` before editing them.

Status labels mean different things — do not harmonise them: `ABSENT -> FAIL` = the runner's manifest
check; `ARMED -> FAIL` = the leg ran and returned RED (or its run function crashed after arming);
`CRASH -> FAIL` = the checker itself raised.

## 3. `SHIPPED_TARGETS` / `REQUIRED_TRACKED`, short

- `scripts/gate/legs/repo_files.py` `SHIPPED_TARGETS` — a **declared** manifest of each armed leg's
  shipped paths (leg 3: `leg_b.py`, `bar.py`). The runner checks it inside each leg's `try`, before the
  checker runs: an untracked declared target is `ABSENT -> FAIL`, never SKIP. Declared, not computed
  (computing "has it shipped?" from the repo is the circularity item 27 fixed); not from git history
  (rewritable and clone-dependent).
- `cv_reproducibility.py` `REQUIRED_TRACKED` — leg 3's **own** list of what it imports, checked in
  `main_check()` before `run_checks()` (which is where the import happens), independent of the
  manifest. So a manifest edit alone cannot disarm the leg, and the gate cannot execute an untracked
  engine file. Standalone and under the runner give the same verdict.
- **B.1 reviewer line (harness-design.md):** when a leg arms, its shipped targets go into
  `SHIPPED_TARGETS` in the same commit. No code checks the manifest is complete; that is the reviewer's
  job. Same for a leg declaring its own `REQUIRED_TRACKED`.

## 4. Item 30 — done, pending verification

Ledger row 30 in `docs/roles/lead/open-items-ledger.md`. The unit-tests leg is armed (table above), and
leg K's description now reads "rules K0-K6 as coded in legs/secret_scan.py" instead of naming
`docs/security/key-denylist.md` as its authority; the rules are unchanged. Still uncovered:
`docs/guardrail-v2.1/analysis/sub2_backfill_test.py` (never run by any leg) and `helm/ingest/` (leg T
SKIP, waits on SDE1). The row stays open until CCL closes it.

## 5. Lessons from items 25–30

- **LL-48 (a gate that cannot fail is worse than none).** Item 25: one leg's crash stopped the runner
  before four later legs, so per-leg isolation is part of "armed". Item 26: a leg can be armed on the
  *shape* of a rule and still blind to its *value* — test the exact boundary. Items 27–28: a leg must not
  decide its own arming, and must not be disarmable by a single edit elsewhere; prove every fix with a
  planted control that reproduces the defect first.
- **LL-48, item 30 addendum.** Control (f) found a bug in the leg, not just a property of it: a suite
  loaded by path without a `sys.modules` entry has its `setUpModule` silently skipped by unittest. A
  control that does not bite as planted is evidence; investigate it before blaming the control.
- **LL-10 (run it, don't read it).** Reproduce the defect before fixing it. Item 28's repro showed it was
  worse than reported (a PASS on executed untracked code, not a SKIP). Verify peer SHAs with
  `git ls-remote`, not from the message.
- **LL-35 (state what you did NOT cover).** Every report ends with NOT COVERED; items 25–28 closed
  disarming paths without adding coverage; item 30 is the first to add some (armed surface {K, 3, unit
  tests}).
- **LL-54 (append collision: keep both, yours last — then byte-prefix check).** On the item-20 rebase two
  log entries ended with the same line; git hoisted one copy outside the conflict and keep-both silently
  deleted QA's sign-off. Marker arithmetic cannot see that. After any working-log rebase or append,
  check the incoming content is an exact byte prefix of the result — even when there was no conflict.

**Environment traps:** stored blobs are LF, working tree CRLF (`core.autocrlf=true`). In this Git Bash,
`grep -c $'\r'` and `awk /\r$/` miscount CR — use Python on raw bytes. Python is 3.12.10; tests are
stdlib `unittest`. Your shell holds a real `MASSIVE_API_KEY`: tests must clear it inside
`patch.dict(os.environ)`; check presence only, never print a value.

## 6. Standing rules that bind this seat

- **CCD-038:** No HELM seat calls Massive, SEC-API.io or any other data provider through a connector or
  tool unless (a) a task dispatched by the Lead names the call, and (b) Arthur has authorized live
  provider calls for that work. Any call made in error is reported to the Lead at once, with the count
  and the time. A Massive connector may appear in this session's tool list; its presence is not
  authorization.
- **D-TRADE-049 rule 2:** own clone and GitHub only; no other folder, Momentum Watcher, key file, key-file
  path or chat history; nothing of `breakout_model`; no subagents.
- Never print, echo, log or read a key or key file; never dump `os.environ`.
- Write-lane: root config, docker-compose*, `.github/**`, `scripts/gate/**`, RLS/policy lint, drift guard,
  secrets/keys, `.mcp.json`; read-only elsewhere. Nothing under `helm/` unless a dispatch says so.
- Commits: targeted `git add <paths>` only, trailer exactly `Authored by: Mähnbach <noreply@mahnbach.com>`,
  commit locally, **do not push** (Arthur pushes after CCL and CCD). No model IDs in the repo.
- Report once at completion with SHA, parent, tree and the full format-patch, so CCL can rebuild at
  source. Log each completed item in `docs/app-design/working-log.md`; only the Lead edits
  `canonical-design.md`.
