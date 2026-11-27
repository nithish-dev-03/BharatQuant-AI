export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  environment: string;
  timestamp: string;
}

export interface ReadinessResponse {
  status: string;
  database: string;
  redis: string;
  market_data_provider: string;
  sms_enabled: boolean;
  timestamp: string;
}

export interface Instrument {
  id: number;
  symbol: string;
  exchange: string;
  company_name: string;
  instrument_type: string;
  sector: string | null;
  is_active: boolean;
}

export interface MarketStatus {
  exchange: string;
  is_open: boolean;
  session_label: string;
  current_ist: string;
  next_open_ist: string | null;
  is_holiday: boolean;
  holiday_name: string | null;
  data_mode: string;
  delay_minutes: number;
  provider: string;
  provider_healthy: boolean;
}

export interface CandlePoint {
  candle_time: string;
  received_at: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  provider: string;
  is_complete: boolean;
  delay_seconds: number;
  ema_20?: number | null;
  ema_50?: number | null;
  rsi_14?: number | null;
  macd?: number | null;
  macd_signal?: number | null;
  macd_hist?: number | null;
  atr_14?: number | null;
  volume_sma_20?: number | null;
}

export interface CandleSeriesOut {
  symbol: string;
  exchange: string;
  timeframe: string;
  is_delayed: boolean;
  delay_minutes: number;
  provider: string;
  items: CandlePoint[];
}

export interface LatestQuote {
  symbol: string;
  exchange: string;
  company_name: string;
  instrument_type: string;
  timeframe: string;
  candle_time: string;
  received_at: string;
  close: number;
  open: number;
  high: number;
  low: number;
  volume: number;
  change: number;
  change_pct: number;
  provider: string;
  delay_seconds: number;
  is_delayed: boolean;
  is_mock_data: boolean;
}

export interface WatchlistItemView {
  item_id: number;
  instrument_id: number;
  symbol: string;
  exchange: string;
  company_name: string;
  instrument_type: string;
  sector: string | null;
  latest_close: number | null;
  change_pct: number | null;
  candle_time: string | null;
  delay_seconds: number | null;
  latest_signal: string | null;
  latest_trend: string | null;
}

export interface WatchlistResponse {
  id: number;
  name: string;
  description: string | null;
  items: WatchlistItemView[];
}

export interface ForecastPoint {
  step_index: number;
  forecast_for: string;
  predicted_value: number;
  lower_quantile: number | null;
  upper_quantile: number | null;
  quantiles: Record<string, number> | null;
}

export interface ForecastBundle {
  symbol: string;
  timeframe: string;
  model_name: string;
  model_version: string;
  checkpoint: string;
  device: string;
  generated_at: string;
  input_cutoff: string;
  horizon: number;
  is_experimental: boolean;
  disclaimer: string;
  points: ForecastPoint[];
  evaluation: {
    mae: number | null;
    rmse: number | null;
    mape: number | null;
    directional_accuracy: number | null;
    quantile_coverage_80: number | null;
    baselines: Record<string, { mae: number; rmse: number; directional_accuracy: number }>;
  } | null;
}

export interface StrategyDefinition {
  id: number;
  code: string;
  name: string;
  description: string;
  version: string;
  parameters: Record<string, number | boolean | string>;
  enabled: boolean;
}

export interface StrategySignal {
  id: number;
  symbol: string;
  exchange: string;
  strategy_code: string;
  strategy_name: string;
  strategy_version: string;
  timeframe: string;
  signal: string;
  trend: string;
  risk_level: string;
  reasons: string[];
  indicator_snapshot: Record<string, number | null>;
  forecast_direction: string | null;
  generated_at: string;
  data_cutoff: string;
  is_delayed: boolean;
}

export interface BacktestMetrics {
  total_return_pct: number;
  win_rate_pct: number;
  profit_factor: number | null;
  max_drawdown_pct: number;
  sharpe_ratio: number | null;
  avg_trade_return_pct: number;
  num_trades: number;
  transaction_cost_bps: number;
  slippage_bps: number;
  initial_capital: number;
  final_capital: number;
}

export interface BacktestTrade {
  entry_time: string;
  exit_time: string;
  side: string;
  entry_price: number;
  exit_price: number;
  quantity: number;
  gross_pnl: number;
  costs: number;
  net_pnl: number;
  return_pct: number;
}

export interface EquityPoint {
  time: string;
  equity: number;
  drawdown_pct: number;
}

export interface BacktestRun {
  id: number;
  symbol: string;
  strategy_code: string;
  strategy_name: string;
  timeframe: string;
  start_date: string;
  end_date: string;
  configuration: Record<string, unknown>;
  metrics: BacktestMetrics | null;
  equity_curve: EquityPoint[] | null;
  trades: BacktestTrade[] | null;
  status: string;
  error_message: string | null;
  created_at: string;
  completed_at: string | null;
  disclaimer: string;
}

export interface AlertItem {
  id: number;
  symbol: string;
  strategy_code: string;
  alert_type: string;
  message: string;
  status: string;
  created_at: string;
  deliveries: {
    id: number;
    channel: string;
    provider: string;
    provider_message_id: string | null;
    delivery_status: string;
    attempts: number;
    last_attempt_at: string | null;
    delivered_at: string | null;
    error_message: string | null;
  }[];
}

export interface AppSettingsPayload {
  theme: "dark" | "light";
  market_data_provider: string;
  market_data_delay_minutes: number;
  refresh_interval_seconds: number;
  daily_forecast_horizons: number[];
  intraday_forecast_horizons: number[];
  sms_enabled: boolean;
  sms_provider: string;
  sms_recipient_masked: string | null;
  sms_cooldown_minutes: number;
  has_truedata_credentials: boolean;
  has_msg91_credentials: boolean;
}
