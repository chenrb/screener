"""
backend/app/api/v1/pullback.py - 强势回调选股 API
"""
from fastapi import APIRouter, Query, HTTPException, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, literal_column
from datetime import date as date_type, timedelta
from typing import Optional

from app.core.database import get_db_session
from app.core.models import (
    StockList as StockListModel,
    StockSector as StockSectorModel,
    SectorList as SectorListModel,
    RpsDaily as RpsDailyModel,
    RsiDaily as RsiDailyModel,
    MaDaily as MaDailyModel,
    DailyQuote as DailyQuoteModel,
)
from app.models.pullback import (
    PullbackResult, PullbackResponse, PullbackStatusResponse, PullbackPeriod,
)

router = APIRouter()

VALID_RPS_PERIODS = {10, 20, 50, 120, 250}
VALID_RSI_PERIODS = {6, 14}


def _parse_date(date_str: str) -> date_type:
    """解析日期字符串，支持 2026-03-27 和 20260327 两种格式"""
    clean = date_str.replace('-', '')
    return date_type(int(clean[:4]), int(clean[4:6]), int(clean[6:8]))


async def _get_target_date(session: AsyncSession, date: Optional[str]) -> date_type:
    """确定目标日期"""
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
    return target_date


async def _search_stocks(session: AsyncSession, search: str) -> list[str]:
    """按代码/名称搜索股票，返回匹配的 code 列表"""
    keywords = [kw.strip() for kw in search.split(',') if kw.strip()]
    if not keywords:
        return []
    conditions = []
    for kw in keywords:
        conditions.append(StockListModel.code.contains(kw))
        conditions.append(StockListModel.name.contains(kw))
    result = await session.execute(
        select(StockListModel.code).where(or_(*conditions))
    )
    return [row[0] for row in result.all()]


async def _get_multi_day_returns(
    session: AsyncSession, codes: list[str], target_date: date_type, days: int,
) -> dict[str, float | None]:
    """计算 N 个交易日前的涨跌幅 (close_today - close_nd_ago) / close_nd_ago * 100"""
    # 获取最近 N+1 个交易日
    dates_stmt = (
        select(DailyQuoteModel.trade_date)
        .where(DailyQuoteModel.trade_date <= target_date)
        .distinct()
        .order_by(DailyQuoteModel.trade_date.desc())
        .limit(days + 1)
    )
    dates_result = await session.execute(dates_stmt)
    trading_dates = [row[0] for row in dates_result.all()]

    if len(trading_dates) <= days:
        # 没有足够的历史数据
        return {code: None for code in codes}

    past_date = trading_dates[days]

    # 获取目标日收盘价
    close_today_stmt = (
        select(DailyQuoteModel.code, DailyQuoteModel.close)
        .where(DailyQuoteModel.trade_date == target_date)
        .where(DailyQuoteModel.code.in_(codes))
    )
    today_result = await session.execute(close_today_stmt)
    today_map = {}
    for row in today_result.all():
        if row.close is not None:
            today_map[row.code] = float(row.close)

    # 获取 N 日前收盘价
    close_past_stmt = (
        select(DailyQuoteModel.code, DailyQuoteModel.close)
        .where(DailyQuoteModel.trade_date == past_date)
        .where(DailyQuoteModel.code.in_(codes))
    )
    past_result = await session.execute(close_past_stmt)
    past_map = {}
    for row in past_result.all():
        if row.close is not None:
            past_map[row.code] = float(row.close)

    returns_map = {}
    for code in codes:
        c_today = today_map.get(code)
        c_past = past_map.get(code)
        if c_today is not None and c_past is not None and c_past > 0:
            returns_map[code] = round((c_today - c_past) / c_past * 100, 2)
        else:
            returns_map[code] = None
    return returns_map


