"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Brand } from "./brand";

type Preview = {
  prices: { date: string; close: number }[];
  url: string;
  cache_status: string;
};

function MarketBrief() {
  const [data, setData] = useState<Preview | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/preview", { signal: controller.signal, cache: "no-store" })
      .then(response => {
        if (!response.ok) throw new Error();
        return response.json();
      })
      .then((snapshot: Preview) => {
        if (snapshot.prices.length < 21) throw new Error();
        setData(snapshot);
      })
      .catch(() => { if (!controller.signal.aborted) setFailed(true); });
    return () => controller.abort();
  }, []);

  if (!data) {
    return (
      <div className="brief brief-visual pending" role="status">
        <div className="brief-head">
          <span>NSE / RELIANCE</span>
          <span>Snapshot</span>
        </div>
        <div className="brief-pending-copy">
          <strong>Reliance Industries · NSE</strong>
          <span>
            {failed
              ? "Price history unavailable. Practice companies are available in the dashboard."
              : "Loading last 60 completed closes…"}
          </span>
        </div>
        <div className="brief-caption-bar">
          <span>Completed daily closes · INR</span>
        </div>
      </div>
    );
  }

  const { prices } = data;
  const last = prices[prices.length - 1];
  const change = last.close / prices[prices.length - 21].close - 1;
  const values = prices.map(row => row.close);
  const low = Math.min(...values);
  const high = Math.max(...values);
  const spread = high - low || 1;
  const y = (price: number) => 116 - 96 * (price - low) / spread;
  const points = prices.map((row, i) => `${i * 600 / (prices.length - 1)},${y(row.close)}`).join(" ");
  const areaPoints = `0,126 ${points} 600,126`;
  const date = new Date(last.date).toLocaleDateString("en-GB", { dateStyle: "medium", timeZone: "UTC" });

  return (
    <section className="brief brief-visual" aria-label="Reliance market snapshot">
      <div className="brief-head">
        <a href={data.url} target="_blank" rel="noopener noreferrer">NSE / RELIANCE ↗</a>
        <span>{data.cache_status === "stale" && "Last available · "}{date}</span>
      </div>
      <div className="brief-main">
        <div>
          <strong>Reliance Industries</strong>
          <span>Completed daily close</span>
        </div>
        <b>₹{last.close.toLocaleString("en-IN", { minimumFractionDigits: 2 })}</b>
      </div>
      <svg viewBox="0 0 600 128" role="img" aria-label="Last 60 NSE closing prices">
        <defs>
          <linearGradient id="briefFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#111110" stopOpacity="0.12" />
            <stop offset="100%" stopColor="#111110" stopOpacity="0" />
          </linearGradient>
        </defs>
        {[20, 68, 116].map(level => (
          <line key={level} x1="0" x2="600" y1={level} y2={level} stroke="#dcdbd4" strokeDasharray="3 5" />
        ))}
        <polygon points={areaPoints} fill="url(#briefFill)" />
        <polyline fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinejoin="round" points={points} />
        <circle cx="600" cy={y(last.close)} r="4.5" fill="currentColor" />
      </svg>
      <div className="brief-caption-bar">
        <span>60 trading sessions · {low.toFixed(0)}–{high.toFixed(0)} INR</span>
        <span>20-session return <b>{change > 0 ? "+" : ""}{(change * 100).toFixed(2)}%</b></span>
      </div>
    </section>
  );
}

const deskSpecs = [
  ["Market source", "NSE RELIANCE EQ (completed closes)"],
  ["Evidence boundary", "Exact passage & SHA-256 digest"],
  ["Execution replay", "Next-close fill · 0.1% cost per trade"],
  ["Drawdown control", "Halves equity budget at 5.0% drawdown"],
  ["Advisory status", "Educational paper research only"],
] as const;

