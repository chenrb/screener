// RPS 相关类型
export interface RPSResult {
  code: string;
  name: string | null;
  sector_name: string | null;
  rps10: number | null;
  rps20: number | null;
  rps50: number | null;
  rps120: number | null;
  rps250: number | null;
}

export interface StrongStocksResponse {
  date: string;
  count: number;
  stocks: RPSResult[];
}

export interface RPSRequest {
  start_date?: string;
  end_date?: string;
  rps250_threshold?: number;
  rps120_threshold?: number;
}
