"""Load genuine market snapshots and produce submission-ready research JSON."""
import argparse
import json
import os
from pathlib import Path
from .market_prices import market_universe, BENCHMARK
from .market import COMPANIES, build_market_run

ROOT = Path(__file__).resolve().parents[2]


def prepare(cached_only=False):
    if cached_only:
        os.environ["DESK_CACHE_ONLY"] = "1"
    universe = market_universe(cached_only=cached_only)
    availability = []
    for symbol,result in universe.items():
        data=result["data"]
        item={"symbol":symbol,"available":bool(data),"error":result["error"]}
        if data:
            item.update(sessions=len(data["prices"]), as_of=data["prices"][-1]["date"],
                        provider=data["history"]["provider"], basis=data["history"]["basis"],
                        cache_status=data["cache_status"],warnings=data["warnings"])
        availability.append(item)
        print(f"{symbol}: {item.get('sessions', 0)} completed sessions; {item.get('as_of', 'unavailable')}", flush=True)
    # Outputs share the same loaded snapshot and never cause another refresh.
    prior=os.environ.get("DESK_CACHE_ONLY")
    os.environ["DESK_CACHE_ONLY"]="1"
    try:
        runs=[build_market_run(symbol) for symbol in COMPANIES if universe[symbol]["data"]]
    finally:
        if prior is None:
            os.environ.pop("DESK_CACHE_ONLY",None)
        else:
            os.environ["DESK_CACHE_ONLY"]=prior
    output=ROOT/"outputs"
    output.mkdir(exist_ok=True)
    records=[{"company":r["company"],"run_id":r["id"],"dataset_hash":r["dataset_hash"],
              "cutoff":r["prices"][-1]["date"],"forecast":r["forecast"],
              "disclaimer":r["disclaimer"]} for r in runs]
    payloads={
        "market_availability.json":{"mode":"market","instruments":availability},
        "market_forecasts.json":{"mode":"market","forecasts":records},
        "market_portfolios.json":{"mode":"market","portfolios":[{"company":r["company"],"run_id":r["id"],"portfolio":r["portfolio"],"disclaimer":r["disclaimer"]} for r in runs]},
        "market_runs.json":{"mode":"market","runs":runs},
    }
    for name,payload in payloads.items():
        (output/name).write_text(json.dumps(payload,indent=2,ensure_ascii=False,allow_nan=False),encoding="utf-8")
    print(f"Prepared {len(runs)} real research runs. Exports: {output}",flush=True)
    return bool(runs)


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--cached-only",action="store_true")
    args=parser.parse_args()
    raise SystemExit(0 if prepare(args.cached_only) else 1)
