// RPS 数据 Hook
import { useState, useCallback } from 'react';
import type { StrongStocksResponse } from '../types/rps';
import { rpsService } from '../services/rpsService';

export function useRPSData() {
  const [data, setData] = useState<StrongStocksResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchStrongStocks = useCallback(
    async (rps250Threshold = 90, rps120Threshold = 90, date?: string) => {
      setLoading(true);
      setError(null);
      try {
        const result = await rpsService.getStrongStocks(
          rps250Threshold,
          rps120Threshold,
          date
        );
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
