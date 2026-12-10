# Signal Ledger

A local paper research desk for PromptWaves. The default RELIANCE analysis uses free NSE data and built-in rule-based analysts. It needs internet access for the initial prices, with no API key, brokerage account or paid model. Twelve fictional companies support offline testing.

## Data sources

- [NSE MCP](https://www.nseindia.in/nse-mcp) supplies delayed RELIANCE EQ quotes and completed, unadjusted daily closes in INR. The forecast excludes partial sessions. Check the price timestamp and cache status before using a run. Local runtime records are for educational use. Follow NSE terms when sharing data.
- [Reliance Q2 release, page 2](https://www.ril.com/sites/default/files/2026-10/SE_30102026_MR.pdf#page=2) provides the quarterly EBITDA passage.
- [ETMarkets](https://economictimes.indiatimes.com/markets/stocks/news/rs-1200-crore-bet-ril-promoters-buy-87-lakh-shares-in-november-as-stock-recovers/articleshow/136367893.cms) supplies the attributed headline. The desk labels its own interpretation.
- [RBI policy resolution, paragraph 10](https://www.rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx?prid=64116) supplies the dated shock replay.

The three document excerpts are manually curated in `backend/desk/market_sources.json`. Date-only sources become available at day-end IST. Documents are filtered through the most recent completed close. Child runs reuse the same prices and source catalog. The RBI example replays a previously published release. Only the selected evidence changes during replay.

## Run locally

Requires Python 3.11+ and Node.js 20.9+. In two terminals:

```powershell
cd promptwaves/backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn desk.api:app --host 127.0.0.1 --port 8000
```

```powershell
cd promptwaves/frontend
npm install
npm run dev
```

Use the Local URL printed by Next.js. The frontend proxies `/api/*` to `http://127.0.0.1:8000` by default. Configure `DESK_API_URL` on the frontend server to change that origin. In this workspace, the existing parent installation can resolve frontend dependencies; a standalone copy requires installation.

API documentation: `http://127.0.0.1:8000/docs`. Run records are saved to `promptwaves/runtime/runs.sqlite3`, ignored by Git. Override with the server environment variable `DESK_DB_PATH`. Original runs are never overwritten by shocks; each new run carries a parent ID. JSON export is read from that stored record.

## Architecture

```mermaid
flowchart LR
    UI[Next.js research desk] --> API[FastAPI typed endpoints]
    DATA[NSE prices and dated sources or fixtures] --> E[Evidence and numeric engine]
    API --> E
    E --> P[Empirical probability and portfolio constraints]
    E --> A[Three independent analyst roles]
    A --> D[Cross-examination then judge]
    P --> R[Versioned run]
    D --> R
    R --> DB[(SQLite)]
    DB --> UI
    UI --> S[Feed injection]
    S --> G[Untrusted input checks]
    G --> E
```

The numerical engine owns probabilities and allocations. Models can select existing supported claims and bounded interpretations; they cannot overwrite numeric forecasts, execute tools or introduce arbitrary factual prose. Citation existence and arithmetic checks support inspectability; broader semantic faithfulness still needs independent evaluation on the source documents.

## Free inference

The default deterministic analysis runs directly in Python. An optional locally installed Chat Completions server can run the seven-call debate. Set `DESK_AGENT_MODE=local`, `DESK_LLM_MODEL` to a locally loaded model and `DESK_LLM_BASE_URL=http://127.0.0.1:8080/v1` on the backend. Only numeric loopback addresses are accepted. Hosted endpoints and legacy paid settings fall back to built-in analysis. The app sends no authorization header. Cost telemetry covers API fees.

## API

| Method | Path | Result |
| --- | --- | --- |
| GET | `/api/health` | Service and dataset mode |
| GET | `/api/companies` | RELIANCE and synthetic practice companies |
| GET | `/api/events?company_id=A01` | Synthetic releases. For RELIANCE include &run_id={id} |
| POST | `/api/runs` | Analyze `{ "company_id": "RELIANCE" }` |
| GET | `/api/runs/{id}` | Immutable saved run |
| POST | `/api/feed/inject` | New run linked to a parent |
| GET | `/api/runs/{id}/export` | Exact saved JSON download |

Feed fields: `parent_run_id`, `company_id`, `headline`, `body`, `source_type`; optional `scenario: "rate_hike"`. Supported source labels are `RBI_POLICY`, `SOCIAL_POST`, `NEWS_RSS`, `FILING`. **A supplied source label is not evidence of authenticity.** The rate-hike preset is a hypothetical stress assumption, not a verified macro event or a calibrated probability adjustment.

### Replay a primary-source update

Open Market shock, select the dated RBI release or a synthetic practice release, then choose **Inject and rerun**. Inspect the new passage and compare the prior and updated thesis. Repeating the release adds a duplicate observation. A source label alone carries no trust. The scenario checkbox runs a separate sensitivity calculation.

To test another synthetic evidence packet, set `DESK_EVENT_CATALOG` on the backend to a local JSON file matching this schema. The default fixture works without configuration. The server hashes the catalog and stores primary provenance with each accepted passage.

```json
{"mode":"synthetic","version":"demo-1","events":[{"id":"cost-A01","scope":"A01","headline":"Synthetic cost bulletin","body":"Fixture input costs increased.","source_type":"FILING","origin":"Synthetic filing archive","available_session":299,"impact":"margin_pressure"}]}
```

## Evaluation and tests

```powershell
cd promptwaves/backend
python -m unittest discover -s tests -v
python -m desk.evaluate --output-dir ../outputs
```

The domain computes its own synthetic walk-forward outcomes and Brier score. Report exact target, horizon, training observations and held-out count alongside the score. A score on generated data cannot establish market forecasting skill. The RELIANCE run computes its own walk-forward scores and compares capped equity plus cash against a fully invested RELIANCE position. The portfolio replay marks holdings at each session close, fills on the next close, charges 10 basis points per side, and reports per-session Sharpe and drawdown against an equal-weight benchmark. Its initial equity budget is 80%. A 5% drawdown halves target exposure.

```powershell
cd promptwaves/frontend
npm run build
```

Export a run using the interface or `/api/runs/{id}/export`. Do not rename synthetic exports as competition outputs. See `../docs/promptwaves/ACCEPTANCE.md` for release blockers and recorded checks.

## Limitations and next gates

- The published probability uses the smoothed historical gain frequency. Momentum and a past-window selector are challengers. The validation export includes scores, reliability bins and the number of distinct dates. The synthetic comparison informed model choice and supplies no independent estimate of official performance.
- Keyword/encoding checks do not establish universal injection detection. Actual boundaries are restricted data flow, model output schemas and deterministic calculations.
- Market Shock matches the exact headline and body against a server-held primary release for the company and cutoff. A match updates the cited thesis. Copies share a single primary source. Unrecognised items remain unverified. Probabilities and holdings use price history.
- Local endpoints have concurrency and payload bounds but no public authentication/rate limiting. Keep the backend on loopback. Add access control, rate limits and durable storage before public deployment.
- No deployed application, official submission, video or leaderboard result is claimed.

## AI usage and educational disclosure

Developed with OpenAI Codex, including parallel coding/review agents. Gemini's supplied competitor summary informed planning but was treated as unverified reference material. Declare the actual runtime provider/model when configured; default mode has no runtime LLM.

For educational and paper-trading research only. No investment advice, real trades or promised returns. Synthetic and past performance do not guarantee future outcomes. Portfolio limits are allocation controls, not guarantees against losses or drawdowns.
