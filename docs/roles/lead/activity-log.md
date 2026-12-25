# Program Lead — activity log (context-handoff artifact)

The Lead's durable context. On any session handoff, the outgoing Lead writes its full state HERE FIRST
**and pushes it**; the incoming Lead clone **verifies this commit is on origin before resuming** (a clean
local tree ≠ a fetchable handoff — LL-14). All truth lives in the repo, never in a session's context.

🔒 **Re-authored 2026-08-31, end-of-session handoff** (LL-19 — an enormous amount changed this session:
the entire build-GO, a full 4-stage build chain, and this project's first real-provider-data pipeline;
re-authored wholesale, not patched alongside it. The 2026-08-04 version below is now pure history).

## Identity
- **Role:** Program Lead / Orchestrator (the single seat that edits the canonical design doc; never
  self-dispatches a wave; runs the delivery pipeline). Model **Opus 4.8 · High**.
- **Owned clone — a real discrepancy worth knowing about, not silently inherited:** this doc has said
  `…\Trading Project 1\Trade - Lead` since founding, but **this entire session actually ran out of
  `…\Trading Project 1\Trade - AI-ML`** — every file path, every commit, every verification this session
  did happened there, not in `Trade - Lead`. Discovered mid-session, flagged to the Director, never
  resolved either way. `Trade - Lead` still exists and is in sync (same commits), so nothing is
  functionally broken, but a fresh Lead session should confirm which clone it's actually meant to operate
  from rather than assume the doc is accurate. **Related, separately confirmed:** this Lead session and
  the live `Trade - AI-ML` seat session shared the *literal same working directory* for stretches of this
  session (uncommitted edits from one showed up in the other's `git status` before being committed) — a
  real environment quirk, not a design intent of "one session per clone."
- **Session title convention:** other seats verify the ACTIVE Lead by title + owned clone before routing
  a message (session IDs rotate — LL-36). Recommend the new session set its title to
  `HELM (trade) — Program Lead` if not already set.

## State as of 2026-08-31 (end of this session — read this section first)
- **Origin:** `https://github.com/beale3/Trade-Project-1` · branch `main` · **HEAD
  `bdb53a9025d7da65003fc8db7d42be7ca16078fb`** — verify your clone matches this exact hash before acting
  (LL-14); if behind, `git pull --rebase` first.
- **The product framing is UNCHANGED since D-TRADE-028** (2026-08-04) — no new pivot this session. HELM
  Phase-1 still validates the existing equity scanner (`tools/rolling_watchlist.py`) via plain buy
  signals + a trailing-stop exit; no options. Read `docs/app-design/canonical-design.md` in full — it
  still wins on any conflict, now further updated (`<2.2>`/`<3.6>` markers resolved, a new `<3.6>` note
  on raw-vs-adjusted prices).
- **🟢 THE BUILD FREEZE IS LIFTED. P-1/P-3/P-4/P-5 are ALL RESOLVED — do not re-litigate any of them,
  read the actual ratifying decisions if in doubt (D-TRADE-034 through -038 below).** This was the
  single most-asked-and-unanswered question across this project's entire prior history; it is answered
  now, for HELM Phase-1 specifically. **It does NOT cover Phase 2** (`breakout_model`/D-TRADE-033 stays
  held, separately — see below) — D-TRADE-010 was never phase-scoped, so don't assume a Phase-1 lift
  implies a Phase-2 one.
- **The Director's 4-stage build chain (AI/ML build → AIQ audit → QA reproducibility → DevOps arms the
  gate) is FULLY COMPLETE, every single delivery independently Lead-verified at source, not relayed:**
  1. **AI/ML** built the trailing-stop mode (`tools/rolling_watchlist.py::simulate_day_trades`, backward-
     compatible), `helm/screener/adapter.py`, and `helm/validation/engine/{bar,harness,leg_a,leg_b}.py`.
  2. **AIQ** independently audited it (NN-3 honored — imports only raw scanner primitives), found **4 real
     fixable defects** (a statistically weak LOO outlier-robustness check; an undisclosed stability-vs-
     generalization conflation between Leg A/B verdicts; two verdict-schema deviations from the ratified
     4-state enum). AI/ML fixed all 4; AIQ independently re-derived and re-verified each fix — closed.
  3. **QA** — had to bootstrap its own clone first (`Trade - QA`'s directory existed but was never
     actually initialized, a real gap the board understated as "not spawned"). Independently re-ran every
     armed leg, built its own negative control DevOps's self-test didn't cover, and — the check nobody
     else had run — imported the *shipped* engine directly (the one thing AIQ is structurally barred from
     doing) to prove the real committed code, not just AIQ's reimplementation, carries the fixes. Found
     **2 real findings**, routed to DevOps: F-1 (Director-set SEV2) — nothing armed in the repo actually
     binds the shipped engine code, proven by reverting AI/ML's fix and showing the audit still passed;
     F-2 (SEV3) — a hardcoded, self-perpetuating stale SKIP-reason string.
  4. **DevOps** armed both: `scripts/gate/legs/cv_reproducibility.py` (new leg, imports the real shipped
     engine — the one place in the chain allowed to, since DevOps is neither builder nor judge) and
     redesigned `run.py`'s `LEG_TABLE` so SKIP reasons compute from live repo state instead of being
     hardcoded. `python scripts/gate/run.py` now shows **2 ARMED legs (K, 3), fully GREEN.**
