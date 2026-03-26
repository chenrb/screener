// 同步任务服务
import api from './api';
import type { TaskResponse, TaskDetail, SyncStatus } from '../types/sync';

export const syncService = {
  // 触发股票列表同步
  async syncStockList(force = false): Promise<TaskResponse> {
    const response = await api.post<TaskResponse>(`/sync/stock-list?force=${force}`);
    return response.data;
  },

  // 触发日线数据同步
  async syncDailyQuotes(params: {
    start_date?: string;
    end_date?: string;
    force?: boolean;
    max_workers?: number;
  }): Promise<TaskResponse> {
    const response = await api.post<TaskResponse>('/sync/daily-quotes', params);
    return response.data;
  },

  // 触发板块数据同步
  async syncSectors(): Promise<TaskResponse> {
    const response = await api.post<TaskResponse>('/sync/sectors');
    return response.data;
  },

  // 获取同步状态
  async getSyncStatus(): Promise<SyncStatus> {
    const response = await api.get<SyncStatus>('/sync/status');
    return response.data;
  },

  // 获取任务详情
  async getTaskStatus(taskId: string): Promise<TaskDetail> {
    const response = await api.get<TaskDetail>(`/sync/status/${taskId}`);
    return response.data;
  },

  // 获取同步历史
  async getSyncHistory() {
    const response = await api.get('/sync/history');
    return response.data;
  },

  // 取消任务
  async cancelTask(taskId: string) {
    const response = await api.post(`/sync/cancel/${taskId}`);
    return response.data;
  },
};
