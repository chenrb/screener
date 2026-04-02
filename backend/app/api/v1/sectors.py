"""
backend/app/api/v1/sectors.py - 板块数据API
"""
from fastapi import APIRouter, HTTPException, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional

from app.core.database import get_db_session
from app.core.models import SectorList as SectorListModel, StockSector as StockSectorModel
from app.models.sector import Sector, SectorList, SectorStock

router = APIRouter()


@router.get("", response_model=SectorList)
async def get_sectors(
    sector_type: Optional[str] = Query(None, description="按板块类型过滤"),
    session: AsyncSession = Depends(get_db_session),
):
    """获取所有板块"""
    query = select(SectorListModel)
    if sector_type:
        query = query.where(SectorListModel.sector_type == sector_type)
    result = await session.execute(query)
    rows = result.scalars().all()

    sector_list = [
        Sector(
            sector_code=row.sector_code,
            sector_name=row.sector_name,
            sector_type=row.sector_type,
        )
        for row in rows
    ]

    return SectorList(sectors=sector_list, total=len(sector_list))


@router.get("/{sector_code}/stocks", response_model=SectorStock)
async def get_sector_stocks(
    sector_code: str,
    session: AsyncSession = Depends(get_db_session),
):
    """获取板块内的股票"""
    sector_row = await session.get(SectorListModel, sector_code)

    if not sector_row:
        raise HTTPException(status_code=404, detail="板块不存在")

    query = select(StockSectorModel.code).where(
        StockSectorModel.sector_code == sector_code
    )
    result = await session.execute(query)
    stock_codes = [row[0] for row in result.all()]

    return SectorStock(
        sector_code=sector_code,
        sector_name=sector_row.sector_name,
        stocks=stock_codes,
        count=len(stock_codes),
    )
