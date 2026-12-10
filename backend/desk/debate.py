"""Evidence-bound, deterministic debate for the local fixture schema."""
import re


def _anchor(claim_id):
    return f"[{claim_id}]"


def _reading(claim):
    return f"{claim['text']} {_anchor(claim['id'])}"


def analyze_evidence(company, claims, forecast):
    """Resolve the audited filing, call, price calculation and any verified feed updates."""
    index = {c["id"]: c for c in claims if c["status"] in {"verified", "calculated"}}
    first, balance, call, macro, news, price = [index[f"C{i}"] for i in range(1, 7)]
    events = [c for c in index.values() if c.get("origin") == "feed" and c["status"] == "verified"]
    event = events[-1] if events else None
    price_change = price["calculation"]["result"]
    direction = "rose" if price_change > 0 else "fell" if price_change < 0 else "was flat"
    price_reading = f"The scaled price {direction} over 20 sessions ({price_change:+.2%}) [C6]."
    # Parse only the already-verified fixture filing. A changed schema gets a literal quote.
    amounts = re.search(r"revenue increased from ([\d.]+) to ([\d.]+) synthetic units", first["text"])
    revenue_rising = None
    revenue_reading = _reading(first)
    if amounts:
        previous, recent = map(float, amounts.groups())
        revenue_rising = recent > previous
        revenue_reading = f"The filing reports revenue of {recent:g} synthetic units, compared with {previous:g} previously [C1]."

    refers_to_call = "repeats the earnings call" in news["text"].casefold()
    source_reading = (
        "The news report repeats the earnings call. Both point back to management [C3, C5]."
        if refers_to_call else _reading(news)
    )
    if revenue_rising is None:
        conflict = f"Compare the original filing [C1] with the price move [C6]."
    elif revenue_rising and price_change < 0:
        conflict = "Revenue rose while the price fell. Business growth and the recent price signal point in different directions [C1, C6]."
    elif revenue_rising and price_change > 0:
        conflict = "Revenue and the recent price both rose. Whether those gains will continue is uncertain [C1, C6]."
    else:
        conflict = f"{revenue_reading} {price_reading}"

    event_risk = ""
    if event:
        impact_question = {
            "margin_pressure": "Could rising costs absorb the gains from sales?",
            "funding_pressure": "Could the cost of financing put pressure on earnings?",
        }.get(event.get("impact"), "How might this update affect the earlier business outlook?")
        event_risk = f"{_reading(event)} {impact_question}"

    fundamentals = {
        "id": "fundamentals", "name": "Fundamentals analyst",
        "perspective": "Revenue quality, operating margin and debt",
        "summary": f"{revenue_reading} {_reading(balance)}",
        "claim_ids": ["C1", "C2", "C3"] + ([event["id"]] if event else []),
        "challenge": (f"Can the filing's earlier margin still support the thesis after the update {_anchor(event['id'])}?"
                      if event else "Can one filing establish whether revenue growth will last [C1]?"),
        "reply": (f"{event_risk} The last reported margin [C2] is a historical observation."
                  if event else f"{_reading(call)} That qualification limits how far I would extrapolate the filing."),
    }
    quant = {
        "id": "quant", "name": "Quantitative analyst",
        "perspective": "Price direction, outcome frequency and statistical uncertainty",
        "summary": price_reading, "claim_ids": ["C6", "C1"],
        "challenge": "Does the recent price move settle the fundamental analyst's argument [C1, C6]?",
        "reply": f"{conflict} The model estimates the chance of a positive return. It does not estimate how large the gain or loss could be.",
    }
    skeptic = {
        "id": "skeptic", "name": "Sentiment & macro skeptic",
        "perspective": "Source independence, policy and new evidence",
        "summary": event_risk if event else source_reading,
        "claim_ids": ["C3", "C4", "C5"] + [c["id"] for c in events],
        "challenge": ("How should we weigh the new source against management's earlier outlook [C3]?"
                      if event else "Does the news independently confirm management's outlook [C3, C5]?"),
        "reply": ((f"The verified update {_anchor(event['id'])} adds a primary observation. "
                   "The size of its effect on future returns is unknown.") if event else source_reading),
    }
    material_ids = list(dict.fromkeys(["C1", "C6", "C3", "C5"] + [c["id"] for c in events]))
    verdict = {
        "summary": " ".join(filter(None, [company["name"] + ".", conflict, price_reading, event_risk or source_reading])),
        "claim_ids": material_ids,
        "risks": [
            "The observations and prices come from synthetic fixtures.",
            f"The model was checked at {forecast['validation_count']} earlier forecast dates. Such a small sample gives an uncertain estimate of accuracy.",
            event_risk if event else "One filing and a short price history leave uncertainty about future performance [C1, C6].",
        ],
        "disagreements": [conflict, skeptic["reply"]],
    }
    return [fundamentals, quant, skeptic], verdict
