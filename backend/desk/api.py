"""Local paper research API."""
import asyncio
import json
import os
from pathlib import Path
from time import perf_counter
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, ConfigDict, Field

from .data import get_dataset
from .engine import build_run
from .market import COMPANY, build_market_run
from .market_prices import MarketDataUnavailable, load_market_prices
from .events import eligible_events, load_catalog
from .provider import apply_debate
from .store import RunStore


class AnalyzeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    company_id: str = Field(pattern=r"^(RELIANCE|A\d{2})$")


class ShockRequest(AnalyzeRequest):
    parent_run_id: str = Field(min_length=1, max_length=100)
    headline: str = Field(min_length=1, max_length=240)
    body: str = Field(min_length=1, max_length=20000)
    source_type: Literal["RBI_POLICY", "SOCIAL_POST", "NEWS_RSS", "FILING"]
    scenario: Literal["rate_hike"] | None = None


def create_app(db_path: str | Path | None = None) -> FastAPI:
    app = FastAPI(title="Signal Ledger", version="0.1.0", description="NSE paper research and synthetic test cases.")
    default_db = Path(__file__).resolve().parents[2] / "runtime" / "runs.sqlite3"
    store = RunStore(db_path or os.getenv("DESK_DB_PATH", str(default_db)))
    app.state.store = store
    gate = asyncio.Semaphore(2)

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        # FastAPI's default detail can echo untrusted input; only return locations/messages.
        return JSONResponse(status_code=422, content={"detail": [{"loc": e["loc"], "msg": e["msg"], "type": e["type"]} for e in exc.errors()]})

    @app.middleware("http")
    async def boundaries(request: Request, call_next):
        if request.method == "POST":
            # Bound bytes for chunked as well as Content-Length requests.
            content = bytearray()
            async for chunk in request.stream():
                content.extend(chunk)
                if len(content) > 96000:
                    return JSONResponse(status_code=413, content={"detail": "Request is too large."})
            request._body = bytes(content)
        try:
            response = await call_next(request)
        except Exception:
            return JSONResponse(status_code=500, content={"detail": "Analysis failed. No result was committed."})
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"
        return response

    def load(run_id):
        run = store.get(run_id)
        if run is None:
            raise HTTPException(404, "Run not found.")
        return run

    def check_company(company_id):
        if company_id != COMPANY["id"] and company_id not in {c["id"] for c in get_dataset()["companies"]}:
            raise HTTPException(404, "Company not found in this dataset.")

    async def execute(company_id, shock=None, parent=None):
        check_company(company_id)
        async with gate:
            started = perf_counter()
            builder = build_market_run if company_id == COMPANY["id"] else build_run
            try:
                run = await asyncio.to_thread(builder, company_id, shock, parent)
            except MarketDataUnavailable as error:
                raise HTTPException(503, "NSE data unavailable. Retry or select a synthetic company.") from error
            run = await apply_debate(run)
            run["metrics"]["duration_ms"] = round((perf_counter() - started) * 1000, 2)
            store.save(run)
            return run

    @app.get("/api/health")
    def health():
        return {"status": "ok", "mode": "mixed"}

    @app.get("/api/preview")
    def preview():
        """Read only completed closes without creating a research run."""
        try:
            snapshot = load_market_prices()
        except MarketDataUnavailable as error:
            raise HTTPException(503, "NSE preview unavailable.") from error
        return {"prices": snapshot["prices"][-60:], "url": snapshot["history"]["url"],
                "cache_status": snapshot["cache_status"]}

    @app.get("/api/companies")
    def companies():
        fixtures = [{k: c[k] for k in ("id", "name", "sector")} for c in get_dataset()["companies"]]
        return {"companies": [COMPANY, *fixtures], "mode": "mixed"}

    @app.post("/api/runs")
    async def analyze(payload: AnalyzeRequest):
        return await execute(payload.company_id)

    @app.get("/api/events")
    def events(company_id: str, run_id: str | None = None):
        check_company(company_id)
        if company_id == COMPANY["id"]:
            if not run_id:
                raise HTTPException(422, "Select a saved market run.")
            run = load(run_id)
            if run["company"]["id"] != company_id:
                raise HTTPException(422, "Company mismatch.")
            return {"mode": "market", "events": [
                {"id": e["id"], "headline": e["headline"], "body": e["text"], "source_type": e["source_type"]}
                for e in run["market"]["releases"]
            ]}
        catalog, digest = load_catalog()
        records = eligible_events(catalog, company_id, get_dataset()["as_of_session"])
        return {"mode": catalog.mode, "version": catalog.version, "catalog_sha256": digest,
                "events": [event.model_dump() for event in records]}

    @app.get("/api/runs/{run_id}")
    def get_run(run_id: str):
        return load(run_id)

    @app.post("/api/feed/inject")
    async def inject(payload: ShockRequest):
        parent = load(payload.parent_run_id)
        if parent["company"]["id"] != payload.company_id:
            raise HTTPException(422, "The shock company must match its parent run.")
        return await execute(payload.company_id, payload.model_dump(exclude={"parent_run_id"}), parent)

    @app.get("/api/runs/{run_id}/export")
    def export(run_id: str):
        run = load(run_id)
        return Response(json.dumps(run, ensure_ascii=False, allow_nan=False, indent=2), media_type="application/json", headers={"Content-Disposition": 'attachment; filename="signal-ledger-run.json"'})

    return app


app = create_app()
