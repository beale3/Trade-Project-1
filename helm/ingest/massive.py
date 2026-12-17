"""
Massive OHLCV point-in-time adapter (ADR-0001 sec-4, Lane A). The ONLY
place under helm/ a provider SDK/host may appear (leg T boundary) --
tools/rolling_watchlist.py's own api.massive.com calls are the pre-existing
shared-library exception the ADR grandfathers, not a second sanctioned site.

Reuses tools.rolling_watchlist.require_massive_api_key (key resolution, not a
provider-host call) rather than re-deriving key handling -- the STRICT reader,
because every path in this file pulls real data and cannot proceed keyless; the
soft-skip _resolve_massive_api_key is for the scanner's optional lookups. The
HTTP call to api.massive.com lives here, parameterized by an explicit
[start_date, end_date] historical window -- the scanner's own _massive_aggs
only supports "N days back from today," which doesn't fit a point-in-time
historical backtest pull (D-TRADE-037/038).

D-TRADE-039: requests RAW (unadjusted) prices for Leg A/B specifically --
adjusted historical prices can be retroactively restated by a later
corporate action on this reverse-split-prone microcap cohort (AIQ's
D-TRADE-038 audit finding). Deliberately diverges from
tools/rolling_watchlist.py's own adjusted=true live-scan call, which stays
adjusted (AIQ's own finding: the distinction doesn't matter there) -- do
not "fix" this file to match that one.
"""
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.rolling_watchlist import require_massive_api_key

MASSIVE_AGGS_URL = "https://api.massive.com/v2/aggs/ticker/{ticker}/range/1/day/{start}/{end}"
MASSIVE_INTRADAY_URL = "https://api.massive.com/v2/aggs/ticker/{ticker}/range/5/minute/{start}/{end}"


def fetch_daily_ohlcv(ticker: str, start_date: date, end_date: date, api_key: str) -> pd.DataFrame:
    """
    One ticker, one call: daily OHLCV bars over [start_date, end_date]
    (inclusive), point-in-time -- every row's date is <= end_date by
    construction (NN-1). Returns an empty DataFrame on any failure or
    zero-row response rather than raising, matching the scanner's own
    graceful-skip convention (a missing ticker is a data fact, not a
    crash) -- shaped identically to tools.rolling_watchlist.load_daily's
    output (DatetimeIndex, Open/High/Low/Close/Volume).
    """
    try:
        resp = requests.get(
            MASSIVE_AGGS_URL.format(ticker=ticker, start=start_date.isoformat(), end=end_date.isoformat()),
            params={"adjusted": "false", "sort": "asc", "limit": 50000, "apiKey": api_key},
            timeout=20,
        )
        resp.raise_for_status()
        results = resp.json().get("results", [])
    except Exception as e:
        # Class name only: a requests error message carries the URL, and Massive takes
        # the key in its query string (CCL-032 finding; leaked a revoked key 2026-08-31).
        print(f"  [Massive daily pull failed for {ticker}: {type(e).__name__}]")
        return pd.DataFrame()

    if not results:
        return pd.DataFrame()

    df = pd.DataFrame(results)
    df["date"] = (pd.to_datetime(df["t"], unit="ms", utc=True)
                  .dt.tz_convert("America/New_York").dt.tz_localize(None))
    df = df.set_index("date").sort_index()
    df = df.rename(columns={"o": "Open", "h": "High", "l": "Low", "c": "Close", "v": "Volume"})
    return df[["Open", "High", "Low", "Close", "Volume"]]


def fetch_intraday_ohlcv(ticker: str, event_date: date, api_key: str) -> pd.DataFrame:
    """
    One ticker, one specific historical trading day, one call: 5-minute bars
    (D-TRADE-041/AI/ML data contract: matches load_intraday's own default
    interval, ADR-0001 coordination log 2026-08-31) for event_date only, raw
    prices (D-TRADE-039, same as the daily adapter). Same graceful-empty-on-
    failure convention as fetch_daily_ohlcv.
    """
    try:
        resp = requests.get(
            MASSIVE_INTRADAY_URL.format(ticker=ticker, start=event_date.isoformat(), end=event_date.isoformat()),
            params={"adjusted": "false", "sort": "asc", "limit": 50000, "apiKey": api_key},
            timeout=20,
        )
        resp.raise_for_status()
        results = resp.json().get("results", [])
    except Exception as e:
        # Class name only, same reason as fetch_daily_ohlcv.
        print(f"  [Massive intraday pull failed for {ticker} {event_date}: {type(e).__name__}]")
        return pd.DataFrame()

    if not results:
        return pd.DataFrame()

    df = pd.DataFrame(results)
    df["date"] = (pd.to_datetime(df["t"], unit="ms", utc=True)
                  .dt.tz_convert("America/New_York").dt.tz_localize(None))
    df = df.set_index("date").sort_index()
    # Ledger item 35 (CCD-agreed rule): since 2026-12-06 Massive also returns the overnight
    # session (21:00-04:00). Keep only 04:00 to before 20:00 on every date -- the pre-12/6
    # extended session -- compared on New York local time AFTER conversion, so DST can't
    # shift the window. Applied here, where bars enter, before anything else reads them.
    df = df[(df.index.hour >= 4) & (df.index.hour < 20)]
    df = df.rename(columns={"o": "Open", "h": "High", "l": "Low", "c": "Close", "v": "Volume"})
    return df[["Open", "High", "Low", "Close", "Volume"]]


def fetch_sampled_intraday(sample: pd.DataFrame) -> dict:
    """
    sample: a DataFrame with (ticker, date) columns -- one call per row
    (D-TRADE-041's approved, bounded shape). Returns
    {"data": {(ticker,date_str): DataFrame}, "calls": [...]}, same
    checkable-calls-list convention as fetch_universe_daily.
    """
    # Strict: this path pulls real data, so a missing key is a hard stop, not a
    # skip. require_massive_api_key raises with a message that names the variable
    # and never carries a value (ledger item 20).
    api_key = require_massive_api_key()

    data = {}
    calls = []
    for _, row in sample.iterrows():
        ticker, event_date = row["ticker"], row["date"].date()
        df = fetch_intraday_ohlcv(ticker, event_date, api_key)
        calls.append({"ticker": f"{ticker}@{event_date}", "rows": len(df), "ok": not df.empty})
        if not df.empty:
            data[(ticker, event_date.isoformat())] = df
    return {"data": data, "calls": calls}


def fetch_universe_daily(tickers: list[str], start_date: date, end_date: date) -> dict:
    """
    One call per ticker (D-TRADE-038's approved, bounded shape -- no
    per-ticker pagination beyond the single range call). Returns
    {"data": {ticker: DataFrame}, "calls": [{"ticker", "rows", "ok"}]} --
    the calls list is the checkable artifact for exactly how many real
    provider calls this run made (protocol 16), independent of the
    spend_ledger file helm.storage writes from it.
    """
    # Strict: this path pulls real data, so a missing key is a hard stop, not a
    # skip. require_massive_api_key raises with a message that names the variable
    # and never carries a value (ledger item 20).
    api_key = require_massive_api_key()

    data = {}
    calls = []
    for ticker in tickers:
        df = fetch_daily_ohlcv(ticker, start_date, end_date, api_key)
        calls.append({"ticker": ticker, "rows": len(df), "ok": not df.empty})
        if not df.empty:
            data[ticker] = df
    return {"data": data, "calls": calls}
