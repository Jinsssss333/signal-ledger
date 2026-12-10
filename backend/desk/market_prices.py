"""Local educational use of NSE's free, read-only cash market and Bhavcopy MCPs."""

from datetime import date, datetime, time, timedelta, timezone
import json
import math
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock

import httpx


IST = timezone(timedelta(hours=5, minutes=30))
UTC = timezone.utc
SYMBOL = "RELIANCE"
HISTORY_URL = "https://mcp.nseindia.in/bhavcopy/cm/mcp"
QUOTE_URL = "https://mcp.nseindia.in/cmmkt/mcp"
SOURCE = "https://www.nseindia.in/nse-mcp"
CACHE = Path(__file__).resolve().parents[2] / "runtime" / "market" / "reliance-prices.json"
QUOTE_TTL = timedelta(seconds=60)
HISTORY_TTL = timedelta(hours=6)
_lock = Lock()
_errors = (httpx.HTTPError, OSError, ValueError, KeyError, TypeError, IndexError, OverflowError)


class MarketDataUnavailable(RuntimeError):
    """No complete series available from NSE or the local cache."""


def _now():
    return datetime.now(UTC)


def _timestamp(value):
    moment = datetime.fromisoformat(value)
    if moment.tzinfo is None:
        raise ValueError("Missing time zone")
    return moment.astimezone(UTC)


def _price(number):
    if type(number) not in (float, int) or not math.isfinite(number) or number <= 0:
        raise ValueError("Invalid INR price")
    return number


def _check_equity(row):
    if row["symbol"] != SYMBOL or row["series"] != "EQ":
        raise ValueError("Unexpected NSE instrument")


def _connect(client, url):
    response = client.post(url, json={
        "jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2025-03-26", "capabilities": {},
                   "clientInfo": {"name": "SignalLedger", "version": "1"}},
    })
    response.raise_for_status()
    if not response.json()["result"]["protocolVersion"]:
        raise ValueError("NSE omitted the MCP protocol version")
    if "mcp-session-id" in response.headers:
        client.headers["mcp-session-id"] = response.headers["mcp-session-id"]
    client.post(url, json={"jsonrpc": "2.0", "method": "notifications/initialized"}).raise_for_status()


def _call(client, url, request_id, tool, **arguments):
    response = client.post(url, json={
        "jsonrpc": "2.0", "id": request_id, "method": "tools/call",
        "params": {"name": tool, "arguments": arguments},
    })
    response.raise_for_status()
    payload = response.json()
    result = payload["result"]
    if payload["id"] != request_id or not isinstance(result, dict) or result.get("isError"):
        raise ValueError("NSE tool call failed")
    return json.loads(result["content"][0]["text"])


def _client():
    return httpx.Client(timeout=8, headers={"Accept": "application/json, text/event-stream"})


def _fetch_history():
    # NSE pages history backwards in intervals of up to three months.
    rows = []
    end = _now().astimezone(IST).date()
    with _client() as client:
        _connect(client, HISTORY_URL)
        for page in range(8):
            data = _call(client, HISTORY_URL, page + 2, "get_stock_history",
                         symbol=SYMBOL, months=3, endDate=end.isoformat())
            if data["symbol"] != SYMBOL or len(data["data"]) != data["trading_days"]:
                raise ValueError("Incomplete NSE response")
            for record in data["data"]:
                # Bhavcopy can return T+0 settlement rows even for an EQ query.
                if record["symbol"] == SYMBOL and record["series"] == "T0":
                    continue
                _check_equity(record)
                rows.append({"date": record["date"], "close": record["close"]})
            cursor = date.fromisoformat(data["next_end_date"])
            if cursor >= end:
                raise ValueError("NSE history cursor did not advance")
            end = cursor
    return {"rows": sorted(rows, key=lambda row: row["date"]), "fetched_at": _now().isoformat()}


def _history(snapshot, now):
    fetched = _timestamp(snapshot["fetched_at"])
    if fetched > now:
        raise ValueError("Future history retrieval")
    prices = []
    last = None
    for row in snapshot["rows"]:
        day = date.fromisoformat(row["date"])
        if day > fetched.astimezone(IST).date() or (last and day <= last):
            raise ValueError("Invalid NSE trading dates")
        # The Bhavcopy is date-only. Its as-of is the scheduled close, not a tick.
        close = datetime.combine(day, time(15, 30), IST).astimezone(UTC)
        if close <= fetched:
            prices.append({"session": len(prices), "date": day.isoformat(), "close": _price(row["close"])})
            last = day
    if len(prices) < 181:
        raise ValueError("Insufficient completed sessions")
    return prices, {
        "provider": "NSE Bhavcopy", "url": SOURCE, "tool": "get_stock_history",
        "basis": "Unadjusted INR closes. Only EQ observations count. T0 rows and dividend adjustments are excluded.",
        "as_of": datetime.combine(last, time(15, 30), IST).astimezone(UTC).isoformat(),
        "time_basis": "Session date at scheduled 15:30 IST close", "fetched_at": fetched.isoformat(),
    }


