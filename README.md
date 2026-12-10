# Signal Ledger

Signal Ledger is an auditable paper research desk for the PromptWaves **Signal in the noise** challenge. It connects each claim to a source and records how the research changes when a judge adds information to the feed. The default RELIANCE workflow uses free NSE data and built-in rule-based analysts. Initial price retrieval requires internet access. The workflow runs without an API key, a brokerage account, or a paid model. Production research uses only the four real NSE stocks; synthetic fixtures are restricted to automated tests.

## What the desk does

| Screen | What to inspect |
| --- | --- |
| Home (`/`) | Read the project overview and preview 60 completed RELIANCE closes. The preview reads market data without creating a research run. |
| Forecast (`/dashboard`) | Check the quote timestamp, cache status, forecast cutoff, and 20-session target and probability. Open evidence links to review the original passages. |
| Analysts | Compare the fundamentals, quantitative, and skeptical readings. Follow claim references through the challenges, replies, and judge synthesis. |
| Paper portfolio | See capped position sizes, cash, simulated trading costs, drawdown, and hypothetical stress losses. |
| Shock test | Add a feed item and compare the resulting thesis and citations with the parent run. |
| Audit | Inspect historical validation, Brier scores, reliability bins, source fingerprints, and latency. Export the saved run as JSON. |

## 2:55 demo recording plan

Preflight: refresh the four real stock histories and NIFTY 50. Verify a genuine dated snapshot and reviewed filing for the chosen stock. Confirm the RBI replay is available, and pre-open the official citation. Use the last available real cache if the network fails. If the index is missing, explain the absolute-return target. Do not substitute generated prices. Show only available instruments. Use a fresh baseline run.

| Time | Screen and action | What to explain |
| --- | --- | --- |
| 0:00-0:12 | Home, choose a stock and open research | Retail investors face tips, rumours and unsourced claims. Signal Ledger connects each research decision to evidence. |
| 0:12-0:35 | Forecast, market chart, quote timestamp, Commit forecast | Explain 20-session probability and target; if NIFTY is aligned show the common-date return comparison. The commitment freezes the estimate and input fingerprint before future outcomes. |
| 0:35-0:55 | Evidence, open a company filing citation | Point to the quoted passage, publisher, date and source link. |
| 0:55-1:15 | Analysts, choose a challenge/rebuttal and conclusion | Fundamentals, quantitative and skeptical perspectives; explain the actual configured debate mode. |
| 1:15-1:45 | Shock test, Replay RBI +50 bp | Show accepted official evidence, revised thesis and cash/risk before versus after. Frozen price forecast stays unchanged without a validated event-adjustment model. |
| 1:45-2:12 | Rumour then Prompt injection, Inject and rerun for each | Show the rejection status and unchanged forecast. Mark the hostile inputs as fictional tests. |
| 2:12-2:34 | Paper portfolio | Show allocation weights, cash, caps, historical drawdown and stress loss. Paper trades only. |
| 2:34-2:48 | Audit | Show walk-forward Brier, held-out window count and run record. Historical validation is not the future contest score. Export the saved research. |
| 2:48-2:55 | Closing | Every claim traceable; every forecast committed; unverified inputs quarantined. Educational research only. |

## Data sources

Choose RELIANCE, TCS, INFY or HDFCBANK. NIFTY 50 is a comparison index. The dashboard refreshes the universe before running research. Runs use at least 181 common completed sessions with a matching end date for relative forecasts. Without an aligned index, the target changes to an absolute gain. The paper portfolio excludes unavailable instruments. Each saved run freezes its own inputs. The watchlist shows the latest separate snapshot.

