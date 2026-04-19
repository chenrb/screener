"""
stocks/services/rsi_engine.py - RSI 策略模块
负责：RSI计算、信号检测
"""
import pandas as pd
import logging
from typing import List, Dict, Optional

from django.conf import settings
from django.db import connection, models

logger = logging.getLogger("screener.sync")


def calculate_rsi_series(close: pd.Series, period: int) -> pd.Series:
    """计算单只股票的 RSI 指标（Wilder 平滑法）"""
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = (-delta).clip(lower=0)

    avg_gain = pd.Series(index=close.index, dtype=float)
    avg_loss = pd.Series(index=close.index, dtype=float)

    avg_gain.iloc[period] = gain.iloc[1:period + 1].mean()
    avg_loss.iloc[period] = loss.iloc[1:period + 1].mean()

    for i in range(period + 1, len(close)):
        avg_gain.iloc[i] = (avg_gain.iloc[i - 1] * (period - 1) + gain.iloc[i]) / period
        avg_loss.iloc[i] = (avg_loss.iloc[i - 1] * (period - 1) + loss.iloc[i]) / period

    rs = avg_gain / avg_loss
    rsi = 100 - 100 / (1 + rs)
    return rsi


def calculate_rsi_for_all(price_data: pd.DataFrame, periods: List[int] = None) -> dict:
    """计算所有股票的多周期 RSI"""
    if periods is None:
        periods = settings.RSI_PERIODS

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
    dates, rsi6_values, rsi14_values,
    oversold_threshold: float = None,
    overbought_threshold: float = None,
) -> str:
    """检测单只股票最新一天的 RSI 信号"""
    if oversold_threshold is None:
        oversold_threshold = settings.RSI_OVERSOLD
    if overbought_threshold is None:
        overbought_threshold = settings.RSI_OVERBOUGHT

    if len(rsi6_values) < 2:
        return 'none'

    curr_rsi6 = rsi6_values[-1]
    curr_rsi14 = rsi14_values[-1]
    prev_rsi6 = rsi6_values[-2]
    prev_rsi14 = rsi14_values[-2]

    golden_cross = prev_rsi6 <= prev_rsi14 and curr_rsi6 > curr_rsi14
    strong_golden = golden_cross and curr_rsi14 >= settings.RSI_MIDLINE
    death_cross = prev_rsi6 >= prev_rsi14 and curr_rsi6 < curr_rsi14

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

    oversold = curr_rsi14 < oversold_threshold
    overbought = curr_rsi14 > overbought_threshold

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


def calculate_and_save_rsi() -> bool:
    """从 daily_quotes 计算全量 RSI 并写入 rsi_daily 表。幂等写入。"""
    from stocks.models import DailyQuote, RsiDaily

    rsi_latest = RsiDaily.objects.aggregate(
        max_date__max=models.Max('trade_date')
    )['max_date__max']
    quotes_latest = DailyQuote.objects.aggregate(
        max_date__max=models.Max('trade_date')
    )['max_date__max']

    if rsi_latest and quotes_latest and rsi_latest >= quotes_latest:
        logger.info(f'RSI 已是最新: {rsi_latest}, 跳过计算')
        return False

    logger.info(f'开始计算 RSI: rsi_daily 最新={rsi_latest}, daily_quotes 最新={quotes_latest}')

    query = "SELECT code, trade_date, close FROM daily_quotes ORDER BY trade_date"
    price_data = pd.read_sql(query, connection)

    if price_data.empty:
        logger.warning('daily_quotes 无数据，跳过 RSI 计算')
        return False

    price_data = price_data.pivot(index="trade_date", columns="code", values="close")

    periods = settings.RSI_PERIODS
    rsi_results = calculate_rsi_for_all(price_data, periods=periods)

    all_dates = rsi_results[f'RSI{periods[0]}'].index
    total_dates = len(all_dates)
    written = 0

    sql = """
    INSERT INTO rsi_daily (code, trade_date, rsi6, rsi14)
    VALUES (%s, %s, %s, %s)
    ON DUPLICATE KEY UPDATE rsi6=VALUES(rsi6), rsi14=VALUES(rsi14)
    """

    for idx, trade_date in enumerate(all_dates):
        codes = rsi_results[f'RSI{periods[0]}'].columns
        params = []
        for code in codes:
            row_vals = [code, trade_date.date() if hasattr(trade_date, 'date') else trade_date]
            for period in periods:
                key = f'RSI{period}'
                rsi_df = rsi_results[key]
                if trade_date not in rsi_df.index or code not in rsi_df.columns:
                    row_vals.append(None)
                else:
                    val = rsi_df.loc[trade_date, code]
                    row_vals.append(float(val) if pd.notna(val) else None)
            params.append(row_vals)

        with connection.cursor() as cursor:
            cursor.executemany(sql, params)
        written += len(params)

        if (idx + 1) % 50 == 0:
            logger.info(f'RSI 保存进度: {idx + 1}/{total_dates} 天')

    logger.info(f'RSI 计算完成: 共写入 {written} 条记录')
    return True
