"""
backend/app/models/sync.py - 同步任务模型
"""
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from enum import Enum


class TaskStatus(str, Enum):
    """任务状态"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class SyncTaskRequest(BaseModel):
    """同步任务请求"""
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    force: bool = False
    max_workers: Optional[int] = 5


class SingleStockSyncRequest(BaseModel):
    """单只股票同步请求"""
    start_date: Optional[str] = None
    end_date: Optional[str] = None


class TaskResponse(BaseModel):
    """任务响应"""
    task_id: str
    status: TaskStatus


class TaskDetail(BaseModel):
    """任务详情"""
    task_id: str
    task_type: str
    status: TaskStatus
    progress: int = 0
    message: str = ""
    error: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None


class SyncStatusResponse(BaseModel):
    """同步状态响应"""
    stocks_count: int
    quotes_count: int
    latest_trade_date: Optional[str]
    last_sync_date: Optional[str]
