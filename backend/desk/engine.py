"""Auditable first workflow. Offline agents are deterministic, not simulated LLMs."""
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import math
import re
import time
import uuid

from .data import get_dataset, passage
from .forecasting import forecast
from .portfolio import allocate
from .events import process_feed
from .debate import analyze_evidence


def verify_claims(claims, evidence, cutoff):
    indexed = {item["id"]: item for item in evidence}
    for claim in claims:
        if not claim["evidence_ids"]:
            raise ValueError("Unsourced claim")
        for identifier in claim["evidence_ids"]:
            item = indexed.get(identifier)
            if item is None or item["available_session"] > cutoff:
                raise ValueError("Missing or future evidence")
            if hashlib.sha256(item["text"].encode()).hexdigest() != item["sha256"]:
                raise ValueError("Evidence hash mismatch")
        if claim["status"] == "verified" and not any(claim["text"] == indexed[e]["text"] for e in claim["evidence_ids"]):
            raise ValueError("Extractive claim does not match cited passage")
        if claim["status"] == "calculated":
            calculation = claim.get("calculation", {})
            if calculation.get("operation") != "close_ratio_minus_one" or len(claim["evidence_ids"]) != 2:
                raise ValueError("Unsupported calculation")
            source_rows = []
            for identifier in claim["evidence_ids"]:
                original = indexed[identifier]
                match = re.fullmatch(r"Synthetic price row: session (\d+), close ([0-9.]+) scaled units\.", original["text"])
                if original.get("date"):
                    match = re.fullmatch(r"[A-Z][A-Z0-9]* session (\d+), close ([0-9.]+) INR on " + re.escape(original["date"]), original["text"])
                if original["source_type"] != "PRICE" or match is None:
                    raise ValueError("Calculation source is not a price row")
                source_rows.append((int(match[1]), float(match[2])))
            (first_session, first_close), (last_session, last_close) = source_rows
            if last_session - first_session != 20 or first_close <= 0:
                raise ValueError("Invalid return horizon or price")
            expected = last_close / first_close - 1
            expected_text = f"Computed 20-session return: ({last_close:.6f} / {first_close:.6f} - 1) × 100 = {expected * 100:.2f}%."
            if calculation.get("inputs") != [last_close, first_close] or not math.isclose(calculation.get("result", float("nan")), expected, rel_tol=1e-12, abs_tol=1e-12) or claim["text"] != expected_text:
                raise ValueError("Calculation does not match original source values")


def add_return(company_id, prices, evidence, claims, history=None):
    first, last = prices[-21], prices[-1]
    for row in (first, last):
        if history:
            text = f"{company_id} session {row['session']}, close {row['close']} INR on {row['date']}"
            record = passage(f"{company_id}-prices", row["session"], text, "PRICE", row["session"])
            record.update(date=row["date"], provider=history["provider"], url=history["url"], passage=row["date"])
            evidence.append(record)
            continue
        evidence.append(passage(f"{company_id}-prices", row["session"], f"Synthetic price row: session {row['session']}, close {row['close']:.6f} scaled units.", "PRICE", row["session"]))
    change = last["close"] / first["close"] - 1
    calculation = f"Computed 20-session return: ({last['close']:.6f} / {first['close']:.6f} - 1) × 100 = {change * 100:.2f}%."
    claims.append({"id": f"C{len(claims) + 1}", "text": calculation, "evidence_ids": [evidence[-2]["id"], evidence[-1]["id"]], "status": "calculated",
                   "calculation": {"operation": "close_ratio_minus_one", "inputs": [last["close"], first["close"]], "result": change}})


def build_run(company_id="A01", shock=None, parent=None):
    started = time.perf_counter()
    data = get_dataset()
    company = next((c for c in data["companies"] if c["id"] == company_id), None)
    if company is None:
        raise ValueError("Unknown company")
    if parent and parent["company"]["id"] != company_id:
        raise ValueError("Parent company mismatch")
    prices = company["prices"]
    prediction = forecast(prices)
    evidence = deepcopy(company["evidence"])
    claims = [{"id": f"C{index + 1}", "text": item["text"], "evidence_ids": [item["id"]], "status": "verified"} for index, item in enumerate(evidence)]
    add_return(company_id, prices, evidence, claims)
    previous_items = parent["security"]["items"] if parent else []
    security_items, confirmed = process_feed(shock, previous_items, company_id, data["as_of_session"])
    for event in confirmed:
        evidence.append(event)
        claims.append({
            "id": f"C{len(claims) + 1}", "origin": "feed",
            "event_id": event["event_id"], "impact": event["impact"],
            "text": event["text"], "evidence_ids": [event["id"]], "status": "verified",
        })
    verify_claims(claims, evidence, data["as_of_session"])
    scenario = any(item["status"] == "scenario_only" for item in security_items)
    portfolio = allocate(data["companies"], rate_scenario=scenario)
    agents, verdict = analyze_evidence(company, claims, prediction)
    return {"id": uuid.uuid4().hex, "created_at": datetime.now(timezone.utc).isoformat(), "mode": "synthetic", "agent_mode": "offline",
            "dataset_hash": data["hash"], "company": {key: company[key] for key in ("id", "name", "sector")}, "prices": prices,
            "forecast": prediction, "claims": claims, "evidence": evidence, "agents": agents, "verdict": verdict,
            "portfolio": portfolio, "security": {"status": security_items[-1]["status"] if security_items else "no_feed_items", "items": security_items},
            "metrics": {"duration_ms": round((time.perf_counter() - started) * 1000, 2), "provider_calls": 0, "tokens": 0, "estimated_cost_usd": 0},
            "disclaimer": "Synthetic software demonstration. Educational research and paper trading only; not investment advice. No real market facts or competition performance are represented. Simulated outcomes do not guarantee future returns.",
            "parent_run_id": parent["id"] if parent else None}
