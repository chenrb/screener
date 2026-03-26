// 股票数据服务
import api from './api';
import type { StockList, StockHistory } from '../types/stock';

export const stockService = {
  // 获取股票列表
  async getStocks(skip = 0, limit = 100, industry?: string): Promise<StockList> {
    const params = new URLSearchParams({
      skip: String(skip),
      limit: String(limit),
    });
    if (industry) {
      params.append('industry', industry);
    }
    const response = await api.get<StockList>(`/stocks?${params}`);
    return response.data;
  },

  // 获取股票详情
  async getStock(code: string) {
    const response = await api.get(`/stocks/${code}`);
    return response.data;
  },

  // 获取股票历史
  async getStockHistory(code: string, startDate: string, endDate: string): Promise<StockHistory> {
    const response = await api.get<StockHistory>(
      `/stocks/${code}/history?start_date=${startDate}&end_date=${endDate}`
    );
    return response.data;
  },

  // 搜索股票
  async searchStocks(keyword: string) {
    const response = await api.get(`/stocks/search?keyword=${encodeURIComponent(keyword)}`);
    return response.data;
  },
};
