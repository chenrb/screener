"""
backend/app/core/rps.py - RPS 策略模块
负责：RPS计算、强势股筛选
"""
import pandas as pd
import asyncio
from datetime import date as date_type
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import create_engine, select, func
from sqlalchemy.dialects.mysql import insert as mysql_insert
from app.utils.logging import sync_logger as logger
from typing import List, Tuple, Dict, Optional

from app.config import settings
from app.core.models import DailyQuote as DailyQuoteModel, RpsDaily as RpsDailyModel

# 独立同步引擎，供 pandas read_sql 使用（避免 async 上下文 greenlet 冲突）
_sync_engine = create_engine(
    settings.database_url.replace('+aiomysql', '+pymysql'),
    pool_size=5,
    max_overflow=10,
    pool_recycle=3600,
)


def calculate_rps(data: pd.DataFrame, period: int) -> pd.DataFrame:
    """
    计算指定周期的RPS指标

    参数:
        data: 股票收盘价数据，index为日期，columns为股票代码
        period: 计算周期（如20、50、120、250）

    返回:
        RPS值DataFrame，范围0-100
    """
    returns = data / data.shift(period) - 1

    returns = returns.iloc[period:, :].fillna(0)

    rps_df = pd.DataFrame(index=returns.index, columns=returns.columns)

    for date in returns.index:
        daily_ret = returns.loc[date].sort_values(ascending=False)

        ranks = daily_ret.rank(ascending=False, method='min')

        total_stocks = len(ranks)
        rps_values = (1 - ranks / total_stocks) * 100

        rps_df.loc[date] = rps_values

    return rps_df


def multi_period_rps(data: pd.DataFrame, periods: List[int] = None) -> dict:
    """
    计算多周期RPS

    参数:
        data: 收盘价数据
        periods: 周期列表，如[20, 50, 120, 250]

    返回:
        字典，key为周期，value为对应的RPS DataFrame
    """
    if periods is None:
        periods = settings.rps_periods

    rps_dict = {}
    for period in periods:
        rps_dict[f'RPS{period}'] = calculate_rps(data, period)
        logger.info(f'已完成 RPS{period} 计算')
    return rps_dict


def filter_strong_stocks(
    rps_results: dict,
    thresholds: Dict[str, float] = None,
) -> Tuple[List[str], str]:
    """
    筛选强势股（多周期组合筛选）

    参数:
        rps_results: 多周期RPS结果，key 如 "RPS250"
        thresholds: 各周期阈值，如 {"RPS250": 90, "RPS120": 90, "RPS50": 80}
                    为 None 则使用 settings 中的全部已配置阈值

    返回:
        (强势股代码列表, 最新日期)
    """
    if thresholds is None:
        thresholds = {}
        for period in settings.rps_periods:
            key = f"RPS{period}"
            attr = f"rps_threshold_{period}"
            val = getattr(settings, attr, None)
            if val is not None and key in rps_results:
                thresholds[key] = val

    if not thresholds:
        logger.warning("未提供任何阈值，无法筛选")
        first_df = next(iter(rps_results.values()))
        return [], first_df.index[-1].strftime('%Y%m%d')

    # 使用第一个有阈值的 RPS DataFrame 确定最新日期
    first_key = next(iter(thresholds))
    latest_date = rps_results[first_key].index[-1]

    # 取所有参与筛选的股票的并集
    all_codes = set()
    for key in thresholds:
        if key in rps_results:
            all_codes.update(rps_results[key].columns)

    strong_stocks = []
    for code in all_codes:
        passed = True
        for key, threshold in thresholds.items():
            df = rps_results.get(key)
            if df is None:
                continue
            if code not in df.columns:
                passed = False
                break
            val = df.loc[latest_date, code]
            if pd.isna(val) or val < threshold:
                passed = False
                break
        if passed:
            strong_stocks.append(code)

    logger.info(f'强势股筛选: 阈值 {thresholds}, 命中 {len(strong_stocks)} 只')
    return strong_stocks, latest_date.strftime('%Y%m%d')


def get_rps_for_stock(rps_results: dict, code: str) -> Optional[Dict[str, float]]:
    """
    获取指定股票的最新RPS值

    参数:
        rps_results: 多周期RPS结果
        code: 股票代码

    返回:
        各周期RPS值的字典
    """
    result = {}
    for key, df in rps_results.items():
        if code in df.columns and not df.empty:
            latest_date = df.index[-1]
            value = df.loc[latest_date, code]
            if not pd.isna(value):
                result[key] = float(value)
    return result if result else None


async def calculate_and_save_rps(session: AsyncSession) -> bool:
    """
    从 daily_quotes 计算全量 RPS 并写入 rps_daily 表。
    幂等：ON DUPLICATE KEY UPDATE 覆盖写入。

    返回:
        True if new RPS data was written, False if skipped
    """
    # 1. Check if calculation needed
    rps_max = await session.execute(
        select(func.max(RpsDailyModel.trade_date))
    )
    rps_latest = rps_max.scalar()

    quotes_max = await session.execute(
        select(func.max(DailyQuoteModel.trade_date))
    )
    quotes_latest = quotes_max.scalar()

    if rps_latest and quotes_latest and rps_latest >= quotes_latest:
        logger.info(f'RPS 已是最新: {rps_latest}, 跳过计算')
        return False

    logger.info(f'开始计算 RPS: rps_daily 最新={rps_latest}, daily_quotes 最新={quotes_latest}')

    # 2. Load all close prices from daily_quotes
    query = (
        select(DailyQuoteModel.code, DailyQuoteModel.trade_date, DailyQuoteModel.close)
        .order_by(DailyQuoteModel.trade_date)
    )
    price_data = await asyncio.to_thread(pd.read_sql, query, _sync_engine)

    if price_data.empty:
        logger.warning('daily_quotes 无数据，跳过 RPS 计算')
        return False

    # 3. Pivot to wide format
    price_data = price_data.pivot(index="trade_date", columns="code", values="close")

    # 4. Calculate multi-period RPS
    periods = settings.rps_periods  # [10, 20, 50, 120, 250]
    rps_results = multi_period_rps(price_data, periods=periods)

    # 5. Save to rps_daily in batches (per trade_date)
    # Use the shortest period's dates (has most rows), skip dates not in longer periods
    all_dates = rps_results[f'RPS{periods[0]}'].index
    total_dates = len(all_dates)
    written = 0

    for idx, trade_date in enumerate(all_dates):
        records = []
        codes = rps_results[f'RPS{periods[0]}'].columns

        for code in codes:
            row = {'code': code, 'trade_date': trade_date.date() if hasattr(trade_date, 'date') else trade_date}
            for period in periods:
                key = f'RPS{period}'
                rps_df = rps_results[key]
                if trade_date not in rps_df.index or code not in rps_df.columns:
                    row[f'rps{period}'] = None
                else:
                    val = rps_df.loc[trade_date, code]
                    row[f'rps{period}'] = float(val) if pd.notna(val) else None
            records.append(row)

        if records:
            stmt = mysql_insert(RpsDailyModel).values(records)
            stmt = stmt.on_duplicate_key_update(
                rps10=stmt.inserted.rps10,
                rps20=stmt.inserted.rps20,
                rps50=stmt.inserted.rps50,
                rps120=stmt.inserted.rps120,
                rps250=stmt.inserted.rps250,
            )
            await session.execute(stmt)
            written += len(records)

        if (idx + 1) % 50 == 0:
            await session.flush()
            logger.info(f'RPS 保存进度: {idx + 1}/{total_dates} 天')

    await session.flush()
    logger.info(f'RPS 计算完成: 共写入 {written} 条记录')
    return True
