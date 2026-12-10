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

  if (!data) return <div className="brief pending" role="status">
    <strong>Reliance Industries · NSE</strong>
    <span>{failed ? "Price history unavailable. Practice companies are available in the dashboard." : "Loading daily closes…"}</span>
  </div>;

  const { prices } = data;
  const last = prices[prices.length - 1];
  const change = last.close / prices[prices.length - 21].close - 1;
  const values = prices.map(row => row.close);
  const low = Math.min(...values);
  const spread = Math.max(...values) - low || 1;
  const y = (price: number) => 84 - 76 * (price - low) / spread;
  const points = prices.map((row, i) => `${i * 600 / (prices.length - 1)},${y(row.close)}`).join(" ");
  const date = new Date(last.date).toLocaleDateString("en-GB", { dateStyle: "medium", timeZone: "UTC" });

  return <section className="brief" aria-label="Reliance market snapshot">
    <div className="brief-head">
      <a href={data.url} target="_blank" rel="noopener noreferrer">NSE / RELIANCE ↗</a>
      <span>{data.cache_status === "stale" && "Last available · "}{date}</span>
    </div>
    <div className="brief-main">
      <div><strong>Reliance Industries</strong><span>Closing price</span></div>
      <b>₹{last.close.toLocaleString("en-IN", { minimumFractionDigits: 2 })}</b>
    </div>
    <svg viewBox="0 0 600 92" role="img" aria-label="Last 60 NSE closing prices">
      {[8, 46, 84].map(level => <line key={level} x1="0" x2="600" y1={level} y2={level} stroke="#cccac5" strokeDasharray="3 5"/>)}
      <polyline fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinejoin="round" points={points}/>
      <circle cx="600" cy={y(last.close)} r="5" fill="currentColor"/>
    </svg>
    <div className="brief-foot"><span>60 trading sessions</span><span>20-session return <b>{change > 0 ? "+" : ""}{(change * 100).toFixed(2)}%</b></span></div>
  </section>;
}

export default function Home() {
  return <main className="intro">
    <header className="mast">
      <Brand/>
      <nav><a href="#how">Project overview</a><Link className="outline" href="/dashboard">Dashboard ↗</Link></nav>
    </header>
    <section className="hero">
      <h1>Signal<br/>Ledger.</h1>
      <p>Signal Ledger checks Indian stock claims against filings, news and NSE prices, then estimates the chance of a gain over 20 trading sessions.</p>
      <MarketBrief/>
      <Link className="primary button launch" href="/dashboard">Open dashboard <span aria-hidden="true">→</span></Link>
    </section>
    <section className="how" id="how">
      <h2>Project overview</h2>
      <ol>
        <li><strong>Forecast.</strong> Historical prices show how often the stock gained over similar periods.</li>
        <li><strong>Evidence.</strong> Three analysts examine company results, price trends and news. Each claim links to a source.</li>
        <li><strong>Market shocks.</strong> Verified releases can change the analysis. Unsupported claims stay out.</li>
        <li><strong>Risk.</strong> A paper portfolio shows allocations, past losses and stress tests.</li>
      </ol>
      <Link className="text-button" href="/dashboard">Open dashboard →</Link>
    </section>
    <footer className="disclosure">Educational research and paper trading only. No investment advice.</footer>
  </main>;
}
