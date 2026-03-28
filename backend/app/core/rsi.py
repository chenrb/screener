"""
backend/app/core/rsi.py - RSI 策略模块
负责：RSI计算、信号检测
"""
import pandas as pd
import asyncio
from datetime import date as date_type
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import create_engine, select, func
from sqlalchemy.dialects.mysql import insert as mysql_insert
from app.utils.logging import sync_logger as logger
from typing import List, Dict, Optional

from app.config import settings
from app.core.models import DailyQuote as DailyQuoteModel, RsiDaily as RsiDailyModel

# 独立同步引擎，供 pandas read_sql 使用（避免 async 上下文 greenlet 冲突）
_sync_engine = create_engine(
    settings.database_url.replace('+aiomysql', '+pymysql'),
    pool_size=5,
    max_overflow=10,
    pool_recycle=3600,
)


def calculate_rsi_series(close: pd.Series, period: int) -> pd.Series:
    """
    计算单只股票的 RSI 指标（Wilder 平滑法）

    参数:
        close: 收盘价序列
        period: RSI 周期（如 6、14）

    返回:
        RSI 值序列，范围 0-100
    """
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = (-delta).clip(lower=0)

    avg_gain = pd.Series(index=close.index, dtype=float)
    avg_loss = pd.Series(index=close.index, dtype=float)

    # 初始化：前 period 个值用简单滚动均值
    avg_gain.iloc[period] = gain.iloc[1:period + 1].mean()
    avg_loss.iloc[period] = loss.iloc[1:period + 1].mean()

    # Wilder 平滑
    for i in range(period + 1, len(close)):
        avg_gain.iloc[i] = (avg_gain.iloc[i - 1] * (period - 1) + gain.iloc[i]) / period
        avg_loss.iloc[i] = (avg_loss.iloc[i - 1] * (period - 1) + loss.iloc[i]) / period

    rs = avg_gain / avg_loss
    rsi = 100 - 100 / (1 + rs)

    return rsi


def calculate_rsi_for_all(price_data: pd.DataFrame, periods: List[int] = None) -> dict:
    """
    计算所有股票的多周期 RSI

    参数:
        price_data: 收盘价数据，index 为日期，columns 为股票代码
        periods: 周期列表，默认使用 settings.rsi_periods

    返回:
        字典，key 为 "RSI6"/"RSI14"，value 为对应的 RSI DataFrame
    """
    if periods is None:
        periods = settings.rsi_periods

    rsi_dict = {}
    for period in periods:
        rsi_df = pd.DataFrame(index=price_data.index, columns=price_data.columns, dtype=float)
        for code in price_data.columns:
            close_series = price_data[code].dropna()
            if len(close_series) > period:
                rsi_values = calculate_rsi_series(close_series, period)
                rsi_df.loc[rsi_values.index, code] = rsi_values
        rsi_dict[f'RSI{period}'] = rsi_df
        logger.info(f'已完成 RSI{period} 计算')
    return rsi_dict


def detect_signals_for_stock(
    dates,
    rsi6_values,
    rsi14_values,
    oversold_threshold: float = None,
    overbought_threshold: float = None,
) -> str:
    """
    检测单只股票最新一天的 RSI 信号

    参数:
        dates: 日期列表
        rsi6_values: RSI6 值列表
        rsi14_values: RSI14 值列表
        oversold_threshold: 超卖阈值，默认使用 settings
        overbought_threshold: 超买阈值，默认使用 settings

    返回:
        信号类型字符串
    """
    if oversold_threshold is None:
        oversold_threshold = settings.rsi_oversold_threshold
    if overbought_threshold is None:
        overbought_threshold = settings.rsi_overbought_threshold

    if len(rsi6_values) < 2:
        return 'none'

    curr_rsi6 = rsi6_values[-1]
    curr_rsi14 = rsi14_values[-1]
    prev_rsi6 = rsi6_values[-2]
    prev_rsi14 = rsi14_values[-2]

    # 金叉：前一日 rsi6 <= rsi14，当日 rsi6 > rsi14
    golden_cross = prev_rsi6 <= prev_rsi14 and curr_rsi6 > curr_rsi14

    # 强金叉：金叉且当前 rsi14 >= 50
    strong_golden = golden_cross and curr_rsi14 >= settings.rsi_midline

    # 死叉：前一日 rsi6 >= rsi14，当日 rsi6 < rsi14
    death_cross = prev_rsi6 >= prev_rsi14 and curr_rsi6 < curr_rsi14

    # 被拒绝的死叉：3天前 rsi6 > rsi14，昨日 rsi6 仍 > rsi14 但差距 < 5，当日差距扩大
    rejected_death_cross = False
    if len(rsi6_values) >= 3:
        rsi6_3d_ago = rsi6_values[-3]
        rsi14_3d_ago = rsi14_values[-3]
        if rsi6_3d_ago > rsi14_3d_ago:
            prev_gap = prev_rsi6 - prev_rsi14
            if prev_rsi6 > prev_rsi14 and prev_gap < 5:
                curr_gap = curr_rsi6 - curr_rsi14
                if curr_gap > prev_gap:
                    rejected_death_cross = True

    # 超卖：当前 rsi14 < 阈值
    oversold = curr_rsi14 < oversold_threshold

    # 超买：当前 rsi14 > 阈值
    overbought = curr_rsi14 > overbought_threshold

    # 优先级判断
    if strong_golden:
        return 'strong_golden'
    if golden_cross:
        return 'golden_cross'
    if rejected_death_cross:
        return 'rejected_death_cross'
    if death_cross:
        return 'death_cross'
    if oversold:
        return 'oversold'
    if overbought:
        return 'overbought'
    return 'none'


