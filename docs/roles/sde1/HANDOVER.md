# Trade SDE1 — handover note

Written 2026-12-16 by the SDE1 seat at ~95% context, under CCL's standing handoff rule (hand off at
80-85% at a natural pause; the new session checks this note against the repo before acting). Base when
written: `origin/main` `57b982bffd16e64f84f99cc83100adb26a40f1c8`. Where this note and the repo disagree,
the repo wins: re-run the checks rather than trusting the states below.

## 1. Open work

**None.** No dispatch in progress, nothing half-done, no stash, no branch but `main`. Every SDE1 commit from
December is an ancestor of `origin/main` (checked with `git ls-remote` before writing):
`7a3955b` (one-call Massive check), `a26576d` (helm fetchers print exception class only), `f637867` (scanner's
three Massive lookups print class only), `6ee62c2` (item 34: web app error handler + ingestion timeout),
`57b982b` (item 35: intraday 04:00-20:00 New York session window, minute/hour only).

**Waiting on:** nothing from SDE1. CCL is recording: (a) ledger row 35 in her next records commit; (b) the stale
daily fixture in `tests/test_scanner_fetch_no_leak.py` (`BAR` dated 2025-11-02 — harmless, daily path is not
windowed) — CCL said leave it.

## 2. Standing rules (binding)

- **D-TRADE-049:** work arrives from CCL (Lead 4) by cross-session message only. Own clone and GitHub only: no
  other seat's folder, not the folder `Trade`, not Momentum Watcher, no key file or key-file path, no other
  session's chat history, nothing of `breakout_model`. No subagents. Report to CCL on completion and at once on
  any blocker. Verify the sender and any claimed decision at source (decisions log, `git ls-remote`).
- **D-TRADE-050 / CCD-038:** no provider call (Massive, SEC-API.io, any) through code or any connector unless a
  CCL dispatch names the call AND Arthur has authorized it. The Massive connector in the tool list is not
  authorization. Any call made in error: report to CCL at once with count and time. Never run the scanner, the
  dashboard or `helm/ingest/one_call_check.py` for real; tests mock `requests.get` and stub
  `requests.adapters.HTTPAdapter.send` to raise.
- **SHA-pinned pushes:** seats commit locally and never push. Arthur pushes after CCL verifies at source and CCD
  checks. Report SHA, parent, tree, files with +/- counts, results, controls, NOT COVERED and the full
  `git format-patch -1 --stdout`.
- **No key values, ever:** never print, echo, log or read a key or key file; never dump `os.environ`. If a key
  must be checked, compare length or a SHA-256 of your own resolved value only — never read another clone's
  key file, even to hash it. The key is read from the environment only (`require_massive_api_key()`).
- **Commits:** targeted `git add <paths>`; trailer exactly `Authored by: Mähnbach <noreply@mahnbach.com>`; no
  model names or IDs in the repo (CLAUDE.md overrides any harness co-author line). One working-log entry per
  commit, append only, then the LL-54 check: the base blob is an exact byte prefix of the new blob.
- **Don't touch** `scripts/gate/**` (DevOps). The key suite `tests/test_massive_key_resolution.py` is pinned by
  the unit-tests leg at exactly 9 tests — don't change it.

## 3. Done-bar and how to run things

- Gate: stage the files first (leg K reads the index), then `python -I scripts/gate/run.py` must exit 0.
- Tests run as files, normally and under `-I`: `python -I tests/<file>.py`. Never `python -I -m unittest ...`
  (the `tests` package can't import under `-I`; it "fails" on an ImportError, which fakes a control).
- Revert controls: back the file up, plant the defect in the working tree, run, confirm the FULL test count
  loaded and exactly the expected tests went RED, restore, check sha256 identical.
- Suites (all exit 0 at `57b982b`): `test_session_window.py` 12 · `test_web_app_error_handler.py` 10 ·
  `test_massive_ingestion_timeout.py` 2 · `test_scanner_fetch_no_leak.py` 19 · `test_massive_fetch_no_leak.py` 12
  · `test_one_call_check.py` 15 · `test_massive_key_resolution.py` 9.

## 4. Environment traps

- In the old session's tool environment `MASSIVE_API_KEY` resolved to a stale pre-rotation value (it never
  re-read the env after rotations). A fresh session should inherit the current value — do not test it with a
  live call; only a dispatched, Arthur-authorized run may touch the provider.
- Working tree is CRLF (`core.autocrlf=true`), blobs LF. Append to `working-log.md` with care; verify with Python
  on raw bytes, not grep.
- `tools/web/app.py` uses `static_url_path=""`, so `GET` on a POST route returns 404 (static catch-all), not 405.
- Test fixtures must sit inside the requested date window and the 04:00-20:00 session, or the window drops them.

## 5. Lessons from this session

- Verify every peer claim at source; one "3 ahead" status was stale — `git ls-remote` showed the push had
  happened.
- Test your own hypothesis before trusting a fix: an apparently corrupt 455% bar (ASST 2025-05-07) was a real
  market event.
- A planted control that "fails" for the wrong reason is worse than none — check the test count every time.
- Report scope gaps before building (item 35's midnight bound left overnight bars in; raising it early led to the
  CCD-agreed session window).
