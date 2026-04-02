// RSI 数据 Hook
import { useState, useCallback } from 'react';
import type { RSISignalsResponse } from '../types/rsi';
import { rsiService } from '../services/rsiService';

export function useRSIData() {
  const [data, setData] = useState<RSISignalsResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchSignals = useCallback(
    async (params: {
      signal_type?: string;
      rsi_above_50?: boolean;
      date?: string;
      sector_code?: string;
    } = {}) => {
      setLoading(true);
      setError(null);
      try {
        const result = await rsiService.getSignals(params);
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
    fetchSignals,
  };
}
