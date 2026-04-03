"""
backend/app/models/pullback.py - 强势回调选股 Pydantic 模型
"""
from pydantic import BaseModel
from typing import List, Optional
from enum import Enum


class PullbackPeriod(str, Enum):
    MA5 = "ma5"
    MA10 = "ma10"
    MA20 = "ma20"
    MA30 = "ma30"


class PullbackResult(BaseModel):
    """强势回调选股结果"""
    code: str
    name: Optional[str] = None
    sector_name: Optional[str] = None
    rps_value: Optional[float] = None
    rsi_value: Optional[float] = None
    ma_type: Optional[str] = None
    ma_value: Optional[float] = None
    close: Optional[float] = None
    pct_chg: Optional[float] = None
    pct_chg_5d: Optional[float] = None
    pct_chg_10d: Optional[float] = None
    volume_ratio: Optional[float] = None
    is_pullback: bool = False


class PullbackResponse(BaseModel):
    """强势回调筛选响应"""
    date: str
    count: int
    stocks: List[PullbackResult]


class PullbackStatusResponse(BaseModel):
    """强势回调数据状态"""
    latest_quotes_date: Optional[str] = None
    latest_rps_date: Optional[str] = None
    latest_rsi_date: Optional[str] = None
    latest_ma_date: Optional[str] = None
    total_rps_records: int = 0
    total_rsi_records: int = 0
    total_ma_records: int = 0
