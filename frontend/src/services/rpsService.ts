// RPS 策略服务
import api from './api';
import type { StrongStocksResponse } from '../types/rps';

export const rpsService = {
  // 获取强势股列表
  async getStrongStocks(
    rps250Threshold = 90,
    rps120Threshold = 90,
    date?: string
  ): Promise<StrongStocksResponse> {
    const params = new URLSearchParams({
      rps250_threshold: String(rps250Threshold),
      rps120_threshold: String(rps120Threshold),
    });
    if (date) {
      params.append('date', date);
    }
    const response = await api.get<StrongStocksResponse>(`/rps/strong-stocks?${params}`);
    return response.data;
  },

  // 计算 RPS
  async calculateRPS(params: {
    start_date?: string;
    end_date?: string;
    rps250_threshold?: number;
    rps120_threshold?: number;
  }) {
    const response = await api.post('/rps/calculate', params);
    return response.data;
  },
};
