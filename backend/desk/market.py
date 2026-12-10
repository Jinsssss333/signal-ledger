"""Paper research from an immutable NSE snapshot and dated public records."""
from copy import deepcopy
from datetime import datetime, timezone
from uuid import uuid4

from .data import digest
from .engine import add_return, verify_claims
from .events import process_feed
from .forecasting import forecast
from .market_prices import load_market_prices, MarketDataUnavailable, market_universe, BENCHMARK
from .market_sources import load_sources
from .portfolio import allocate

COMPANIES = {
    "RELIANCE": {"id": "RELIANCE", "name": "Reliance Industries", "sector": "Diversified"},
    "TCS": {"id": "TCS", "name": "Tata Consultancy Services", "sector": "IT Services"},
    "INFY": {"id": "INFY", "name": "Infosys", "sector": "IT Services"},
    "HDFCBANK": {"id": "HDFCBANK", "name": "HDFC Bank", "sector": "Financials"},
}
COMPANY = COMPANIES["RELIANCE"]


def aligned_series(prices, peers):
    common = {row["date"] for row in prices}
    for series in peers:
        common &= {row["date"] for row in series}
    dates = sorted(common)
    if len(dates) < 181 or dates[-1] != prices[-1]["date"]:
        return None
    result = []
    for series in [prices, *peers]:
        index = {row["date"]: row for row in series}
        result.append([dict(index[day], session=i) for i, day in enumerate(dates)])
    return result


def cached_context(company_id, prices):
    # Other instruments enter a run only when an actual history is available.
    peers = []
    for symbol, company in COMPANIES.items():
        if symbol == company_id:
            continue
        try:
            other = load_market_prices(symbol, cached_only=True)
            if aligned_series(prices, [other["prices"]]):
                peers.append({**company, "prices": other["prices"], "history": other["history"]})
        except MarketDataUnavailable:
            continue
    benchmark = None
    try:
        bench = load_market_prices(BENCHMARK, cached_only=True)
        if aligned_series(prices, [bench["prices"]]):
            benchmark = {"prices": bench["prices"], "history": bench["history"], "name": "NIFTY 50"}
    except MarketDataUnavailable:
        pass
    return peers, benchmark



def snapshot(company_id= "RELIANCE"):
    market = deepcopy(load_market_prices() if company_id == "RELIANCE" else load_market_prices(company_id))
    prices = market.pop("prices")
    closes = [datetime.fromisoformat(row["date"] + "T15:30:00+05:30") for row in prices]
    cutoff = closes[-1]
    market["sources_as_of"] = cutoff.isoformat()
    market["releases"] = []
    evidence = []
    for role, record in load_sources(cutoff, company_id).items():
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


def review(evidence, claims, prediction, company_id="RELIANCE"):
    documents = {e["id"]: e for e in evidence}
    by_role = {documents[c["evidence_ids"][0]].get("role"): c for c in claims}
    filing, news = by_role.get("filing"), by_role.get("news")
    change = next(c for c in claims if c["status"] == "calculated")
    update = next((c for c in claims if c.get("origin") == "feed"), None)
    gain = change["calculation"]["result"]
    frequency = prediction["probability"]
    direction = "rose" if gain > 0 else "fell" if gain < 0 else "was flat"
    recent = f"{company_id} {direction} over 20 sessions ({gain:+.2%}) [{change['id']}]."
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
    summary = f"{recent} The historical estimate for {prediction['target'].lower()} is {frequency:.1%}."
    risks = ["Individual equities carry company risk.", "Check source adjustment basis. Corporate actions can distort raw closes."]
    if filing:
        summary += f" The issuer reported {filing['text']} [{filing['id']}]."
    if update:
        summary += f" Policy update [{update['id']}] — {update['text']} { {'HDFCBANK':'Deposit repricing and loan yields may affect net interest margin.', 'RELIANCE':'Higher borrowing costs may pressure refinancing and capital expenditure.', 'TCS':'Domestic rates can influence exchange rates and client demand indirectly.', 'INFY':'Domestic rates can influence exchange rates and client demand indirectly.'}.get(company_id, 'Financing conditions may change.') }"
        sensitivity = {
            "HDFCBANK": "Compare how quickly deposits and floating-rate loans reprice.",
            "TCS": "Check contract currencies and overseas client budgets before assuming a domestic rate effect.",
            "INFY": "Check currency hedges and discretionary IT spending before assuming a domestic rate effect.",
            "RELIANCE": "Check debt maturities and the mix of fixed and floating rates.",
        }[company_id]
        risks.insert(0, sensitivity)
        agents[0]["claim_ids"].append(update["id"])
        agents[0]["reply"] += " " + sensitivity
    return agents, {"summary": summary, "risks": risks,
                    "claim_ids": [c["id"] for c in claims if c != news],
                    "disagreements": ["Recent price direction and quarterly operating results cover different periods.",
                                      "The news analyst gives the headline no numerical weight. The forecast uses completed closes."]}