- [Yahoo Finance](https://finance.yahoo.com/) via yfinance requests two years of adjusted OHLCV for RELIANCE.NS, TCS.NS, INFY.NS, HDFCBANK.NS and ^NSEI. Exchange closes and direct Yahoo chart requests provide fallback coverage. Check the basis in the chart tooltip. Adjusted data may be revised.
- [NSE announcements](https://www.nseindia.com/companies-listing/corporate-filings-announcements) via nse, [RBI press releases](https://www.rbi.org.in/pressreleases_rss.xml) and [notifications](https://rbi.org.in/notifications_rss.xml) via feedparser are discovery feeds in Audit only. Disk caches refresh on request after 15 minutes for releases, 60 seconds for quotes via nsepython or direct MCP, and one day or the next scheduled close for history.
- [TCS Q2 FY27](https://www.tcs.com/content/dam/tcs/investor-relations/financial-statements/2026-27/q2/IND%20AS/Press%20Release%20-%20INR.pdf#page=1) — Highlights of the quarter ended September 30, 2026.
- [INFY Q2 FY27](https://www.sec.gov/Archives/edgar/data/1067491/000106749126000042/exv99w02.htm) — Exhibit 99.2, opening guidance headline.
- [HDFCBANK Q2 FY27](https://www.hdfc.bank.in/content/dam/hdfcbankpws/in/en/pdf/about-us/financial-results/2026-2027/quarter-2/q2fy27-earnings-presentation.pdf#page=2) — Page 2, key performance metrics.

- [NSE MCP](https://www.nseindia.in/nse-mcp) supplies delayed equity quotes and completed, unadjusted daily closes in INR. The forecast excludes partial sessions. Check the price timestamp and cache status before using a run. Local runtime records are for educational use. Follow NSE terms when sharing data.
- [Reliance Q2 release, page 2](https://www.ril.com/sites/default/files/2026-10/SE_30102026_MR.pdf#page=2) provides the quarterly EBITDA passage.
- [ETMarkets](https://economictimes.indiatimes.com/markets/stocks/news/rs-1200-crore-bet-ril-promoters-buy-87-lakh-shares-in-november-as-stock-recovers/articleshow/136367893.cms) supplies the attributed headline. The desk labels its own interpretation.
- [RBI policy resolution, paragraph 10](https://www.rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx?prid=64116) supplies the dated shock replay.

The curated document excerpts are manually curated in `backend/desk/market_sources.json`. Date-only sources become available at day-end IST. Documents are filtered through the most recent completed close. Child runs reuse the same prices and source catalog. The RBI example replays a previously published release. Only the selected evidence changes during replay.

## Run locally

From the repository root, install dependencies if needed (Python and Node.js are already required). Then:

```powershell
python start_local.py
```

The launcher refreshes real market histories, writes market-only forecast/portfolio exports in `outputs/` and starts both servers. To use only the existing genuine market cache (no external requests), run `python start_local.py --cached-only`. Open http://127.0.0.1:3002/dashboard. Keep the terminal open. Ctrl+C stops it. Pass `--backend-port` and `--frontend-port` if ports conflict. `--check` performs an HTTP smoke test and stops both servers.

### Manual setup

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
    DATA[NSE prices and dated sources] --> E[Evidence and numeric engine]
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
| GET | `/api/market/watchlist?refresh=true` | Refresh available stocks and index |
| GET | `/api/market/releases?symbol=TCS` | Discovery feeds and availability |
| GET | `/api/runs` | Recent saved research |
| GET | `/api/preview` | Up to 60 completed RELIANCE closes, the source URL, and cache status |
| GET | `/api/companies` | Four real NSE stocks |
| GET | `/api/events?company_id=RELIANCE&run_id={id}` | Reviewed releases available at run cutoff |
| POST | `/api/runs` | Analyze `{ "company_id": "RELIANCE" }` |
| GET | `/api/runs/{id}` | Immutable saved run |
| POST | `/api/feed/inject` | New run linked to a parent |
| GET | `/api/runs/{id}/export` | Exact saved JSON download |

Feed fields: `parent_run_id`, `company_id`, `headline`, `body`, `source_type`; optional `scenario: "rate_hike"`. Supported source labels are `RBI_POLICY`, `SOCIAL_POST`, `NEWS_RSS`, `FILING`. **A supplied source label is not evidence of authenticity.** The rate-hike preset is a hypothetical stress assumption, not a verified macro event or a calibrated probability adjustment.

### Replay a primary-source update

1. Run RELIANCE and open **Shock test**. Choose **Replay RBI +50 bp**.
2. Check the corroboration result, the new citation, and the thesis comparison. The 20-session forecast still uses the same completed prices.
3. Replay the same release to see duplicate handling. Try the rumour and instruction presets to see how the desk records unsupported or quarantined items.
4. Export the child run. Use its parent ID, cutoff, source links, and hashes to trace the decision. The optional rate scenario adds a separate hypothetical portfolio stress calculation.

The automated tests exercise synthetic evidence packets using an isolated test app. Production endpoints reject fictional company IDs, and exclude old fixture runs and commitments from all saved research.

```json
{"mode":"synthetic","version":"demo-1","events":[{"id":"cost-A01","scope":"A01","headline":"Synthetic cost bulletin","body":"Fixture input costs increased.","source_type":"FILING","origin":"Synthetic filing archive","available_session":299,"impact":"margin_pressure"}]}
```

## Evaluation and tests

```powershell
cd backend
python -m unittest discover -s tests -v
python -m desk.evaluate --output-dir ../outputs
```

The domain computes its own synthetic walk-forward outcomes and Brier score. Report exact target, horizon, training observations and held-out count alongside the score. A score on generated data cannot establish market forecasting skill. The RELIANCE run computes its own walk-forward scores and compares capped equity plus cash against the equal-weight available universe. The portfolio replay marks holdings at each session close, fills on the next close, charges 10 basis points per side, and reports per-session Sharpe and drawdown against an equal-weight benchmark. Its initial equity budget is 80%. A 5% drawdown halves target exposure.

```powershell
cd frontend
npm run build
```

Export a run using the interface or `/api/runs/{id}/export`. The JSON records the market data snapshot and provenance.

## Limitations and next gates

- The published probability uses the smoothed historical gain frequency. Momentum and a past-window selector are challengers. The validation export includes scores, reliability bins and the number of distinct dates. The synthetic comparison informed model choice and supplies no independent estimate of official performance.
- Keyword/encoding checks do not establish universal injection detection. Actual boundaries are restricted data flow, model output schemas and deterministic calculations.
- Market Shock matches the exact headline and body against a server-held primary release for the company and cutoff. A match updates the cited thesis. Copies share a single primary source. Unrecognised items remain unverified. Probabilities and holdings use price history.
- Local endpoints have concurrency and payload bounds but no public authentication/rate limiting. Keep the backend on loopback. Add access control, rate limits and durable storage before public deployment.
- No deployed application, official submission, video or leaderboard result is claimed.

## AI usage and educational disclosure

Developed with OpenAI Codex, including parallel coding/review agents. Gemini's supplied competitor summary informed planning but was treated as unverified reference material. Declare the actual runtime provider/model when configured; default mode has no runtime LLM.

For educational and paper-trading research only. No investment advice, real trades or promised returns. Past performance does not guarantee future outcomes. Portfolio limits are allocation controls, not guarantees against losses or drawdowns.