- **🟢 First real-provider-data pipeline this project has ever run, through D-TRADE-037/038/039 — a
  two-gate-per-pull discipline, not a blanket authorization:**
  - **Gate 1** (SDE1 proposes scope) → **Gate 2** (Director approves before any pull executes) — this
    pattern is now the standing model for every future real-data pull, not a one-off.
  - **Delivered:** 100 tickers (a proven subset of the short-interest study's 754-ticker cohort),
    2024-06-01→pull-date−45d, **45,426 real daily OHLCV rows, zero nulls** — Lead independently
    recomputed every summary statistic from the actual files, exact match every time, across pull, event-
    identification, and audit stages.
  - **A real, non-trivial diagnostic chain got the pull working at all** — worth reading in the
    chronological log below if you hit anything similar: dead-credential and stale-env-var theories both
    ruled out with independent verification; a session restart didn't fix it; the actual root cause was a
    **UTF-8 BOM** in PowerShell-written key files (`-Encoding utf8` on Windows PowerShell 5.1 writes BOM
    by default; the resolver's plain `encoding="utf-8"` doesn't strip it) — found content-blind by SDE1,
    present in a file the Lead had *also* written the same broken way days earlier, undetected the whole
    session until forced into the open. **SDE1's own session still doesn't inherit env-var updates for
    reasons never diagnosed** — worked around via a local key-file fallback, not solved. Recommended,
    not yet applied: harden `_resolve_massive_api_key()` to `encoding="utf-8-sig"` so this can't recur.
  - **651 real guardrail event-days identified** (not the ~120 pre-pull estimate — a real characteristic
    of this specific 100-ticker subset, not a bug), Lead-verified against the actual scanner thresholds.
  - **AIQ's independent audit of the pull itself came back clean** (point-in-time bound respected, zero
    data-sanity violations, ledger reconciles exactly) but surfaced a real, previously-undisclosed
    methodology gap: `adjusted=true` (inherited unchanged from the live-scan code, harmless there) is a
    genuine look-ahead risk once it's load-bearing for an actual historical backtest on a
    reverse-split-prone microcap cohort. **Director ruled raw/unadjusted prices for Leg A/B (D-TRADE-039)**
    — recorded in canonical `<3.6>`, code fixed in `helm/ingest/massive.py` only (deliberately does NOT
    touch `tools/rolling_watchlist.py`'s own `adjusted=true`, which stays as-is for the live scanner).
  - **TWO REAL DECISIONS STILL SITTING WITH THE DIRECTOR, not yet answered as of this handoff** — see
    `open-items-ledger.md` item 19 for the live version, this is a snapshot:
    1. **Intraday-pull scope** — a bounded ~150-event subset (SDE1's proposed target, not yet drawn) vs.
       the full, Lead-verified 651 (~6.5x the approved call volume — squarely the "materially higher call
       volume" case the standing condition already reserved). Needed before a real intraday pull, needed
       before a real Leg-A/B verdict, since intraday is required for ALL 9 of OP-4's Leg-A components (no
       daily-only escape hatch — AI/ML confirmed from the actual code).
    2. **Re-pull authorization** — the already-completed daily pull was fetched under the OLD `adjusted=
       true` default, before D-TRADE-039 existed. SDE1 empirically proved (a real before/after check, 3/10
       sampled tickers showing 90-99% price divergence matching real reverse-split ratios) that at least 3
       of the 100 approved tickers would be silently wrong for Leg A/B on the current data. SDE1's
       technical read: needs re-pulling, same approved scope/source/method, ~100 more calls — but hasn't
       self-authorized spending them. **No real CLEARED/DROPPED verdict exists yet** — this is still the
       actual NN-9 finish line, not yet crossed.
  - **Standing condition, attached to Gate 2, durable not one-time — do not let a future session forget
    this:** the Massive per-minute rate-limit ceiling and `helm/spend/` (NN-8's spend-cap guard) are BOTH
    still unconfirmed/unarmed. Tolerable for the ~100-call runs executed so far; **explicitly NOT cleared
    for any future pull that scales beyond that** (more tickers, more frequency, materially higher call
    volume) without one of those two being resolved first.
- **Phase 2 (`breakout_model`/"Predictive Model 7.0") is logged and HELD, separately, D-TRADE-033.** Real
  code exists in the standalone `Trade/` repo (not `Trading Project 1`) — Lead-verified: 9 files, its own
  synthetic test suite passes 8/8. **Not authorized to build/train further** — needs its own Phase-2 scope
  decision, independent of the Phase-1 lift above.
- **A real self-caused security incident this session, handled the way this project handles every
  incident — disclosed immediately, not minimized:** while diagnosing SDE1's credential issue, the Lead
  ran `env | grep -i MASSIVE` and printed the live key into this session's own transcript. Disclosed to
  the Director immediately; Director rotated (the *third* Massive-key rotation this session, after two
  earlier ones tied to a command-bar-paste incident and a stale-transcript-candidate question); Lead
  independently re-verified the new key live and genuinely different from the prior value, updated both
  real locations. **Recorded plainly in `docs/security/b5-secret-approval-checklist.md` as a Lead-caused
  incident, not folded into the same language as the other two.** SEC-API.io (S6) is fully closed, no
  open questions. Massive (S5) is closed as a credential-exposure matter but its underlying env-var/BOM
  saga (above) took several more rounds to actually make usable.
- **🔴 Item 18, still completely unexplained — carry this forward, do not let it drop.** Uncommitted WIP
  (`lookup_edgar_catalyst()` wired into the live scanner, empty `modeling/diagnostics/` stubs,
  `tools/backfill_forward_returns.py`) has sat stashed in this clone since ~2026-08-14. The Lead flagged
  it once early this session with no answer; AI/ML independently rediscovered the identical stash on
  Stage-1 pickup and traced it more precisely against D-TRADE-032 than the Lead had, confirming it's
  unlogged and not the one thing that *was* authorized from that episode. Still stashed (`git stash
  list`), never built on, never discarded. **Ask the Director directly what this is — two independent
  sessions have now hit it with no resolution.**
- **A recurring pattern from earlier in this project's history, still worth knowing:** the Director has
  repeatedly pasted content from *other*, unrelated Claude conversations into a session believing it was
  relevant — verify claimed artifacts against the actual local filesystem before treating a paste as
  ground truth, and don't be afraid to ask "is this the right conversation?" directly.
- **A tool worth knowing about that wasn't obvious from the start:** `mcp__ccd_session_mgmt__*`
  (`list_sessions`/`send_message`/etc.) reaches other Claude Code sessions **by their real title**,
  reliably — much better than guessing among anonymous `ListAgents` peer identities when several sessions
  appear at once (which happened repeatedly this session). Use it first for dispatch when you know or can
  find a seat's session title.

## Decisions of record (see `docs/decisions-log.md` for full text + propagation — D-TRADE-001…039)
The load-bearing ones for a fresh Lead to know before doing anything — D-TRADE-001…031 unchanged from the
prior handoff (still accurate, not re-summarized here); **new this session:**
- **D-TRADE-032** — `docs/guardrail-v2.1/` (an unlogged, ungrouped-session commit found mid-session) ruled
  exploratory/non-canonical — does not enter HELM, does not reopen ADR-0001 OP-4. Not eligible for
  dispatch without an explicit D-TRADE assignment + protocol-17 AIQ validation.
- **D-TRADE-033** — `breakout_model`/"Predictive Model 7.0" (Phase 2) logged and held — see above.
- **D-TRADE-034** — **P-1 (D-TRADE-010) LIFTED, scoped strictly to HELM Phase-1.** The build-GO.
- **D-TRADE-035** — P-3 resolved: `helm/universe` drops entirely.
- **D-TRADE-036** — P-4 locked (OP-1 grid, primary cell trail=8%/init=3%; OP-2=1d/1w/1m; OP-3=fixed N=5
  trading days) — **Director-authorized Lead defaults, explicitly NOT AIQ-cosigned**, flagged not hidden.
- **D-TRADE-037/038** — the real-data dispatch + Gate-2 scope approval (100 tickers, 2024-06-01→pull-date
  −45d) — see the real-data pipeline section above for full detail.
- **D-TRADE-039** — raw/unadjusted prices for Leg A/B, per Director ruling on AIQ's finding.

## Live board summary
Full detail + Next-up per seat: `docs/AGENT-COORDINATION.md` §LIVE BOARD — refreshed continuously this
session, current as of this commit. Read it directly rather than trusting a stale copy here. Short
version: **AI/ML, AIQ, DevOps, SDE1** all delivered real, Lead-verified work this session and are
holding/awaiting next dispatch. **QA is now spawned** (was not, at the last handoff) and delivered Stage 3.
**SecOps** delivered the full P-5 six-secret review. **FinOps** is live, synced, ready, but its
`helm/spend/` lane has never been formally dispatched — same status as SDE1's `helm/ingest` was before
D-TRADE-037, a real, live open item. **Architect** still owes a text-only ADR-0001 update (stale
"CONDITIONAL — likely DROPS" `helm/universe` language, "e.g." grid phrasing) reflecting D-TRADE-035/036 —
named, never done. **Designer**'s D-TRADE-023 dashboard work stays fully delivered, untouched this
session. **GA/Legal/Data-Eng** still never spawned — Data-Eng is now confirmed unnecessary (D-TRADE-035).

## Standing Lead practices (protocol references in the charter; new lessons from this session marked)
- **Verify-don't-attest — including my own synthesis** (LL-34): this session did this on *every single
  delivery* across a 6-stage real chain (2 builds, 2 audits, a reproducibility pass, a fix pass) plus the
  entire real-data pipeline, by actually re-running scripts and recomputing numbers from source files, not
  reading reports. It caught nothing false this session — every seat's work held up — but that itself is
  only known because it was checked, not assumed.
- **NEW — independent verification has a spend cost too; know when to stop.** When SDE1's credential issue
  needed confirming, the Lead deliberately did NOT make extra live API calls itself to double-check
  SDE1's price-divergence claim, since that would itself be unauthorized spend — verified what was
  checkable for free (the code diff, the honest spend-ledger record) and said plainly what wasn't
  independently reproduced. Verify-don't-attest doesn't mean "spend money to be sure" when the claim is
  already well-evidenced and re-deriving it has a real cost.
- **NEW — a peer's own diagnostic instinct can be more disciplined than the Lead's.** SDE1 twice corrected
  the Lead's own proposed verification method mid-task (declining to read another clone's secret file
  directly even hash-only; flagging that "keep it bounded" binds on API call count, not date-range length)
  and was right both times. Treat a peer's pushback on a Lead instruction as signal, not friction.
- **NEW — check whether your own mistake is isolated before treating it as fixed.** When the Lead found it
  had introduced a UTF-8 BOM in one key file, checking whether the identical mistake existed anywhere else
  the Lead had written the same way (it did — `Trade - Lead`'s own key file, silently broken the whole
  session) caught a second real bug for the cost of one `xxd` check.
- **NEW — a shared working directory between two "separate" sessions is real, not hypothetical.** Confirmed
  twice this session (Lead/AI-ML, and a duplicate-dispatch confusion from the same cause) — don't assume
  `git status` reflects only your own edits.
- **Recurring validation of my own output** (LL-64/protocol 17): AIQ substituted for GA again this session
  (still not spawned) for every CRITICAL-tier check, and it worked well again — **recommend spawning GA if
  this keeps recurring**, same standing recommendation as the last handoff, still not acted on.
- **One report per piece of work, at completion** (LL-65): the Director explicitly overrode this for the
  build chain and the real-data pipeline, asking for staged reporting at each handoff instead — an
  explicit, scoped exception, not a new standing default.
- **Never self-dispatch a wave; never unilaterally reinterpret an explicit Director ruling.** Even after
  the build-GO, the Lead never wrote build code itself (one narrow, explicitly-authorized exception
  earlier — a Guardrail v2.1 bug fix, pre-build-GO) — every real deliverable this session came from a
  named seat, dispatched by message, independently verified after the fact.
- **Sync before every write:** unchanged, still the only thing that kept the repo coherent through very
  high concurrent-seat activity this session too.
- **When in doubt about a secret file's git status, check `git log -p` on that exact path.** Now four real
  credential-hygiene incidents across this project's history (three Massive-key rotations this session
  alone, one earlier SEC-API.io one) — all resolved, all disclosed plainly, none hidden.
- **When verifying a live credential, use it — don't just inspect it.** Applied repeatedly this session
  (every rotation, every "is this the current value" question) via real authenticated calls, value never
  printed. When you need to compare two secret values without either party reading the other's raw file,
  **hash-compare on each side separately and share only the hash** — a pattern SDE1 introduced this
  session that's worth reusing.

## Full log (chronological, this session)
### [Lead · 2026-08-04] Session resumed from the 2026-08-01 handoff
Verified HEAD match, absorbed the 4-seat D-TRADE-023 dispatch status, claimed the board row. Consolidated
reports from Architect (ADR-0002 landed), DevOps, AI/ML, Designer as each completed its D-TRADE-023 build
task — verified every claim at source (grepped for the actual code, not just trusted the commit
messages) before acknowledging. All three build tasks (backend, frontend, infra) delivered and
integration-tested via real browser round-trips; two real bugs found and fixed that way, not by review.

### [Lead · 2026-08-04] SEC-API.io key + tier confirmation (D-TRADE-026/027)
Director asked to confirm a key file's identity. Verified programmatically — read the key from disk,
made a real authenticated call to `api.sec-api.io` (two failed attempts first, from sending the whole
`NAME=VALUE` line instead of just the value; diagnosed and fixed), got back real EDGAR filing data.
Confirmed via a screenshot the Director shared. Recorded, then the Director confirmed the exact tier
(Personal & Startups) directly.

### [Lead · 2026-08-04] D-TRADE-023 follow-on features (D-TRADE-024/025) + the credential-exposure finding
Director asked for a real ticker-input control and a full trade-simulator panel — both dispatched to
Designer, delivered, verified at source. Separately, SecOps's routine confirm task surfaced a real
credential at rest in plaintext outside the repo (`float-study/log_pull.txt`) — escalated to the
Director immediately, recommended rotation + scrub. **No confirmation received that this happened** —
see "State as of" above, ask again on resume.

### [Lead · 2026-08-04] The second major pivot — D-TRADE-028
After several rounds of cross-session-paste confusion (see the standing-lessons note above), the
Director gave a direct, explicit instruction to drop all options framing from HELM and validate plain
stock buy/sell signals with a trailing-stop exit instead — confirmed via AskUserQuestion that this
applied to HELM Phase-1 itself, not just the dashboard. Re-authored canonical-design.md §1-3/§5 wholesale
(LL-19), recorded D-TRADE-028, dispatched an ADR-0001 revision to the Architect with the specific design
questions that needed answering, notified all 7 other live seats of their re-scoped impact. Caught and
fixed a real propagation gap afterward — `AGENT-COORDINATION.md`'s §1-3 (the first doc any seat reads)
still described the deleted options framing after the canonical-doc rewrite.

### [Lead · 2026-08-04] ADR-0001 Revision 2 — design, review, and ratification (D-TRADE-029/030)
The Architect delivered a full two-leg validation redesign. Routed AIQ's required protocol-17 co-sign
before treating it as reconciled — AIQ found 3 real, precisely-cited objections against the actual text
(not hypothetical concerns), all verified at source by the Lead before relaying to the Architect. AI/ML
independently converged with AIQ on all of them and added a 4th (a minimum-trigger-count floor for
thin-firing components), which the Lead ratified directly as D-TRADE-029 (well-precedented against the
already-ratified D-TRADE-021 bar, not escalated). The Architect folded all 4 fixes into the ADR text;
AIQ re-read the actual revised text (explicitly not just the chat convergence) before formally
co-signing; AI/ML did the same. Lead verified the final text at source, then ratified and absorbed the
whole design into canonical as D-TRADE-030. This was the most rigorous review chain of the session —
every single claimed fix was checked against the actual file content by at least two parties before
being accepted, and it caught real problems (not just theoretical ones) before any code existed.

### [Lead · 2026-08-04] D-TRADE-031 — min_float guardrail + float-distribution script
Director supplied a real reference implementation as a ZIP. Verified it directly (unzipped, read the
actual source) rather than trusting the paste. Dispatched to AI/ML with the exact spec plus the critical
caveat that this reprises a data-availability problem the project's own completed float study already
found NO-GO on twice. AI/ML delivered, and in the process caught a real citation error on the Lead's
part (a stale, different ZIP with a same-named file that didn't actually match) — verified the correct
current source before building. Delivered and verified clean.

### [Lead · 2026-08-04] This handoff
Director asked to save durably and produce a clone-generation prompt. Re-authored this log wholesale
(LL-19 — too much had changed for a patch to be honest), refreshed the stale portions of
`AGENT-COORDINATION.md`'s LIVE BOARD that a fresh session would read before this log, verified
canonical-design.md/decisions-log.md/open-items-ledger.md were already current (they were — kept in sync
throughout the session as each decision landed, not deferred to handoff time). Pushed everything.

### [Lead · 2026-08-14] Session resumed from the 2026-08-04 handoff; Guardrail v2.1 provenance + D-TRADE-032
Verified HEAD against origin (`git pull --rebase`, fast-forward, no conflicts with existing local WIP —
`tools/rolling_watchlist.py` mods + `modeling/` + `tools/backfill_forward_returns.py` untracked, none of
it mine, left untouched), claimed the board row. Read all six handoff artifacts (activity-log,
canonical-design, open-items-ledger, AGENT-COORDINATION board, ADR-0001 R2) — state matches what's recorded
below, P-1/P-3/P-4 and the `log_pull.txt` credential-rotation question are all **still unanswered**, ask
again next contact.

Independently discovered `docs/guardrail-v2.1/` — a commit (`c088e44`, same day as this session but
predating it) not referenced anywhere in activity-log/canonical-design/decisions-log/working-log: real,
self-validated spec + code work (SI-Gate/Rel-Vol/Tradability/S3/Composite revisions + an EDGAR-mirror
wrapper with a known field-mapping bug), landed via an ungrouped, non-seat session with no D-TRADE number
and no protocol-15 report. Flagged it to the Director rather than assume either way — it revises components
ADR-0001 OP-4 currently treats as settled, which would be protocol-17 CRITICAL-tier if real.

Director pasted that ungrouped session's own transcript as catch-up context — verified its claims against
the actual filesystem rather than trusting the paste directly (LL-45-class check): confirmed the commit's
"not pushed" note was stale (it *was* on origin — asked whether the Director pushed it separately) and that
the corrected Block B code shown in the paste had **not** actually been written to disk anywhere (checked
both this clone and `Trade - Lead`, both clean) — the committed file still had the original bug.

Director then gave a direct, explicit fix instruction for Block B only. Applied it against the real
`Trade/edgar_client.py` schema (independently re-verified, not just re-trusted from the paste), caught one
error the instruction didn't cover (`parents[4]` → `parents[5]`, since this file sits one directory deeper
than `rolling_watchlist.py`), and verified the fix with a real query against `Trade/edgar_index.duckdb`
(100 real AAPL filings, fields correctly populated) rather than just inspecting it. Delivered (`382c514`).

Director then ruled directly on the governance question: Guardrail v2.1 §3-§9 stays **exploratory, not
canonical** — does not enter HELM Leg A/B, does not reopen ADR-0001 OP-4, not dispatch-eligible without an
explicit D-TRADE assignment + AIQ protocol-17 validation; the Block B fix is explicitly distinguished as
already-authorized (correcting an ingestion bug in existing production code, not a build-freeze exception).
Ratified as **D-TRADE-032**, recorded in `decisions-log.md`, propagated to `guardrail-v2.1/README.md`
(status banner) and `open-items-ledger.md` (§A item 10, closed). Canonical-design.md untouched — correctly,
since this explicitly doesn't enter HELM.

**Still open, unresolved by any of this:** P-1 (D-TRADE-010), P-3 (universe drop), P-4 (OP-1/2/3
pre-registration), the `log_pull.txt` credential-rotation confirmation, and whether the Director pushed
`c088e44` themselves.

### [Lead · 2026-08-30] D-TRADE-033 — breakout_model / "Predictive Model 7.0" logged and held
Director raised a scope conflict directly: a separate, active Claude project had been building a
breakout-prediction pipeline (`config.py`/`data_pipeline.py`/`dataset_builder.py`/`features.py`/
`labeling.py`/`main.py`/`train_model.py`/`catalyst_features.py`/`test_synthetic.py`) — asked whether this
is the same work P-1 freezes, and if so what the actual reconciliation process is (log it, hold it, or
unwind it), rather than let it run invisibly the way Guardrail v2.1 did before being discovered.

First pass: searched the whole machine for the four files named in the Director's initial message — none
of `data_pipeline.py`/`features.py`/`train_model.py` existed anywhere; only pre-existing `Trade/
catalyst_features.py` (unrelated, predates this session) was real. Also checked for other live/reachable
Claude sessions (`ListAgents`) to try to identify "the Trade model training chat" the Director asked
about — none reachable. Reported both findings plainly rather than guess, and flagged that this Lead
session has itself been operating out of the `Trade - AI-ML` checkout all along despite `activity-log.md`
naming `Trade - Lead` as the Lead's own clone — a real identity mismatch worth the Director reconciling,
not something to paper over.

Answered the Director's 4 questions directly: (1) yes, same freeze — D-TRADE-010 isn't phase-scoped, and
canonical `<1.4>`/ADR-0001 §10 already name this exact pipeline as Phase 2, out of scope; if anything more
clearly frozen than Phase 1 since Phase 1 hasn't cleared P-1 either. (2) recommended the D-TRADE-032
shape — log under a new number, don't unwind real tested work, don't treat unit-test-passing as CV
clearance, hold pending both P-1 and a Phase-2-specific decision. (3) N/A. (4) could not independently
confirm what "the Trade model training chat" is.

Director then reported the code landed on disk at `Trade/` and asked to confirm visibility + assign
D-TRADE-033. **Verified directly, not attested:** all 9 files present (`Trade/`, dated 2026-08-30),
`Trade/`'s own git status checked (untracked, `.gitignore` diff reviewed — `sec_api_key.txt` still
correctly ignored, no secret-exposure risk from the change), and **ran `test_synthetic.py` independently**
— exit code 0, all 8 PASS lines matched the Director's report exactly (labeling correctness, no-lookahead
checks on features/catalyst/vwap/consolidation/parabolic-curvature, a 6-fold walk-forward smoke run). This
is unit/synthetic-level verification only, not the D-TRADE-021 OOS/CV bar — recorded as such, not
oversold. Ratified as **D-TRADE-033**: logged, held, no further build/training authorized. Recorded in
`decisions-log.md` and `open-items-ledger.md` (item 12). `Trade/` repo itself untouched — separate,
ungoverned repo from `beale3/Trade-Project-1`; no commits made there, nothing requested there beyond
confirming visibility.

