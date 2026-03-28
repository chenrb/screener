"""
backend/app/core/rps.py - RPS 策略模块
负责：RPS计算、强势股筛选
"""
import pandas as pd
from app.utils.logging import sync_logger as logger
from typing import List, Tuple, Dict, Optional

from app.config import settings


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
        periods = settings.RPS_PERIODS

    rps_dict = {}
    for period in periods:
        rps_dict[f'RPS{period}'] = calculate_rps(data, period)
        logger.info(f'已完成 RPS{period} 计算')
    return rps_dict


def filter_strong_stocks(
    rps_results: dict,
    rps250_threshold: float = None,
    rps120_threshold: float = None
) -> Tuple[List[str], str]:
    """
    筛选强势股

    参数:
        rps_results: 多周期RPS结果
        rps250_threshold: RPS250 阈值
        rps120_threshold: RPS120 阈值

    返回:
        (强势股代码列表, 最新日期)
    """
    if rps250_threshold is None:
        rps250_threshold = settings.RPS_THRESHOLD_250
    if rps120_threshold is None:
        rps120_threshold = settings.RPS_THRESHOLD_120

    latest_date = rps_results['RPS250'].index[-1]

    strong_stocks = []
    for code in rps_results['RPS250'].columns:
        rps250 = rps_results['RPS250'].loc[latest_date, code]
        rps120 = rps_results['RPS120'].loc[latest_date, code]

        if not pd.isna(rps250) and not pd.isna(rps120):
            if rps250 >= rps250_threshold and rps120 >= rps120_threshold:
                strong_stocks.append(code)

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
