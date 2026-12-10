"""Curated, offline Reliance citations independent of the price refresh.

To update market_sources.json, verify the passage at the publisher, record its
locator and publication time, and hash the exact UTF-8 excerpt and downloaded
document separately. HTML hashes identify the reviewed response and can vary
between requests. Use 23:59:59 IST when only a publication date is available.
The policy item is held out for the feed and must never enter baseline claims.
"""
from datetime import datetime, time, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import urlsplit


_MANIFEST = Path(__file__).with_name("market_sources.json")
_IST = timezone(timedelta(hours=5, minutes=30))
_SOURCES = {
    "filing": ("FILING", "official", "www.ril.com"),
    "news": ("NEWS", "secondary", "economictimes.indiatimes.com"),
    "event": ("RBI_POLICY", "official", "www.rbi.org.in"),
}


def load_sources(as_of: datetime, symbol="RELIANCE") -> dict:
    """Return one isolated passage per role, or None before its release."""
    if as_of.utcoffset() is None:
        raise ValueError("Source cutoff must include a time zone")
    manifest = json.loads(_MANIFEST.read_text(encoding="utf-8"))
    result = dict.fromkeys(_SOURCES)
    for role, (source_type, tier, host) in _SOURCES.items():
        record = manifest.get("companies", {}).get(symbol, {}).get(role) if symbol != "RELIANCE" and role != "event" else manifest[role]
        if record is None:
            continue
        if role == "filing" and symbol != "RELIANCE":
            host = {"TCS": "www.tcs.com", "INFY": "www.sec.gov", "HDFCBANK": "www.hdfc.bank.in"}[symbol]
        published = datetime.fromisoformat(record["published_at"])
        if published.utcoffset() is None or record["precision"] not in {"date", "second"}:
            raise ValueError(f"Invalid publication timestamp for {role}")
        if record["precision"] == "date" and published.astimezone(_IST).time() != time(23, 59, 59):
            raise ValueError(f"Date-only {role} must use the end of the day in India")
        if published > as_of:
            continue

        url = urlsplit(record["url"])
        if url.scheme != "https" or url.netloc != host:
            raise ValueError(f"Unexpected publisher URL for {role}")
        if sha256(record["text"].encode("utf-8")).hexdigest() != record["sha256"]:
            raise ValueError(f"Passage hash mismatch for {role}")
        if ("document_sha256" in record and not re.fullmatch(r"[a-f0-9]{64}", record["document_sha256"])) or ("document_sha256" not in record and not record.get("verification")):
            raise ValueError(f"Invalid document hash for {role}")

        record.update(id=f"{record['document_id']}:p1", source_type=source_type,
                      trust_tier=tier, mode="curated_replay", provenance=record["provider"])
        if role == "event":
            record.update(event_id=record["document_id"], headline=record["title"])
        result[role] = record
    return result
