"""
stocks/services/rps_engine.py - RPS 策略模块
负责：RPS计算、强势股筛选
"""
import pandas as pd
import logging
from typing import List, Tuple, Dict, Optional

from django.conf import settings
from django.db import connection, models

logger = logging.getLogger("screener.sync")


def calculate_rps(data: pd.DataFrame, period: int) -> pd.DataFrame:
    """计算指定周期的 RPS 指标，返回 0-100 分位值"""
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
    """计算多周期 RPS"""
    if periods is None:
        periods = settings.RPS_PERIODS

    rps_dict = {}
    for period in periods:
        rps_dict[f'RPS{period}'] = calculate_rps(data, period)
        logger.info(f'已完成 RPS{period} 计算')
    return rps_dict


def filter_strong_stocks(
    rps_results: dict,
    thresholds: Dict[str, float] = None,
) -> Tuple[List[str], str]:
    """筛选强势股（多周期组合筛选）"""
    if thresholds is None:
        thresholds = {}
        for period in settings.RPS_PERIODS:
            key = f"RPS{period}"
            val = settings.RPS_THRESHOLDS.get(f"rps{period}")
            if val is not None and key in rps_results:
                thresholds[key] = val

    if not thresholds:
        logger.warning("未提供任何阈值，无法筛选")
        first_df = next(iter(rps_results.values()))
        return [], first_df.index[-1].strftime('%Y%m%d')

    first_key = next(iter(thresholds))
    latest_date = rps_results[first_key].index[-1]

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
    """获取指定股票的最新 RPS 值"""
    result = {}
    for key, df in rps_results.items():
        if code in df.columns and not df.empty:
            latest_date = df.index[-1]
            value = df.loc[latest_date, code]
            if not pd.isna(value):
                result[key] = float(value)
    return result if result else None


def calculate_and_save_rps() -> bool:
    """从 daily_quotes 计算全量 RPS 并写入 rps_daily 表。幂等写入。"""
    from stocks.models import DailyQuote, RpsDaily

    # 1. Check if calculation needed
    rps_latest = RpsDaily.objects.aggregate(
        max_date__max=models.Max('trade_date')
    )['max_date__max']
    quotes_latest = DailyQuote.objects.aggregate(
        max_date__max=models.Max('trade_date')
    )['max_date__max']

    if rps_latest and quotes_latest and rps_latest >= quotes_latest:
        logger.info(f'RPS 已是最新: {rps_latest}, 跳过计算')
        return False

    logger.info(f'开始计算 RPS: rps_daily 最新={rps_latest}, daily_quotes 最新={quotes_latest}')

    # 2. Load all close prices
    query = "SELECT code, trade_date, close FROM daily_quotes ORDER BY trade_date"
    price_data = pd.read_sql(query, connection)

    if price_data.empty:
        logger.warning('daily_quotes 无数据，跳过 RPS 计算')
        return False

    # 3. Pivot to wide format
    price_data = price_data.pivot(index="trade_date", columns="code", values="close")

    # 4. Calculate multi-period RPS
    periods = settings.RPS_PERIODS
    rps_results = multi_period_rps(price_data, periods=periods)

    # 5. Save to rps_daily in batches
    all_dates = rps_results[f'RPS{periods[0]}'].index
    total_dates = len(all_dates)
    written = 0

    cols = ', '.join([f'rps{p}' for p in periods])
    placeholders = ', '.join(['%s'] * (2 + len(periods)))
    update_clause = ', '.join([f'rps{p}=VALUES(rps{p})' for p in periods])
    sql = f"""
    INSERT INTO rps_daily (code, trade_date, {cols})
    VALUES ({placeholders})
    ON DUPLICATE KEY UPDATE {update_clause}
    """

    for idx, trade_date in enumerate(all_dates):
        codes = rps_results[f'RPS{periods[0]}'].columns
        params = []
        for code in codes:
            row_vals = [code, trade_date.date() if hasattr(trade_date, 'date') else trade_date]
            for period in periods:
                key = f'RPS{period}'
                rps_df = rps_results[key]
                if trade_date not in rps_df.index or code not in rps_df.columns:
                    row_vals.append(None)
                else:
                    val = rps_df.loc[trade_date, code]
                    row_vals.append(float(val) if pd.notna(val) else None)
            params.append(row_vals)

        with connection.cursor() as cursor:
            cursor.executemany(sql, params)
        written += len(params)

        if (idx + 1) % 50 == 0:
            logger.info(f'RPS 保存进度: {idx + 1}/{total_dates} 天')

    logger.info(f'RPS 计算完成: 共写入 {written} 条记录')
    return True