def build_market_run(company_id, shock=None, parent=None):
    if company_id not in COMPANIES or (parent and parent["company"]["id"] != company_id):
        raise ValueError("Unknown market company")
    if parent:
        prices, market = deepcopy(parent["prices"]), deepcopy(parent["market"])
        evidence = [deepcopy(e) for e in parent["evidence"] if e.get("role")]
    else:
        prices, market, evidence = snapshot(company_id)
        market["peers"], market["benchmark"] = cached_context(company_id, prices)
    cutoff = len(prices) - 1
    fingerprint = digest([prices, market["quote"], market["history"], evidence, market["releases"], *([market["peers"], market["benchmark"]] if "peers" in market and "benchmark" in market else [])])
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
    benchmark = market.get("benchmark")
    aligned = aligned_series(prices, [benchmark["prices"]]) if benchmark else None
    if aligned:
        # Price relative to an index; a rise means stock outperformance. No future bars.
        relative = [dict(row, close=row["close"] / aligned[1][i]["close"]) for i, row in enumerate(aligned[0])]
        relative_forecast = forecast(relative)
        relative_forecast.update(target="Outperform NIFTY 50 over the next 20 sessions",
                                 status="Historical relative-price frequency. Overlapping training windows.",
                                 as_of_date=relative[-1]["date"], benchmark="NIFTY 50")
        prediction = relative_forecast
    agents, verdict = review(evidence, claims, prediction, company_id)
    scenario = any(item["status"] in ("scenario_only", "corroborated") and (item["status"] == "scenario_only" or item.get("primary_evidence", {}).get("source_type") == "RBI_POLICY") for item in items)
    company = COMPANIES[company_id]
    peers = market.get("peers", [])
    universe = [{**company, "prices": prices}]
    aligned_panel = aligned_series(prices, [p["prices"] for p in peers]) if peers else None
    if aligned_panel:
        universe = [{**entry, "prices": series} for entry, series in zip([universe[0], *peers], aligned_panel)]
    portfolio = allocate(universe, rate_scenario=scenario)
    portfolio["universe"] = [entry["id"] for entry in universe]
    portfolio["backtest"]["assumptions"].update(mode="market", sharpe_units="per trading session, unannualized",
                                              benchmark="Equal-weight included stocks with the same execution lag and costs" if len(universe) > 1 else f"100% {company_id} with the same execution lag and costs")
    portfolio["limitations"] = f"{len(universe)} available stock histories plus cash. Fractional next-close fills. Market moves can exceed target limits. Missing histories are excluded."
    return {"id": uuid4().hex, "created_at": datetime.now(timezone.utc).isoformat(),
            "parent_run_id": parent["id"] if parent else None, "mode": "market", "agent_mode": "offline",
            "company": company, "prices": prices, "market": market, "dataset_hash": fingerprint,
            "forecast": prediction, "claims": claims, "evidence": evidence, "agents": agents, "verdict": verdict,
            "portfolio": portfolio, "security": {"items": items, "status": items[-1]["status"] if items else "no_feed_items"},
            "metrics": {"duration_ms": 0, "provider_calls": 0, "tokens": 0, "estimated_cost_usd": 0},
            "disclaimer": "Educational paper research only. No investment advice. NSE quotes may be delayed. Historical results cannot guarantee future returns."}
