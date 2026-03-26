"""
backend/app/api/v1/rps.py - RPS策略API
"""
from fastapi import APIRouter, Query, HTTPException
from datetime import datetime
from typing import Optional

from app.core.database import get_db
from app.core.rps import multi_period_rps, filter_strong_stocks, get_rps_for_stock
from app.core.baostock import login, logout
from app.models.rps import RPSResult, StrongStocksResponse, RPSRequest

router = APIRouter()


@router.post("/calculate")
async def calculate_rps(request: RPSRequest):
    """计算RPS（触发计算，不返回结果）"""
    # 这里只返回任务状态，实际计算通过同步任务完成
    return {
        "message": "RPS计算需要先同步数据",
        "hint": "请使用 /sync/daily-quotes 接口同步数据后再查询"
    }


@router.get("/strong-stocks", response_model=StrongStocksResponse)
async def get_strong_stocks(
    rps250_threshold: float = Query(90, ge=0, le=100),
    rps120_threshold: float = Query(90, ge=0, le=100),
    date: Optional[str] = Query(None, pattern=r"^\d{8}$")
):
    """获取强势股列表"""
    db = get_db()

    end_date = date or datetime.now().strftime('%Y%m%d')

    codes = db.get_all_stock_codes()
    if not codes:
        raise HTTPException(status_code=404, detail="数据库中无股票数据")

    price_data = db.load_price_data(codes, start_date="20230101", end_date=end_date)

    if price_data.empty:
        raise HTTPException(status_code=404, detail="无价格数据，请先同步")

    rps_results = multi_period_rps(price_data, periods=[10, 20, 50, 120, 250])

    strong_codes, latest_date = filter_strong_stocks(
        rps_results,
        rps250_threshold=rps250_threshold,
        rps120_threshold=rps120_threshold
    )

    stocks_df = db.get_stock_list()
    results = []

    for code in strong_codes:
        row = stocks_df[stocks_df['code'] == code]
        rps_values = get_rps_for_stock(rps_results, code)

        results.append(RPSResult(
            code=code,
            name=row.iloc[0]['name'] if not row.empty else '',
            industry=row.iloc[0].get('industry', '') if not row.empty else '',
            rps10=rps_values.get('RPS10') if rps_values else None,
            rps20=rps_values.get('RPS20') if rps_values else None,
            rps50=rps_values.get('RPS50') if rps_values else None,
            rps120=rps_values.get('RPS120') if rps_values else None,
            rps250=rps_values.get('RPS250') if rps_values else None
        ))

    return StrongStocksResponse(
        date=latest_date,
        count=len(results),
        stocks=results
    )


@router.get("/results/{date}")
async def get_rps_by_date(date: str):
    """获取指定日期的RPS结果（需要先计算）"""
    # TODO: 实现历史RPS结果查询
    raise HTTPException(status_code=501, detail="功能开发中")
