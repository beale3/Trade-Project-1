# DevOps — gate-harness + Phase-1 repo/CI design-of-record

> 🔒 **Re-authored 2026-08-01 for the personal-tool pivot (D-TRADE-020, LL-19 — re-author, not patch).**
> The prior version of this document (Node/TS · Fastify · React · Docker-Postgres · RLS/tenant-isolation ·
> the SaaS-scale money-truth chokepoint) **no longer describes HELM** and is deleted below, not parked —
> `<3.5>` drops Node/Fastify/React entirely; there is no service, no web surface, no multi-tenant DB.
>
> **⚠️ STALE BANNER, kept for history — P-1 cleared long ago (2026-08-30, D-TRADE-034) and build is
> underway (Stages 1–4 of the AI/ML→AIQ→QA→DevOps chain, `scripts/gate/{run.py,legs/*.py}` and
> `helm/validation/{engine,audit}/` are real, shipped code as of 2026-08-31).** The "hold, design-only"
> framing below described 2026-08-01's state, not today's — left as-is per this project's append-don't-
> rewrite discipline rather than silently edited. §B/§C/§D/§E/§F below are correspondingly dated; treat
> `scripts/gate/run.py` and its legs as the actual source of truth for what's armed right now, this
> document as the historical design rationale for why. Individual sections updated where a specific build
> task (e.g. leg 3, below) required correcting them.

Author: DevOps seat (clone `Trade - DevOps`). Reviewers on Phase-1 GO: Lead (infra tradeoffs) · QA
(re-runs the harness + every CV script) · GA (leg-coverage audit) · SecOps (owns leg K/T rule content,
already authored — I wire it, not re-derive it) · FinOps (owns the spend-guard cap values) · **Architect
(ADR-0001 owner — module boundaries, lane cut, the 9 non-negotiables I wire as legs)**.

---

## §A · Validated environment (re-verified 2026-08-01, THIS session — LL-1)
Independently confirmed, not taken on the Lead's word alone (verify-don't-attest, §Routines).

