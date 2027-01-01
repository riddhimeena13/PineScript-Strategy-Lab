const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type Strategy = {
  id: string;
  name: string;
  description: string | null;
  status: string;
  current_version_id: string | null;
  created_at: string;
  updated_at: string;
};

export type StrategyVersion = {
  id: string;
  version_number: number;
  pine_source: string;
  source_hash: string;
  compiler_version: string;
  compile_status: string;
  created_at: string;
};

export type StrategyDetail = Strategy & { latest_version: StrategyVersion | null };
export type CompilerDiagnostic = { severity: string; code: string; message: string; line: number; column: number };
export type CompileResult = { valid: boolean; language_version: string | null; script_type: string | null; diagnostics: CompilerDiagnostic[]; compiler_stage: string };
export type BacktestCandle = { timestamp: string; open: number; high: number; low: number; close: number; volume?: number };
export type BacktestRequest = { candles: BacktestCandle[]; fast_ema?: number; slow_ema?: number; rsi_length?: number; rsi_filter?: boolean; stop_loss_pct?: number; take_profit_pct?: number; quantity?: number; initial_capital?: number };
export type PineBacktestRequest = { pine_source: string; candles: BacktestCandle[]; stop_loss_pct?: number; take_profit_pct?: number; quantity?: number; initial_capital?: number };
export type PineBacktestResult = { runtime: string; total_trades: number; winning_trades: number; losing_trades: number; win_rate_pct: number; net_pnl: number; ending_capital: number; max_drawdown_pct: number; trades: { side: string; entry_time: string; exit_time: string; entry_price: number; exit_price: number; quantity: number; pnl: number; exit_reason: string }[]; signals: { type: string; signal_time: string; fill_time: string | null; signal_close: number }[]; supported_features: string[] };
export type BacktestResult = { engine: string; mode: string; total_trades: number; winning_trades: number; losing_trades: number; win_rate_pct: number; net_pnl: number; ending_capital: number; max_drawdown_pct: number; trades: { side: string; entry_time: string; exit_time: string; entry_price: number; exit_price: number; quantity: number; pnl: number; exit_reason: string }[] };

export type ZerodhaInstrument = { instrument_token: number; tradingsymbol: string; name: string; exchange: string; lot_size: number; expiry?: string | null; instrument_type?: string };
export type HistoricalCandleResponse = { instrument_token: number; interval: string; candles: (BacktestCandle & { volume: number })[] };
export type QuoteSnapshot = { exchange: string; tradingsymbol: string; instrument_token: number; last_price: number; volume: number; last_trade_time: string | null; ohlc: { open?: number; high?: number; low?: number; close?: number } };
export type PaperPosition = { id: string; symbol: string; side: "LONG" | "SHORT"; quantity: string; entry_price: string; last_price: string; stop_loss: string | null; take_profit: string | null; status: "open" | "closed"; exit_price: string | null; realized_pnl: string | null; unrealized_pnl: string; exit_reason: string | null; notes: string | null; opened_at: string; closed_at: string | null };
export type PaperSummary = { total_positions: number; open_positions: number; closed_positions: number; realized_pnl: string; unrealized_pnl: string; net_pnl: string };
export type PaperStreamStatus = { state: string; connected: boolean; subscribed_symbols: string[]; last_tick_at: string | null; last_error: string | null; last_error_at: string | null; mode: "paper_only" };
export const marketDataApi = {
  searchInstruments: (q: string) => request<ZerodhaInstrument[]>(`/market-data/instruments?q=${encodeURIComponent(q)}&exchange=ALL`),
  historical: (instrument_token: number, from_date: string, to_date: string, interval: string) =>
    request<HistoricalCandleResponse>(`/market-data/historical?instrument_token=${instrument_token}&from_date=${encodeURIComponent(from_date)}&to_date=${encodeURIComponent(to_date)}&interval=${interval}`),
  quote: (tradingsymbol: string, exchange = "NSE") => request<QuoteSnapshot>(`/market-data/quote?tradingsymbol=${encodeURIComponent(tradingsymbol)}&exchange=${encodeURIComponent(exchange)}`),
};

export const backtestApi = {
  run: (payload: BacktestRequest) => request<BacktestResult>("/backtest/run", {
    method: "POST", body: JSON.stringify(payload),
  }),
  runPine: (payload: PineBacktestRequest) => request<PineBacktestResult>("/backtest/run-pine", {
    method: "POST", body: JSON.stringify(payload),
  }),
};

export const compilerApi = {
  validate: (pine_source: string) => request<CompileResult>("/compiler/validate", {
    method: "POST", body: JSON.stringify({ pine_source }),
  }),
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}/api${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    cache: "no-store",
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    throw new Error(payload.detail ?? `Request failed (${response.status})`);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export const strategyApi = {
  list: () => request<Strategy[]>("/strategies"),
  get: (id: string) => request<StrategyDetail>(`/strategies/${id}`),
  create: (payload: { name: string; description?: string; pine_source: string }) =>
    request<StrategyDetail>("/strategies", { method: "POST", body: JSON.stringify(payload) }),
  update: (id: string, payload: { name: string; description: string | null }) =>
    request<Strategy>(`/strategies/${id}`, { method: "PUT", body: JSON.stringify(payload) }),
  versions: (id: string) => request<StrategyVersion[]>(`/strategies/${id}/versions`),
  saveVersion: (id: string, pine_source: string) =>
    request<StrategyVersion>(`/strategies/${id}/versions`, {
      method: "POST", body: JSON.stringify({ pine_source }),
    }),
  archive: (id: string) =>
    request<void>(`/strategies/${id}`, { method: "DELETE" }),
};

export const paperTradingApi = {
  summary: () => request<PaperSummary>("/paper-trading/summary"),
  streamStatus: () => request<PaperStreamStatus>("/paper-trading/stream/status"),
  positions: (status?: "open" | "closed") => request<PaperPosition[]>(`/paper-trading/positions${status ? `?status=${status}` : ""}`),
  open: (payload: { symbol: string; side: "LONG" | "SHORT"; quantity: number; entry_price: number; stop_loss?: number | null; take_profit?: number | null; notes?: string }) =>
    request<PaperPosition>("/paper-trading/positions", { method: "POST", body: JSON.stringify(payload) }),
  mark: (symbol: string, price: number) =>
    request<PaperPosition[]>( "/paper-trading/mark", { method: "POST", body: JSON.stringify({ symbol, price }) }),
  close: (id: string, exit_price: number) =>
    request<PaperPosition>(`/paper-trading/positions/${id}/close`, { method: "POST", body: JSON.stringify({ exit_price }) }),
};

export type GlobalSettings = {
  trading_mode: "PAPER";
  trading_enabled: boolean;
  live_trading_enabled: false;
  default_quantity: number;
  default_stop_loss_pct: number;
  default_take_profit_pct: number;
  max_open_positions: number;
  max_daily_trades: number;
  max_daily_loss: number;
  daily_profit_target: number;
  account_capital: number;
  risk_per_trade_pct: number;
  max_capital_allocation: number;
  market_hours_only: boolean;
  market_open: string;
  market_close: string;
  timezone: "Asia/Kolkata";
};

export const globalSettingsApi = {
  get: (token: string) =>
    request<GlobalSettings>("/settings", {
      headers: { Authorization: "Bearer " + token },
    }),
  update: (token: string, payload: GlobalSettings) =>
    request<GlobalSettings>("/settings", {
      method: "PUT",
      headers: { Authorization: "Bearer " + token },
      body: JSON.stringify(payload),
    }),
};
