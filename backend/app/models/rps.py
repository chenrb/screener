"""
backend/app/models/rps.py - RPS相关模型
"""
from pydantic import BaseModel
from typing import List, Optional, Dict


class RPSResult(BaseModel):
    """RPS结果"""
    code: str
    name: Optional[str] = None
    sector_name: Optional[str] = None
    rps10: Optional[float] = None
    rps20: Optional[float] = None
    rps50: Optional[float] = None
    rps120: Optional[float] = None
    rps250: Optional[float] = None


class StrongStocksResponse(BaseModel):
    """强势股响应"""
    date: str
    count: int
    stocks: List[RPSResult]


class RPSRequest(BaseModel):
    """RPS计算请求"""
    start_date: Optional[str] = "20230101"
    end_date: Optional[str] = None
    rps250_threshold: float = 90.0
    rps120_threshold: float = 90.0


class RPSHistoryPoint(BaseModel):
    """单个 RPS 历史数据点"""
    trade_date: str
    rps10: Optional[float] = None
    rps20: Optional[float] = None
    rps50: Optional[float] = None
    rps120: Optional[float] = None
    rps250: Optional[float] = None


class RPSHistoryResponse(BaseModel):
    """RPS 历史查询响应"""
    code: str
    count: int
    history: List[RPSHistoryPoint]


class RPSStatusResponse(BaseModel):
    """RPS 计算状态"""
    latest_rps_date: Optional[str] = None
    latest_quotes_date: Optional[str] = None
    total_rps_records: int = 0
    need_recalculate: bool = False
