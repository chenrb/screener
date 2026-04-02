// RSI 信号服务
import api from './api';
import type { RSISignalsResponse, RSIHistoryResponse, RSIStatusResponse } from '../types/rsi';

export const rsiService = {
  async getSignals(params: {
    signal_type?: string;
    rsi_above_50?: boolean;
    date?: string;
    sector_code?: string;
  }): Promise<RSISignalsResponse> {
    const searchParams = new URLSearchParams();
    if (params.signal_type && params.signal_type !== 'all') {
      searchParams.append('signal_type', params.signal_type);
    }
    if (params.rsi_above_50 !== undefined) {
      searchParams.append('rsi_above_50', String(params.rsi_above_50));
    }
    if (params.date) {
      searchParams.append('date', params.date);
    }
    if (params.sector_code) {
      searchParams.append('sector_code', params.sector_code);
    }
    const qs = searchParams.toString();
    const url = qs ? `/rsi/signals?${qs}` : '/rsi/signals';
    const response = await api.get<RSISignalsResponse>(url);
    return response.data;
  },

  async getStockHistory(code: string): Promise<RSIHistoryResponse> {
    const response = await api.get<RSIHistoryResponse>(`/rsi/stock/${code}/history`);
    return response.data;
  },

  async getStatus(): Promise<RSIStatusResponse> {
    const response = await api.get<RSIStatusResponse>('/rsi/status');
    return response.data;
  },
};