async def _build_response(
    session: AsyncSession,
    codes: list[str],
    target_date: date_type,
    rps_field: str,
    rsi_field: str,
    ma_col: str,
    rps_map: dict | None = None,
    rsi_map: dict | None = None,
    ma_map: dict | None = None,
    is_pullback: bool = False,
) -> PullbackResponse:
    """构建统一响应，附带 RPS/RSI/MA/成交量/涨跌幅数据"""
    if not codes:
        return PullbackResponse(
            date=target_date.strftime('%Y%m%d'), count=0, stocks=[]
        )

    code_set = set(codes)

    # RPS data (if not provided)
    if rps_map is None:
        rps_stmt = (
            select(
                RpsDailyModel.code,
                literal_column(rps_field).label("rps_val"),
            )
            .where(RpsDailyModel.trade_date == target_date)
            .where(RpsDailyModel.code.in_(code_set))
        )
        rps_result = await session.execute(rps_stmt)
        rps_map = {}
        for row in rps_result.all():
            if row.rps_val is not None:
                rps_map[row.code] = float(row.rps_val)

    # RSI data (if not provided)
    if rsi_map is None:
        rsi_stmt = (
            select(
                RsiDailyModel.code,
                literal_column(rsi_field).label("rsi_val"),
            )
            .where(RsiDailyModel.trade_date == target_date)
            .where(RsiDailyModel.code.in_(code_set))
        )
        rsi_result = await session.execute(rsi_stmt)
        rsi_map = {}
        for row in rsi_result.all():
            if row.rsi_val is not None:
                rsi_map[row.code] = float(row.rsi_val)

    # MA data (if not provided)
    if ma_map is None:
        ma_stmt = (
            select(
                MaDailyModel.code,
                literal_column(ma_col).label("ma_val"),
            )
            .where(MaDailyModel.trade_date == target_date)
            .where(MaDailyModel.code.in_(code_set))
        )
        ma_result = await session.execute(ma_stmt)
        ma_map = {}
        for row in ma_result.all():
            if row.ma_val is not None:
                ma_map[row.code] = float(row.ma_val)

    # Volume & close & pct_chg
    vol_stmt = (
        select(DailyQuoteModel.code, DailyQuoteModel.volume)
        .where(DailyQuoteModel.trade_date == target_date)
        .where(DailyQuoteModel.code.in_(code_set))
    )
    vol_result = await session.execute(vol_stmt)
    vol_map = {}
    for row in vol_result.all():
        if row.volume is not None:
            vol_map[row.code] = float(row.volume)

    avg_vol_stmt = (
        select(
            DailyQuoteModel.code,
            func.avg(DailyQuoteModel.volume).label("avg_vol"),
        )
        .where(
            and_(
                DailyQuoteModel.trade_date >= target_date - timedelta(days=9),
                DailyQuoteModel.trade_date <= target_date,
            )
        )
        .where(DailyQuoteModel.code.in_(code_set))
        .group_by(DailyQuoteModel.code)
    )
    avg_vol_result = await session.execute(avg_vol_stmt)
    avg_vol_map = {}
    for row in avg_vol_result.all():
        if row.avg_vol is not None:
            avg_vol_map[row.code] = float(row.avg_vol)

    close_stmt = (
        select(
            DailyQuoteModel.code,
            DailyQuoteModel.close,
            DailyQuoteModel.pct_chg,
        )
        .where(DailyQuoteModel.trade_date == target_date)
        .where(DailyQuoteModel.code.in_(code_set))
    )
    close_result = await session.execute(close_stmt)
    close_map = {}
    pct_map = {}
    for row in close_result.all():
        if row.close is not None:
            close_map[row.code] = float(row.close)
        if row.pct_chg is not None:
            pct_map[row.code] = float(row.pct_chg)

    # Multi-day returns
    returns_5d = await _get_multi_day_returns(session, codes, target_date, 5)
    returns_10d = await _get_multi_day_returns(session, codes, target_date, 10)

    # Stock info & sector names
    stocks_result = await session.execute(
        select(StockListModel).where(StockListModel.code.in_(code_set))
    )
    stock_rows = {row.code: row for row in stocks_result.scalars().all()}

    sector_result = await session.execute(
        select(StockSectorModel.code, SectorListModel.sector_name)
        .join(SectorListModel, StockSectorModel.sector_code == SectorListModel.sector_code)
        .where(StockSectorModel.code.in_(code_set))
    )
    sector_map = {}
    for row in sector_result.all():
        if row.code not in sector_map:
            sector_map[row.code] = row.sector_name

    # Build stocks list
    stocks = []
    for code in codes:
        stock = stock_rows.get(code)
        vol = vol_map.get(code)
        avg = avg_vol_map.get(code)
        vol_ratio = round(vol / avg, 2) if (vol and avg and avg > 0) else None

        stocks.append(
            PullbackResult(
                code=code,
                name=stock.name if stock else "",
                sector_name=sector_map.get(code, ""),
                rps_value=rps_map.get(code),
                rsi_value=rsi_map.get(code),
                ma_type=ma_col,
                ma_value=ma_map.get(code),
                close=close_map.get(code),
                pct_chg=pct_map.get(code),
                pct_chg_5d=returns_5d.get(code),
                pct_chg_10d=returns_10d.get(code),
                volume_ratio=vol_ratio,
                is_pullback=is_pullback,
            )
        )

    return PullbackResponse(
        date=target_date.strftime('%Y%m%d'), count=len(stocks), stocks=stocks
    )


