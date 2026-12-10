"""Reproduce measured fixture scores and labelled exports; never official results."""
import argparse
import json
from pathlib import Path
from statistics import mean

from .data import get_dataset
from .engine import build_run
from .forecasting import reliability_bins


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    dataset = get_dataset()
    runs = [build_run(company["id"]) for company in dataset["companies"]]
    records = [{"company_id": run["company"]["id"], **run["forecast"]} for run in runs]
    observations = [v for record in records for v in record["validation"]]
    model_scores = {
        key: mean((v[key] - v["outcome"]) ** 2 for v in observations)
        for key in ("probability", "baseline_probability", "momentum_probability", "challenger_probability")
    } if observations else {}
    prefix = {"mode": "synthetic", "dataset_hash": dataset["hash"], "disclaimer": runs[0]["disclaimer"]}
    args.output_dir.mkdir(parents=True, exist_ok=True)
    exports = {
        "synthetic_forecasts.json": {**prefix, "forecasts": records},
        "synthetic_portfolio.json": {**prefix, "portfolio": runs[0]["portfolio"]},
        "synthetic_run.json": runs[0],
        "synthetic_validation.json": {
            **prefix,
            "brier": model_scores,
            "observations": len(observations),
            "distinct_forecast_dates": len({v["origin_session"] for v in observations}),
            "reliability": reliability_bins(observations),
            "target": records[0]["target"],
            "limitations": "Companies share dates and simulated shocks. The number of independent periods is small.",
        },
    }
    for name, content in exports.items():
        (args.output_dir / name).write_text(json.dumps(content, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    print(json.dumps({"mode": "synthetic", "companies": len(records), "files": list(exports),
                      "validation_observations": sum(r["validation_count"] for r in records),
                      "notice": "Correlated synthetic outcomes; not official evaluation."}))


if __name__ == "__main__":
    main()
