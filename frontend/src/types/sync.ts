// 同步任务相关类型
export type TaskStatus = 'pending' | 'running' | 'completed' | 'failed';

export interface SyncTaskRequest {
  start_date?: string;
  end_date?: string;
  force?: boolean;
  max_workers?: number;
}

export interface TaskResponse {
  task_id: string;
  status: TaskStatus;
}

export interface TaskDetail {
  task_id: string;
  task_type: string;
  status: TaskStatus;
  progress: number;
  message: string;
  error?: string;
  created_at?: string;
  completed_at?: string;
}

export interface SyncStatus {
  stocks_count: number;
  quotes_count: number;
  latest_trade_date: string | null;
  last_sync_date: string | null;
}

export interface ProgressMessage {
  task_id: string;
  task_type?: string;
  status: TaskStatus;
  progress: number;
  message: string;
  timestamp?: string;
  completed?: number;
  total?: number;
}
