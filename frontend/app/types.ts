export type Company = { id: string; name: string; sector: string };
export type CatalogEvent = { id: string; headline: string; body: string; source_type: string };
export type Performance = {
  net_return: number;
  max_drawdown: number;
  sharpe: number | null;
  turnover: number;
  cost_paid: number;
};
export type CurvePoint = {
  session: number;
  strategy_nav: number;
  benchmark_nav: number;
  strategy_drawdown: number;
};
export type RebalanceDecision = {
  signal_session: number;
  execution_session: number;
  defensive: boolean;
  scheduled_rebalance: boolean;
  target_weights: Record<string, number>;
};
export type ValidationRow = {
  origin_session: number;
  outcome_session: number;
  outcome: number;
  probability: number;
  model: string;
  baseline_probability: number;
  challenger_probability: number;
  momentum_probability: number;
  max_training_label_session: number | null;
};
export type Evidence = {
  id: string;
  document_id: string;
  passage: string | number;
  text: string;
  source_type: string;
  available_session: number;
  sha256: string;
  url?: string;
  provider?: string;
  published_at?: string;
  precision?: string;
  interpretation?: string;
};
export type SecurityItem = {
  id: string;
  text: string;
  status: string;
  reason: string;
  source_type?: string;
  sha256?: string;
  affects_forecast?: boolean;
};
export type Run = {
  id: string;
  created_at: string;
  mode: string;
  dataset_hash: string;
  company: Company;
  prices: { session: number; close: number; date?: string; open?: number; high?: number; low?: number; volume?: number }[];
  market?: {
    quote: { price: number; as_of: string; kind: string; provider: string; url: string; fetched_at: string };
    history: { basis: string; provider: string; url: string; as_of: string };
    cache_status: string;
    warnings: string[];
    benchmark?: { name: string; prices: Run['prices']; history: { basis: string; provider: string; url: string; as_of: string } } | null;
  };
  forecast: {
    probability: number;
    prior_probability?: number;
    momentum_probability?: number;
    challenger_probability?: number;
    challenger_model?: string;
    target: string;
    horizon: number;
    method: string;
    model?: string;
    model_version?: string;
    calibrated?: boolean;
    sample_count: number;
    momentum_sample_count?: number;
    training_count?: number;
    selection_count?: number;
    max_training_label_session?: number | null;
    brier: number | null;
    baseline_brier: number | null;
    momentum_brier?: number | null;
    challenger_brier?: number | null;
    validation_count: number;
    status: string;
    validation?: ValidationRow[];
    reliability?: { lower: number; upper: number; count: number; mean_probability: number; event_rate: number }[];
  };
  claims: {
    id: string;
    text: string;
    evidence_ids: string[];
    status: string;
    calculation?: { operation: string; inputs?: number[]; result: number };
  }[];
  evidence: Evidence[];
  agents: {
    id: string;
    name: string;
    perspective: string;
    summary: string;
    claim_ids: string[];
    challenge: string;
    reply: string;
  }[];
  verdict: { summary: string; risks: string[]; disagreements: string[]; claim_ids?: string[] };
  portfolio: {
    positions: { company_id: string; sector: string; weight: number }[];
    cash_weight: number;
    max_position: number;
    max_sector: number;
    stress_tests: { name: string; assumption: string; loss: number }[];
    sharpe: number | null;
    drawdown: number | null;
    sector_exposure?: Record<string, number>;
    method?: string;
    limitations?: string;
    backtest?: {
      strategy: Performance;
      benchmark: Performance;
      observations: number;
      signal_count?: number;
      decisions?: RebalanceDecision[];
      curve?: CurvePoint[];
      assumptions?: Record<string, string | number>;
    };
    risk?: { current_drawdown: number; threshold: number; equity_budget: number; reduced: boolean };
  };
  security: { status: string; items: SecurityItem[] };
  metrics: { duration_ms: number; provider_calls: number; tokens: number | null; estimated_cost_usd: number | null };
  disclaimer: string;
  parent_run_id: string | null;
  agent_mode?: string;
  provider_model?: string;
  provider_error?: string;
  debate_trace?: {
    initial: { stance: string; rationale: string; claim_ids: string[]; challenge_id: string }[];
    rebuttals: { stance: string; rationale: string; claim_ids: string[]; challenge_id: string }[];
    judge: { stance: string; rationale: string; claim_ids: string[]; challenge_id: string };
  };
};
