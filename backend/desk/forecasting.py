"""Past-only probability estimates for a provisional 20-session positive-return event."""
from statistics import mean, stdev

HORIZON = 20
LOOKBACK = 20
FIRST_SELECTION_ORIGIN = 60
FIRST_TEST_ORIGIN = 160


def momentum_bin(prices, session):
    change = prices[session]["close"] / prices[session - LOOKBACK]["close"] - 1
    return -1 if change < -0.02 else (1 if change > 0.02 else 0)


def estimate(prices, as_of):
    """Training label endpoints strictly precede the prediction session."""
    rows = []
    for origin in range(LOOKBACK, as_of - HORIZON):
        outcome = int(prices[origin + HORIZON]["close"] > prices[origin]["close"])
        rows.append((momentum_bin(prices, origin), outcome, origin, origin + HORIZON))
    prior = (sum(row[1] for row in rows) + 1) / (len(rows) + 2)
    current_bin = momentum_bin(prices, as_of)
    selected = [row for row in rows if row[0] == current_bin]
    probability = (sum(row[1] for row in selected) + 4 * prior) / (len(selected) + 4)
    return probability, prior, selected, rows


def prediction_at(prices, as_of):
    if not LOOKBACK <= as_of < len(prices):
        raise ValueError("A forecast needs 20 prior sessions and a valid cutoff")
    momentum_error = prior_error = 0.0
    selection_count = 0
    for origin in range(FIRST_SELECTION_ORIGIN, as_of - HORIZON, HORIZON):
        candidate, prior, _, _ = estimate(prices, origin)
        actual = int(prices[origin + HORIZON]["close"] > prices[origin]["close"])
        momentum_error += (candidate - actual) ** 2
        prior_error += (prior - actual) ** 2
        selection_count += 1
    use_momentum = selection_count >= 4 and momentum_error < prior_error
    momentum, prior, matches, rows = estimate(prices, as_of)
    return {
        "probability": prior,
        "model": "historical_prior",
        "challenger_probability": momentum if use_momentum else prior,
        "challenger_model": "momentum_frequency" if use_momentum else "historical_prior",
        "momentum_probability": momentum,
        "prior_probability": prior,
        "selection_count": selection_count,
        "sample_count": len(rows),
        "momentum_sample_count": len(matches),
        "training_count": len(rows),
        "max_training_label_session": rows[-1][3] if rows else None,
    }


def probability_at(prices, as_of):
    return prediction_at(prices, as_of)["probability"]


def reliability_bins(rows):
    """Observed frequencies in fixed probability bins. Never fit using these outcomes."""
    bins = []
    for index in range(5):
        selected = [row for row in rows if min(4, int(row["probability"] * 5)) == index]
        if selected:
            bins.append({
                "lower": index / 5, "upper": (index + 1) / 5, "count": len(selected),
                "mean_probability": mean(row["probability"] for row in selected),
                "event_rate": mean(row["outcome"] for row in selected),
            })
    return bins


def forecast(prices):
    as_of = len(prices) - 1
    current = prediction_at(prices, as_of)
    validation = []
    for origin in range(FIRST_TEST_ORIGIN, len(prices) - HORIZON, HORIZON):
        predicted = prediction_at(prices, origin)
        validation.append({
            "origin_session": origin, "outcome_session": origin + HORIZON,
            "outcome": int(prices[origin + HORIZON]["close"] > prices[origin]["close"]),
            "probability": predicted["probability"], "model": predicted["model"],
            "baseline_probability": predicted["prior_probability"],
            "challenger_probability": predicted["challenger_probability"],
            "momentum_probability": predicted["momentum_probability"],
            "max_training_label_session": predicted["max_training_label_session"],
        })

    def brier(key):
        return mean((row[key] - row["outcome"]) ** 2 for row in validation) if validation else None

    return {
        **current,
        "target": "Positive close-to-close return over the next 20 synthetic sessions",
        "horizon": HORIZON,
        "method": "Count earlier completed 20-session windows with gains. Add one gain and one loss to smooth the estimate. Momentum and a past-window selector run separately for comparison.",
        "brier": brier("probability"), "baseline_brier": brier("baseline_probability"),
        "momentum_brier": brier("momentum_probability"),
        "challenger_brier": brier("challenger_probability"),
        "validation_count": len(validation), "reliability": reliability_bins(validation),
        "status": "Synthetic evaluation with few independent dates. Training labels overlap.",
        "as_of_session": as_of, "validation": validation,
        "model_version": "historical-prior-v2", "probability_source": "computed", "calibrated": False,
    }


def volatility(prices):
    changes = [prices[i]["close"] / prices[i - 1]["close"] - 1 for i in range(len(prices) - 20, len(prices))]
    return stdev(changes)
