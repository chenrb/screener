"""
backend/app/api/v1/rps.py - RPS策略API
"""
from fastapi import APIRouter, Query, HTTPException, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from datetime import date as date_type
from typing import Optional

from app.core.database import get_db_session


def _parse_date(date_str: str) -> date_type:
    """解析日期字符串，支持 2026-03-27 和 20260327 两种格式"""
    clean = date_str.replace('-', '')
    return date_type(int(clean[:4]), int(clean[4:6]), int(clean[6:8]))
from app.core.models import (
    StockList as StockListModel,
    DailyQuote as DailyQuoteModel,
    StockSector as StockSectorModel,
    SectorList as SectorListModel,
    RpsDaily as RpsDailyModel,
)
from app.models.rps import (
    RPSResult, StrongStocksResponse, RPSRequest,
    RPSHistoryPoint, RPSHistoryResponse, RPSStatusResponse,
)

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
    rps250_threshold: float = Query(0, ge=0, le=100),
    rps120_threshold: float = Query(0, ge=0, le=100),
    rps50_threshold: float = Query(0, ge=0, le=100),
    rps20_threshold: float = Query(0, ge=0, le=100),
    rps10_threshold: float = Query(0, ge=0, le=100),
    date: Optional[str] = Query(None, pattern=r"^\d{4}-?\d{2}-?\d{2}$"),
    sector_code: Optional[str] = Query(None, description="按行业板块筛选"),
    session: AsyncSession = Depends(get_db_session),
):
    """
    获取强势股列表（多周期组合筛选）

    各周期阈值均需同时满足（AND 关系）。阈值为 0 表示该周期不参与筛选。

    - **rps250_threshold**: RPS250 阈值，默认 90
    - **rps120_threshold**: RPS120 阈值，默认 90
    - **rps50_threshold**: RPS50 阈值，默认 0（不筛选）
    - **rps20_threshold**: RPS20 阈值，默认 0（不筛选）
    - **rps10_threshold**: RPS10 阈值，默认 0（不筛选）
    - **date**: 截止日期，格式 YYYY-MM-DD 或 YYYYMMDD，默认最新计算日期

    示例: `/rps/strong-stocks?rps250_threshold=90&rps120_threshold=90&rps50_threshold=80`
    """
    # Determine target date: find the most recent trading day <= requested date
    if date:
        target_date = _parse_date(date)
        result = await session.execute(
            select(func.max(RpsDailyModel.trade_date))
            .where(RpsDailyModel.trade_date <= target_date)
        )
        target_date = result.scalar()
    else:
        result = await session.execute(
            select(func.max(RpsDailyModel.trade_date))
        )
        target_date = result.scalar()

    if not target_date:
        raise HTTPException(status_code=404, detail="无 RPS 数据，请先同步并计算")

    # Load all RPS rows for target date
    result = await session.execute(
        select(RpsDailyModel).where(RpsDailyModel.trade_date == target_date)
    )
    rps_rows = result.scalars().all()

    if not rps_rows:
        raise HTTPException(status_code=404, detail=f"{target_date} 无 RPS 数据")

    # Build thresholds dict (0 = skip)
    thresholds = {}
    if rps250_threshold > 0:
        thresholds["rps250"] = rps250_threshold
    if rps120_threshold > 0:
        thresholds["rps120"] = rps120_threshold
    if rps50_threshold > 0:
        thresholds["rps50"] = rps50_threshold
    if rps20_threshold > 0:
        thresholds["rps20"] = rps20_threshold
    if rps10_threshold > 0:
        thresholds["rps10"] = rps10_threshold

    # Filter strong stocks
    strong_codes = []
    for row in rps_rows:
        passed = True
        for field, threshold in thresholds.items():
            val = getattr(row, field, None)
            if val is None or val < threshold:
                passed = False
                break
        if passed:
            strong_codes.append(row.code)

    # Filter by sector if specified
    if sector_code and strong_codes:
        sector_result = await session.execute(
            select(StockSectorModel.code).where(
                StockSectorModel.sector_code == sector_code
            )
        )
        sector_codes = {row[0] for row in sector_result.all()}
        strong_codes = [c for c in strong_codes if c in sector_codes]

    # Get stock info
    stocks_result = await session.execute(
        select(StockListModel).where(StockListModel.code.in_(strong_codes))
    )
    stock_rows = {row.code: row for row in stocks_result.scalars().all()}

    # Get sector info
    sector_result = await session.execute(
        select(StockSectorModel.code, SectorListModel.sector_name)
        .join(SectorListModel, StockSectorModel.sector_code == SectorListModel.sector_code)
        .where(StockSectorModel.code.in_(strong_codes))
    )
    sector_map = {}
    for row in sector_result.all():
        if row.code not in sector_map:
            sector_map[row.code] = row.sector_name

    # Build response
    rps_map = {row.code: row for row in rps_rows}

    results = []
    for code in strong_codes:
        stock = stock_rows.get(code)
        rps = rps_map[code]
        results.append(
            RPSResult(
                code=code,
                name=stock.name if stock else "",
                sector_name=sector_map.get(code, ""),
                rps10=rps.rps10,
                rps20=rps.rps20,
                rps50=rps.rps50,
                rps120=rps.rps120,
                rps250=rps.rps250,
            )
        )

    date_str = target_date.strftime('%Y%m%d') if hasattr(target_date, 'strftime') else str(target_date)
    return StrongStocksResponse(date=date_str, count=len(results), stocks=results)


@router.get("/results/{date}")
async def get_rps_by_date(date: str):
    """获取指定日期的RPS结果（需要先计算）"""
    raise HTTPException(status_code=501, detail="功能开发中")


@router.get("/stock/{code}/history", response_model=RPSHistoryResponse)
async def get_stock_rps_history(
    code: str,
    session: AsyncSession = Depends(get_db_session),
):
    """获取单只股票的历史 RPS 数据（用于画线）"""
    result = await session.execute(
        select(RpsDailyModel)
        .where(RpsDailyModel.code == code)
        .order_by(RpsDailyModel.trade_date)
    )
    rows = result.scalars().all()

    history = [
        RPSHistoryPoint(
            trade_date=row.trade_date.strftime('%Y%m%d'),
            rps10=row.rps10,
            rps20=row.rps20,
            rps50=row.rps50,
            rps120=row.rps120,
            rps250=row.rps250,
        )
        for row in rows
    ]

    return RPSHistoryResponse(code=code, count=len(history), history=history)


@router.get("/status", response_model=RPSStatusResponse)
async def get_rps_status(
    session: AsyncSession = Depends(get_db_session),
):
    """获取 RPS 计算状态"""
    rps_max = await session.execute(select(func.max(RpsDailyModel.trade_date)))
    rps_latest = rps_max.scalar()

    quotes_max = await session.execute(select(func.max(DailyQuoteModel.trade_date)))
    quotes_latest = quotes_max.scalar()

    total = await session.execute(select(func.count()).select_from(RpsDailyModel))
    total_records = total.scalar() or 0

    need_recalculate = (
        quotes_latest is not None
        and (rps_latest is None or rps_latest < quotes_latest)
    )

    return RPSStatusResponse(
        latest_rps_date=rps_latest.strftime('%Y%m%d') if rps_latest else None,
        latest_quotes_date=quotes_latest.strftime('%Y%m%d') if quotes_latest else None,
        total_rps_records=total_records,
        need_recalculate=need_recalculate,
    )
