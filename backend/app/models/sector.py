"""
backend/app/models/sector.py - 板块模型
"""
from pydantic import BaseModel
from typing import List, Optional


class Sector(BaseModel):
    """板块模型"""
    sector_code: str
    sector_name: str
    sector_type: Optional[str] = None


class SectorList(BaseModel):
    """板块列表"""
    sectors: List[Sector]
    total: int


class SectorStock(BaseModel):
    """板块股票"""
    sector_code: str
    sector_name: str
    stocks: List[str]
    count: int
