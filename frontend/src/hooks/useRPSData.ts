// RPS 数据 Hook
import { useState, useCallback } from 'react';
import type { StrongStocksResponse } from '../types/rps';
import { rpsService } from '../services/rpsService';

export interface RPSFilterParams {
  rps250?: number;
  rps120?: number;
  rps50?: number;
  rps20?: number;
  rps10?: number;
  date?: string;
  sector_code?: string;
}

export function useRPSData() {
  const [data, setData] = useState<StrongStocksResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchStrongStocks = useCallback(
    async (params: RPSFilterParams) => {
      setLoading(true);
      setError(null);
      try {
        const result = await rpsService.getStrongStocks(params);
        setData(result);
      } catch (e) {
        setError(e instanceof Error ? e.message : '获取数据失败');
      } finally {
        setLoading(false);
      }
    },
    []
  );

  return {
    data,
    loading,
    error,
    fetchStrongStocks,
  };
}
