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
