import type { CurvePoint, Run } from "./types";

const percent = (value: number) => `${(100 * value).toFixed(1)}%`;
const fmtBrier = (value: number | null | undefined) => (value == null ? "—" : value.toFixed(4));

function EquityCurve({ curve }: { curve: CurvePoint[] }) {
  if (curve.length < 2) return null;
  const navs = curve.flatMap(point => [point.strategy_nav, point.benchmark_nav]);
  const low = Math.min(...navs);
  const high = Math.max(...navs);
  const spread = high - low || 0.01;
  const x = (index: number) => 54 + (index / (curve.length - 1)) * 626;
  const y = (nav: number) => 18 + ((high - nav) / spread) * 124;
  const deskLine = curve.map((point, index) => `${x(index)},${y(point.strategy_nav)}`).join(" ");
  const benchLine = curve.map((point, index) => `${x(index)},${y(point.benchmark_nav)}`).join(" ");
  const last = curve[curve.length - 1];

  return (
    <div className="curve-wrap">
      <div className="curve-legend">
        <span><i className="legend-solid" aria-hidden="true" />Desk NAV ({last.strategy_nav.toFixed(3)})</span>
        <span><i className="legend-dash" aria-hidden="true" />Benchmark NAV ({last.benchmark_nav.toFixed(3)})</span>
      </div>
      <svg
        className="chart"
        viewBox="0 0 700 172"
        role="img"
        aria-label={`Paper portfolio NAV from session ${curve[0].session} to ${last.session}`}
      >
        {[0, 0.5, 1].map(f => (
          <g key={f}>
            <line x1="54" x2="680" y1={18 + f * 124} y2={18 + f * 124} stroke="#e2e1da" strokeDasharray="3 5" />
            <text x="0" y={23 + f * 124}>{(high - f * spread).toFixed(2)}</text>
          </g>
        ))}
        <polyline points={benchLine} fill="none" stroke="#8c8c85" strokeWidth="1.8" strokeDasharray="5 4" />
        <polyline points={deskLine} fill="none" stroke="#111110" strokeWidth="2.4" strokeLinejoin="round" />
        <text x="54" y="164">Session {curve[0].session}</text>
        <text x="680" y="164" textAnchor="end">Session {last.session}</text>
      </svg>
    </div>
  );
}

