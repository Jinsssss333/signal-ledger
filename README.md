# Signal Ledger

Signal Ledger is an auditable paper research desk for the PromptWaves **Signal in the noise** challenge. It connects each claim to a source and records how the research changes when a judge adds information to the feed. The default RELIANCE workflow uses free NSE data and built-in rule-based analysts. Initial price retrieval requires internet access. The workflow runs without an API key, a brokerage account, or a paid model. Twelve fictional companies support offline testing.

## What the desk does

| Screen | What to inspect |
| --- | --- |
| Home (`/`) | Read the project overview and preview 60 completed RELIANCE closes. The preview reads market data without creating a research run. |
| Overview (`/dashboard`) | Check the quote timestamp, cache status, forecast cutoff, and 20-session gain probability. Open evidence links to review the original passages. |
| Debate | Compare the fundamentals, quantitative, and skeptical readings. Follow claim references through the challenges, replies, and judge synthesis. |
| Paper portfolio | See capped position sizes, cash, simulated trading costs, drawdown, and hypothetical stress losses. |
| Market shock | Add a feed item and compare the resulting thesis and citations with the parent run. |
| Run details | Inspect historical validation, Brier scores, reliability bins, source fingerprints, and latency. Export the saved run as JSON. |

## Three-minute demo

Start on the home page with the RELIANCE chart loaded. Allow 15 seconds for transitions.

| Time | Screen | Action and talking point |
| --- | --- | --- |
| 0:00–0:15 | Home | Point to the dated close. Open **Dashboard** to investigate the stock. |
| 0:15–0:45 | Overview | Contrast the delayed quote with the last completed close. Explain that the percentage estimates the chance of a gain over 20 sessions. Open the Reliance filing citation and show the page number. |
| 0:45–1:05 | Debate | Show how the three rule-based analysts challenge the filing, price trend and news. Follow one claim ID. |
| 1:05–2:05 | Market shock | Select **RBI decision** and **Inject and rerun**. Show the policy citation and revised conclusion. Repeat with **Rumour** and **Prompt injection**. Compare the verification results. The price history stays fixed across the replay. |
| 2:05–2:30 | Paper portfolio | Show cash, the position cap, drawdown and the comparison with holding RELIANCE. Explain that all trades are simulated. |
| 2:30–2:45 | Run details | Show the validation sample size and API cost. Choose **Export run** to save the evidence and decision history. |

## Data sources

