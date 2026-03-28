"""
backend/app/api/v1/stocks.py - 股票数据API
"""
from fastapi import APIRouter, Query, HTTPException, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, or_

from app.core.database import get_db_session
from app.core.models import StockList as StockListModel, DailyQuote as DailyQuoteModel
from app.models.stock import Stock, StockList, StockHistory

router = APIRouter()


@router.get("", response_model=StockList)
async def get_stocks(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    session: AsyncSession = Depends(get_db_session),
):
    """获取股票列表"""
    # Base query
    query = select(StockListModel)
    count_query = select(func.count()).select_from(StockListModel)

    # Get total count
    total_result = await session.execute(count_query)
    total = total_result.scalar() or 0

    # Get paginated results
    query = query.offset(skip).limit(limit)
    result = await session.execute(query)
    rows = result.scalars().all()

    stocks = [
        Stock(
            code=row.code,
            name=row.name or "",
        )
        for row in rows
    ]

    return StockList(stocks=stocks, total=total)


@router.get("/{code}", response_model=Stock)
async def get_stock(
    code: str,
    session: AsyncSession = Depends(get_db_session),
):
    """获取股票详情"""
    row = await session.get(StockListModel, code)

    if row is None:
        raise HTTPException(status_code=404, detail="股票不存在")

    return Stock(
        code=row.code,
        name=row.name or "",
    )


@router.get("/{code}/history", response_model=StockHistory)
async def get_stock_history(
    code: str,
    start_date: str = Query(..., pattern=r"^\d{4}-?\d{2}-?\d{2}$"),
    end_date: str = Query(..., pattern=r"^\d{4}-?\d{2}-?\d{2}$"),
    session: AsyncSession = Depends(get_db_session),
):
    """获取股票历史行情"""
    from datetime import date as date_type

    sd = start_date.replace('-', '')
    ed = end_date.replace('-', '')
    start_dt = date_type(int(sd[:4]), int(sd[4:6]), int(sd[6:8]))
    end_dt = date_type(int(ed[:4]), int(ed[4:6]), int(ed[6:8]))

    query = (
        select(DailyQuoteModel.trade_date, DailyQuoteModel.close)
        .where(DailyQuoteModel.code == code)
        .where(DailyQuoteModel.trade_date >= start_dt)
        .where(DailyQuoteModel.trade_date <= end_dt)
        .order_by(DailyQuoteModel.trade_date)
    )
    result = await session.execute(query)
    rows = result.all()

    if not rows:
        raise HTTPException(status_code=404, detail="无历史数据")

    history = [
        {"date": row.trade_date.strftime("%Y%m%d"), "close": float(row.close)}
        for row in rows
    ]

    return StockHistory(code=code, history=history)


@router.get("/search", response_model=None)
async def search_stocks(
    keyword: str = Query(..., min_length=1),
    session: AsyncSession = Depends(get_db_session),
):
    """搜索股票"""
    query = select(StockListModel).where(
        or_(
            StockListModel.code.contains(keyword),
            StockListModel.name.contains(keyword),
        )
    ).limit(20)

    result = await session.execute(query)
    rows = result.scalars().all()

    stocks = [
        {
            "code": row.code,
            "name": row.name or "",
        }
        for row in rows
    ]

    return {"stocks": stocks}