@router.get("/scan", response_model=PullbackResponse)
async def scan_pullback(
    rps_period: int = Query(10, description="RPS周期"),
    rps_threshold: float = Query(85, ge=0, le=100, description="RPS阈值"),
    rsi_period: int = Query(6, description="RSI周期"),
    rsi_min: float = Query(30, ge=0, le=100, description="RSI下限"),
    rsi_max: float = Query(50, ge=0, le=100, description="RSI上限"),
    ma_period: PullbackPeriod = Query(PullbackPeriod.MA10, description="均线周期"),
    sector_code: Optional[str] = Query(None, description="行业板块筛选"),
    date: Optional[str] = Query(None, pattern=r"^\d{4}-?\d{2}-?\d{2}$", description="截止日期"),
    search: Optional[str] = Query(None, description="股票名称/代码搜索，多个用逗号分隔"),
    session: AsyncSession = Depends(get_db_session),
):
    """
    强势回调选股扫描

    两种模式：
    A. 搜索模式（有 search 参数）：直接按名称/代码查找，不受其他条件限制
    B. 筛选模式（无 search）：RPS + RSI + MA + 量比组合筛选
    """
    # --- Validate periods ---
    if rps_period not in VALID_RPS_PERIODS:
        raise HTTPException(
            status_code=400,
            detail=f"RPS周期必须是 {sorted(VALID_RPS_PERIODS)} 之一",
        )
    if rsi_period not in VALID_RSI_PERIODS:
        raise HTTPException(
            status_code=400,
            detail=f"RSI周期必须是 {sorted(VALID_RSI_PERIODS)} 之一",
        )

    target_date = await _get_target_date(session, date)
    rps_field = f"rps{rps_period}"
    rsi_field = f"rsi{rsi_period}"
    ma_col = ma_period.value

    # --- Mode A: Search mode (independent of filters) ---
    if search:
        codes = await _search_stocks(session, search)
        if not codes:
            return PullbackResponse(
                date=target_date.strftime('%Y%m%d'), count=0, stocks=[]
            )
        return await _build_response(
            session, codes, target_date, rps_field, rsi_field, ma_col,
            is_pullback=False,
        )

    # --- Mode B: Filter pipeline ---

    # 1. RPS filter
    rps_stmt = (
        select(
            RpsDailyModel.code,
            literal_column(rps_field).label("rps_val"),
        )
        .where(RpsDailyModel.trade_date == target_date)
        .where(literal_column(rps_field) >= rps_threshold)
    )
    rps_result = await session.execute(rps_stmt)
    rps_map = {}
    for row in rps_result.all():
        if row.rps_val is not None:
            rps_map[row.code] = float(row.rps_val)

    if not rps_map:
        return PullbackResponse(
            date=target_date.strftime('%Y%m%d'), count=0, stocks=[]
        )

    # 2. RSI filter
    rsi_stmt = (
        select(
            RsiDailyModel.code,
            literal_column(rsi_field).label("rsi_val"),
        )
        .where(RsiDailyModel.trade_date == target_date)
        .where(literal_column(rsi_field) >= rsi_min)
        .where(literal_column(rsi_field) <= rsi_max)
    )
    rsi_result = await session.execute(rsi_stmt)
    rsi_map = {}
    for row in rsi_result.all():
        if row.rsi_val is not None:
            rsi_map[row.code] = float(row.rsi_val)

    candidate_codes = set(rps_map.keys()) & set(rsi_map.keys())
    if not candidate_codes:
        return PullbackResponse(
            date=target_date.strftime('%Y%m%d'), count=0, stocks=[]
        )

    # 3. MA filter: close >= ma
    ma_stmt = (
        select(
            MaDailyModel.code,
            literal_column(ma_col).label("ma_val"),
        )
        .where(MaDailyModel.trade_date == target_date)
        .where(MaDailyModel.code.in_(candidate_codes))
    )
    ma_result = await session.execute(ma_stmt)
    ma_map = {}
    for row in ma_result.all():
        if row.ma_val is not None:
            ma_map[row.code] = float(row.ma_val)

    close_stmt_ma = (
        select(DailyQuoteModel.code, DailyQuoteModel.close)
        .where(DailyQuoteModel.trade_date == target_date)
        .where(DailyQuoteModel.code.in_(candidate_codes))
    )
    close_ma_result = await session.execute(close_stmt_ma)
    close_ma_map = {}
    for row in close_ma_result.all():
        if row.close is not None:
            close_ma_map[row.code] = float(row.close)

    ma_codes = []
    for code in candidate_codes:
        ma_val = ma_map.get(code)
        close_val = close_ma_map.get(code)
        if ma_val is not None and close_val is not None and close_val >= ma_val:
            ma_codes.append(code)

    if not ma_codes:
        return PullbackResponse(
            date=target_date.strftime('%Y%m%d'), count=0, stocks=[]
        )

    # 4. Volume shrink filter
    vol_stmt = (
        select(DailyQuoteModel.code, DailyQuoteModel.volume)
        .where(DailyQuoteModel.trade_date == target_date)
        .where(DailyQuoteModel.code.in_(ma_codes))
    )
    vol_result = await session.execute(vol_stmt)
    vol_map = {}
    for row in vol_result.all():
        if row.volume is not None:
            vol_map[row.code] = float(row.volume)

    avg_vol_stmt = (
        select(
            DailyQuoteModel.code,
            func.avg(DailyQuoteModel.volume).label("avg_vol"),
        )
        .where(
            and_(
                DailyQuoteModel.trade_date >= target_date - timedelta(days=9),
                DailyQuoteModel.trade_date <= target_date,
            )
        )
        .where(DailyQuoteModel.code.in_(ma_codes))
        .group_by(DailyQuoteModel.code)
    )
    avg_vol_result = await session.execute(avg_vol_stmt)
    avg_vol_map = {}
    for row in avg_vol_result.all():
        if row.avg_vol is not None:
            avg_vol_map[row.code] = float(row.avg_vol)

    final_codes = []
    for code in ma_codes:
        vol = vol_map.get(code)
        avg = avg_vol_map.get(code)
        if vol is not None and avg is not None and avg > 0 and vol < avg:
            final_codes.append(code)

    if not final_codes:
        return PullbackResponse(
            date=target_date.strftime('%Y%m%d'), count=0, stocks=[]
        )

    # 5. Sector filter
    if sector_code:
        sector_result = await session.execute(
            select(StockSectorModel.code).where(
                StockSectorModel.sector_code == sector_code
            )
        )
        sector_codes = {row[0] for row in sector_result.all()}
        final_codes = [c for c in final_codes if c in sector_codes]

    if not final_codes:
        return PullbackResponse(
            date=target_date.strftime('%Y%m%d'), count=0, stocks=[]
        )

    return await _build_response(
        session, final_codes, target_date, rps_field, rsi_field, ma_col,
        rps_map={c: rps_map[c] for c in final_codes if c in rps_map},
        rsi_map={c: rsi_map[c] for c in final_codes if c in rsi_map},
        ma_map={c: ma_map[c] for c in final_codes if c in ma_map},
        is_pullback=True,
    )


