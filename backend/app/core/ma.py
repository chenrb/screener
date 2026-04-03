"""
backend/app/core/ma.py - 均线(MA)计算模块
"""
import pandas as pd
import asyncio
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import create_engine, select, func
from sqlalchemy.dialects.mysql import insert as mysql_insert
from app.utils.logging import sync_logger as logger
from typing import List

from app.config import settings
from app.core.models import DailyQuote as DailyQuoteModel, MaDaily as MaDailyModel

# 独立同步引擎，供 pandas read_sql 使用
_sync_engine = create_engine(
    settings.database_url.replace('+aiomysql', '+pymysql'),
    pool_size=5,
    max_overflow=10,
    pool_recycle=3600,
)


def calculate_ma(price_data: pd.DataFrame, periods: List[int] = None) -> dict:
    """
    计算多周期均线

    参数:
        price_data: 收盘价数据，index 为日期，columns 为股票代码
        periods: 周期列表，默认使用 settings.ma_periods

    返回:
        字典，key 为 "MA5" 等，value 为对应的均线 DataFrame
    """
    if periods is None:
        periods = settings.ma_periods

    ma_dict = {}
    for period in periods:
        ma_df = price_data.rolling(window=period, min_periods=period).mean()
        ma_dict[f'MA{period}'] = ma_df
        logger.info(f'已完成 MA{period} 计算')
    return ma_dict


async def calculate_and_save_ma(session: AsyncSession) -> bool:
    """
    从 daily_quotes 计算全量均线并写入 ma_daily 表。
    幂等：ON DUPLICATE KEY UPDATE 覆盖写入。
    """
    # 1. Check if calculation needed
    ma_max = await session.execute(
        select(func.max(MaDailyModel.trade_date))
    )
    ma_latest = ma_max.scalar()

    quotes_max = await session.execute(
        select(func.max(DailyQuoteModel.trade_date))
    )
    quotes_latest = quotes_max.scalar()

    if ma_latest and quotes_latest and ma_latest >= quotes_latest:
        logger.info(f'MA 已是最新: {ma_latest}, 跳过计算')
        return False

    logger.info(f'开始计算 MA: ma_daily 最新={ma_latest}, daily_quotes 最新={quotes_latest}')

    # 2. Load all close prices
    query = (
        select(DailyQuoteModel.code, DailyQuoteModel.trade_date, DailyQuoteModel.close)
        .order_by(DailyQuoteModel.trade_date)
    )
    price_data = await asyncio.to_thread(pd.read_sql, query, _sync_engine)

    if price_data.empty:
        logger.warning('daily_quotes 无数据，跳过 MA 计算')
        return False

    # 3. Pivot to wide format
    price_data = price_data.pivot(index="trade_date", columns="code", values="close")

    # 4. Calculate multi-period MA
    periods = settings.ma_periods
    ma_results = calculate_ma(price_data, periods=periods)

    # 5. Save to ma_daily in batches (per trade_date)
    all_dates = ma_results[f'MA{periods[0]}'].index
    total_dates = len(all_dates)
    written = 0

    for idx, trade_date in enumerate(all_dates):
        records = []
        codes = ma_results[f'MA{periods[0]}'].columns

        for code in codes:
            row = {'code': code, 'trade_date': trade_date.date() if hasattr(trade_date, 'date') else trade_date}
            for period in periods:
                key = f'MA{period}'
                ma_df = ma_results[key]
                if trade_date not in ma_df.index or code not in ma_df.columns:
                    row[f'ma{period}'] = None
                else:
                    val = ma_df.loc[trade_date, code]
                    row[f'ma{period}'] = float(val) if pd.notna(val) else None
            records.append(row)

        if records:
            stmt = mysql_insert(MaDailyModel).values(records)
            stmt = stmt.on_duplicate_key_update(
                ma5=stmt.inserted.ma5,
                ma10=stmt.inserted.ma10,
                ma20=stmt.inserted.ma20,
                ma30=stmt.inserted.ma30,
                ma50=stmt.inserted.ma50,
                ma120=stmt.inserted.ma120,
                ma250=stmt.inserted.ma250,
            )
            await session.execute(stmt)
            written += len(records)

        if (idx + 1) % 50 == 0:
            await session.flush()
            logger.info(f'MA 保存进度: {idx + 1}/{total_dates} 天')

    await session.flush()
    logger.info(f'MA 计算完成: 共写入 {written} 条记录')
    return True
