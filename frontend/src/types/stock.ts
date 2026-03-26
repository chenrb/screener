// 股票相关类型
export interface Stock {
  code: string;
  name: string | null;
  industry: string | null;
  industry_classification: string | null;
}

export interface StockList {
  stocks: Stock[];
  total: number;
}

export interface StockHistoryItem {
  date: string;
  close: number;
}

export interface StockHistory {
  code: string;
  history: StockHistoryItem[];
}