export default function Home() {
  return (
    <div className="overview-shell">
      <header className="top-nav">
        <div className="top-nav-inner">
          <Brand />
          <nav className="top-links" aria-label="Overview navigation">
            <a href="#overview">Overview</a>
            <a href="#how">How it works</a>
            <a href="#trust">Trust &amp; math</a>
            <Link href="/dashboard">Workspace</Link>
          </nav>
          <Link className="pill-button primary" href="/dashboard">
            Open dashboard <span aria-hidden="true">›</span>
          </Link>
        </div>
      </header>

      <main className="editorial-stack">
        <section className="card-frame hero-card" aria-labelledby="hero-heading">
          <div className="hero-copy">
            <span className="eyebrow">SIGNAL LEDGER · NSE PAPER RESEARCH</span>
            <h1 id="hero-heading">
              A closer look at
              <br />
              <em>how stock claims hold up.</em>
            </h1>
            <p className="hero-lead">
              Signal Ledger checks Indian stock claims against filings, news and NSE prices, then estimates the chance of a gain over 20 trading sessions.
            </p>
            <div className="hero-actions">
              <Link className="pill-button primary" href="/dashboard">
                Open dashboard <span aria-hidden="true">›</span>
              </Link>
              <a className="pill-button secondary" href="#how">
                How it works
              </a>
            </div>
          </div>
          <div className="hero-visual">
            <MarketBrief />
          </div>
        </section>

        <section className="card-frame overview-card" id="overview">
          <div className="overview-intro">
            <div className="overview-title-col">
              <span className="eyebrow">THE IDEA BEHIND THE DESK</span>
              <h2>
                More context.
                <br />
                <em>Every claim with receipts.</em>
              </h2>
            </div>
            <div className="overview-prose-col">
              <p>
                Company research often fragments into headlines, opinions and disconnected price charts. Signal Ledger brings the primary passages and the quantitative record into one workspace.
              </p>
              <p>
                Inspect exact filing lines, compare three analyst perspectives, check the 20-session gain probability and test how verified news or rumours affect a paper portfolio.
              </p>
            </div>
          </div>

          <hr className="hairline" />

          <div className="how-section" id="how">
            <h2>How it works</h2>
            <ol className="steps-list">
              <li>
                <strong>Forecast</strong> — Historical closes measure how often the stock gained over similar 20-session windows.
              </li>
              <li>
                <strong>Evidence</strong> — Three analysts review company filings, price moves and news. Every claim links to an exact passage.
              </li>
              <li>
                <strong>Market shocks</strong> — Verified releases can update the thesis. Uncorroborated rumours and prompt injections stay out.
              </li>
              <li>
                <strong>Paper portfolio</strong> — Simulated allocations report position caps, past drawdowns and hypothetical stress losses.
              </li>
            </ol>

            <aside className="trust-callout" id="trust">
              <h3>Why trust this?</h3>
              <p>
                Analysts inspect filings and news, while deterministic Python calculates every probability, drawdown and portfolio weight. Nothing alters the forecast math unless verified price history changes.
              </p>
            </aside>
          </div>

          <hr className="hairline" />

          <div className="specs-section">
            <div className="inline-stats" aria-label="Desk scope">
              <div className="inline-stat">
                <strong>20</strong>
                <span>session forecast horizon</span>
              </div>
              <div className="inline-stat">
                <strong>60</strong>
                <span>recent NSE closes</span>
              </div>
              <div className="inline-stat">
                <strong>12</strong>
                <span>practice companies</span>
              </div>
              <div className="inline-stat">
                <strong>62</strong>
                <span>passing backend tests</span>
              </div>
            </div>

            <div className="ruled-table">
              <span className="eyebrow">SIGNAL LEDGER · DESK GUARANTEES</span>
              <dl className="ruled-list">
                {deskSpecs.map(([key, value]) => (
                  <div className="ruled-row" key={key}>
                    <dt>{key}</dt>
                    <dd>{value}</dd>
                  </div>
                ))}
              </dl>
            </div>

            <div className="overview-footer-cta">
              <Link className="pill-button primary" href="/dashboard">
                Launch research workspace <span aria-hidden="true">→</span>
              </Link>
              <span className="caption">Runs locally · Loopback API · No brokerage connection</span>
            </div>
          </div>
        </section>

        <footer className="disclosure">
          Educational research and paper trading only. No investment advice.
        </footer>
      </main>
    </div>
  );
}
