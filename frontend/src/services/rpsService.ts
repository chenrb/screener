// RPS 策略服务
import api from './api';
import type { StrongStocksResponse } from '../types/rps';
import type { RPSFilterParams } from '../hooks/useRPSData';

export const rpsService = {
  // 获取 RPS 状态（最新日期等）
  async getStatus() {
    const response = await api.get<{ latest_rps_date: string | null }>('/rps/status');
    return response.data;
  },

  // 获取强势股列表
  async getStrongStocks(params: RPSFilterParams): Promise<StrongStocksResponse> {
    const searchParams = new URLSearchParams();
    if (params.rps250) searchParams.set('rps250_threshold', String(params.rps250));
    if (params.rps120) searchParams.set('rps120_threshold', String(params.rps120));
    if (params.rps50) searchParams.set('rps50_threshold', String(params.rps50));
    if (params.rps20) searchParams.set('rps20_threshold', String(params.rps20));
    if (params.rps10) searchParams.set('rps10_threshold', String(params.rps10));
    if (params.date) searchParams.set('date', params.date);
    if (params.sector_code) searchParams.set('sector_code', params.sector_code);
    const response = await api.get<StrongStocksResponse>(`/rps/strong-stocks?${searchParams}`);
    return response.data;
  },

  // 计算 RPS
  async calculateRPS(params: {
    start_date?: string;
    end_date?: string;
  }) {
    const response = await api.post('/rps/calculate', params);
    return response.data;
  },
};
