"""
backend/app/models/stock.py - 股票相关模型
"""
from pydantic import BaseModel
from typing import List, Optional


class Stock(BaseModel):
    """股票模型"""
    code: str
    name: Optional[str] = None
    industry: Optional[str] = None
    industry_classification: Optional[str] = None


class StockList(BaseModel):
    """股票列表"""
    stocks: List[Stock]
    total: int


class StockHistoryItem(BaseModel):
    """历史行情项"""
    date: str
    close: float


class StockHistory(BaseModel):
    """股票历史行情"""
    code: str
    history: List[StockHistoryItem]