export function BacktestPanel({ portfolio, market }: { portfolio: Run["portfolio"]; market: boolean }) {
  const test = portfolio.backtest;
  if (!test) return <p className="notice">Run a new analysis to see a historical portfolio replay.</p>;

  const decisions = test.decisions ?? [];
  const curve = test.curve ?? [];

  return (
    <section className="panel">
      <div className="section-head">
        <div>
          <span className="eyebrow">{market ? "MARKET REPLAY" : "SYNTHETIC BACKTEST"}</span>
          <h2>Historical performance</h2>
        </div>
        <span className="caption">Next-close fill · 0.1% cost/trade · {test.observations} sessions</span>
      </div>

      {curve.length > 1 && <EquityCurve curve={curve} />}

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Portfolio</th>
              <th>Net return</th>
              <th>Max drawdown</th>
              <th>Sharpe / session</th>
              <th>Turnover</th>
              <th>Fees paid</th>
            </tr>
          </thead>
          <tbody>
            {([["Desk", test.strategy], [test.assumptions?.benchmark?.toString() ?? "Equal weight", test.benchmark]] as const).map(([name, result]) => (
              <tr key={name}>
                <th scope="row">{name}</th>
                <td>{percent(result.net_return)}</td>
                <td>{percent(result.max_drawdown)}</td>
                <td>{result.sharpe?.toFixed(3) ?? "—"}</td>
                <td>{percent(result.turnover)}</td>
                <td>{percent(result.cost_paid)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {portfolio.risk && (
        <p className="muted">
          Drawdown {percent(portfolio.risk.current_drawdown)} · Equity budget {percent(portfolio.risk.equity_budget)} · Halves at {percent(portfolio.risk.threshold)} drawdown.
        </p>
      )}

      {decisions.length > 0 && (
        <details>
          <summary>Rebalance log ({decisions.length} fills)</summary>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Signal</th>
                  <th>Fill</th>
                  <th>Trigger</th>
                  <th>Target equity</th>
                </tr>
              </thead>
              <tbody>
                {decisions.slice(-8).reverse().map(d => {
                  const equity = Object.values(d.target_weights).reduce((sum, w) => sum + w, 0);
                  return (
                    <tr key={`${d.signal_session}-${d.execution_session}`}>
                      <td>S{d.signal_session}</td>
                      <td>S{d.execution_session}</td>
                      <td>{d.defensive ? "Drawdown guard" : "Scheduled"}</td>
                      <td>{percent(equity)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </details>
      )}
    </section>
  );
}

export function ModelComparisonPanel({ forecast }: { forecast: Run["forecast"] }) {
  const rows = [
    {
      name: "Historical prior",
      prob: forecast.prior_probability ?? forecast.probability,
      brier: forecast.baseline_brier,
      note: `${forecast.training_count ?? forecast.sample_count} windows · Active`,
    },
    {
      name: "Momentum regime",
      prob: forecast.momentum_probability,
      brier: forecast.momentum_brier,
      note: forecast.momentum_sample_count != null ? `${forecast.momentum_sample_count} regime matches` : "20-session bin",
    },
    {
      name: "Past-window selector",
      prob: forecast.challenger_probability,
      brier: forecast.challenger_brier,
      note: forecast.challenger_model === "momentum_frequency" ? "Selected momentum" : "Selected prior",
    },
  ];
  const validation = forecast.validation ?? [];

  return (
    <section className="panel">
      <div className="section-head">
        <div>
          <span className="eyebrow">WALK-FORWARD COMPARISON</span>
          <h2>Model benchmark</h2>
        </div>
        <span className="caption">
          {forecast.model_version ?? "historical-prior"} · {forecast.validation_count} held-out dates
        </span>
      </div>

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Model</th>
              <th>Current estimate</th>
              <th>Brier score</th>
              <th>Selection / scope</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(row => (
              <tr key={row.name}>
                <th scope="row">{row.name}</th>
                <td>{row.prob != null ? percent(row.prob) : "—"}</td>
                <td>{fmtBrier(row.brier)}</td>
                <td>{row.note}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {validation.length > 0 && (
        <details>
          <summary>Validation windows ({validation.length})</summary>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Origin</th>
                  <th>Outcome</th>
                  <th>Prior</th>
                  <th>Momentum</th>
                  <th>Actual</th>
                </tr>
              </thead>
              <tbody>
                {validation.slice(-10).reverse().map(v => (
                  <tr key={v.origin_session}>
                    <td>S{v.origin_session}</td>
                    <td>S{v.outcome_session}</td>
                    <td>{percent(v.baseline_probability)}</td>
                    <td>{percent(v.momentum_probability)}</td>
                    <td>{v.outcome ? "Occurred" : "Did not occur"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      )}
    </section>
  );
}

export function ReliabilityPanel({ forecast }: { forecast: Run["forecast"] }) {
  if (!forecast.reliability?.length) return null;
  return (
    <section className="panel">
      <span className="eyebrow">CALIBRATION BINS</span>
      <h2>Predictions vs. actual outcomes</h2>
      <p className="muted">Small samples limit confidence in these estimates.</p>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Predicted range</th>
              <th>Average prediction</th>
              <th>Observed event rate</th>
              <th>Windows</th>
            </tr>
          </thead>
          <tbody>
            {forecast.reliability.map(bin => (
              <tr key={bin.lower}>
                <td>{percent(bin.lower)}–{percent(bin.upper)}</td>
                <td>{percent(bin.mean_probability)}</td>
                <td>{percent(bin.event_rate)}</td>
                <td>{bin.count}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
