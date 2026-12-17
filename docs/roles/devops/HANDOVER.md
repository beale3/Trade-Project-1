# Trade DevOps — handover note

Written 2026-12-16 by the DevOps seat, at CCL's request (D-TRADE-049), before this session compacts.
For a compacted or fresh DevOps session. Base when written: `origin/main` `ce3fa71`.
This note is a pointer set, not a source of truth: where it and the repo disagree, the repo wins —
re-run the gate (LL-10) rather than trusting the states below.

## 1. Open work

**None.** Nothing committed-but-unpushed, nothing half-done, no stash, no branch but `main`.
Every DevOps commit from items 25–28 and 20 is an ancestor of `origin/main` (checked by
`git merge-base --is-ancestor`): `50a16ed` (25), `246f6cf` (26), `b4fec2a` (27), `c282a2e` (20),
`8f5dfe3` (28).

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
| **unit tests** (DevOps/B3) | SKIP | Discoverable tests are tracked, but pytest is not wired — **and pytest is not installed; CCL ruled do not install it**. Row 30 says arm on stdlib `unittest` first. |
| **C** compliance (Legal HUMAN) | SKIP | Unarmed pending Legal's <4.3> ruling — a policy gate, not a repo signal. |

**Clean-tree done-bar, all must exit 0, each normally AND under `python -I`:** `run.py`,
`cv_reproducibility.py --selftest`, `secret_scan.py --selftest`, `tests/test_massive_key_resolution.py`.
A self-test that cannot start under `-I` is not a passing self-test (harness-design §B.1).

**Planted controls on record (working tree only; revert each, then confirm the tree is clean):**
- Item 27 — `git rm --cached helm/validation/engine/leg_b.py` → exit 1, leg 3 `ABSENT -> FAIL`.
  Same for `bar.py`. `GIT_DIR` pointed nowhere → visible FAIL, runner survives.
- Item 28 — rename leg 3's `SHIPPED_TARGETS` key to `"3x"` + un-index `leg_b.py` → exit 1,
  `ARMED -> FAIL` naming it, and no `PASS: outlier` line (the engine was never imported).
  Key renamed only → exit 0. Key renamed + un-index `bar.py` → exit 1 naming `bar.py`.
- Item 26 — `MIN_SUPPORT = 29` in `bar.py` → leg 3 RED.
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

## 4. Item 30 — NOT dispatched

Ledger row 30 in `docs/roles/lead/open-items-ledger.md` (owner Trade DevOps): shipped code no armed leg
covers, plus leg K's PASS-line wording. Read it there. **Do not start it** — it comes as its own task.

## 5. Lessons from items 25–28

- **LL-48 (a gate that cannot fail is worse than none).** Item 25: one leg's crash stopped the runner
  before four later legs, so per-leg isolation is part of "armed". Item 26: a leg can be armed on the
  *shape* of a rule and still blind to its *value* — test the exact boundary. Items 27–28: a leg must not
  decide its own arming, and must not be disarmable by a single edit elsewhere; prove every fix with a
  planted control that reproduces the defect first.
- **LL-10 (run it, don't read it).** Reproduce the defect before fixing it. Item 28's repro showed it was
  worse than reported (a PASS on executed untracked code, not a SKIP). Verify peer SHAs with
  `git ls-remote`, not from the message.
- **LL-35 (state what you did NOT cover).** Every report ends with NOT COVERED; armed surface is still
  {K, 3} — closing disarming paths is not adding coverage.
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
