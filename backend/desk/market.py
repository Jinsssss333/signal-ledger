"""Paper research from an immutable NSE snapshot and dated public records."""
from copy import deepcopy
from datetime import datetime, timezone
from uuid import uuid4

from .data import digest
from .engine import add_return, verify_claims
from .events import process_feed
from .forecasting import forecast
from .market_prices import load_market_prices
from .market_sources import load_sources
from .portfolio import allocate

COMPANY = {"id": "RELIANCE", "name": "Reliance Industries", "sector": "Diversified"}


def snapshot():
    market = deepcopy(load_market_prices())
    prices = market.pop("prices")
    closes = [datetime.fromisoformat(row["date"] + "T15:30:00+05:30") for row in prices]
    cutoff = closes[-1]
    market["sources_as_of"] = cutoff.isoformat()
    market["releases"] = []
    evidence = []
    for role, record in load_sources(cutoff).items():
        if not record:
            continue
        published = datetime.fromisoformat(record["published_at"])
        if published > cutoff:
            continue
        record = dict(record, available_session=next(i for i, close in enumerate(closes) if close >= published))
        if role == "event":
            record.update(event_id=record["id"], headline=record.get("headline") or record["title"],
                          provenance=record["provider"], scope=record.get("scope", "ALL"),
                          impact=record.get("impact", "funding_pressure"))
            market["releases"].append(record)
        else:
            evidence.append(dict(record, role=role))
    return prices, market, evidence


def review(evidence, claims, prediction):
    documents = {e["id"]: e for e in evidence}
    by_role = {documents[c["evidence_ids"][0]].get("role"): c for c in claims}
    filing, news = by_role.get("filing"), by_role.get("news")
    change = next(c for c in claims if c["status"] == "calculated")
    update = next((c for c in claims if c.get("origin") == "feed"), None)
    gain = change["calculation"]["result"]
    frequency = prediction["probability"]
    direction = "rose" if gain > 0 else "fell" if gain < 0 else "was flat"
    recent = f"RELIANCE {direction} over 20 sessions ({gain:+.2%}) [{change['id']}]."
    agents = [
        {"id": "fundamentals", "name": "Fundamentals", "perspective": "Issuer disclosures",
         "summary": filing["text"] if filing else "No eligible filing at this close.",
         "claim_ids": [filing["id"]] if filing else [],
         "challenge": "Does reported operating performance predict the next month?",
         "reply": "A quarterly result covers an earlier period. Its effect depends on what investors expected."},
        {"id": "quant", "name": "Quantitative", "perspective": "Completed trading sessions",
         "summary": recent, "claim_ids": [change["id"]],
         "challenge": "Should the latest move determine the forecast?",
         "reply": f"The estimate uses {prediction['sample_count']} completed windows. Overlap limits how much independent evidence they provide."},
        {"id": "skeptic", "name": "News skeptic", "perspective": "Headline and source quality",
         "summary": f"Reported headline — {news['text']}" if news else "No eligible news at this close.",
         "claim_ids": [news["id"]] if news else [],
         "challenge": "Does coverage independently confirm future earnings?",
         "reply": "The headline records what the publisher reported. Repeated coverage adds no independent financial evidence."},
    ]
    summary = f"{recent} The smoothed historical chance of a gain over the next 20 sessions is {frequency:.1%}."
    risks = ["A single stock concentrates company risk.", "Price returns exclude dividends. Corporate actions can distort raw closes."]
    if filing:
        summary += f" The issuer reported {filing['text']} [{filing['id']}]."
    if update:
        summary += f" Policy update [{update['id']}] — {update['text']} Higher borrowing costs could pressure refinancing."
        risks.insert(0, "The effect of higher rates depends on debt maturities and the mix of fixed and floating rates.")
        agents[0]["claim_ids"].append(update["id"])
        agents[0]["reply"] += " Review refinancing exposure against the newly cited policy decision."
    return agents, {"summary": summary, "risks": risks,
                    "claim_ids": [c["id"] for c in claims if c != news],
                    "disagreements": ["Recent price direction and quarterly operating results cover different periods.",
                                      "The news analyst gives the headline no numerical weight. The forecast uses completed closes."]}


def build_market_run(company_id, shock=None, parent=None):
    if company_id != COMPANY["id"] or (parent and parent["company"]["id"] != company_id):
        raise ValueError("Unknown market company")
    if parent:
        prices, market = deepcopy(parent["prices"]), deepcopy(parent["market"])
        evidence = [deepcopy(e) for e in parent["evidence"] if e.get("role")]
    else:
        prices, market, evidence = snapshot()
    cutoff = len(prices) - 1
    fingerprint = digest([prices, market["quote"], market["history"], evidence, market["releases"]])
    if parent and fingerprint != parent["dataset_hash"]:
        raise ValueError("Market snapshot changed")
    claims = [{"id": f"C{i}", "text": e["text"], "evidence_ids": [e["id"]], "status": "verified"}
              for i, e in enumerate(evidence, 1)]
    add_return(company_id, prices, evidence, claims, market["history"])
    items, updates = process_feed(shock, parent["security"]["items"] if parent else [], company_id,
                                  cutoff, releases=market["releases"])
    for event in updates:
        evidence.append(event)
        claims.append({"id": f"C{len(claims)+1}", "origin": "feed", "text": event["text"],
                       "event_id": event["event_id"], "evidence_ids": [event["id"]], "status": "verified"})
    verify_claims(claims, evidence, cutoff)
    prediction = forecast(prices)
    prediction.update(target="Positive close-to-close return over the next 20 NSE sessions",
                      status="Overlapping training windows. Limited validation history.",
                      as_of_date=prices[-1]["date"])
    agents, verdict = review(evidence, claims, prediction)
    scenario = any(item["status"] == "scenario_only" for item in items)
    portfolio = allocate([{**COMPANY, "prices": prices}], rate_scenario=scenario)
    portfolio["backtest"]["assumptions"].update(mode="market", sharpe_units="per trading session, unannualized",
                                              benchmark="100% RELIANCE with the same execution lag and costs")
    portfolio["limitations"] = "Single stock plus cash. Fractional next-close fills. Market moves can exceed target limits."
    return {"id": uuid4().hex, "created_at": datetime.now(timezone.utc).isoformat(),
            "parent_run_id": parent["id"] if parent else None, "mode": "market", "agent_mode": "offline",
            "company": COMPANY, "prices": prices, "market": market, "dataset_hash": fingerprint,
            "forecast": prediction, "claims": claims, "evidence": evidence, "agents": agents, "verdict": verdict,
            "portfolio": portfolio, "security": {"items": items, "status": items[-1]["status"] if items else "no_feed_items"},
            "metrics": {"duration_ms": 0, "provider_calls": 0, "tokens": 0, "estimated_cost_usd": 0},
            "disclaimer": "Educational paper research only. No investment advice. NSE quotes may be delayed. Historical results cannot guarantee future returns."}
