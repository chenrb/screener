"""
backend/app/api/v1/rsi.py - RSI 信号 API
"""
from fastapi import APIRouter, Query, HTTPException, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from datetime import date as date_type
from typing import Optional

from app.core.database import get_db_session
from app.core.models import (
    StockList as StockListModel,
    DailyQuote as DailyQuoteModel,
    StockSector as StockSectorModel,
    SectorList as SectorListModel,
    RsiDaily as RsiDailyModel,
)
from app.models.rsi import (
    RSISignalResult, RSISignalsResponse,
    RSIHistoryPoint, RSIHistoryResponse, RSIStatusResponse,
)
from app.core.rsi import detect_signals_for_stock

router = APIRouter()


def _parse_date(date_str: str) -> date_type:
    clean = date_str.replace('-', '')
    return date_type(int(clean[:4]), int(clean[4:6]), int(clean[6:8]))


@router.get("/signals", response_model=RSISignalsResponse)
async def get_rsi_signals(
    signal_type: Optional[str] = Query("all", pattern=r"^(all|golden_cross|strong_golden|rejected_death_cross|oversold|overbought)$"),
    rsi_above_50: Optional[bool] = Query(None),
    date: Optional[str] = Query(None, pattern=r"^\d{4}-?\d{2}-?\d{2}$"),
    sector_code: Optional[str] = Query(None, description="按行业板块筛选"),
    session: AsyncSession = Depends(get_db_session),
):
    # Determine target date: find the most recent trading day <= requested date
    if date:
        target_date = _parse_date(date)
        result = await session.execute(
            select(func.max(RsiDailyModel.trade_date))
            .where(RsiDailyModel.trade_date <= target_date)
        )
        target_date = result.scalar()
    else:
        result = await session.execute(
            select(func.max(RsiDailyModel.trade_date))
        )
        target_date = result.scalar()

    if not target_date:
        raise HTTPException(status_code=404, detail="无 RSI 数据，请先同步并计算")

    # Get last 3 distinct dates for signal detection
    date_result = await session.execute(
        select(RsiDailyModel.trade_date)
        .distinct()
        .order_by(RsiDailyModel.trade_date.desc())
        .limit(3)
    )
    recent_dates = [row[0] for row in date_result.all()]

    # Load RSI rows for recent dates
    rsi_rows_map = {}
    for d in recent_dates:
        result = await session.execute(
            select(RsiDailyModel).where(RsiDailyModel.trade_date == d)
        )
        rows = {row.code: row for row in result.scalars().all()}
        rsi_rows_map[d] = rows

    if target_date not in rsi_rows_map or not rsi_rows_map[target_date]:
        raise HTTPException(status_code=404, detail=f"{target_date} 无 RSI 数据")

    target_rows = rsi_rows_map[target_date]

    # Build signal results
    results = []
    for code, row in target_rows.items():
        if row.rsi14 is None or row.rsi6 is None:
            continue

        # Collect RSI values for signal detection (sorted ascending by date)
        dates_list = sorted(recent_dates)
        valid_rsi6 = []
        valid_rsi14 = []
        for d in dates_list:
            if code in rsi_rows_map.get(d, {}):
                r = rsi_rows_map[d][code]
                if r.rsi6 is not None and r.rsi14 is not None:
                    valid_rsi6.append(r.rsi6)
                    valid_rsi14.append(r.rsi14)

        signal = detect_signals_for_stock(dates_list, valid_rsi6, valid_rsi14)

        # Apply filters
        if signal_type != "all" and signal != signal_type:
            continue
        if rsi_above_50 is True and row.rsi14 <= 50:
            continue
        if rsi_above_50 is False and row.rsi14 >= 50:
            continue

        results.append((code, row, signal))

    # Filter by sector if specified
    if sector_code and results:
        codes = [r[0] for r in results]
        sector_result = await session.execute(
            select(StockSectorModel.code).where(
                StockSectorModel.sector_code == sector_code
            )
        )
        sector_codes = {row[0] for row in sector_result.all()}
        results = [r for r in results if r[0] in sector_codes]

    if not results:
        return RSISignalsResponse(
            date=target_date.strftime('%Y%m%d'),
            count=0,
            stocks=[],
        )

    # Get stock info
    codes = [r[0] for r in results]
    stocks_result = await session.execute(
        select(StockListModel).where(StockListModel.code.in_(codes))
    )
    stock_rows = {row.code: row for row in stocks_result.scalars().all()}

    # Get sector info
    sector_result = await session.execute(
        select(StockSectorModel.code, SectorListModel.sector_name)
        .join(SectorListModel, StockSectorModel.sector_code == SectorListModel.sector_code)
        .where(StockSectorModel.code.in_(codes))
    )
    sector_map = {}
    for row in sector_result.all():
        if row.code not in sector_map:
            sector_map[row.code] = row.sector_name

    # Build response
    signal_results = []
    for code, row, signal in results:
        stock = stock_rows.get(code)
        signal_results.append(
            RSISignalResult(
                code=code,
                name=stock.name if stock else "",
                sector_name=sector_map.get(code, ""),
                rsi6=row.rsi6,
                rsi14=row.rsi14,
                signal=signal,
                is_above_50=row.rsi14 > 50 if row.rsi14 else False,
            )
        )

    return RSISignalsResponse(
        date=target_date.strftime('%Y%m%d'),
        count=len(signal_results),
        stocks=signal_results,
    )


@router.get("/stock/{code}/history", response_model=RSIHistoryResponse)
async def get_stock_rsi_history(
    code: str,
    session: AsyncSession = Depends(get_db_session),
):
    result = await session.execute(
        select(RsiDailyModel)
        .where(RsiDailyModel.code == code)
        .order_by(RsiDailyModel.trade_date)
    )
    rows = result.scalars().all()

    history = [
        RSIHistoryPoint(
            trade_date=row.trade_date.strftime('%Y%m%d'),
            rsi6=row.rsi6,
            rsi14=row.rsi14,
        )
        for row in rows
    ]

    return RSIHistoryResponse(code=code, count=len(history), history=history)


@router.get("/status", response_model=RSIStatusResponse)
async def get_rsi_status(
    session: AsyncSession = Depends(get_db_session),
):
    rsi_max = await session.execute(select(func.max(RsiDailyModel.trade_date)))
    rsi_latest = rsi_max.scalar()

    quotes_max = await session.execute(select(func.max(DailyQuoteModel.trade_date)))
    quotes_latest = quotes_max.scalar()

    total = await session.execute(select(func.count()).select_from(RsiDailyModel))
    total_records = total.scalar() or 0

    need_recalculate = (
        quotes_latest is not None
        and (rsi_latest is None or rsi_latest < quotes_latest)
    )

    return RSIStatusResponse(
        latest_rsi_date=rsi_latest.strftime('%Y%m%d') if rsi_latest else None,
        latest_quotes_date=quotes_latest.strftime('%Y%m%d') if quotes_latest else None,
        total_rsi_records=total_records,
        need_recalculate=need_recalculate,
    )
