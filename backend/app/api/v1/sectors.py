"""
backend/app/api/v1/sectors.py - 板块数据API
"""
from fastapi import APIRouter, HTTPException
from typing import List

from app.core.database import get_db
from app.models.sector import Sector, SectorList, SectorStock

router = APIRouter()


@router.get("", response_model=SectorList)
async def get_sectors():
    """获取所有板块"""
    db = get_db()
    sectors = db.get_all_sectors()

    sector_list = [
        Sector(
            sector_code=s[0],
            sector_name=s[1],
            sector_type=s[2] if len(s) > 2 else None
        )
        for s in sectors
    ]

    return SectorList(sectors=sector_list, total=len(sector_list))


@router.get("/{sector_code}/stocks", response_model=SectorStock)
async def get_sector_stocks(sector_code: str):
    """获取板块内的股票"""
    db = get_db()

    sectors = db.get_all_sectors()
    sector_info = next((s for s in sectors if s[0] == sector_code), None)

    if not sector_info:
        raise HTTPException(status_code=404, detail="板块不存在")

    stocks = db.get_stocks_by_sector(sector_code)

    return SectorStock(
        sector_code=sector_code,
        sector_name=sector_info[1],
        stocks=stocks,
        count=len(stocks)
    )
