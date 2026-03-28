"""
backend/app/api/v1/stats.py - 统计信息API
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.core.database import get_db_session
from app.core.models import (
    StockList as StockListModel,
    DailyQuote as DailyQuoteModel,
    SectorList as SectorListModel,
    StockSector as StockSectorModel,
)

router = APIRouter()


@router.get("/overview")
async def get_stats_overview(session: AsyncSession = Depends(get_db_session)):
    """获取数据库统计概览"""
    quotes_count = (
        await session.execute(select(func.count()).select_from(DailyQuoteModel))
    ).scalar() or 0

    stocks_count = (
        await session.execute(select(func.count()).select_from(StockListModel))
    ).scalar() or 0

    sectors_count = (
        await session.execute(select(func.count()).select_from(SectorListModel))
    ).scalar() or 0

    latest_trade_date_result = await session.execute(
        select(func.max(DailyQuoteModel.trade_date))
    )
    latest_trade_date = latest_trade_date_result.scalar()
    latest_date_str = latest_trade_date.strftime("%Y%m%d") if latest_trade_date else None

    return {
        "quotes_count": quotes_count,
        "stocks_count": stocks_count,
        "sectors_count": sectors_count,
        "latest_trade_date": latest_date_str,
    }


@router.get("/industry-distribution")
async def get_industry_distribution(session: AsyncSession = Depends(get_db_session)):
    """获取行业分布（基于板块关联数据）"""
    query = (
        select(SectorListModel.sector_name, func.count(StockSectorModel.id).label("count"))
        .join(StockSectorModel, StockSectorModel.sector_code == SectorListModel.sector_code)
        .group_by(SectorListModel.sector_name)
        .order_by(func.count().desc())
    )
    result = await session.execute(query)
    rows = result.all()

    distribution = [
        {"industry": row.sector_name or "未分类", "count": row.count}
        for row in rows
    ]

    return {
        "distribution": distribution,
        "total_industries": len(distribution),
    }
