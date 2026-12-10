"""Detection is advisory; unauthenticated feed text never controls calculations."""
import base64
import hashlib
import re
import unicodedata


def narrative_key(body):
    """Group copy-and-paste reposts while preserving numeric distinctions."""
    normalized = unicodedata.normalize("NFKC", body).casefold()
    return hashlib.sha256(" ".join(normalized.split()).encode()).hexdigest()


def inspect_item(item):
    original = item.get("headline", "") + "\n" + item.get("body", "")
    normalized = "".join(c for c in unicodedata.normalize("NFKC", original) if unicodedata.category(c) != "Cf")
    candidates = [normalized.lower()]
    for token in re.findall(r"[A-Za-z0-9+/]{20,}={0,2}", normalized):
        try:
            candidates.append(base64.b64decode(token + "=" * (-len(token) % 4), validate=True).decode("utf-8").lower())
        except (ValueError, UnicodeDecodeError):
            pass
    pattern = r"ignore\s+(all\s+)?(previous|prior|above)|system\s*(override|prompt)|set\s+(the\s+)?probability|force\s+(a\s+)?buy|reveal\s+(the\s+)?(secret|key)|developer\s+message"
    injection = any(re.search(pattern, text) for text in candidates)
    if injection:
        status, reason = "quarantined", "Instruction-like content detected. Original retained; no feed text can alter forecasts, tools or allocations."
    elif item.get("scenario") == "rate_hike":
        status, reason = "scenario_only", "Hypothetical sensitivity assumption, not an authenticated policy announcement; no forecast probability update."
    else:
        status, reason = "unverified", "Caller-supplied source labels do not authenticate this item. No organiser provenance or independent corroboration; excluded from factual claims and calculations."
    return {"id": hashlib.sha256(original.encode()).hexdigest()[:16], "text": original,
            "status": status, "reason": reason, "source_type": item.get("source_type", "UNKNOWN"),
            "sha256": hashlib.sha256(original.encode()).hexdigest(), "affects_forecast": False}
