"""
One live Massive call through HELM's key reader (D-TRADE-049 dispatch, CCD-041).

Arthur runs this himself, outside market hours, from the per-run launcher:

    python -I helm/ingest/one_call_check.py

A seat never runs it: every seat's tests call main() with the request mocked.

What it does, and nothing else:
  - reads the key only through tools.rolling_watchlist.require_massive_api_key()
    (this file reads no file and never touches the process environment itself);
  - makes exactly ONE HTTPS request: one daily bar, one liquid ticker, one fixed
    past trading day -- no retries, no pagination, redirects not followed (a
    followed redirect would be a second request), 15 s timeout;
  - prints exactly one line, `ok <status> <rows>` (exit 0) or
    `fail <status or exception class name>` (exit 1);
  - writes no files and no logs.

It never prints the key, the URL, headers, the response body or an exception's
message. Massive takes the key in the query string, so a requests error message
can carry the full URL with the key in it: only the exception's class name is
printed.

Why not reuse fetch_daily_ohlcv: it prints `{e}` on failure (the leak above),
returns only a DataFrame (the HTTP status is lost), uses a 20 s timeout and
follows redirects. This file reuses its URL template instead, so the check hits
the same endpoint HELM's real pulls do.

Deliberately NOT written to helm/storage/data/spend_ledger.csv (the dispatch
says no files); whoever records the run should add the one call there by hand
if the ledger is to stay complete.
"""
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from helm.ingest.massive import MASSIVE_AGGS_URL  # noqa: E402
from tools.rolling_watchlist import require_massive_api_key  # noqa: E402

TICKER = "AAPL"
DAY = "2026-11-02"  # a Monday; not a US market holiday
TIMEOUT_S = 15


def main() -> int:
    try:
        key = require_massive_api_key()
    except Exception as e:
        print(f"fail {type(e).__name__}")
        return 1

    try:
        resp = requests.get(
            MASSIVE_AGGS_URL.format(ticker=TICKER, start=DAY, end=DAY),
            params={"adjusted": "false", "apiKey": key},
            timeout=TIMEOUT_S,
            allow_redirects=False,
        )
    except Exception as e:
        print(f"fail {type(e).__name__}")
        return 1

    if resp.status_code != 200:
        print(f"fail {resp.status_code}")
        return 1

    try:
        rows = len(resp.json().get("results") or [])
    except Exception as e:
        print(f"fail {type(e).__name__}")
        return 1

    print(f"ok {resp.status_code} {rows}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
