"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Brand } from "./brand";

type Preview = {
  prices: { date: string; close: number }[];
  url: string;
  cache_status: string;
};

const pipelineSteps = [
  {
    num: "01",
    title: "Ingest & Ground",
    body: "Pulls unadjusted NSE daily closes alongside date-filtered primary sources—quarterly filings, attributed ETMarkets headlines, and RBI policy releases—cut off strictly at the last completed session.",
  },
  {
    num: "02",
    title: "Debate & Cross-Examine",
    body: "Three independent analyst roles (Fundamentals, Quantitative, Skeptical) challenge every citation ID (C1–C3), trade replies, and produce a judge-synthesized thesis with traceable claim links.",
  },
  {
    num: "03",
    title: "Inject Shock & Audit",
    body: "Replay a dated RBI decision, market rumour, or prompt injection to spawn a versioned child run in SQLite, compare thesis shifts side-by-side, and export a cryptographic audit JSON.",
  },
];

const guardrailRules = [
  {
    tag: "RULE // 01",
    title: "Strict Citation Lock",
    body: "Every claim maps to a SHA-256 hashed source (C1 Filing, C2 News, C3 Price Return) with explicit passage or page provenance.",
  },
  {
    tag: "RULE // 02",
    title: "Untrusted Feed Quarantine",
    body: "Exact headline and body matching separates verified primary releases from unrecognised rumours or Base64/Unicode injection payloads.",
  },
  {
    tag: "RULE // 03",
    title: "Immutable Lineage",
    body: "Every shock replay creates a child run linked to its parent_run_id, preserving price history, replay parameters, and source fingerprints.",
  },
];

const deskParameters = [
  ["Forecast Horizon", "20 trading sessions (Laplace-smoothed gain frequency)"],
  ["Max Equity Budget", "80% initial cap (20% cash buffer)"],
  ["Drawdown Circuit Breaker", "5% drawdown halves target exposure"],
  ["Execution & Friction", "Next-close fill · 10 bps cost per side"],
  ["Primary Evidence Corpus", "NSE daily closes · Q2 Filing (p. 2) · ETMarkets · RBI Policy (¶10)"],
  ["Inference Mode", "Deterministic Python default (optional local loopback LLM)"],
] as const;

