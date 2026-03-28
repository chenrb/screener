// RSI 相关类型

export type SignalType =
  | 'none'
  | 'golden_cross'
  | 'strong_golden'
  | 'death_cross'
  | 'rejected_death_cross'
  | 'oversold'
  | 'overbought';

export interface RSISignalResult {
  code: string;
  name: string | null;
  sector_name: string | null;
  rsi6: number | null;
  rsi14: number | null;
  signal: SignalType;
  is_above_50: boolean;
}

export interface RSISignalsResponse {
  date: string;
  count: number;
  stocks: RSISignalResult[];
}

export interface RSIHistoryPoint {
  trade_date: string;
  rsi6: number | null;
  rsi14: number | null;
}

export interface RSIHistoryResponse {
  code: string;
  count: number;
  history: RSIHistoryPoint[];
}

export interface RSIStatusResponse {
  latest_rsi_date: string | null;
  latest_quotes_date: string | null;
  total_rsi_records: number;
  need_recalculate: boolean;
}