def _fetch_quote():
    with _client() as client:
        _connect(client, QUOTE_URL)
        stock = _call(client, QUOTE_URL, 2, "cm_get_stock_quote", symbol=SYMBOL)["stock"]
    _check_equity(stock)
    at = datetime.strptime(stock["latestTimestamp"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=IST)
    return {"price": stock["lastTradedPrice"], "as_of": at.astimezone(UTC).isoformat(),
            "fetched_at": _now().isoformat()}


def _quote(snapshot, now):
    at = _timestamp(snapshot["as_of"])
    fetched = _timestamp(snapshot["fetched_at"])
    if at > fetched or fetched > now:
        raise ValueError("Invalid NSE quote time")
    return {"price": _price(snapshot["price"]), "as_of": at.isoformat(), "fetched_at": fetched.isoformat(),
            "kind": "delayed", "currency": "INR", "provider": "NSE Cash Market",
            "tool": "cm_get_stock_quote", "url": SOURCE}


def _read_cache():
    try:
        data = json.loads(CACHE.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("symbol") == SYMBOL:
            return data
    except (OSError, ValueError):
        pass
    return {}


def _save_cache(data):
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    temp = NamedTemporaryFile(dir=CACHE.parent, delete=False, mode="w", encoding="utf-8")
    try:
        with temp:
            json.dump(data, temp, allow_nan=False)
        os.replace(temp.name, CACHE)
    finally:
        Path(temp.name).unlink(missing_ok=True)


def _history_expired(history, now):
    fetched = _timestamp(history["fetched_at"])
    close = datetime.combine(now.astimezone(IST).date(), time(15, 30), IST)
    return now - fetched >= HISTORY_TTL or fetched < close <= now


def load_market_prices():
    """Return completed daily closes and a separately timestamped snapshot for RELIANCE EQ."""
    with _lock:
        now = _now()
        cache = _read_cache()
        warnings = []
        refreshed = False
        try:
            prices, history = _history(cache["history"], now)
        except _errors:
            history = None
        if not history or _history_expired(history, now):
            try:
                fresh = _fetch_history()
                series, metadata = _history(fresh, _now())
                if history and metadata["as_of"] < history["as_of"]:
                    raise ValueError("NSE returned an older series")
                prices, history = series, metadata
                cache["history"] = fresh
                refreshed = True
            except _errors as exc:
                if not history:
                    raise MarketDataUnavailable("NSE history unavailable. Retry when connected.") from exc
                warnings.append("NSE history refresh failed. Using the last cached closes.")
        try:
            quote = _quote(cache["quote"], now)
        except _errors:
            quote = None
            cache.pop("quote", None)
        if not quote or now - _timestamp(quote["fetched_at"]) >= QUOTE_TTL:
            try:
                fresh = _fetch_quote()
                updated = _quote(fresh, _now())
                if quote and updated["as_of"] < quote["as_of"]:
                    raise ValueError("NSE returned an older quote")
                quote = updated
                cache["quote"] = fresh
                refreshed = True
            except _errors:
                warnings.append("NSE quote refresh failed. Check the displayed price timestamp.")
        if not quote or quote["as_of"] < history["as_of"]:
            quote = {"price": prices[-1]["close"], "currency": "INR", "kind": "eod",
                     **{k: history[k] for k in ("as_of", "fetched_at", "provider", "url", "tool", "time_basis")}}
            warnings.append("Showing the last completed daily close.")
        now = _now()
        local = now.astimezone(IST)
        market_hours = local.weekday() < 5 and time(9, 15) <= local.time() <= time(15, 30)
        max_age = timedelta(minutes=15) if market_hours else timedelta(days=4)
        if now - _timestamp(quote["as_of"]) > max_age:
            warnings.append("The NSE price may be stale. Check its as-of time.")
        if now - _timestamp(history["as_of"]) > timedelta(days=5):
            warnings.append("NSE history ends more than five days ago.")
        status = "stale" if warnings else ("fresh" if refreshed else "cached")
        if refreshed:
            try:
                _save_cache({**cache, "symbol": SYMBOL})
            except (OSError, ValueError):
                warnings.append("Unable to save the local price cache.")
        return {"prices": prices, "quote": quote, "history": history,
                "cache_status": status, "warnings": warnings}
