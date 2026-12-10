"""Seeded fictional fixtures. No external prices, issuers, dates or market facts."""
from copy import deepcopy
from functools import lru_cache
import hashlib
import json
import math
import random


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def passage(document_id, number, text, source_type, session):
    return {"id": f"{document_id}:p{number}", "document_id": document_id,
            "passage": f"Passage {number}", "text": text, "source_type": source_type,
            "available_session": session, "sha256": hashlib.sha256(text.encode()).hexdigest()}


@lru_cache(maxsize=1)
def _dataset():
    rng = random.Random(20261210)
    common = [rng.gauss(0.0002, 0.006) for _ in range(300)]
    companies = []
    sectors = ["Technology", "Industrials", "Consumer", "Financials"]
    for index in range(12):
        identifier = f"A{index + 1:02}"
        sector = sectors[index % 4]
        price = 100.0
        prices = [{"session": 0, "close": price}]
        for session in range(1, 300):
            drift = 0.00025 * math.sin(index + session / 39) + (index - 5) * 0.00004
            change = common[session] + rng.gauss(drift, 0.009 + index * 0.0003)
            price = max(1, price * (1 + change))
            prices.append({"session": session, "close": round(price, 6)})
        revenue_prior = 80 + index * 7
        revenue = round(revenue_prior * (1.03 + (index % 6) * 0.025), 2)
        margin = 11 + index % 5 * 2
        debt_ratio = round(0.3 + (index % 4) * 0.25, 2)
        filing = f"{identifier}-filing"
        evidence = [
            passage(filing, 1, f"Fictional filing: revenue increased from {revenue_prior:.2f} to {revenue:.2f} synthetic units across the two reported periods.", "FILING", 280),
            passage(filing, 2, f"Fictional filing: operating margin is {margin}% and debt-to-equity is {debt_ratio:.2f}.", "FILING", 280),
            passage(f"{identifier}-call", 1, "Fictional earnings call: management expects demand to remain uneven and identifies input costs as a risk.", "TRANSCRIPT", 282),
            passage("macro-fixture", 1, "Fictional macro release: policy conditions are unchanged in this fixture; no real RBI announcement is represented.", "MACRO", 285),
            passage(f"{identifier}-news", 1, "Fictional news report: management's demand outlook is mixed; this report repeats the earnings call and is not independent corroboration.", "NEWS", 286),
        ]
        companies.append({"id": identifier, "name": f"Company {identifier}", "sector": sector,
                          "prices": prices, "evidence": evidence, "margin": margin, "debt_ratio": debt_ratio})
    data = {"mode": "synthetic", "version": "synthetic-v1", "as_of_session": 299,
            "companies": companies, "official_dataset_available": False,
            "notice": "Entirely fictional fixtures for software testing; no competition performance is implied."}
    data["hash"] = digest(data)
    return data


def get_dataset():
    """Return isolated copies so callers cannot mutate the shared frozen fixture."""
    return deepcopy(_dataset())
