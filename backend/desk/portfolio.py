"""Long-only target policy shared by the current allocation and paper replay."""
from copy import deepcopy
from functools import lru_cache
from math import fsum, isfinite

from .backtest import DRAWDOWN_TRIGGER, FIRST_SIGNAL, replay
from .forecasting import probability_at, volatility

POSITION_CAP = 0.10
SECTOR_CAP = 0.25
EQUITY_BUDGET = 0.80


def target_weights(companies, as_of, drawdown):
    scores = []
    for company in companies:
        prices = company["prices"]
        probability = probability_at(prices, as_of)
        if probability > 0.5:
            # Volatility is calculated only on the price history visible at as_of.
            trailing = prices[as_of - 20:as_of + 1]
            scores.append((company, (probability - 0.5) / max(volatility(trailing), 0.005)))
    sector_used, weights = {}, {}
    total = fsum(score for _, score in scores)
    scale = 0.5 if drawdown >= DRAWDOWN_TRIGGER else 1.0
    for company, score in sorted(scores, key=lambda pair: (-pair[1], pair[0]["id"])):
        sector = company["sector"]
        nominal = min(POSITION_CAP, EQUITY_BUDGET * score / total,
                      max(0, SECTOR_CAP - sector_used.get(sector, 0)))
        if nominal > 0:
            sector_used[sector] = sector_used.get(sector, 0) + nominal
            weights[company["id"]] = nominal * scale
    return weights


def freeze_panel(companies):
    """Key the replay cache by all pricing, sector and universe inputs."""
    if not companies:
        raise ValueError("A nonempty universe is required")
    count = len(companies[0]["prices"])
    if count <= FIRST_SIGNAL:
        raise ValueError("Insufficient synthetic history for paper replay")
    panel = []
    identifiers = set()
    for company in companies:
        rows = company["prices"]
        if company["id"] in identifiers:
            raise ValueError("Duplicate portfolio company")
        identifiers.add(company["id"])
        if len(rows) != count or any(row["session"] != i for i, row in enumerate(rows)):
            raise ValueError("Replay requires aligned synthetic sessions starting at zero")
        closes = tuple(row["close"] for row in rows)
        if any(not isfinite(close) or close <= 0 for close in closes):
            raise ValueError("Invalid synthetic close")
        panel.append((company["id"], company["sector"], closes))
    return tuple(sorted(panel))


@lru_cache(maxsize=4)
def replay_frozen(panel):
    companies = [{"id": name, "sector": sector, "prices": [
        {"session": session, "close": close} for session, close in enumerate(closes)
    ]} for name, sector, closes in panel]
    return replay(companies, target_weights)


def allocate(companies, rate_scenario=False):
    history = deepcopy(replay_frozen(freeze_panel(companies)))
    as_of = len(companies[0]["prices"]) - 1
    current_drawdown = history["current_drawdown"]
    weights = target_weights(companies, as_of, current_drawdown)
    sectors_by_id = {company["id"]: company["sector"] for company in companies}
    positions = [{"company_id": name, "sector": sectors_by_id[name], "weight": weight}
                 for name, weight in weights.items()]
    sectors = {}
    for position in positions:
        sector = position["sector"]
        sectors[sector] = sectors.get(sector, 0) + position["weight"]
    equity = fsum(weights.values())
    stress = [
        {"name": "Broad decline", "assumption": "All equity prices fall 15% and cash is unchanged.",
         "loss": equity * 0.15},
        {"name": "Largest sector decline", "assumption": "The largest sector exposure loses 25%. Other exposures are unchanged.",
         "loss": max(sectors.values(), default=0) * 0.25}
    ]
    if rate_scenario:
        loss = fsum(p["weight"] * (0.10 if p["sector"] == "Financials" else 0.04) for p in positions)
        stress.append({"name": "Hypothetical rate sensitivity",
                       "assumption": "For a hypothetical +50 bps shock, assume Financials fall 10%, other equities 4%, cash unchanged. Price sensitivities are illustrative.",
                       "loss": loss})
    reduced = current_drawdown >= DRAWDOWN_TRIGGER
    return {"positions": positions, "cash_weight": 1 - equity, "max_position": POSITION_CAP,
            "max_sector": SECTOR_CAP, "stress_tests": stress, "sharpe": history["strategy"]["sharpe"],
            "drawdown": history["strategy"]["max_drawdown"], "backtest": history,
            "risk": {"current_drawdown": current_drawdown, "threshold": DRAWDOWN_TRIGGER,
                     "equity_budget": EQUITY_BUDGET * (0.5 if reduced else 1), "reduced": reduced},
            "method": "As-of target for next close. Size positive gain probabilities above 0.5 by trailing volatility, cap positions and sectors, and hold residual cash. At 5% drawdown halve target equity weights.",
            "limitations": "Historical replay uses synthetic prices and fractional next-close fills. Caps apply to rebalance targets. Prices can move before execution and drawdown can exceed the threshold.",
            "sector_exposure": sectors}
