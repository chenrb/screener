"""
backend/app/api/v1/rps.py - RPS策略API
"""
import pandas as pd
from fastapi import APIRouter, Query, HTTPException, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from datetime import datetime
from typing import Optional

from app.core.database import get_db_session, engine
from app.core.models import (
    StockList as StockListModel,
    DailyQuote as DailyQuoteModel,
    StockSector as StockSectorModel,
    SectorList as SectorListModel,
)
from app.core.rps import multi_period_rps, filter_strong_stocks, get_rps_for_stock
from app.models.rps import RPSResult, StrongStocksResponse, RPSRequest

router = APIRouter()


@router.post("/calculate")
async def calculate_rps(request: RPSRequest):
    """计算RPS（触发计算，不返回结果）"""
    return {
        "message": "RPS计算需要先同步数据",
        "hint": "请使用 /sync/daily-quotes 接口同步数据后再查询",
    }


@router.get("/strong-stocks", response_model=StrongStocksResponse)
async def get_strong_stocks(
    rps250_threshold: float = Query(90, ge=0, le=100),
    rps120_threshold: float = Query(90, ge=0, le=100),
    date: Optional[str] = Query(None, pattern=r"^\d{8}$"),
    session: AsyncSession = Depends(get_db_session),
):
    """获取强势股列表"""
    end_date = date or datetime.now().strftime("%Y%m%d")

    # Get all stock codes
    codes_result = await session.execute(select(StockListModel.code))
    codes = [row[0] for row in codes_result.all()]

    if not codes:
        raise HTTPException(status_code=404, detail="数据库中无股票数据")

    # Load price data using sync engine for pandas pivot
    from datetime import date as date_type

    start_dt = date_type(2023, 1, 1)
    end_dt = date_type(
        int(end_date[:4]), int(end_date[4:6]), int(end_date[6:8])
    )

    price_query = (
        select(DailyQuoteModel.code, DailyQuoteModel.trade_date, DailyQuoteModel.close)
        .where(DailyQuoteModel.code.in_(codes))
        .where(DailyQuoteModel.trade_date >= start_dt)
        .where(DailyQuoteModel.trade_date <= end_dt)
        .order_by(DailyQuoteModel.trade_date)
    )
    price_data = pd.read_sql(price_query, engine.sync_engine)

    if price_data.empty:
        raise HTTPException(status_code=404, detail="无价格数据，请先同步")

    # Pivot to wide format
    price_data = price_data.pivot(
        index="trade_date", columns="code", values="close"
    )

    rps_results = multi_period_rps(price_data, periods=[10, 20, 50, 120, 250])

    strong_codes, latest_date = filter_strong_stocks(
        rps_results,
        rps250_threshold=rps250_threshold,
        rps120_threshold=rps120_threshold,
    )

    # Get stock info for strong codes
    stocks_result = await session.execute(
        select(StockListModel).where(StockListModel.code.in_(strong_codes))
    )
    stock_rows = {row.code: row for row in stocks_result.scalars().all()}

    # Get sector info for strong codes (one sector per stock, pick first)
    sector_result = await session.execute(
        select(
            StockSectorModel.code,
            SectorListModel.sector_name,
        )
        .join(SectorListModel, StockSectorModel.sector_code == SectorListModel.sector_code)
        .where(StockSectorModel.code.in_(strong_codes))
    )
    sector_map = {}
    for row in sector_result.all():
        if row.code not in sector_map:
            sector_map[row.code] = row.sector_name

    results = []
    for code in strong_codes:
        row = stock_rows.get(code)
        rps_values = get_rps_for_stock(rps_results, code)

        results.append(
            RPSResult(
                code=code,
                name=row.name if row else "",
                sector_name=sector_map.get(code, ""),
                rps10=rps_values.get("RPS10") if rps_values else None,
                rps20=rps_values.get("RPS20") if rps_values else None,
                rps50=rps_values.get("RPS50") if rps_values else None,
                rps120=rps_values.get("RPS120") if rps_values else None,
                rps250=rps_values.get("RPS250") if rps_values else None,
            )
        )

    return StrongStocksResponse(date=latest_date, count=len(results), stocks=results)


@router.get("/results/{date}")
async def get_rps_by_date(date: str):
    """获取指定日期的RPS结果（需要先计算）"""
    raise HTTPException(status_code=501, detail="功能开发中")
