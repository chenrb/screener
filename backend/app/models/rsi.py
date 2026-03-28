"""
backend/app/models/rsi.py - RSI 相关模型
"""
from pydantic import BaseModel
from typing import List, Optional
from enum import Enum


class SignalType(str, Enum):
    NONE = "none"
    GOLDEN_CROSS = "golden_cross"
    STRONG_GOLDEN = "strong_golden"
    DEATH_CROSS = "death_cross"
    REJECTED_DEATH_CROSS = "rejected_death_cross"
    OVERSOLD = "oversold"
    OVERBOUGHT = "overbought"


class RSISignalResult(BaseModel):
    """RSI 信号结果"""
    code: str
    name: Optional[str] = None
    sector_name: Optional[str] = None
    rsi6: Optional[float] = None
    rsi14: Optional[float] = None
    signal: SignalType = SignalType.NONE
    is_above_50: bool = False


class RSISignalsResponse(BaseModel):
    """RSI 信号列表响应"""
    date: str
    count: int
    stocks: List[RSISignalResult]


class RSIHistoryPoint(BaseModel):
    """单个 RSI 历史数据点"""
    trade_date: str
    rsi6: Optional[float] = None
    rsi14: Optional[float] = None


class RSIHistoryResponse(BaseModel):
    """RSI 历史查询响应"""
    code: str
    count: int
    history: List[RSIHistoryPoint]


class RSIStatusResponse(BaseModel):
    """RSI 计算状态"""
    latest_rsi_date: Optional[str] = None
    latest_quotes_date: Optional[str] = None
    total_rsi_records: int = 0
    need_recalculate: bool = False
