// 强势回调选股相关类型

export type MAPeriod = 'ma5' | 'ma10' | 'ma20' | 'ma30';

export interface PullbackResult {
  code: string;
  name: string | null;
  sector_name: string | null;
  rps_value: number | null;
  rsi_value: number | null;
  ma_type: string | null;
  ma_value: number | null;
  close: number | null;
  pct_chg: number | null;
  pct_chg_5d: number | null;
  pct_chg_10d: number | null;
  volume_ratio: number | null;
  is_pullback: boolean;
}

export interface PullbackResponse {
  date: string;
  count: number;
  stocks: PullbackResult[];
}

export interface PullbackStatusResponse {
  latest_quotes_date: string | null;
  latest_rps_date: string | null;
  latest_rsi_date: string | null;
  latest_ma_date: string | null;
  total_rps_records: number;
  total_rsi_records: number;
  total_ma_records: number;
}
