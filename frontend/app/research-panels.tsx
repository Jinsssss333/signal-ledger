import type { Run } from "./types";

const percent = (value: number) => `${(100 * value).toFixed(1)}%`;

export function BacktestPanel({ portfolio, market }: { portfolio: Run["portfolio"]; market: boolean }) {
  const test = portfolio.backtest;
  if (!test) return <p className="notice">Run a new analysis to see a historical portfolio replay.</p>;
  return <section className="panel">
    <span className="eyebrow">{market ? "SINGLE-STOCK REPLAY" : "SYNTHETIC BACKTEST"}</span>
    <h2>What happened after each allocation?</h2>
    <p className="muted">Each signal uses prices available at that session. Trades execute at the following close. Both portfolios include trading costs.</p>
    <div className="table-wrap"><table>
      <thead><tr><th>Portfolio</th><th>Net return</th><th>Largest fall from peak</th><th>Sharpe per session</th></tr></thead>
      <tbody>{([["Desk", test.strategy], [market ? "100% RELIANCE" : "Equal weight", test.benchmark]] as const).map(([name, result]) =>
        <tr key={name}><th scope="row">{name}</th><td>{percent(result.net_return)}</td><td>{percent(result.max_drawdown)}</td><td>{result.sharpe?.toFixed(3) ?? "Undefined"}</td></tr>
      )}</tbody>
    </table></div>
    <p className="caption">Sharpe compares average excess return with its variability over {test.observations} sessions. Cash earns zero in this replay.</p>
    {portfolio.risk && <p className="muted">Current fall from peak: {percent(portfolio.risk.current_drawdown)}. Equity budget: {percent(portfolio.risk.equity_budget)}. The desk reduces its allocation when drawdown reaches {percent(portfolio.risk.threshold)}.</p>}
  </section>;
}

export function ReliabilityPanel({ forecast }: { forecast: Run["forecast"] }) {
  if (!forecast.reliability?.length) return null;
  return <section className="panel">
    <span className="eyebrow">FORECAST CHECK</span>
    <h2>How often did the event occur?</h2>
    <p className="muted">Each row compares earlier predictions with later outcomes. Small groups give limited evidence about calibration.</p>
    <div className="table-wrap"><table><thead><tr><th>Predicted range</th><th>Average prediction</th><th>Actual gains</th><th>Windows</th></tr></thead>
      <tbody>{forecast.reliability.map(bin => <tr key={bin.lower}><td>{percent(bin.lower)}–{percent(bin.upper)}</td><td>{percent(bin.mean_probability)}</td><td>{percent(bin.event_rate)}</td><td>{bin.count}</td></tr>)}</tbody>
    </table></div>
  </section>;
}
