"""
main.py - A股RPS选股工具入口
基于 baostock 数据源，CANSLIM投资策略筛选强势股
"""
import sys
import os

from datetime import datetime

from config import RPS_PERIODS, RPS_THRESHOLD_250, RPS_THRESHOLD_120
from db import get_db
from fetcher import (
    login,
    logout,
    sync_stock_list,
    incremental_update,
    get_price_data,
)
from strategy import multi_period_rps, filter_strong_stocks


def main():
    """主函数"""
    # 登录 baostock
    login()

    try:
        # 显示数据库状态
        db = get_db()
        record_count = db.count_records()
        last_date = db.get_latest_trade_date()
        print(f'本地数据库: {record_count} 条记录, 最新日期: {last_date or "无"}\n')

        # 获取股票列表
        stocks_df = sync_stock_list()
        codes = stocks_df['code'].tolist()
        print(f'共获取 {len(codes)} 只股票\n')

        # 获取价格数据
        price_data = get_price_data(
            codes,
            start_date='20230101',
            end_date=datetime.now().strftime('%Y%m%d')
        )

        if price_data.empty:
            print('无价格数据，退出')
            return [], {}

        # 计算多周期RPS
        rps_results = multi_period_rps(price_data, periods=RPS_PERIODS)

        # 筛选强势股
        strong_stocks, latest_date = filter_strong_stocks(
            rps_results,
            rps250_threshold=RPS_THRESHOLD_250,
            rps120_threshold=RPS_THRESHOLD_120
        )

        # 输出结果
        print(f'\n{"="*40}')
        print(f'筛选结果 ({latest_date})')
        print(f'{"="*40}')
        print(f'RPS强势股数量: {len(strong_stocks)}')

        if strong_stocks:
            print('\n强势股列表:')
            for code in strong_stocks[:20]:
                row = stocks_df[stocks_df['code'] == code]
                name = row.iloc[0]['name'] if not row.empty else ''
                industry = row.iloc[0].get('industry', '') if not row.empty else ''
                print(f'  {code} {name:8} {industry}')

            if len(strong_stocks) > 20:
                print(f'  ... 共 {len(strong_stocks)} 只')

        return strong_stocks, rps_results

    finally:
        logout()


if __name__ == '__main__':
    stocks, rps_data = main()