export default function Home() {
  const [preview, setPreview] = useState<Preview | null>(null);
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
        setPreview(snapshot);
      })
      .catch(() => { if (!controller.signal.aborted) setFailed(true); });
    return () => controller.abort();
  }, []);

  const prices = preview?.prices ?? [];
  const last = prices.at(-1);
  const prior = prices.length >= 21 ? prices[prices.length - 21] : undefined;
  const move = last && prior ? last.close / prior.close - 1 : null;
  const closeDate = last?.date ?? null;

  return (
    <div className="overview-shell">
      <header className="top-nav">
        <div className="top-nav-inner">
          <Brand />
          <nav className="top-links" aria-label="Overview navigation">
            <a href="#how">How it works</a>
            <a href="#architecture">Architecture</a>
            <a href="#guardrails">Guardrails</a>
          </nav>
          <span className="status-pill">
            <span className="status-dot" aria-hidden="true" />
            NSE DELAYED · PAPER DESK
          </span>
        </div>
      </header>

      <main className="overview-container">
        {/* Centered Institutional Hero */}
        <section className="hero-centered" aria-labelledby="hero-heading">
          <span className="eyebrow">PROMPTWAVES · AUDITABLE EQUITY RESEARCH DESK</span>
          <h1 id="hero-heading">
            VERIFY THE THESIS.
            <br />
            AUDIT EVERY CLAIM.
          </h1>
          <p className="hero-subtitle">
            Multi-analyst equity research backed by primary filings, deterministic probability math, and tamper-evident shock replays.
          </p>

          <div className="kpi-strip">
            <article className="kpi-card">
              <span className="eyebrow">BENCHMARK TICKER</span>
              <div className="kpi-meta">RELIANCE · NSE</div>
              <strong className="kpi-value">
                {last
                  ? `₹${last.close.toLocaleString("en-IN", { minimumFractionDigits: 2 })}`
                  : failed
                    ? "Offline"
                    : "Loading…"}
              </strong>
              <p className="kpi-foot">
                {closeDate
                  ? `${preview?.cache_status === "stale" ? "Last available" : "Cached close"} (${closeDate})`
                  : failed
                    ? "Practice companies active in desk"
                    : "Reading NSE snapshot…"}
              </p>
            </article>

            <article className="kpi-card">
              <span className="eyebrow">20-SESSION WINDOW</span>
              <strong className="kpi-value">
                {move !== null ? `${move > 0 ? "+" : ""}${(move * 100).toFixed(2)}%` : "20 sessions"}
              </strong>
              <p className="kpi-foot">
                {prices.length ? `${prices.length} completed closes` : "Walk-forward horizon"}
              </p>
              <span className="kpi-tag">Laplace-smoothed base rate</span>
            </article>

            <article className="kpi-card">
              <span className="eyebrow">RUNTIME COST</span>
              <strong className="kpi-value">₹0 / $0</strong>
              <div className="kpi-meta">LOCAL-FIRST</div>
              <p className="kpi-foot">Zero API keys required</p>
            </article>
          </div>

          <div className="dark-banner">
            <p>
              Financial feeds mix verified filings with uncorroborated rumours and prompt injections—and standard LLMs blend them without receipts.
            </p>
            <div className="dark-banner-actions">
              <Link className="pill-button invert" href="/dashboard">
                OPEN RESEARCH DESK <span aria-hidden="true">→</span>
              </Link>
              <a className="pill-button ghost-dark" href="#receipts">
                Inspect Claim Registry
              </a>
            </div>
          </div>
        </section>

        {/* How it works */}
        <section className="overview-section" id="how">
          <span className="eyebrow">HOW IT WORKS</span>
          <h2 className="section-heading">Execution Pipeline: Ingest → Debate → Shock-Test</h2>
          <div className="three-col-grid">
            {pipelineSteps.map(step => (
              <article className="outline-card" key={step.num}>
                <span className="step-badge">{step.num}</span>
                <h3>{step.title}</h3>
                <p>{step.body}</p>
              </article>
            ))}
          </div>
        </section>

        {/* Architecture & Guardrails */}
        <section className="overview-section" id="architecture">
          <span className="eyebrow">ARCHITECTURE &amp; GUARDRAILS</span>
          <h2 className="section-heading">Models reason. Python owns the math.</h2>

          <div className="statement-box">
            <p>
              Analyst agents can only cite verified claim IDs and bounded interpretations—they cannot overwrite probabilities, execute tools, or invent figures. Every 20-session forecast, walk-forward Brier score, and position cap runs in deterministic Python, while Market Shock quarantines unverified rumours and prompt injections before they touch portfolio weights.
            </p>
          </div>

          <div className="three-col-grid" id="guardrails">
            {guardrailRules.map(rule => (
              <article className="outline-card rule-card" key={rule.tag}>
                <span className="eyebrow">{rule.tag}</span>
                <h3>{rule.title}</h3>
                <p>{rule.body}</p>
              </article>
            ))}
          </div>

          <div className="metric-trio">
            <div>
              <strong>20</strong>
              <span>Completed trading-session forecast horizon</span>
            </div>
            <div>
              <strong>12</strong>
              <span>Offline synthetic practice tickers (A01–A12) for deterministic testing</span>
            </div>
            <div>
              <strong>3 + 1</strong>
              <span>Analyst roles (Fundamentals, Quant, Skeptical) + Judge synthesis</span>
            </div>
          </div>

          <div className="param-table-card">
            <div className="param-table-head">
              <span className="eyebrow">RELIANCE · DEFAULT DESK PARAMETERS</span>
              <span className="eyebrow">LOCKED IN PYTHON</span>
            </div>
            <dl className="param-rows">
              {deskParameters.map(([key, value]) => (
                <div className="param-row" key={key}>
                  <dt>{key}</dt>
                  <dd>{value}</dd>
                </div>
              ))}
            </dl>
          </div>
        </section>

        {/* Grounded Claim Registry Preview */}
        <section className="overview-section" id="receipts">
          <span className="eyebrow">VERIFIED RECEIPTS PREVIEW</span>
          <h2 className="section-heading">
            Grounded Claim Registry (RELIANCE){closeDate ? ` · Cutoff: ${closeDate}` : ""}
          </h2>

          <div className="receipt-list">
            <div className="receipt-row">
              <span className="receipt-badge">C1 · FILING</span>
              <strong className="receipt-source">RIL Q2 Release (p. 2)</strong>
              <span className="receipt-text">Consolidated Q2 FY27 operational &amp; EBITDA passage (verified excerpt)</span>
            </div>
            <div className="receipt-row">
              <span className="receipt-badge">C2 · NEWS</span>
              <strong className="receipt-source">ETMarkets</strong>
              <span className="receipt-text">Attributed promoter share purchase headline (desk-labelled interpretation)</span>
            </div>
            <div className="receipt-row">
              <span className="receipt-badge">C3 · PRICE</span>
              <strong className="receipt-source">NSE Daily Closes</strong>
              <span className="receipt-text">
                {last && prior && move !== null
                  ? `${(move * 100).toFixed(2)}% 20-session return (₹${prior.close.toFixed(2)} → ₹${last.close.toFixed(2)})`
                  : "Deterministic 20-session close-to-close return calculation"}
              </span>
            </div>
          </div>

          <div className="launch-strip">
            <p>
              Runs out of the box with zero API keys, no brokerage login, and full offline support across 12 synthetic companies.
            </p>
            <Link className="pill-button primary" href="/dashboard">
              OPEN RESEARCH DESK <span aria-hidden="true">→</span>
            </Link>
          </div>
        </section>

        <footer className="disclosure">
          Educational paper-trading research only. Not investment advice. Delayed NSE quotes and historical/synthetic backtests do not guarantee future returns.
        </footer>
      </main>
    </div>
  );
}
