"""
backend/app/api/v1/stocks.py - 股票数据API
"""
from fastapi import APIRouter, Query, HTTPException
from typing import List, Optional

from app.core.database import get_db
from app.models.stock import Stock, StockList, StockHistory

router = APIRouter()


@router.get("", response_model=StockList)
async def get_stocks(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    industry: Optional[str] = Query(None)
):
    """获取股票列表"""
    db = get_db()
    df = db.get_stock_list()

    if df is None or df.empty:
        return StockList(stocks=[], total=0)

    if industry:
        df = df[df['industry'].str.contains(industry, na=False, case=False)]

    total = len(df)
    df = df.iloc[skip:skip + limit]

    stocks = [
        Stock(
            code=row['code'],
            name=row.get('name', ''),
            industry=row.get('industry', ''),
            industry_classification=row.get('industry_classification', '')
        )
        for _, row in df.iterrows()
    ]

    return StockList(stocks=stocks, total=total)


@router.get("/{code}", response_model=Stock)
async def get_stock(code: str):
    """获取股票详情"""
    db = get_db()
    stock = db.get_stock_by_code(code)

    if stock is None:
        raise HTTPException(status_code=404, detail="股票不存在")

    return Stock(**stock)


@router.get("/{code}/history", response_model=StockHistory)
async def get_stock_history(
    code: str,
    start_date: str = Query(..., pattern=r"^\d{8}$"),
    end_date: str = Query(..., pattern=r"^\d{8}$")
):
    """获取股票历史行情"""
    db = get_db()
    df = db.load_price_data([code], start_date, end_date)

    if df.empty:
        raise HTTPException(status_code=404, detail="无历史数据")

    history = [
        {"date": date.strftime('%Y%m%d'), "close": float(df.loc[date, code])}
        for date in df.index
    ]

    return StockHistory(code=code, history=history)


@router.get("/search")
async def search_stocks(keyword: str = Query(..., min_length=1)):
    """搜索股票"""
    db = get_db()
    df = db.get_stock_list()

    if df is None or df.empty:
        return {"stocks": []}

    mask = (
        df['code'].str.contains(keyword, na=False) |
        df['name'].str.contains(keyword, na=False)
    )
    df = df[mask].head(20)

    stocks = [
        {"code": row['code'], "name": row.get('name', ''), "industry": row.get('industry', '')}
        for _, row in df.iterrows()
    ]

    return {"stocks": stocks}
