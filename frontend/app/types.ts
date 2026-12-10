export type Company = { id: string; name: string; sector: string };
export type CatalogEvent = { id: string; headline: string; body: string; source_type: string };
type Performance = { net_return: number; max_drawdown: number; sharpe: number | null; turnover: number; cost_paid: number };
export type Evidence = { id: string; document_id: string; passage: string | number; text: string; source_type: string; available_session: number; sha256: string; url?: string; provider?: string; published_at?: string; precision?: string; interpretation?: string };
export type Run = {
  id: string; created_at: string; mode: string; dataset_hash: string; company: Company;
  prices: { session: number; close: number; date?: string }[];
  market?: {
    quote: { price: number; as_of: string; kind: string; provider: string; url: string; fetched_at: string };
    history: { basis: string; provider: string; url: string; as_of: string };
    cache_status: string; warnings: string[];
  };
  forecast: { probability: number; target: string; horizon: number; method: string; model?: string; sample_count: number; brier: number | null; baseline_brier: number | null; momentum_brier?: number | null; challenger_brier?: number | null; validation_count: number; status: string; reliability?: {lower:number;upper:number;count:number;mean_probability:number;event_rate:number}[] };
  claims: { id: string; text: string; evidence_ids: string[]; status: string; calculation?: { operation: string; result: number } }[];
  evidence: Evidence[];
  agents: { id: string; name: string; perspective: string; summary: string; claim_ids: string[]; challenge: string; reply: string }[];
  verdict: { summary: string; risks: string[]; disagreements: string[]; claim_ids?: string[] };
  portfolio: { positions: { company_id: string; sector: string; weight: number }[]; cash_weight: number; max_position: number; max_sector: number; stress_tests: { name: string; assumption: string; loss: number }[]; sharpe: number | null; drawdown: number | null; backtest?: {strategy:Performance;benchmark:Performance;observations:number}; risk?: {current_drawdown:number;threshold:number;equity_budget:number;reduced:boolean} };
  security: { status: string; items: { id: string; text: string; status: string; reason: string }[] };
  metrics: { duration_ms: number; provider_calls: number; tokens: number | null; estimated_cost_usd: number | null };
  disclaimer: string; parent_run_id: string | null; agent_mode?: string; provider_error?: string;
};