async def calculate_and_save_rsi(session: AsyncSession) -> bool:
    """
    从 daily_quotes 计算全量 RSI 并写入 rsi_daily 表。
    幂等：ON DUPLICATE KEY UPDATE 覆盖写入。

    返回:
        True if new RSI data was written, False if skipped
    """
    # 1. Check if calculation needed
    rsi_max = await session.execute(
        select(func.max(RsiDailyModel.trade_date))
    )
    rsi_latest = rsi_max.scalar()

    quotes_max = await session.execute(
        select(func.max(DailyQuoteModel.trade_date))
    )
    quotes_latest = quotes_max.scalar()

    if rsi_latest and quotes_latest and rsi_latest >= quotes_latest:
        logger.info(f'RSI 已是最新: {rsi_latest}, 跳过计算')
        return False

    logger.info(f'开始计算 RSI: rsi_daily 最新={rsi_latest}, daily_quotes 最新={quotes_latest}')

    # 2. Load all close prices from daily_quotes
    query = (
        select(DailyQuoteModel.code, DailyQuoteModel.trade_date, DailyQuoteModel.close)
        .order_by(DailyQuoteModel.trade_date)
    )
    price_data = await asyncio.to_thread(pd.read_sql, query, _sync_engine)

    if price_data.empty:
        logger.warning('daily_quotes 无数据，跳过 RSI 计算')
        return False

    # 3. Pivot to wide format
    price_data = price_data.pivot(index="trade_date", columns="code", values="close")

    # 4. Calculate multi-period RSI
    periods = settings.rsi_periods  # [6, 14]
    rsi_results = calculate_rsi_for_all(price_data, periods=periods)

    # 5. Save to rsi_daily in batches (per trade_date)
    all_dates = rsi_results[f'RSI{periods[0]}'].index
    total_dates = len(all_dates)
    written = 0

    for idx, trade_date in enumerate(all_dates):
        records = []
        codes = rsi_results[f'RSI{periods[0]}'].columns

        for code in codes:
            row = {'code': code, 'trade_date': trade_date.date() if hasattr(trade_date, 'date') else trade_date}
            for period in periods:
                key = f'RSI{period}'
                rsi_df = rsi_results[key]
                if trade_date not in rsi_df.index or code not in rsi_df.columns:
                    row[f'rsi{period}'] = None
                else:
                    val = rsi_df.loc[trade_date, code]
                    row[f'rsi{period}'] = float(val) if pd.notna(val) else None
            records.append(row)

        if records:
            stmt = mysql_insert(RsiDailyModel).values(records)
            stmt = stmt.on_duplicate_key_update(
                rsi6=stmt.inserted.rsi6,
                rsi14=stmt.inserted.rsi14,
            )
            await session.execute(stmt)
            written += len(records)

        if (idx + 1) % 50 == 0:
            await session.flush()
            logger.info(f'RSI 保存进度: {idx + 1}/{total_dates} 天')

    await session.flush()
    logger.info(f'RSI 计算完成: 共写入 {written} 条记录')
    return True
