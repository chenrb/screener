// 强势回调数据 Hook
import { useState, useCallback } from 'react';
import type { PullbackResponse } from '../types/pullback';
import { pullbackService } from '../services/pullbackService';
import type { PullbackFilterParams } from '../services/pullbackService';

export function usePullbackData() {
  const [data, setData] = useState<PullbackResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchPullback = useCallback(
    async (params: PullbackFilterParams) => {
      setLoading(true);
      setError(null);
      try {
        const result = await pullbackService.getScan(params);
        setData(result);
      } catch (e) {
        setError(e instanceof Error ? e.message : '获取数据失败');
      } finally {
        setLoading(false);
      }
    },
    [],
  );

  return {
    data,
    loading,
    error,
    fetchPullback,
  };
}
