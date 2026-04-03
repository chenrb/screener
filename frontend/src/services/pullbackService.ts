// 强势回调选股服务
import api from './api';
import type { PullbackResponse, PullbackStatusResponse } from '../types/pullback';

export interface PullbackFilterParams {
  rps_period?: number;
  rps_threshold?: number;
  rsi_period?: number;
  rsi_min?: number;
  rsi_max?: number;
  ma_period?: string;
  sector_code?: string;
  date?: string;
  search?: string;
}

export const pullbackService = {
  async getScan(params: PullbackFilterParams): Promise<PullbackResponse> {
    const searchParams = new URLSearchParams();
    if (params.rps_period) searchParams.set('rps_period', String(params.rps_period));
    if (params.rps_threshold) searchParams.set('rps_threshold', String(params.rps_threshold));
    if (params.rsi_period) searchParams.set('rsi_period', String(params.rsi_period));
    if (params.rsi_min !== undefined) searchParams.set('rsi_min', String(params.rsi_min));
    if (params.rsi_max !== undefined) searchParams.set('rsi_max', String(params.rsi_max));
    if (params.ma_period) searchParams.set('ma_period', params.ma_period);
    if (params.sector_code) searchParams.set('sector_code', params.sector_code);
    if (params.date) searchParams.set('date', params.date);
    if (params.search) searchParams.set('search', params.search);
    const qs = searchParams.toString();
    const response = await api.get<PullbackResponse>(`/pullback/scan${qs ? `?${qs}` : ''}`);
    return response.data;
  },

  async getStatus(): Promise<PullbackStatusResponse> {
    const response = await api.get<PullbackStatusResponse>('/pullback/status');
    return response.data;
  },
};