- [NSE MCP](https://www.nseindia.in/nse-mcp) supplies delayed RELIANCE EQ quotes and completed, unadjusted daily closes in INR. The forecast excludes partial sessions. Check the price timestamp and cache status before using a run. Local runtime records are for educational use. Follow NSE terms when sharing data.
- [Reliance Q2 release, page 2](https://www.ril.com/sites/default/files/2026-10/SE_30102026_MR.pdf#page=2) provides the quarterly EBITDA passage.
- [ETMarkets](https://economictimes.indiatimes.com/markets/stocks/news/rs-1200-crore-bet-ril-promoters-buy-87-lakh-shares-in-november-as-stock-recovers/articleshow/136367893.cms) supplies the attributed headline. The desk labels its own interpretation.
- [RBI policy resolution, paragraph 10](https://www.rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx?prid=64116) supplies the dated shock replay.

The three document excerpts are manually curated in `backend/desk/market_sources.json`. Date-only sources become available at day-end IST. Documents are filtered through the most recent completed close. Child runs reuse the same prices and source catalog. The RBI example replays a previously published release. Only the selected evidence changes during replay.

## Run locally

Requires Python 3.11+ and Node.js 20.9+. In two terminals:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn desk.api:app --host 127.0.0.1 --port 8000
```

```powershell
cd frontend
npm install
npm run dev
```

Run each block from the repository root in a separate terminal. Open [the home page](http://127.0.0.1:3001/) and select **Open dashboard**. The frontend proxies `/api/*` to `http://127.0.0.1:8000` by default. If you use a different backend port, set `DESK_API_URL` in the frontend terminal before starting Next.js.

See the [local API documentation](http://127.0.0.1:8000/docs). Run records are stored in `runtime/runs.sqlite3`, which Git ignores. Set `DESK_DB_PATH` to use another location. Each shock saves a child run with a parent ID. The JSON export downloads the stored record.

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
| GET | `/api/preview` | Up to 60 completed RELIANCE closes, the source URL, and cache status |
| GET | `/api/companies` | RELIANCE and synthetic practice companies |
| GET | `/api/events?company_id=A01` | Synthetic releases. For RELIANCE include &run_id={id} |
| POST | `/api/runs` | Analyze `{ "company_id": "RELIANCE" }` |
| GET | `/api/runs/{id}` | Immutable saved run |
| POST | `/api/feed/inject` | New run linked to a parent |
| GET | `/api/runs/{id}/export` | Exact saved JSON download |

Feed fields: `parent_run_id`, `company_id`, `headline`, `body`, `source_type`; optional `scenario: "rate_hike"`. Supported source labels are `RBI_POLICY`, `SOCIAL_POST`, `NEWS_RSS`, `FILING`. **A supplied source label is not evidence of authenticity.** The rate-hike preset is a hypothetical stress assumption, not a verified macro event or a calibrated probability adjustment.

### Replay a primary-source update

1. Run RELIANCE and open **Market shock**. Select the dated RBI release and choose **Inject and rerun**.
2. Check the corroboration result, the new citation, and the thesis comparison. The 20-session forecast still uses the same completed prices.
3. Replay the same release to see duplicate handling. Try the rumour and instruction presets to see how the desk records unsupported or quarantined items.
4. Export the child run. Use its parent ID, cutoff, source links, and hashes to trace the decision. The optional rate scenario adds a separate hypothetical portfolio stress calculation.

To test another synthetic evidence packet, set `DESK_EVENT_CATALOG` on the backend to a local JSON file matching this schema. The default fixture works without configuration. The server hashes the catalog and stores primary provenance with each accepted passage.

```json
{"mode":"synthetic","version":"demo-1","events":[{"id":"cost-A01","scope":"A01","headline":"Synthetic cost bulletin","body":"Fixture input costs increased.","source_type":"FILING","origin":"Synthetic filing archive","available_session":299,"impact":"margin_pressure"}]}
```

## Evaluation and tests

```powershell
cd backend
python -m unittest discover -s tests -v
python -m desk.evaluate --output-dir ../outputs
```

The domain computes its own synthetic walk-forward outcomes and Brier score. Report exact target, horizon, training observations and held-out count alongside the score. A score on generated data cannot establish market forecasting skill. The RELIANCE run computes its own walk-forward scores and compares capped equity plus cash against a fully invested RELIANCE position. The portfolio replay marks holdings at each session close, fills on the next close, charges 10 basis points per side, and reports per-session Sharpe and drawdown against an equal-weight benchmark. Its initial equity budget is 80%. A 5% drawdown halves target exposure.

```powershell
cd frontend
npm run build
```

Export a run using the interface or `/api/runs/{id}/export`. The JSON records whether it used market data or synthetic fixtures.

## Limitations and next gates

- The published probability uses the smoothed historical gain frequency. Momentum and a past-window selector are challengers. The validation export includes scores, reliability bins and the number of distinct dates. The synthetic comparison informed model choice and supplies no independent estimate of official performance.
- Keyword/encoding checks do not establish universal injection detection. Actual boundaries are restricted data flow, model output schemas and deterministic calculations.
- Market Shock matches the exact headline and body against a server-held primary release for the company and cutoff. A match updates the cited thesis. Copies share a single primary source. Unrecognised items remain unverified. Probabilities and holdings use price history.
- Local endpoints have concurrency and payload bounds but no public authentication/rate limiting. Keep the backend on loopback. Add access control, rate limits and durable storage before public deployment.
- No deployed application, official submission, video or leaderboard result is claimed.

## AI usage and educational disclosure

Developed with OpenAI Codex, including parallel coding/review agents. Gemini's supplied competitor summary informed planning but was treated as unverified reference material. Declare the actual runtime provider/model when configured; default mode has no runtime LLM.

For educational and paper-trading research only. No investment advice, real trades or promised returns. Synthetic and past performance do not guarantee future outcomes. Portfolio limits are allocation controls, not guarantees against losses or drawdowns.
