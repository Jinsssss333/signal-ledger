# Run outputs

Run `python -m desk.warmup` from `backend/` to refresh genuine market data and export `market_availability.json`, `market_forecasts.json`, `market_portfolios.json` and `market_runs.json`. Add `--cached-only` to export already retrieved real histories without network access. Missing price histories are shown as unavailable. Generated test fixtures are never submission outputs. No forecast number is hardcoded.
