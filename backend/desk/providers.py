"""Optional network providers. Discovery items never enter the evidence set."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import json
import os
from threading import Lock
import httpx

ROOT = Path(__file__).resolve().parents[2] / "runtime" / "market"
IST = timezone(timedelta(hours=5, minutes=30))
RSS = {"RBI press releases": "https://www.rbi.org.in/pressreleases_rss.xml",
       "RBI notifications": "https://rbi.org.in/notifications_rss.xml"}
_lock = Lock()


def adjusted(symbol):
    import yfinance as yf
    ticker = "^NSEI" if symbol == "NIFTY50" else symbol + ".NS"
    frame = yf.Ticker(ticker).history(period="2y", interval="1d", auto_adjust=True, timeout=8)
    rows = [{"date": stamp.date().isoformat(),
             **{k.lower(): float(row[k]) for k in ("Open", "High", "Low", "Close", "Volume")}}
            for stamp, row in frame.dropna(subset=["Open","High","Low","Close","Volume"]).iterrows()]
    if len(rows) < 181:
        raise ValueError("Incomplete adjusted series")
    return {"rows": rows, "provider": "Yahoo Finance", "tool": "yfinance",
            "url": f"https://finance.yahoo.com/quote/{ticker}/history/",
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "basis": "Adjusted daily OHLC and reported volume. Historical adjustments may be revised."}


def mcp_quote(symbol):
    from nsepython import nse_mcp_cm_get_stock_quote, nse_mcp_cm_get_index_quote
    index = symbol == "NIFTY50"
    response = nse_mcp_cm_get_index_quote("NIFTY 50") if index else nse_mcp_cm_get_stock_quote(symbol)
    row = response.get("index" if index else "stock", response)
    if index:
        if row.get("indexName", row.get("symbol")) != "NIFTY 50":
            raise ValueError("Wrong index")
    elif row["symbol"] != symbol or row["series"] != "EQ":
        raise ValueError("Wrong instrument")
    stamp = datetime.strptime(row["latestTimestamp"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=IST)
    return {"as_of": stamp.astimezone(timezone.utc).isoformat(),
            "price": row.get("lastTradedPrice", row.get("lastPrice")),
            "fetched_at": datetime.now(timezone.utc).isoformat()}


def announcements(symbol):
    from nse import NSE
    today = datetime.now(IST).date()
    with NSE(download_folder=ROOT) as client:
        rows = client.announcements(index="equities", symbol=symbol,
                                    from_date=today-timedelta(days=60), to_date=today)
    return [{"title": str(r.get("desc") or r.get("attchmntText"))[:220],
             "date": str(r.get("an_dt",""))[:32]} for r in rows if r.get("symbol")==symbol][:5]


def rss(url):
    import feedparser
    r = httpx.get(url, timeout=6, follow_redirects=True)
    r.raise_for_status()
    parsed = feedparser.parse(r.content)
    if not parsed.entries:
        raise ValueError("Empty RSS response")
    return [{"title": e.get("title","")[:220], "date": e.get("published","")[:45]}
            for e in parsed.entries[:5]]


def cached(source, fetch):
    with _lock:
        path = ROOT / (source.replace(" ", "-")+".json")
        now = datetime.now(timezone.utc)
        old = None
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
            age = now - datetime.fromisoformat(record["fetched_at"])
            if age >= timedelta(0) and isinstance(record["items"], list):
                old = record
                if age < timedelta(minutes=15):
                    return dict(old,status="cached")
        except (OSError, ValueError, TypeError, KeyError):
            pass
        if os.getenv("DESK_CACHE_ONLY") == "1":
            return dict(old,status="stale") if old else dict(source=source,status="unavailable",items=[])
        try:
            ROOT.mkdir(exist_ok=True,parents=True)
            result = dict(source=source,items=fetch(),fetched_at=now.isoformat())
            temp = path.with_suffix(".tmp")
            temp.write_text(json.dumps(result), encoding="utf-8")
            temp.replace(path)
            return dict(result,status="fresh")
        except Exception:
            return dict(old,status="stale") if old else dict(source=source,status="unavailable",items=[])


def releases(symbol):
    return [cached("NSE "+symbol,lambda: announcements(symbol)),
            *(cached(name,lambda url=url: rss(url)) for name,url in RSS.items())]
