"""
stocks/services/ma_engine.py - 均线(MA)计算模块
"""
import pandas as pd
import logging
from typing import List

from django.conf import settings
from django.db import connection, models

logger = logging.getLogger("screener.sync")


def calculate_ma(price_data: pd.DataFrame, periods: List[int] = None) -> dict:
    """计算多周期均线"""
    if periods is None:
        periods = settings.MA_PERIODS

    ma_dict = {}
    for period in periods:
        ma_df = price_data.rolling(window=period, min_periods=period).mean()
        ma_dict[f'MA{period}'] = ma_df
        logger.info(f'已完成 MA{period} 计算')
    return ma_dict


def calculate_and_save_ma() -> bool:
    """从 daily_quotes 计算全量均线并写入 ma_daily 表。幂等写入。"""
    from stocks.models import DailyQuote, MaDaily

    ma_latest = MaDaily.objects.aggregate(
        max_date__max=models.Max('trade_date')
    )['max_date__max']
    quotes_latest = DailyQuote.objects.aggregate(
        max_date__max=models.Max('trade_date')
    )['max_date__max']

    if ma_latest and quotes_latest and ma_latest >= quotes_latest:
        logger.info(f'MA 已是最新: {ma_latest}, 跳过计算')
        return False

    logger.info(f'开始计算 MA: ma_daily 最新={ma_latest}, daily_quotes 最新={quotes_latest}')

    query = "SELECT code, trade_date, close FROM daily_quotes ORDER BY trade_date"
    price_data = pd.read_sql(query, connection)

    if price_data.empty:
        logger.warning('daily_quotes 无数据，跳过 MA 计算')
        return False

    price_data = price_data.pivot(index="trade_date", columns="code", values="close")

    periods = settings.MA_PERIODS
    ma_results = calculate_ma(price_data, periods=periods)

    all_dates = ma_results[f'MA{periods[0]}'].index
    total_dates = len(all_dates)
    written = 0

    cols = ', '.join([f'ma{p}' for p in periods])
    placeholders = ', '.join(['%s'] * (2 + len(periods)))
    update_clause = ', '.join([f'ma{p}=VALUES(ma{p})' for p in periods])
    sql = f"""
    INSERT INTO ma_daily (code, trade_date, {cols})
    VALUES ({placeholders})
    ON DUPLICATE KEY UPDATE {update_clause}
    """

    for idx, trade_date in enumerate(all_dates):
        codes = ma_results[f'MA{periods[0]}'].columns
        params = []
        for code in codes:
            row_vals = [code, trade_date.date() if hasattr(trade_date, 'date') else trade_date]
            for period in periods:
                key = f'MA{period}'
                ma_df = ma_results[key]
                if trade_date not in ma_df.index or code not in ma_df.columns:
                    row_vals.append(None)
                else:
                    val = ma_df.loc[trade_date, code]
                    row_vals.append(float(val) if pd.notna(val) else None)
            params.append(row_vals)

        with connection.cursor() as cursor:
            cursor.executemany(sql, params)
        written += len(params)

        if (idx + 1) % 50 == 0:
            logger.info(f'MA 保存进度: {idx + 1}/{total_dates} 天')

    logger.info(f'MA 计算完成: 共写入 {written} 条记录')
    return True