| Item | Validated value | Note |
|---|---|---|
| OS / arch | Windows 11 (10.0.26200) · AMD64 | dev host is Windows; CI (if any) should still be OS-portable Python |
| git | ✅ 2.55.0.windows.2, clone identity `Mähnbach <noreply@mahnbach.com>` | unchanged from prior verification |
| **Python** | ✅ **3.12.10** at `C:\Users\beale\AppData\Local\Programs\Python\Python312\python.exe`, resolves on PATH in **this** session (not just the Lead's) | closes the earlier D-TRADE-017 "is this session-specific?" open question — Python was present the whole time; only Node/Docker/pnpm/gh are genuinely absent |
| pip | ✅ 26.1.2 | — |
| **Key libs (importable now)** | pandas 3.0.3 · numpy 2.5.1 · scipy 1.18.0 · yfinance 1.5.2 · matplotlib 3.11.1 · requests 2.34.2 | matches every library the existing screener/backtest/study scripts already use — **zero new-dependency risk for the core analysis stack** |
| ruff / mypy / pytest | 🟡 **not yet installed** (`No module named ruff/mypy/pytest`) | trivial `pip install ruff mypy pytest`, $0, no PATH/admin friction unlike Node/Docker — this is the one real Phase-1-scaffold prerequisite |
| Node / npm / npx / pnpm / docker / gh | 🔴 still absent (D-TRADE-017, unchanged) | **superseded, not fixed** — `<3.5>` drops the entire Node/Docker stack; only re-verify if a non-Python piece is ever pulled in |
| Referenced external artifacts | `Downloads/rolling_watchlist (3).py` ✅ present; `{regime,catalyst,short-interest,float}-study/` ✅ all 4 present at `C:\Users\beale\*-study\`; `tools/rolling_watchlist.py` ✅ already in this repo | 🟢 **UPDATED 2026-08-04 (D-TRADE-028):** the earlier "options-screener/0DTE-engine ZIP not yet located" row is stale — canonical `<1.1>` confirms that search was for an artifact that never needed finding (P-2 is MOOT, not resolved-by-search); the real scanner has been `tools/rolling_watchlist.py`, in-repo, the whole time (also the D-TRADE-023 dashboard's backend) |
| Ports | N/A — no service, no transport leg (`<3.3>` N/A, gate-spec drops transport smoke) | dropped, not carried forward |

---

## §B · Gate-harness design (VERIFIER tier — unchanged mandate, lighter mechanism)
Same discipline as before — **exit-code-honest**, never a piped-tail grep; every leg **ARMED** (proven to
FAIL on a planted negative control) or **exit-visible SKIP**; LL-48's done-bar (a leg never seen to fail is
unproven) still governs.

### B.1 Runner shape (re-scoped: pure Python, no Node dependency)
- **Single source of truth:** `scripts/gate/run.py` (stdlib + at most `ruff`/`mypy`/`pytest` as
  subprocesses), invoked as `python scripts/gate/run.py` or a thin `gate` console-script entry point once
  `pyproject.toml` exists. No `npx`/Node dependency anywhere in the harness — the earlier design's
  cross-platform-via-Node choice is moot now that the whole stack is Python.
- **Leg registry:** `scripts/gate/legs/*.py`, each exposing `{id, name, arms_at, status, run(), negative_control}`.
- **Status vocabulary unchanged:** `ARMED` / exit-visible `SKIP` (never a vacuous green); runner exits
  non-zero **iff** any ARMED leg fails.
- **A leg that RAISES is that leg's FAIL, and the rest of the gate still runs** (added 2026-12-14, QA's
  F-3). Both the leg's checker and its run function are wrapped; the exception type and message are
  printed on the leg's FAIL line, a traceback follows for diagnosis, the final result is FAIL (exit 1),
  and the loop continues to the remaining legs. Rationale, found the hard way: leg 3's stale call
  signature raised `TypeError` and the *unhandled* exception killed the runner mid-table — four legs
  never ran and the gate said nothing about them either way. An armed leg that cannot execute is not
  green, and a crash in one leg is not a reason to stop reporting on the others.
- **Every file-existence reason is computed from TRACKED files only** (added 2026-12-15, CCL's SEV4,
  CCD agreed) — `scripts/gate/legs/repo_files.py` wraps `git ls-files`, and no leg consults the working
  tree. Several legs report "this surface does not exist yet" as their exit-visible SKIP reason; computed
  from the working tree, those reasons were **per-clone**, because a working tree carries each seat's
  untracked scratch files and git-excluded paths. Found live: the unit-tests SKIP reason named a
  git-excluded `ccl_judge/test0/test_rebuild_synthetic.py` in CCL's clone and a different,
  backslash-separated path in DevOps's. Same commit now yields the same gate transcript in every clone,
  so two seats can compare output line for line — which is the whole point of a VERIFIER-tier artifact.
  Results are sorted and forward-slashed, so the output is stable against filesystem walk order and
  path separator as well as against clone contents. **No filesystem fallback on purpose:** if
  `git ls-files` cannot run the helpers raise, and the runner turns a raising checker into that leg's
  visible FAIL — falling back to `os.walk` would quietly reintroduce the bug. Trade-off accepted and
  recorded: an engine that is present locally but *untracked* now SKIPs rather than arming (an untracked
  engine is not what the commit ships and must not turn the gate green for anyone else), and one that is
  tracked but missing locally arms and then FAILs on import (an armed leg whose surface is absent is not
  proven green). 🔒 **First half SUPERSEDED 2026-12-15 by item 27 below:** a present-but-untracked engine
  is now `ABSENT -> FAIL`, not SKIP — that SKIP was the disarming path CCD found. The reasoning behind it
  still holds (an untracked engine is not what the commit ships); what changed is the verdict it earns.
  The second half stands unchanged.
- **The LL-48 "no ARMED legs ran" warning is suppressed when the gate is already failing** (added
  2026-12-15, CCD's note). That warning exists to catch *vacuous green*; printed directly above
  `GATE: FAIL (an armed leg reported RED)` it reads as self-contradictory. The case that produced it is a
  checker that crashed before handing back its run function. The FAIL line and its traceback are the
  honest signal there. Both halves are armed: with every armed checker crashing the warning is absent
  (exit 1), and with every armed leg disarmed to SKIP and nothing failing it still prints (exit 0).
- **A leg whose target has already SHIPPED must arm or FAIL — never SKIP** (added 2026-12-15, ledger
  item 27 / CCD-019 follow-up 2; the defect pre-dates `246f6cf`). Found by CCD: with
  `helm/validation/engine/leg_b.py` removed from the index, leg 3 reported SKIP and the gate passed on
  leg K alone, exit 0 — with the engine still on disk and fully working. The bug was **circular**: leg 3
  decided whether to arm by asking whether the engine was present, so removing the engine also removed
  the only check on the engine, and the gate stayed green. **Mechanism: a declared manifest**,
  `repo_files.SHIPPED_TARGETS` — a fixed, reviewed `leg id -> required paths` map, enforced in the
  runner's loop for *every* leg before its checker runs; a declared path that is not tracked prints
  `ABSENT -> FAIL` and the gate exits 1. Three deliberate choices. (1) **Declared, not computed:** any
  rule the harness derives about itself from its own present contents has the same circular shape and
  can be disarmed the same way — "has this target shipped?" is a fact about decisions already taken,
  not about which bytes exist now, so the harness states it and the statement is reviewed in the diff.
  (2) **Not derived from git history** (CCL's constraint): history is rewritable and clone-dependent —
  `--depth=1`, a rebase or a filter each change the answer, reintroducing exactly the per-clone variance
  the tracked-files fix above removed. (3) **In the loop, not in each leg's checker**, so no leg can
  forget the rule and no future leg has to remember it — a leg deciding its own arming is the bug. The
  check sits *inside* the per-leg `try`, because it queries `git ls-files` and is allowed to raise;
  outside it, that raise would kill the runner mid-table — the F-3 regression. Consequence: **leg 3 no
  longer has a SKIP state**, and `engine_present()` is gone along with the SKIP it existed to produce.
  Legs whose target has **not** shipped (T, G, lint/type-check) are deliberately absent from the
  manifest and keep their computed, tracked-only SKIP reasons. (The unit-tests leg left this list on
  2026-12-16, ledger item 30 — see §B.3.)
- **A crashing checker prints `CRASH -> FAIL`, not `ARMED -> FAIL`** (added 2026-12-15, ledger item 27
  rider (a), the Lead's note on `90a1a15`). The checker is what decides whether a leg arms, so when the
  *checker* raises the run never established that the leg armed at all — legs that can never arm (T, G,
  lint/type-check, unit tests) were printing a claim the gate could not back. The verdict was always
  correct and still fails closed; only the label was wrong. **Not** changed on the other crash path: when
  the *run function* raises, the checker already returned ARMED, so that leg demonstrably did arm and
  `ARMED -> FAIL` is the accurate reading there. Status tokens are padded to a common width
  (`ARMED  `, `CRASH  `, `ABSENT `) so leg lines stay column-aligned for line-for-line transcript diffs.
- **Every leg's `--selftest` must pass under `python -I` as well as normally** (added 2026-12-15, ledger
  item 27 rider (b); DevOps's own offer after CCD-019 follow-up 1). Isolated mode is not a curiosity
  here: this repo's own operating guidance calls for `-I` when running Python over untrusted input, and
  under `-I` Python does **not** put the script's own directory on `sys.path`. Leg 3's fallback import
  therefore raised `ModuleNotFoundError` and `--selftest` exited 1 *before testing anything* — which at
  the exit-code level is indistinguishable from a negative control that failed to bite, the one
  confusion a VERIFIER-tier leg exists to prevent. A self-test that cannot start is not a passing
  self-test. Both invocations are therefore part of the done-bar, and both are run on every harness
  change.
- **A leg binds to its shipped targets TWICE, and entering them in the manifest is a reviewer's check**
  (added 2026-12-15, ledger item 28 / CCD-024, SEV4 — closing the manifest-completeness residual DevOps
  and QA both raised on item 27). Item 27 bound leg 3 through `SHIPPED_TARGETS` alone, which made the
  manifest a single point of failure: CCD showed that renaming leg 3's key in it and un-indexing
  `leg_b.py` left the gate reporting `leg 3 ARMED -> PASS` at exit 0 — an *affirmative* green produced by
  importing and running a file not in the commit, which is worse than the SKIP item 27 fixed, because a
  SKIP is at least exit-visible. A leg therefore now carries its own `REQUIRED_TRACKED` list of the files
  it imports, checked leg-side **before the import**, so one line of manifest edit can no longer switch
  the check off. The two halves answer different questions on purpose — the manifest answers "has this
  leg's target shipped?" (a project-level declaration the runner enforces for every leg), the leg's own
  list answers "is the code I am about to import the code this commit ships?" (which only that leg knows)
  — and disarming a leg now takes edits in two files, both of them code-review surfaces.
  **Reviewer line, which is the part no code can enforce: when a leg arms, its shipped targets are entered
  in `SHIPPED_TARGETS` in the SAME commit.** Nothing checks that the manifest is *complete* — a newly
  armed leg whose targets were never entered is silent, and that is a judgment the gate cannot make about
  itself (asking the repo to confirm its own coverage is the circularity item 27 was about). It belongs to
  whoever reviews the commit that arms the leg.
- **Output:** a table + machine-readable block; human reads the table, CI (if/when adopted) reads the exit code.

### B.2 The done-bar (LL-48, unchanged principle)
Not done until BOTH: (1) `gate` exits 0 on the empty/scaffold tree, every real leg SKIP or armed-and-green;
(2) a **planted violation** (a fake secret, or a provider import outside its sanctioned module) makes it
exit non-zero. Fixture is planted, shown to bite, then reverted — never left in tracked history.

### B.3 Leg schedule — re-scoped to the re-authored `gate-spec.md`
| Leg | Tier | Arms at | Assertion |
|---|---|---|---|
| lint/type-check (`ruff`+`mypy`) | DevOps/B3 | Phase-1 scaffold | style + type errors FAIL |
| **unit tests** (stdlib `unittest`) | DevOps/B3 | **ARMED 2026-12-16** (ledger item 30) | 🔒 **Shipped scope differs from the original plan** (indicator/scoring-math tests via pytest). What shipped is `scripts/gate/legs/unit_tests.py`: named suites only, never discovered files. It armed on ONE, `tests/test_massive_key_resolution.py` (9 tests, the item-20 key-reader proof); see the 2026-12-22 update below for the second. It runs in a child under `python -I` with `MASSIVE_API_KEY` removed from the child's environment, and is RED on an import failure, any failure or error, or no test executed (zero collected or all skipped). **Updated 2026-12-16 (ledger item 32, CCD-044 §5):** the earlier "a single skip stays green" is superseded — QA-4b showed one `@unittest.skip` on `NeverReadsAFile` left the gate at exit 0 (`7 executed, 2 skipped`). Each named suite now carries its EXACT executed count in `SUITES` (9 at the time), and the leg is RED unless the count matches with 0 skipped and 0 expected failures (an `@unittest.expectedFailure` test that fails counts as executed and not skipped, so it was the same one-line disarm). Adding or removing a test = editing the count in the same commit. Declared in `SHIPPED_TARGETS` plus its own `REQUIRED_TRACKED`, as leg 3. pytest is not installed; whether to install it is a separate toolchain decision, not yet taken. Adding a suite = a reviewed edit to `SUITES` + its manifest entry in the same commit (B.1). **Updated 2026-12-22 (CCD-085/086):** second suite added, `tests/test_abcd_causal.py` at exactly 6 (the proof that `detect_abcd_pattern` in `tools/rolling_watchlist.py` does not look ahead); the key suite stays at exactly 9. Both suites import the scanner (`tools/rolling_watchlist.py`), so the leg needs **numpy, pandas and matplotlib** in the gate's interpreter. That is not new: the key suite has imported the scanner since item 20, so the need dates from item 30 and was only written down now. Without any of them it is RED (`cannot be imported`), never a SKIP. Armed: the `ba6f1f9` detector restored → RED; one test removed → RED; the suite un-indexed → `ABSENT -> FAIL`; a failing test in the key suite → still RED; an unimportable pandas planted → both suites RED. |
| **leg 3 · CV reproducibility** | QA VERIFIER (I wire, QA runs) | Stage 4 (D-TRADE build-chain), **ARMED 2026-08-31** | 🔒 **Design superseded by what actually shipped (`scripts/gate/legs/cv_reproducibility.py`) — see F-1 below, not a re-derivation script.** Imports the real `helm/validation/engine/{leg_b,bar}.py` and re-runs QA's own already-independently-reproduced fixtures (`docs/roles/qa/stage3-reproducibility-report.md` §4) against it as a mechanical regression trip-wire — NOT a second independent audit (that's AIQ's job, NN-3 forbids DevOps from re-deriving/judging). Self-test reproduces QA's exact manual finding: reintroduce the pre-Finding-1-fix bug in `leg_b.py` (working tree only) → RED → `git checkout --` → GREEN. **Updated 2026-12-14 (QA's F-3, SEV2):** D-TRADE-044 made `n_comparison` a REQUIRED argument of `clearance_verdict` on 2026-09-06; leg 3's four stale 3-arg calls raised `TypeError`, which also took the whole runner down (legs G/lint/unit-tests/C never ran). All five calls now pass `n_comparison` explicitly, and the verdict-shape cases grew from 4 to 5: the two UNMEASURED cases now isolate **one floor side each** — `n_support` below / `n_comparison` above (D-029's firing-side floor) and `n_support` above / `n_comparison` below with CLEARED-shaped results otherwise (**D-044's symmetric half**, which nothing previously armed, since every other case has both sides above the floor). **Updated 2026-12-15 (QA's F-4, SEV3):** those five cases used only 5 and 40, so they bound the floor's *shape* but not its *value* — any threshold in 6..39 satisfied all of them, and CCL reproduced `MIN_SUPPORT` 30 → 29 in `bar.py` leaving leg 3 GREEN at exit 0 (DevOps reproduced it in both directions: 29 and 31 both slipped through). Three labelled boundary cases now pin the ratified number itself — `(n_support=29, n_comparison=40)` → UNMEASURED, `(40, 29)` → UNMEASURED, `(30, 30)` → CLEARED (the floor is `>=`, so *on* it clears) — CLEARED-shaped in every other respect, so the only thing each case can report is the floor's position. Armed both ways in the working tree: 30 → 29 trips the two MINUS-ONE cases, 30 → 31 trips the ON-THE-FLOOR case, each exit 1. **Updated 2026-12-15 (ledger item 27):** leg 3 **no longer has a SKIP state** — its two engine files are declared shipped in `repo_files.SHIPPED_TARGETS`, checked in the runner's loop, and a missing one is `ABSENT -> FAIL` at exit 1. Previously leg 3 answered "should I arm?" by asking whether the engine was there, so un-indexing `leg_b.py` disarmed the only check on the engine and left the gate green on leg K alone. `main_check()` consults the same helper, so standalone and under-the-runner invocations cannot return different verdicts about one tree. Armed by un-indexing each engine file in turn (`git rm --cached`, restored with `git reset`), each exit 1. |
| **leg K · secret-scan** | SecOps ORACLE (DevOps wires) | Phase-1 scaffold, day one | SecOps's fully-authored 7-pattern denylist (`docs/security/key-denylist.md`) — see §C, I do not re-derive it |
| **leg T · provider-taint (static)** | SecOps ORACLE (DevOps wires) | Phase-1 scaffold | SecOps's sanctioned-module rule (`docs/security/tos-taint-review.md`) adapted to the Python module layout — see §D |
| **leg G · spend guard** | FinOps PARTIAL (DevOps wires) | Phase-1 data-ingestion | a call that would breach the daily cap is BLOCKED, not silently allowed — see §E (⚠️ FinOps's spec needs a light re-author first) |
| **leg C · compliance** | Legal HUMAN | only if Legal's light `<4.3>` review finds something to enforce | very likely stays unarmed (canonical `<4.3>` de-risked) |
| **leg O · per-seat oracle legs** | per row | each seat's Phase-1 task | DevOps wires each; GA audits coverage |

**Dropped, not carried forward (LL-19):** `tsc`, any Node/Fastify build leg, RLS/policy-lint, tenant-isolation,
transport smoke, drift guard on a service contract, Docker-based local DB. None apply — no service, no
multi-tenant DB, no API surface.

---

## §C · Leg K — secret-scan (wiring the ALREADY-AUTHORED SecOps spec, not a new design)
SecOps fully authored this (`docs/security/key-denylist.md`, K0–K6, each with a value-bearing pattern +
planted negative control + the exact placeholder that must stay GREEN). **My job is mechanical: encode it,
not re-derive it** (builder ≠ judge — SecOps authors, DevOps wires, GA audits coverage, QA re-runs).

- **Tool:** **gitleaks** (or an equivalent regex/entropy scanner scriptable in CI-less Python via a
  `pre-commit` hook + a standalone `python scripts/gate/legs/secret_scan.py` for local/CI-less runs — no
  CI service is assumed yet for a personal repo, so the leg must run **locally on demand**, not only in a
  GitHub Action). Custom rules = SecOps's K1–K6 + K0 backstop, verbatim.
- **Two structural rules from SecOps's spec, preserved exactly:** (1) value-bearing, not name-bearing — the
  `.env.example` placeholders and `.mcp.json`'s `${SUPABASE_ACCESS_TOKEN}` indirection must stay GREEN; (2)
  no `.env`/`.env.*` (except `.env.example`) is ever git-tracked, checked directly, not just via `.gitignore`.
- **Negative controls:** SecOps's planted-fake values (K1–K6, K0) — I plant each, prove RED, revert. All
  fake/format-only per their spec; never a real secret.
- **🟢 UPDATED 2026-08-04 (D-TRADE-026/027, SecOps confirm task):** K6 tightened from "issuer TBD" to a
  **confirmed** SEC-API.io key — now two patterns, not one: (a) env-name assignment (unchanged), (b) a new
  **in-URL token match** on the confirmed live host: `api\.sec-api\.io/[^\s"']*[?&]token=[A-Za-z0-9_-]{20,}`
  — both to wire, both with their own negative control. SecOps also flagged a live token found exposed in
  plaintext **outside this repo** (`C:\Users\beale\float-study\log_pull.txt`) — out of leg K's reach (repo-
  scoped only) and already escalated by SecOps to the Director for rotation; noted here for awareness, not
  mine to act on.
- **Confirmed 2026-08-01 (unchanged):** `.gitignore` blocks `.env`/`.env.*` (`!.env.example` only);
  `.env.example` is placeholders-only. ✅

## §D · Leg T — provider-taint, static (CONFIRMED module layout — ADR-0001 §4)
SecOps's rule (`tos-taint-review.md`) is written in `apps/web` / "Lane 2" terms from the superseded SaaS
cut — the **substance** (a provider SDK/credential confined to one sanctioned module) still applies. The
Architect's ADR-0001 §4 now **confirms** the concrete module names (my earlier per-provider draft below is
superseded by the single-module rule the ADR states explicitly):

| Provider | Sanctioned module (ADR-0001 §4, confirmed) | Leg T assertion |
|---|---|---|
| Massive/Polygon (`api.polygon.io` **and** `api.massive.com` — both hosts, per SecOps's rebrand finding) | `helm/ingest/` — **the ONLY place any provider SDK/host may appear** (ADR-0001 §4, verbatim) | an import of the Massive/Polygon client, or a literal call to either host, **outside** `helm/ingest/` FAILS |
| SEC-API.io / EDGAR | `helm/ingest/` (same module — ADR-0001 does not split providers into separate files, one sanctioned package for all provider adapters) | likewise confined |
| Supabase (`@supabase-py`/`postgrest`, service_role/`DATABASE_URL`) | `helm/storage/` (ADR-0001 §4 — "name aligns with DevOps's in-flight harness draft," confirming my earlier guess) | a service_role reference outside `helm/storage/` FAILS; **no `apps/web` carve-out needed — there is no web surface** |

**Two additional import-boundary rules from ADR-0001 §4 (mine to wire as gate legs, Lane E):**
1. `helm/screener/` (AI/ML's lane) **may not import a provider SDK directly** — only through the
   `helm/ingest/` adapter interface. A direct provider import in `helm/screener/` FAILS.
2. `helm/validation/audit/` (AIQ's lane) **may not import `helm/validation/engine`'s outputs** — it
   re-derives from raw data. This is builder≠judge (NN-3) encoded as an import rule, not just a review
   norm — a leg that detects an `audit` → `engine`-results import FAILS. This is the harness's most
   important non-negotiable to get right: it is the mechanical backbone of the whole CV-audit split.

**Negative control:** plant a Massive/Polygon import in, e.g., a top-level analysis script outside the
ingestion module → leg RED. Same fixture doubles as the harness done-bar (§B.2).

## §E · Leg G — spend guard (✅ RESOLVED — wired against FinOps's re-authored `governor-spec.md`)
FinOps re-authored the spec at personal scale (`ab23303`, absorbed here 2026-08-01) — the earlier flag in
this section is closed. FinOps: authors the cap logic + recommended posture. **DevOps wires §2's mechanical
leg.** Cap **values** stay Director-locked (`<2.1>` tier confirmations pending) — the mechanism below does
not need them to be built and tested.

- **Assertion (§2, unchanged from gate-spec leg G):** before a call to a provider with any per-use/overage
  pricing dimension, check **today's running count/estimated-$ for that provider against a daily cap**; a
  call that would **breach** it is **BLOCKED** (never fires) and the block is logged with why (which
  provider, which cap, today's tally) — no silent skip.
- **Cap expression, not a baked number (LL-61):** `min(quota_calls, $_ceiling)` — "whichever bites first."
  SEC-API.io's measured 50 GB/mo → $0.30/GB overage (`cost-model.md` §2.3) is the one **real, current**
  overage line; Massive's paid tiers are flat, so its cap matters mainly on the free/basic rate limit.
- **Module home — CONFIRMED by ADR-0001 §4:** `helm/spend/` — "the spend-guard wrapper around every
  `ingest` call" (owned FinOps · SDE1, DevOps wires the leg). Every call in `helm/ingest/` routes through
  the `helm/spend/` check first — this doubles as an import-boundary leg (an `ingest` provider call not
  wrapped by `helm/spend/` is a gap, not just a style issue).
- **State/storage — explicitly left to DevOps/SDE1 by the spec (§4), decided here:** a **flat JSON file**
  (e.g. `.gate/spend-tally.json`, gitignored — it's runtime state, not config) for Phase 1, keyed by
  `(provider, UTC date) → {calls, est_$}`. Chosen over a Supabase table row because it needs **zero new
  schema/migration work** to stand up and there is **no concurrency to coordinate** (single user, one
  process at a time, per §1/§4) — a Supabase row is a natural *later* upgrade (visibility from anywhere) but
  not a Phase-1 requirement. **Read-before-call, write-after-call**; on a write failure, treat the day as
  uncounted-unsafe and block rather than assume zero spend (§4's conservative-default recommendation).
- **No ledger/idempotency/reconciliation** — correctly dropped per §5; a single counter increment per call
  is sufficient at this scale.
- **Negative control (§2, the actual admission-test artifact — reproducible by QA or the Director):** drive
  the day's tally to the cap, fire one more call → **BLOCKED**, not silently allowed. I plant this as a
  scripted test (seed the tally file at `cap − 1`, assert the next call raises/blocks and does not reach
  the provider), QA re-runs it on phase exit.
- **Light co-check (§6, right-sized):** FinOps confirms the block behavior matches §2; one other seat (QA
  or the Director) reproduces it — no multi-seat sign-off matrix needed at this scale.

---

## §F · Phase-1 DoD (from stage-plan P1-4) — ready-to-execute, HELD on ADR-0001's own P-1
Restated with validated values baked (§A) and confirmed module names (ADR-0001 §4). **My reading: NOT yet
dispatchable** — see the banner at top. Ready to execute the moment **P-1 clears** (Director confirms
Phase-1 build is outside D-TRADE-010's intent) **and** wave-entry GO lands (§12, all co-signs + Director GO).

| Task | Owner | DoD (concrete) |
|---|---|---|
| P1-4a install ruff/mypy/pytest | DevOps | `pip install ruff mypy pytest` (or pin in `pyproject.toml`'s dev deps); $0, no PATH friction expected (unlike Node/Docker) |
| P1-4b repo scaffold | DevOps | `pyproject.toml` (deps = the already-confirmed pandas/numpy/scipy/yfinance/matplotlib/requests + ruff/mypy/pytest), package layout **CONFIRMED by ADR-0001 §4:** `helm/{ingest,universe,screener,validation/{engine,audit},storage,spend}` |
| P1-4c gate harness | DevOps | `scripts/gate/run.py` + `scripts/gate/legs/*.py`; exits 0 on the scaffold tree; **a planted violation makes it FAIL** (LL-48 done-bar) |
| P1-4d leg K wiring | DevOps ← SecOps spec (already authored) | SecOps's 7 patterns encoded; each of the 7 negative controls shown to bite |
| P1-4e leg T wiring | DevOps ← SecOps rule (adapted, §D) | planted cross-module provider import → RED |
| P1-4f leg G skeleton | DevOps ← FinOps's re-authored spec (delivered, §E) | flat-file tally + cap-check-and-block mechanism; cap **value** stays Director-locked, never invented here |
| P1-4g Supabase persistence for scan/backtest history | **SDE1** (not DevOps — noted for coordination only) | co-owned task per stage-plan P1-4; DevOps's role is the surrounding scaffold, not the schema |

**Exit:** `gate` green on the scaffold tree; leg K/T armed + negative controls shown to bite; leg 3
(CV-reproducibility) and leg G remain SKIP until P1-3/P1-ingestion respectively; QA phase-exit re-run.

## §G · Open items / flags surfaced to the Lead (this report)
1. 🟡 **Authorization — now precisely scoped by ADR-0001's own P-1, not just my reading.** ADR-0001
   (PROPOSED) states directly: *"No-build stands until the Director explicitly confirms Phase-1
   quant-research build is outside D-TRADE-010's intent... no seat writes production code until P-1
   clears."* This is no longer just my inference from stage-plan's hedge — the Architect's own precondition
   confirms it. I hold on creating actual files (`pyproject.toml`, `scripts/gate/**`) until P-1 clears
   **and** the ADR's wave-entry GO (§12: all co-signs + Director) lands.
2. 🟢 **RESOLVED — FinOps re-authored `governor-spec.md` at personal scale** (`ab23303`); leg G's wiring
   plan is now fully specified against it (§E), including the storage choice (flat JSON tally file).
   Cap **values** remain Director-locked pending `<2.1>` tier confirmations, but the mechanism doesn't
   need them to be built/tested against the negative control.
3. 🟢 **Toolchain, mostly resolved.** Python + every core analysis library are confirmed present and
   importable in **this** session (not just the Lead's) — D-TRADE-017's Node/Docker gap is genuinely
   superseded for Phase 1, not just claimed superseded. Only `ruff`/`mypy`/`pytest` need a trivial install.
4. 🟡 **DB baseline still open** — unchanged from my last report; Lead is routing capture to the Director/
   an interactive Lead-clone session. No action needed from me.

---

## §H · DevOps co-sign — ADR-0001 §12 (design-review action, not build)
Per ADR-0001 §12, DevOps is a required co-signer before wave-entry GO. This is a review action (confirming
I will carry these as legs once P-1 clears), not code — consistent with the hold above.

- **I co-sign carrying, as gate legs once armed:**
  - **NN-7** (no secret in repo / provider taint) — leg K (§C, SecOps's spec, ready to wire verbatim) + leg
    T (§D, now module-confirmed) + the two additional import-boundary rules (`screener`→provider-SDK,
    `audit`→`engine`-outputs) ADR-0001 §4 adds beyond the original NN-7 text.
  - **NN-8** (spend guard block-on-breach) — leg G (§E, wired against FinOps's confirmed spec).
  - **Lane E's "gate legs + import-boundary" non-negotiable (§12)** — the runner itself (§B), exit-code
    honesty, and the done-bar (§B.2).
- **I do NOT co-sign, and flag as not mine to carry:** NN-1 (no-lookahead, AIQ/DevOps-leakage-assert per
  the table — the *leakage assertion* is AIQ's re-derivation, not a DevOps leg; I wire the import-boundary
  half only, already counted under NN-7 above), NN-2/NN-3 (AI/ML·AIQ's CV-bar/re-derivation), NN-4
  (gate-flag conformance — jointly SDE1/DevOps per the ADR table; I will wire the conformance check but the
  correctness of the `_gates`↔verdict mapping is SDE1's domain to define), NN-5/NN-6 (Data-Eng/SDE1), NN-9
  (QA reproducibility).
- **Readiness note:** every leg I'm co-signing already has a concrete design (§B–§E) and a stated negative
  control — none are placeholders. The only thing standing between this co-sign and an armed leg is P-1 +
  wave-entry GO, not further design work on my end.

**DevOps ▸ co-signed 2026-08-01 (design-review, pre-P-1)**