@router.get("/status", response_model=PullbackStatusResponse)
async def get_pullback_status(
    session: AsyncSession = Depends(get_db_session),
):
    """获取强势回调选股依赖数据状态"""
    rps_max = await session.execute(select(func.max(RpsDailyModel.trade_date)))
    rps_latest = rps_max.scalar()

    quotes_max = await session.execute(select(func.max(DailyQuoteModel.trade_date)))
    quotes_latest = quotes_max.scalar()

    rsi_max = await session.execute(select(func.max(RsiDailyModel.trade_date)))
    rsi_latest = rsi_max.scalar()

    ma_max = await session.execute(select(func.max(MaDailyModel.trade_date)))
    ma_latest = ma_max.scalar()

    total_rps = await session.execute(select(func.count()).select_from(RpsDailyModel))
    total_rps_records = total_rps.scalar() or 0

    total_rsi = await session.execute(select(func.count()).select_from(RsiDailyModel))
    total_rsi_records = total_rsi.scalar() or 0

    total_ma = await session.execute(select(func.count()).select_from(MaDailyModel))
    total_ma_records = total_ma.scalar() or 0

    return PullbackStatusResponse(
        latest_rps_date=rps_latest.strftime('%Y%m%d') if rps_latest else None,
        latest_quotes_date=quotes_latest.strftime('%Y%m%d') if quotes_latest else None,
        latest_rsi_date=rsi_latest.strftime('%Y%m%d') if rsi_latest else None,
        latest_ma_date=ma_latest.strftime('%Y%m%d') if ma_latest else None,
        total_rps_records=total_rps_records,
        total_rsi_records=total_rsi_records,
        total_ma_records=total_ma_records,
    )