### [Lead · 2026-08-30] BUILD-GO — P-1/P-3/P-4 ratified, P-5 checked (D-TRADE-034/035/036)
Director asked what's still outstanding to close canonical Phase 1 and whether Phase 2 had a timeline.
Answered directly from the existing record (ADR-0001 R2 fully designed, zero Phase-1 code written yet
because of P-1/P-3/P-4; no Phase-2 timeline exists, `<1.4>`'s own boundary still open, D-TRADE-033 is the
one piece of Phase-2 work already ahead of that).

Director then authorized, in one message: lift P-1 for Phase-1 work specifically (not Phase 2 — D-TRADE-010
was never phase-scoped, so this needed explicit scoping, not an implied blanket lift); ratify P-3 per the
Architect's drop recommendation; lock P-4's three numbers using the Lead's own recommended defaults; check
whether P-5 (B5) is closed given the SEC-API.io rotation.

**P-5, checked first:** read `b5-secret-approval-checklist.md` directly. The rotation satisfies Step 1's
named pre-condition ("rotate S6 before installing") — marked done, with a citation to the earlier
independently-verified rotation. But **Step 3's sign-off matrix is entirely unchecked for all 6 secrets**,
including S6, and the checklist's own rule is explicit: "the Lead may not self-approve." Reported P-5 as
NOT closed — pre-condition done, Director+SecOps sign-off and a post-install leg-K re-run (which requires
code that doesn't exist yet) both still outstanding.

**P-1 → D-TRADE-034:** lifted, scoped strictly to Phase 1, recorded with an explicit carve-out that
D-TRADE-033 (`breakout_model`) is NOT covered — silence on scope would have been exactly the kind of thing
LL-31 exists to prevent. **P-3 → D-TRADE-035:** `helm/universe` drops entirely, Architect's recommendation
ratified as-is. **P-4 → D-TRADE-036:** converted ADR-0001 §10's "e.g." ranges into fixed pre-registered
numbers per the Director's explicit request to use the Lead's own defaults — OP-1 grid trail∈{5,8,12}%/
init∈{2,3}%, primary clearance-eligible cell trail=8%/init=3% (middle trail setting, looser init floor to
reduce early whipsaw); OP-2 unchanged (1d/1w/1m, already concrete in the ADR); OP-3 = fixed N=5 trading
days (horizon-matched to the 1w window, "the leakage-free simplest option" per the ADR's own text, not the
train-fold-median alternative), N=1/21 as sensitivity only. **Flagged plainly, not buried:** this
explicitly bypasses ADR-0001 §12's own stated expectation that AIQ co-signs "the label design + NN-10 +
the baseline" before wave-entry GO — recorded as Director-authorized shortcut, not an independent
validation standing in for one.

Propagated all three: canonical `<2.2>`/`<3.6>`'s NOT-DECIDED markers resolved (Lead's own write-lane);
`open-items-ledger.md` items 1/8/9 closed; `b5-secret-approval-checklist.md`'s one factual line updated;
`AGENT-COORDINATION.md`'s LIVE BOARD banner rewritten for the build-GO, Program Lead/Architect/DevOps/
AI/ML rows updated to reflect cleared-to-build status, and the Data-Eng row's stale options-era text
(missed across two prior pivots) corrected to N/A now that universe drops. **Did not touch ADR-0001.md
itself** — that's the Architect's write-lane per protocol 13's two-doc note; named the needed text-only
update (drop language, locked numbers) rather than editing it directly. **Did not attempt to build anything
myself** — module ownership (`helm/screener`/`validation/engine` = AI/ML, `validation/audit` = AIQ, etc.)
stays with the named seats; checked `ListAgents` and found no other live session reachable right now, so
actual building is blocked on those seats' sessions existing, not on any remaining ratification.

