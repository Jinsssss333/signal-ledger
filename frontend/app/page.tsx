"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Brand } from "./brand";

const stocks = {RELIANCE:"Reliance Industries", TCS:"Tata Consultancy Services", INFY:"Infosys", HDFCBANK:"HDFC Bank"};
type Preview = {prices:{date:string;close:number}[];url:string;cache_status:string};

export default function Home(){
  const [symbol,choose]=useState<keyof typeof stocks>("RELIANCE");
  const [data,set]=useState<Preview|null>(null);
  const [error,fail]=useState(false);
  useEffect(()=>{
    const controller=new AbortController();
    fetch("/api/preview?company_id="+symbol,{signal:controller.signal,cache:"no-store"})
      .then(r=>{if(!r.ok)throw Error();return r.json()})
      .then(d=>{if(!controller.signal.aborted)set(d)})
      .catch(()=>{if(!controller.signal.aborted)fail(true)});
    return ()=>controller.abort();
  },[symbol]);
  const points=data?.prices??[], last=points.at(-1), values=points.map(x=>x.close);
  const low=Math.min(...values), span=Math.max(...values)-low||1;
  const line=values.map((v,i)=>i*600/(values.length-1)+","+(195-185*(v-low)/span)).join(" ");
  return <main className="entry">
    <header><Brand/><span>India equities · Paper only</span></header>
    <section className="intro">
      <div><span className="eyebrow">NSE / Research desk</span>
        <h1>What could change your <em>call?</em></h1>
        <p>Explore a 20-session forecast, check the original filings and replay an RBI decision to see which assumptions hold.</p>
        <Link className="launch" href={"/dashboard?stock="+symbol}>Research {symbol} ↗</Link>
      </div>
      <div className="sample">
        <div className="choices">{(Object.keys(stocks) as (keyof typeof stocks)[]).map(k=><button aria-pressed={symbol===k} key={k} onClick={()=>{if(k!==symbol){set(null);fail(false);choose(k)}}}>{k}</button>)}</div>
        <h2>{stocks[symbol]}</h2>
        {last ? <><strong>₹{last.close.toLocaleString("en-IN",{minimumFractionDigits:2,maximumFractionDigits:2})}</strong>
        <svg role="img" aria-label={symbol+" daily closes"} viewBox="0 0 600 210">
          {[10,70,130,190].map(y=><path key={y} d={"M0 "+y+"h600"} stroke="#dde5df" strokeDasharray="4 5"/>)}
          <polyline fill="none" stroke="#00694f" strokeWidth="3" points={line}/>
        </svg>
        <a href={data?.url} target="_blank" rel="noreferrer">{points.length} sessions through {last.date} · {data?.cache_status} ↗</a></>:
        <p role="status">{error?"Price history unavailable. Select another stock or open the desk for saved research.":"Loading completed sessions…"}</p>}
      </div>
    </section>
    <footer>Educational research only · Delayed or cached prices · No investment advice</footer>
  </main>;
}