### [Lead · 2026-08-30] P-5 Step 2 + SecOps co-sign delivered, consolidated
Director assigned P-5's Step 2 review to `Trade - SecOps` and asked the Lead to hand it off directly and
confirm pickup. A new peer session appeared in `ListAgents` right as the assignment came in — didn't
assume it was SecOps just from timing; messaged it asking to confirm identity first, with the full task
scope attached in case it was. It replied confirming `Trade - SecOps` (and had independently re-verified
the assignment itself — pulled latest, cross-checked `open-items-ledger.md` item 13, re-read its own
oracle-boundary row — before accepting, not taking the Lead's message on faith).

SecOps delivered Step 2 for all six secrets (classification/blast-radius, least-privilege, ToS-tier match,
storage, rotation policy), pushed to `6498dae`, and checked its own Step 3 co-sign per its own PROFILE duty.
**Verified at source before relaying anything to the Director** — pulled the actual commit and read the
full diff rather than trusting the chat summary; every claim matched (evidence-backed per-secret rows,
Step 3 checkboxes exactly as reported, fail-closed/leg-K honestly left NOT-YET-VERIFIABLE rather than
checked off without evidence). No discrepancy found — a clean result, unlike several earlier verifications
this session that caught real problems.

Consolidated one report to the Director (protocol 15) rather than relaying SecOps's message verbatim:
Step 2 + SecOps co-sign done, `Installed`/`Leg K` still open (correctly, blocked on DevOps), three
non-blocking residual recommendations (S1/S2 rotation cadence, S5 duplicate-key check, S6 old-token
dashboard recheck — the last one independently corroborating a caveat the Lead had already flagged in its
own credential-resolution record). Propagated to `open-items-ledger.md` item 13, `AGENT-COORDINATION.md`
(SecOps row, banner, Program Lead row).

### [Lead · 2026-08-30] S6 vs S5 reconciliation — closed S6, opened a new S5 finding
Director asked to mark S6's exposure item closed as "never actually exposed or compromised" — this
conflicted with three independent sources (the original SecOps finding, the Lead's own HTTP-200 check on
the old on-disk key, and SecOps's fresh same-session re-confirmation), so held rather than complying —
laid out the conflict plainly and asked for reconciliation rather than either silently overwriting the
record or refusing outright.

Director corrected: misremembered which key — the command-bar-paste incident was S5 (Massive), flagged by
the Director's partner at the time; S6's history stands as documented. Closed S6 with the Director's
requested language ("exposure confirmed, no evidence of malicious use, proactively and fully remediated")
since it's consistent with the verified record, not a rewrite of it. Logged the newly-surfaced S5 incident
as its own item (14) — explicitly caveated as Director-reported, not independently verified (no persistent
artifact to check the way `log_pull.txt` was), and flagged the open, blocking question of whether that key
was ever rotated since. Noted SecOps's S5 co-sign predates this information and may need re-confirming.

### [Lead · 2026-08-30] DevOps delivers leg K + six-secret artifact-check, Lead-verified by running it
DevOps (`software-dev-2f`, confirmed identity via the same check-before-act discipline as SecOps) delivered
the assigned leg K scaffold + six-secret Installed check (`9c6f841`). Verified at source before relaying:
pulled the actual push and read `scripts/gate/{run.py,legs/secret_scan.py}` directly, then went further
than reading — **ran both the gate runner and leg K's own `--selftest` myself**, matching the precedent set
verifying `test_synthetic.py` earlier this session. Exact match: 10/10 positive controls RED, 4/4
placeholders GREEN, 2 more checks PASS, real repo scan GREEN, exit 0 on both. No discrepancy anywhere.

DevOps's own report was appropriately conservative — did not claim "P-5 closed." Leg K is unconditionally
GREEN for all six now. Installed is per-secret: S3 clean; S5 present but explicitly not confirmed safe
(DevOps correctly rebased onto the live S5 reopening mid-task rather than close over it — good corroboration
that seat-to-seat awareness of in-flight findings is actually working, not just claimed); S1/S2/S4 genuinely
missing entirely (new finding — no `.env` anywhere, no env var at any scope, across all 9 clones); S6
installed but in the wrong repo for this project's purposes (new finding — a real scope question, not an
oversight). Logged S1/S2/S4 and S6 as their own items (15, 16) rather than burying them in item 13's prose,
since both need an actual Director decision, not just acknowledgment.

### [Lead · 2026-08-30] S5 closed via a second rotation — supersedes, doesn't answer, the transcript question
Director provided a new Massive key at `Trade\MASSIVE_api_key.txt`. Verified before touching anything:
existence/format confirmed, live via a real authenticated call (value never printed), and — via SHA-256
hash comparison against the prior value, neither value ever displayed — confirmed genuinely different, not
the same value relocated. Flagged two things before acting: the file's location/casing mirrors DevOps's
"wrong repo" finding for S6, and asked explicitly whether this closes item 14 or is a separate action,
rather than assume.

Director confirmed: install to both real locations and close S5 on this basis regardless of the transcript
question's answer. Updated the User-scope `MASSIVE_API_KEY` env var and `Trade - Lead\massive_api_key.txt`
directly (value read from source file into memory and written straight across, never appearing in any
visible command or output), then independently re-verified each live post-update — env var via a fresh
`[Environment]::GetEnvironmentVariable` read-back into a real API call, the file via the same pattern used
throughout this session. Both HTTP 200.

Closed item 14, explicit in the record that this **supersedes rather than resolves** the transcript
candidate (`517ca982-...jsonl`) — that stays genuinely unanswered as a factual matter, just no longer
current-risk-relevant. Kept SecOps's co-sign as-is (it was never tied to a specific value) rather than
solicit a redundant re-confirmation for a rotation that doesn't change the secret's classification/handling.

### [Lead · 2026-08-30] Phase-1 build chain formally dispatched — AI/ML → AIQ → QA → DevOps
Director authorized the actual build, sequenced: AI/ML (Leg A/B) → AIQ (independent audit) → QA
(reproducibility) → DevOps (arm remaining gate legs), with staged reporting at each handoff rather than one
report at the end — noted this as an explicit, Director-requested override of the usual protocol-15 default
for this chain specifically, not a new standing practice.

Checked `ListAgents` before doing anything — no AI/ML or AIQ session reachable, matching "currently idle"
in the Director's message. Recorded full task specs in `AGENT-COORDINATION.md`'s AI/ML (Stage 1, the actual
build task: trailing-stop mode + `helm/screener` + `helm/validation/engine`, referencing the locked §6.3
formula and D-TRADE-036 numbers directly, `helm/universe` explicitly excluded per D-TRADE-035), AIQ (Stage
2, queued), and DevOps (Stage 4, queued — arm the LEG_TABLE's remaining SKIP legs) rows, ready to dispatch
by message the moment those sessions are live, same pattern as SecOps/DevOps earlier this session.

**Surfaced a real blocker immediately rather than let the chain discover it at Stage 3:** QA has never been
spawned. The Director's own dispatch names QA as Stage 3; that seat doesn't exist. Logged as open-items-
ledger item 17's explicit status line rather than wait for Stages 1-2 to complete and hit this cold.

### [Lead · 2026-08-31] AIQ self-corrected a stale status ahead of Stage 2 — verified clean at source
AIQ reported (`bbf7a28`) catching its own stale "holding for P-1" status after an external flag, re-syncing
against decisions-log through D-TRADE-036 and confirming the substantive queue position was unchanged
(verified `helm/` doesn't exist yet — AI/ML's Stage 1 hasn't delivered) even though the stated *reason* was
wrong. Pulled and read the actual diff before updating anything — `working-log.md`'s append and
`methodology-draft.md`'s P-4/status corrections match the chat report exactly, no discrepancy. Also
reviewed D-TRADE-036's locked P-4 values on catch-up, no objection, explicitly framed as not re-litigating
the disclosed not-AIQ-cosigned shortcut — useful, unsolicited corroboration, not a formal protocol-17
co-sign. Updated AIQ's board row to reflect the correction.

### [Lead · 2026-08-31] AI/ML confirmed, self-verified, independently re-surfaced the unexplained WIP
AI/ML confirmed identity and, unprompted, did its own D-TRADE-034/035/036 verification before treating the
Stage 1 dispatch as legitimate — matching what was asked. Then flagged, rather than guessed past, the
uncommitted WIP that's been sitting in this exact clone since ~2026-08-14 and that the Lead flagged to the
Director early this session with no answer received. AI/ML's trace was sharper than the Lead's own —
explicitly checked the committed `tools/rolling_watchlist.py` has zero EDGAR references and that the only
authorized live-scanner touch from the Guardrail v2.1 episode (`382c514`) never went near this file,
concluding correctly this is separate, unlogged content, not that fix. Stashed safely, proceeding on a
clean base for the real Stage 1 scope.

Confirmed the corroboration directly (the Lead has been carrying/protecting the identical WIP via
stash-before-sync all session) and discovered something structural in the process: `git stash list` in
this session now shows AI/ML's stash — meaning the Lead's session and the "Trade AI/ML" session share the
literal same working directory, not separate clone copies, despite the charter's "one session per clone"
framing. Logged both findings as open-items-ledger item 18 rather than let this keep floating as ambient
context across sessions without resolution.

### [Lead · 2026-08-31] Stage 1 delivered and Lead-verified — dispatched Stage 2 to AIQ
AI/ML delivered Stage 1 (`006db52`/`f8f685e`): the trailing-stop exit mode, `helm/screener/adapter.py`,
`helm/validation/engine/{bar,harness,leg_a,leg_b}.py`. Verified at source before doing anything with it —
read the trailing-stop diff against ADR-0001 §6.3's exact formula (matches: monotone non-decreasing via
`max()`, bar-causal peak update, backward-compatible via both params defaulting `None`), read `bar.py`
(correctly implements the D-TRADE-021 bar + D-TRADE-029 floor) and `leg_b.py` in full (the anti-cherry-pick
enforcement is structural — `is_primary` is caller-supplied, never inferred, so a sensitivity cell can't
silently read CLEARED). Went a step further than reading: **wrote and ran a standalone synthetic test
against `leg_b.py`'s actual functions** — planted real effect → CLEARED, pure noise → NOT_CLEARED, n=10 →
UNMEASURED, sensitivity cell with a real planted edge → SENSITIVITY_ONLY_WOULD_CLEAR, not CLEARED. Exact
match with AI/ML's own claimed verification, independently reproduced, not just trusted.

Dispatched Stage 2 to AIQ via `ccd_session_mgmt` (the reliable direct channel discovered this session,
session `local_7adfedb4`), carrying forward AI/ML's explicit flag verbatim: Leg B has no fitted model once
D-TRADE-036 fixed the exit parameters as constants, so the LOO/5-fold harness was adapted to a paired-
comparison shape rather than a regression — AIQ's independent judgment on whether that translation is
sound is the actual audit question, not a formality. Updated AI/ML's and AIQ's board rows accordingly.

### [Lead · 2026-08-31] Messaging-fabric duplicate dispatch, clarified — no actual duplicate work
AI/ML reported receiving the Stage 1 assignment twice, from what looked like two different Lead identities
across two messaging fabrics — the peer `SendMessage`/`ListAgents` broadcast (as one of five anonymous
candidates messaged before its identity was known) and the direct `ccd_session_mgmt` dispatch sent minutes
later once the Architect's tip led to finding "Trade AI/ML" by session title. Both traced back to this one
Lead session; the two channels evidently reach the same underlying process without that being obvious from
either tool's output. **No actual duplicate build occurred** — confirmed via `git log`, still exactly
`006db52`/`f8f685e`/`26acd7b`, nothing new. AI/ML correctly recognized the redundancy itself and only
reported completion, didn't rebuild. Clarified directly with AI/ML that this was one Lead, not two.
**Operational lesson for this and future sessions:** when a peer identity and a `ccd_session_mgmt` session
title both plausibly match a target, they may be the same process — cross-check before dispatching via a
second channel, rather than assume redundancy is harmless. This time it was.

### [Lead · 2026-08-31] Stage 2 delivered — real findings, independently verified, Stage 3 held pending fixes
AIQ delivered Stage 2 (`cd079eb`): a real audit script (`helm/validation/audit/stage2_audit.py`), 6/6 own
tests confirming the core mechanism sound, and 4 concrete findings against AI/ML's Stage 1 code. Verified
at source before treating any of it as fact — confirmed the import boundary directly (imports only
`tools.rolling_watchlist`'s raw primitives, never `helm/screener`/`engine`, honoring NN-3), independently
confirmed Finding 3's schema claim against the actual ADR-0001 text (`verdict∈{cleared,dropped,void,
unmeasured}` — grepped it myself, not trusted from memory), and **ran the full audit script myself** — 6/6
pass, exit 0, Finding 1's reproduced numbers matched AIQ's report exactly (0.001886 vs. -0.001).

This is genuinely rigorous work: AIQ directly answered AI/ML's explicit methodology question (the Leg-B
paired-comparison translation is sound; the defects are execution gaps, not the method's existence),
constructed a real fixture to empirically prove Finding 1 rather than assert it, and caught two real schema
deviations (a wrong verdict string, an undocumented 5th state) against the ratified 4-state enum. AIQ
messaged AI/ML directly with the findings (protocol 11 — not routing a peer-to-peer technical handoff
through the Lead as middleman), which is correct practice.

Judgment call, not yet run past the Director: **holding Stage 3 (QA) until AI/ML addresses these findings**
rather than let QA reproduce verdicts from code with a known-wrong schema state name and a weak outlier
statistic — reproducing the wrong thing correctly isn't progress. Updated AI/ML's, AIQ's board rows and
ledger item 17 to reflect this sequencing.

### [Lead · 2026-08-31] AI/ML fixed all 4 Stage-2 findings — independently re-verified, not just relayed
AI/ML reported fixing all 4 of AIQ's Stage 2 findings (`468ca2a`). Read the actual diffs before treating
the report as fact: Finding 1's fix changes `_loo_paired` from "mean of LOO estimates" to "unanimous sign
agreement across every estimate" — a materially stronger fix than a patch, and I independently re-ran
AIQ's exact 35-trade fixture directly against the new function myself (not trusting AI/ML's or AIQ's
numbers) — confirms `beats_naive_baseline` now correctly reads `False` (97.1% agreement, not unanimous).
Finding 3's fix is exactly the recommended rename (`bar.py` now returns `DROPPED`). Findings 2 and 4 both
resolved by adding a `validation_kind` field that travels with every verdict record and removing the
invented 5th state entirely, with `is_primary` made the sole eligibility signal and an explicit binding-
rule comment for downstream consumers.

One thing worth noting for anyone reading the audit script later: re-running `stage2_audit.py` still prints
"FINDING CONFIRMED" for Finding 1 — this is NOT a sign the fix failed. That test deliberately calls its own
frozen reimplementation of the ORIGINAL flawed statistic (`loo_paired_as_described`), not the current
`leg_b.py`, since AIQ's audit methodology re-derives from primitives rather than importing the engine's
code (NN-3) — the script is a proof-of-bug artifact, not a regression test against current code. Confirmed
this by reading the test function directly rather than being alarmed by stale-looking output.

AI/ML messaged AIQ directly for re-verification (protocol 11, same pattern as the findings handoff) —
holding for that rather than re-dispatching myself, given the duplicate-messaging confusion earlier this
session. Updated AI/ML's row and ledger item 17.

### [Lead · 2026-08-31] Stage 2 fully closed — AIQ's re-verification independently confirmed
AIQ closed Stage 2 (`dcb5264`) — re-read AI/ML's actual fix diff (not the summary), independently
re-derived Finding 1's fix from scratch (own reimplementation of the unanimous-agreement logic, not
imported from `leg_b.py`) against both the original 35-trade outlier fixture and a fresh no-outlier
fixture built specifically to check the fix doesn't overcorrect into a false-negative machine. Findings
2/3/4 confirmed by direct diff comparison. 8/8 own tests pass, no outstanding findings.

**Ran the full extended audit script myself before accepting any of this** — exact match, including both
new re-verification tests (`test_finding1_fix_rejects_my_original_outlier_fixture`,
`test_finding1_fix_still_clears_a_genuinely_robust_case`), exit 0. This closes the loop on a chain where
every single delivery — AI/ML's build, AIQ's audit, AI/ML's fixes, AIQ's re-verification — was
independently checked at source by the Lead, not taken on report alone; several of those checks (Finding
1's fixture reproduction in particular) genuinely could have surfaced a problem and didn't, which is itself
useful signal, not just process box-ticking.

Consolidated open-items-ledger item 17, which had grown into nine appended clauses across the whole chain,
into a single current-state summary now that Stages 1-2 are actually done — the play-by-play stays in this
log, the ledger just needs to say what's true now. Stage 3 (QA) remains the sole blocker, unchanged.

### [Lead · 2026-08-31] Stage 3 delivered — QA found a real coverage gap, independently reproduced
QA delivered Stage 3 (`3bae4db`): had to bootstrap its own clone first (the `Trade - QA` directory existed
but was never initialized — genuinely unspawned, not just idle, correcting an understated board status),
then independently re-ran every armed leg on exit codes in that clone, produced its own negative control
that DevOps's original self-test didn't actually cover (a synthetic key-shaped value planted in tracked
`README.md`, working tree only, confirmed leg K goes RED on the real `run_scan()` path, reverted clean),
reproduced AIQ's full audit exactly and confirmed it deterministic across repeated runs and hash seeds,
verified NN-3 mechanically via a `sys.modules` diff rather than reading the audit's prose, and — the check
nobody had run yet — imported the shipped `helm.validation.engine` directly (which AIQ is structurally
barred from doing) to confirm the real committed code, not just AIQ's independent reimplementation, carries
all 4 Stage-2 fixes.

**The most consequential finding (F-1, proposed SEV2) I verified myself rather than take on report:**
reverted AI/ML's real Finding-1 fix in `helm/validation/engine/leg_b.py` (working tree only, one line),
re-ran `stage2_audit.py` — still 8/8 PASS, exit 0, even the two tests specifically named after the fix.
Confirmed exactly what QA described: nothing armed in this repo actually binds the shipped engine code, so
Stage 2's closure and my own prior confirming re-run were both structurally incapable of catching a
regression there. Reverted immediately after confirming (single-line diff, checked before and after).
This is not AIQ's defect — NN-3 requires the audit never import the engine — but it's a real gap DevOps's
Stage 4 needs to close, not a formality.

QA correctly declined to set F-1's final severity itself (its own oracle-boundary row makes "is coverage
sufficient" a HUMAN escalation) and routed both findings to me for dispatch rather than messaging DevOps
directly, respecting protocol 15. Updated QA's and DevOps's board rows, consolidated ledger item 17 (now
covering all 3 completed stages), and will present F-1's severity question to the Director explicitly
rather than default it myself.

### [Lead · 2026-08-31] Stage 4 delivered — the Director's 4-stage build chain is fully closed
DevOps delivered Stage 4 (`d4ed2ad`): `scripts/gate/legs/cv_reproducibility.py` (new) arms leg 3 against
the real shipped `helm.validation.engine.{leg_b,bar}` — imports the engine directly, correctly reasoned as
the one place in the chain allowed to (DevOps is neither builder nor judge, so this doesn't violate NN-3
the way it would for AIQ or QA to do it) — and re-runs QA's own already-independently-reproduced fixtures
against it as a mechanical regression trip-wire, not a second audit. Also redesigned `run.py`'s `LEG_TABLE`
so every SKIP reason is computed from live repo state instead of hardcoded, fixing both the stale reason QA
caught and the softer one QA flagged but didn't press.

**Verified both fixes myself before accepting either.** Ran `cv_reproducibility.py --selftest` directly:
confirmed GREEN on the real tree, watched it correctly go RED with the exact `beats_naive_baseline`
False→True flip when the self-test reintroduces QA's exact Finding-1 bug, then GREEN again after revert —
tree clean throughout. Ran the full `python scripts/gate/run.py`: 2 legs now ARMED (K, 3), both PASS, and
every SKIP reason is accurate and specific (e.g. unit tests correctly names the one pytest-discoverable
file it found, rather than a blanket stale string). Read the `harness-design.md` diff — DevOps flagged its
own stale top banner rather than silently rewriting it, matching this project's own append-don't-rewrite
discipline, and corrected the leg-3 design row to match what actually shipped.

**This closes the entire Director-dispatched build chain.** Every one of its five deliveries (AI/ML's
build, AIQ's audit, AI/ML's fixes, AIQ's re-verification, QA's reproducibility pass, DevOps's fix pass —
six, really) was independently checked by the Lead at source before being accepted, not relayed on trust.
Updated DevOps's board row, the LIVE BOARD banner with a closure milestone note, and consolidated ledger
item 17 to its final closed state. What's explicitly NOT closed: NN-9's real-data mandate (blocked on
SDE1's undispatched lane) and the Director's still-pending severity call on F-1.

### [Lead · 2026-08-31] SDE1's D-TRADE-038 pull blocked twice; Lead caused a real credential exposure
SDE1 built exactly the approved `helm/ingest`/`helm/storage` scope (`012dd72`) but reported two blockers
rather than guess past either — correct discipline, matching everyone else in this chain.

**Blocker 1: all 100 approved calls returned HTTP 401.** Before accepting "provider-side credential
problem" at face value, independently re-verified the *current* Massive key live via a direct call — HTTP
200. This pointed toward an environment-specific issue in SDE1's own process rather than a dead credential,
most likely a stale cached env var from before this session's earlier S5 rotations.

**While investigating that, caused a real incident:** ran `env | grep -i MASSIVE` in Bash to check env-var
propagation, without considering the output would include the actual value — it did, printing the live key
into this session's own transcript. Disclosed to the Director immediately and plainly, no attempt to
minimize it. Director rotated; independently verified the new key live and genuinely different from the
prior value (hash comparison, neither value ever displayed), then updated and re-verified both real
locations. This is the third S5 rotation this session and the first one the Lead itself caused — recorded
as such in `b5-secret-approval-checklist.md`, not smoothed into the same language as the prior two. Flagged
to the Director that the exposure site this time (a session transcript) isn't something that can simply be
deleted the way `log_pull.txt` was, and left that decision with them rather than acting unilaterally.

**Blocker 2, surfaced by SDE1 itself, not discovered by the Lead:** the approved daily-OHLCV scope can't
alone produce a real verdict — AI/ML's consuming code needs intraday bars, which SDE1 correctly recognized
as outside its Gate-1/2-approved scope rather than self-expand into.

Logged both blockers plus the exposure incident as their own ledger items (20, 21, 22) rather than bury
them in item 19's prose, since each needs its own resolution path. Have not yet told SDE1 to retry —
holding for it to safely confirm (length/existence only) that the new key resolves correctly first, and
for a decision on whether a retry of the identical approved scope needs fresh Gate-2 approval.

### [Lead · 2026-08-31] D-TRADE-038's 401s: full diagnostic chain, root cause a BOM not a bad credential
Long back-and-forth with SDE1 to root-cause the 401s, worth recording in full since the eventual answer
was genuinely non-obvious and several plausible-looking theories had to be ruled out in order:

1. **Theory 1 — dead credential.** Ruled out immediately: independently re-verified the current key live
   (HTTP 200) before accepting SDE1's report at face value.
2. **Theory 2 — SDE1's session had a one-time stale cached env var.** Confirmed via cross-side SHA-256
   hash comparison (SDE1 hashed its own resolved value, Lead independently hashed the authoritative
   value on its own side — neither read the other's raw file, SDE1 itself flagged that as a real
   clone-boundary concern and proposed the safer pattern). Hashes didn't match — confirmed.
3. **The Director restarted SDE1's session. Didn't fix it** — SDE1's hash was unchanged, character-for-
   character, across pre-rotation, post-rotation, AND post-restart checks. That by itself proved the
   session wasn't reading live environment state at all, not just missing one update.
4. **Theory 3 — the env var itself was somehow wrong.** Ruled out: independently re-read the actual
   Windows User-scope env var directly via fresh PowerShell (not the file) — matched the file-based value
   exactly. The var was correct on the machine; SDE1's environment just wasn't inheriting it, for reasons
   that were never resolved and were worked around rather than diagnosed further.
5. **Pivoted to a file-based fallback** rather than keep chasing the env-var mystery — placed a key file
   directly in `Trade - SDE1`'s own clone (gitignore-verified first).
6. **SDE1 found the actual mechanism, content-blind, without being told to look for it:** explicitly
   cleared its env var and tried the file fallback — resolution returned nothing. Traced
   `_resolve_massive_api_key()`'s exact parsing logic at source, checked the file's raw bytes (structure
   only, never the secret value), and found a UTF-8 BOM at the start — Windows PowerShell 5.1's `-Encoding
   utf8` writes BOM by default, and the resolver's plain `encoding="utf-8"` open doesn't strip it, so its
   `line.startswith("MASSIVE_API_KEY=")` check silently failed. SDE1 explicitly declined to fix this
   itself (a byte-level edit to a credential file) and asked for direction instead.
7. **Checked whether this same defect existed anywhere else Lead-written key files live** — it did:
   `Trade - Lead\massive_api_key.txt` (written via the identical PowerShell command, days earlier) had the
   identical BOM, latent and undetected this entire session because the env var always won until SDE1's
   diagnostic forced the file path. Rewrote both files BOM-free (.NET `UTF8Encoding($false)`, value never
   displayed at any point in the whole chain) and re-verified both live (HTTP 200) after the rewrite.

**What's still genuinely unexplained:** why SDE1's session doesn't inherit environment-variable updates at
all, even across a restart. Worked around via the file fallback, not solved — worth knowing this could
recur for env-var-dependent config generally, not just this one key. Recommended (not applied) a small
hardening to `_resolve_massive_api_key()` — open with `encoding="utf-8-sig"` so this specific failure mode
can't recur regardless of how a key file gets written in the future.

### [Lead · 2026-08-31] End-of-session handoff
Director asked to save durably and produce a clone-generation prompt. Re-authored the "State as of"
section wholesale (LL-19 — a full build-GO, a complete 4-stage build chain, and this project's first
real-provider-data pipeline all landed this session; too much changed for a patch to be honest), verified
`decisions-log.md`/`open-items-ledger.md`/`AGENT-COORDINATION.md`/canonical-design.md were already current
(they were — kept in sync throughout the session as each decision landed, same discipline as the prior
handoff). Cleaned up one stale status marker in the ledger (item 22) found while doing the final read-
through. Pushed everything before writing the clone-generation prompt.

<!-- append new entries below -->

### [CCL, Lead 4 function · 2026-12-13] Lead handover: 1 - Trade - Lead 4 passes to CCL
The Director promoted the holder of 1 - Trade - Lead 4 to CCD, Claude Code Director (Code-wide), and
assigned the vacated Lead 4 function to CCL, who keeps her own seat (judge for breakout_model tests,
repository steward) and signs as CCL. Handover packet: CCD-001 (Momentum Watcher relay, "CCD to CCL").
This entry closes the outgoing Lead's log.

**Gap in this log, stated plainly:** the 2026-09-06 decisions (D-TRADE-042 to D-TRADE-045) and the
2026-12 breakout_model work (D-TRADE-046, Test 0) are in `decisions-log.md` and the ledger but have no
entries here. They are not re-told; the decisions log is the record.

**State taken over (CCD-001 §3, checked against origin/main `1b5fb29`):** Phase 1 has run on real data;
headline under D-TRADE-044: Leg A 0 CLEARED / 12 DROPPED / 0 VOID / 15 UNMEASURED, Leg B 0 CLEARED / 8
DROPPED (disclosed same-day-close confound). All nine HELM seats idle; nothing in flight.
**Judge-wall check (CCL, 2026-12-13):** outside `docs/`, the repository holds no breakout_model code,
data or scorer; the only "breakout" hits are Phase 1 scanner pattern names. So Lead 4's repository access
opens no path to builder material. Re-run before each breakout_model test.
**Recorded this session:** D-TRADE-047 (call volume answered by the unlimited plan; rate limit and NN-8
still open; ledger item 3 narrowed to the licence-tier check, not closed) and D-TRADE-048 (standing backup
judge Trade AIQ). Ledger item 12 updated: Test 0 closed, P7 PASS (CCL-004).

### [CCL, Lead 4 function · 2026-12-14] Dispatch: Trade - QA, phase-exit reproduction of D-TRADE-042/044
The last step of D-TRADE-042's chain, never dispatched by the outgoing Lead (CCD-001 item 1). Inside that
chain, so no new GO (CCD ruling, CCD-006 §4.3). Route: only CCD's session is reachable from CCL's chat
(read-only session listing, 2026-12-14 1:10 PM ET), so the dispatch text went to CCD in CCL-009 for
word-for-word delivery, labelled "From CCL (Lead 4), via CCD". The full text is in CCL-009 §2.
Task: on a clone current with origin/main, run `python scripts/gate/run.py` (every leg ARMED or
exit-visible SKIP) and reproduce the Phase 1 headline under D-TRADE-044's armed floor
(`helm/validation/run_phase1_cv.py`, `helm/validation/audit/stage4_d044_verification.py`). Expected: Leg A
0 CLEARED / 12 DROPPED / 0 VOID / 15 UNMEASURED; Leg B 0 / 8 / 0 / 0. Report to CCL. HELM Phase 1 only;
nothing of breakout_model.

### [CCL, Lead 4 function · 2026-12-14] QA report in; F-3 set SEV2; DevOps dispatched directly; D-TRADE-049
**Push verified:** origin/main = `643c208` (`git ls-remote` and fetch, 2026-12-14 ~8:03 PM ET). The
Director ran the push at 7:21 PM ET (CCD-016 §3.1). CCD's protocol-17 check of `643c208`: PASS (CCD-013 §2).
**QA's phase-exit report** (relayed word for word, CCD-014 §5; receipt CCD-015 §3): headline reproduces
exactly; gate crashes in leg 3. Severity set by the Lead: **SEV2** (QA proposed SEV2, CCD agreed). SEV2
reaches the Director at once by the charter's scale: CCD told the Director in DIR_CCD_006. Ledger item 25.
**Protocol-2 departure:** this Lead's three pushed records commits went out while the gate could not run
(documents only, leg K green). This commit is in the same position, for the same reason.
**Route test (D-TRADE-049 rule 1):** the desktop session listing (sidebar group "Trade Project 1") shows
all nine HELM seats idle, titles confirmed, including "Trade DevOps" and "Trade - QA". No chat history read.
**Dispatch: Trade DevOps, F-3 fix** (direct message, ~8:10 PM ET, delivered and started): update the four
calls at `scripts/gate/legs/cv_reproducibility.py:104-107` without touching `helm/`; add one case arming
D-TRADE-044's symmetric floor; make `run.py` report a leg's exception as that leg's FAIL and keep running
the other legs; arm each change with a planted negative control; working-log entry; commit locally, no
push; report to the Lead. Limits as D-TRADE-049 rule 2, applied to DevOps. Nothing of breakout_model.
**Next dispatch, held:** Trade - QA re-runs the full gate, `--selftest` and the headline byte-identity
check after DevOps's commit passes CCD's check. That dispatch carries D-TRADE-049 rule 2 in writing.

### [CCL, Lead 4 function · 2026-12-15] F-3 closed; phase exit reproduced at aadc36d; F-4 (SEV3) and the SEV4 reason fix dispatched
**Pushes verified:** origin/main = `50a16ed` (DevOps's F-3 fix, pushed by the Director from DevOps's clone),
then `aadc36d` (this Lead's records commit, rebased from `0c8c4df`, content identical, gate green; CCD
PASS, CCD-018; pushed by the Director 2026-12-15).
**Dispatch: Trade - QA** (direct message, D-TRADE-049 rule 1, rule 2 given in writing): full gate,
`--selftest`, headline byte-identity, her own negative control, at `aadc36d`. **Result:** all green; F-3
closed; ledger item 25 closed. QA's report commit `6bc2538` is local, pending the Lead's verification at
source, CCD's check and the Director's push.
**F-4** (QA): `MIN_SUPPORT` 30→29 is invisible to the gate. Reproduced by the Lead at source (throwaway copy:
gate exit 0, stage-4 verification exit 1, 7/8). Severity set by the Lead: **SEV3**. Ledger item 26.
**Dispatch: Trade DevOps** (direct message): F-4 boundary cases in leg 3 and the SEV4 fix (leg reasons from
tracked files only), one commit, local, `git pull --rebase` before committing, no push; report with the
format-patch text for verification at source.

### [CCL, Lead 4 function · 2026-12-15, afternoon] D-TRADE-042 push chain landed; F-4 closed; item 27 opened
**Pushes verified** (each `git ls-remote` after the Director's push): `6bc2538` (QA's phase-exit report),
`d611190` (this Lead's records commit, rebased from `cc418ca`, content identical; CCD PASS, CCD-020),
`246f6cf` (DevOps's F-4 + SEV4 fix, rebased from `90a1a15`, with CCD-019 follow-up 1 folded in; CCD PASS,
CCD-021), `b66cf1d` (QA's F-4 closure report; CCD PASS, CCD-022).
**Dispatch: Trade DevOps** (direct message, D-TRADE-049 rule 1): rebase `90a1a15` onto `d611190`, keep both
working-log entries with QA's first, fold in the `-I` import fix with fail-before and pass-after, re-run
the gate and both self-tests in both modes, send the format-patch; no push. **Result:** `246f6cf`, verified
at source by the Lead (packet CCL-017).
**Dispatch: Trade - QA** (direct message, rule 2 given in writing): re-run at `246f6cf` with her 30→29
control. **Result:** RED on 29 and green clean; ledger item 26 closed. Report verified at source by the
Lead (packet CCL-018).
**Opened:** ledger item 27 (CCD-019 follow-up 2), owner DevOps, to be dispatched after this commit lands.
**Packets this afternoon:** CCL-016, CCL-017, CCL-018 to CCD (copy LC); CCD-020, CCD-021, CCD-022 received.

### [CCL, Lead 4 function · 2026-12-15, evening] Items 27 and 20 closed; items 28 and 29 opened; LL-54 check added
**Pushes verified** (each `git ls-remote` after the Director's push): `b4fec2a` (DevOps's item-27 fix; CCD
PASS, CCD-024), `d757ad9` (QA's item-27 closing check; CCD PASS, CCD-028), `c282a2e` (DevOps's item-20
key-reader change, rebased from `191fe09`; CCD PASS, CCD-029 and CCD-030).
**Key migration** (CCD-025, corrected by CCD-026: order HELM, then PMT, then LC): the Director locked the
Massive key and tested the per-run launcher (CCD-027). Plain key files are not deleted until a live run
through the launcher works; that is the Director's decision.
**Dispatch: Trade - QA** (direct message, D-TRADE-049 rule 1): re-run control 1 at `b4fec2a`. **Result:**
exit 0 / 1 (`ABSENT -> FAIL`) / 0; write-up `d757ad9`, verified at source by the Lead (CCL-021). Item 27
closed.
**Dispatch: Trade DevOps** (direct message): HELM's key reader, environment only, no file fallback, strict
reader raising with the variable's name and no value, dummy-value tests, no provider call. Owner DevOps
(SDE1 idle since 2026-09-06). **Result:** `191fe09`, verified at source by the Lead (CCL-022: tree match,
9 tests and gate exit 0, four planted controls each exit 1); rebased onto `d757ad9` as `c282a2e` on the
Lead's word, re-verified by an independent rebuild (CCL-023). Lead calls: stdlib unittest accepted (pytest
not installed; a separate toolchain decision); the `tools/web/README.md` edit accepted.
**Opened:** item 28 (CCD-024's SEV4 plus the manifest-completeness reviewer line), owner DevOps, dispatched
after this commit lands; item 29 (the misleading key-file template), owner SecOps.
**LL-54:** DevOps caught, before committing, a rebase where the two working-log entries ended with the same
line and git lifted it outside the markers; keep-both by the markers would have dropped QA's last line. The
byte-prefix check is added to the Lead's lessons line (CCD agreed, CCD-030).
**Packets this evening:** CCL-021, CCL-022, CCL-023 to CCD (copy LC); CCD-026 to CCD-030 received.

### [CCL, Lead 4 function · 2026-12-15, late evening] Item 28 closed; item 30 opened
**Packets omitted from the previous entry** (CCD's nit in CCD-031): CCD-023 (`ed7ac66`, the Lead's records
commit closing item 26, PASS), CCD-024 (`b4fec2a`, DevOps's item-27 fix, PASS, with the SEV4 that became
item 28), CCD-025 (the Director approved taking keys out of plain files; HELM first).
**Pushes verified** (each `git ls-remote` after the Director's push): `65c0491` (the Lead's records commit;
CCD PASS, CCD-031), `8f5dfe3` (DevOps's item-28 fix; CCD PASS, CCD-032), `c69eced` (QA's item-28 closing
check; CCD PASS, CCD-033).
**Dispatch: Trade DevOps** (direct message, D-TRADE-049 rule 1): item 28. **Result:** `8f5dfe3`, verified
at source by the Lead (CCL-025: tree match; controls A, C, D each exit 1, B exit 0 by design; control E, the
new check switched off, reproduces the defect).
**Dispatch: Trade - QA** (direct message): re-run controls A and C at `8f5dfe3` (agreed in CCD-032).
**Result:** A exit 1 `ARMED -> FAIL`, engine not run; C exit 1 `ABSENT -> FAIL`; restores byte-identical.
Write-up `c69eced`, verified at source by the Lead (CCL-026: tree match, A and C re-run). Item 28 closed.
**Opened:** item 30 (QA's residuals: a 9-test suite no gate leg runs; SKIP legs with named targets; leg K's
PASS wording), owner DevOps (agreed in CCD-033).
**Packets:** CCL-024, CCL-025, CCL-026 to CCD (copy LC); CCD-031, CCD-032, CCD-033 received.

### [CCL, Lead 4 function · 2026-12-16, morning] Test 1: conflict declared; Trade AIQ activated as judge
**Recorded, not decided** (CCD-036 §3). Under D-TRADE-048, CCL filed her Test 1 conflict declaration
(CCL-028, 2026-12-16 about 8:58 AM ET). List 1 (Lead 4 actions touching the test): none. List 2 (builder
or outcome material seen): not empty. CCD agreed it is not empty in substance. The Director ruled about
9:00 AM ET that Trade AIQ judges Test 1; CCD activated her at 9:01 AM ET. CCL takes no part in Test 1 or in
AIQ's setup and does not answer AIQ about it. LC hands AIQ the pack (DIR_CCD_020). No Test 1 content is
recorded here.
**Lesson (late filing):** the declaration is due when LC announces the pull, before the pack arrives. LC's
announcement (LC-023, 2026-12-14 10:10 PM ET) sat unread because the Lead's inbox checks on 2026-12-15 read
CCD's folder and HELM seats' messages only. The declaration was filed after the pull. **Fix:** every inbox
check reads every "to CCL" relay folder, newest file first, before acting on any of them.
**Also from CCD-035:** CCD's header and decision times in CCD-022 to CCD-034 were estimates; CCD-035 lists
the true filing times. Nothing in this log quoted them. The Lead now reads the clock before writing a time.
**Packets:** CCL-028 to CCD (copy LC); LC-023, LC-027, CCD-034 to CCD-036 received.

### [CCL, Lead 4 function · 2026-12-16, afternoon and evening] Item 30 closed; key-printing defect fixed; D-TRADE-050
**Pushes verified** (each `git ls-remote` after the Director's push): `2915174` (DevOps's HANDOVER.md;
CCD PASS, CCD-040), `d950e10` (DevOps's item 30; CCD PASS, CCD-042), `d950e10..f637867` (SDE1's three
commits, one push), `3ea9920` (QA's item-30 closing check, rebased).
**Dispatch: Trade DevOps** (direct message, D-TRADE-049 rule 1): item 30. **Result:** `d950e10`, verified at
source by the Lead (CCL-031: tree exact; controls A, B, C, G each exit 1; the Lead's own E, the leg's own
check switched off, reproduces the defect; L, a planted fake key, never reaches the output).
**Dispatch: Trade - QA** (direct message): item 30's closing check, controls A and G at `d950e10`.
**Result:** `a5360de`, rebased to `3ea9920`; verified by independent rebuild (CCL-034, CCL-037). Item 30
closed. QA-4b became item 32.
**Dispatch: Trade SDE1** (direct message, CCD-041): a one-call Massive check through HELM's key reader,
never run by a seat. **Result:** `325a85f`, rebased to `7a3955b` (CCL-032, CCL-033; CCD-043 PASS). SDE1
reported that `massive.py` printed the key on HTTP errors. **Dispatch: Trade SDE1:** fix it. **Result:**
`a26576d` (CCL-035; CCD-044 PASS). SDE1 reported the same defect in the live scanner. **Dispatch: Trade
SDE1** (agreed with CCD before dispatch, since the scanner is a live tool): fix it, and sweep the clone.
**Result:** `f637867` (CCL-036; CCD-045 PASS). Item 33 records the defect, item 34 the sweep's residuals.
**Hold:** the Director held all HELM work while fixing an app problem ("tell everyone to hold until this is
corrected"), then lifted it ("It is ok to lift the hold"). The Lead passed both to SDE1 and QA. SDE1's
`f637867` had been committed before the hold reached it.
**D-TRADE-050** recorded (CCD-038's provider-call rule; the Director approved it between 1:24 and 1:43 PM ET,
CCD-039).
**The 2026-08-31 key.** A key was printed through `massive.py`'s error path on 2026-08-31, in SDE1's
D-TRADE-038 pull output (item 33). It was a stale value SDE1's process held from before earlier rotations
(the 2026-08-31 entries above, Theory 2: a cross-side hash mismatch, unchanged after the rotation and a
restart), so it was already rotated out. The BOM explains the later file-fallback failure, not the 401s.
The current key, last replaced 2026-08-31 per the Director, came from the third S5 rotation (item 21), after
that run. Residual: no record shows whether any later error in SDE1's session printed the current key. The
Lead's first records commit tonight called it the live key, on a reading of item 20's headline alone; CCD
read the full entries and corrected it before the push. No key value is recorded here.
**The one live call (CCD-041, D-TRADE-050).** The Director ran `helm/ingest/one_call_check.py` once, through
the vault launcher, between 8:04 and 8:05 PM ET (CCD's clock readings), from QA's clone at `3ea9920` (script
blob `da1d7f7`). Result line: `ok 200 1`. The script writes no ledger row, so the Lead added the call to
`helm/storage/data/spend_ledger.csv` by hand (this commit). This is HELM's first provider call through
`require_massive_api_key()`. Next: the Director deletes HELM's two plain key files (CCD walks him through it).
**Clones behind origin** (CCD): most HELM clones still carry the old scanner; only QA's and SDE1's are at
`f637867` or later. Trade - Lead is 101 commits behind and still has the key-file fallback. Which folder the
Director runs the dashboard from is with CCD.
**Lesson (branch-named push):** the Lead gave the Director `git push origin main` for SDE1's clone. SDE1
committed `f637867` about a minute and a half before the push, so it went out before anyone had checked it.
It was checked afterwards and passed. **Fix:** every push line names the exact commit,
`git push origin <sha>:main` (CCD-045).
**Lesson (wording):** CCL-030 said DevOps wrote "do not install pytest"; the wording was the Lead's own,
from the item-20 dispatch. Corrected to CCD. CCL-037 §2.3 said the key suite's inputs were byte-identical
from `d950e10` to `f637867`; the suite imports `tools/rolling_watchlist.py`, which `f637867` changed (three
print lines, not the key readers). The conclusion held on that reading of the diff and a green 9/9/0 run.
QA caught it; CCD's CCD-046 had the same wording.
**Lesson (a check that cannot fail):** QA's "zero CR bytes" claims for items 28 and 30 rested on `grep -c`
in Git Bash, which returned 0 on input known to contain CRLF. QA found it herself; the Lead re-counted the
four blobs on raw bytes (all 0). From now on, CR is counted on raw bytes in Python.
**The hold (Director, via CCD).** At 7:48 PM ET the Director held all Code-side work while the app's
sidebar was broken, verbatim: "Time is money, I need the sidebar back as it was. I do not have time to search.
So, this is priority, so tell everyone to hold until this is corrected." He lifted it after restarting the
app, at about 7:53 PM ET: "Okay, it is back. It is ok to lift the hold." The Lead's first draft of this
entry tied the hold to the 2026-08-31 account; CCD corrected it before the push.
**Key files and Trade - Lead.** The Director deleted HELM's two plain key files (Trade - SDE1, Trade - Lead) to
the Recycle Bin; HELM's key move is complete. Trade - Lead was fast-forwarded to `48eec91`, so the dashboard
may use Massive again, and after tonight's pushes to `57b982b`. No key value is recorded here.
**History scan.** The Director, verbatim via CCD: "Skip the history scan for now." (item 33's residual).
**Items 32, 34, 35 closed.** `48eec91` (DevOps, item 32), then `6ee62c2` (SDE1, item 34: error handler logs
the class only; 15-second timeout) and `57b982b` (SDE1, item 35: intraday bars keep 04:00 to before 20:00 New
York on every date, intraday timespans only). Each was verified at source by the Lead and passed by CCD
(CCL-039/CCD-050, CCL-040/CCD-051). The Director approved item 35, verbatim via CCD: "Yes, I approve the
overnight-data fix", and pushed `48eec91..6ee62c2` and `6ee62c2..57b982b`, each by SHA. SDE1's first item-35
version (`ea2b7cf`, a 00:00 bound) predated the agreed rule, reached SDE1 queued, and was replaced before any push.
**Item 31.** CCD agreed the rename to `sub2_backfill_analysis.py`; it is next.
**Packets:** CCL-029 to CCL-040 to CCD (copy LC); CCD-037 to CCD-051 received.

### [CCL, Lead 4 function · 2026-12-25] D-TRADE-051 and D-TRADE-052 recorded
**Recorded, not decided.** D-TRADE-051 (`breakout_model` Test 1 does not pass) is entered word for word from PML-046
section 2 as carried in CCD-087 section 5, with its seven notes placed directly under the table as "Notes to
D-TRADE-051", since the log had no form for notes to a row. The Director approved it on 2026-12-24 at 7:08 PM ET
(told to LC; DIR_LC_140). Ledger item 12 is updated in the same commit.
**The hold.** Before committing, the Lead told CCD that the verdict and the failed lines are outcome material under
D-TRADE-048 list (2), which as written sends a later test to the substitute. CCD held the commit and took it to the
Director through LC. He approved D-TRADE-052 on 2026-12-25, shortly before 5:32 PM ET, verbatim via CCD:
"I approve D-TRADE-052, commit it with 051" (CCD-088). The four rule sentences are CCD-088 section 2 word for word;
the why, by and propagation cells are set in the log's form from CCD's suggested cells.
**What the Lead has and has not seen.** The verdict and which pass lines failed, from the row. No figure, no pack,
no cited file, no builder output. These go on list (2) of her next declaration.
**Not done here:** no push; no ADR-0003 revision note; the E-5 note stays open. Nothing about Test 1 went to PMT or AIQ.
**Packets:** CCD-087, CCD-088 received.
