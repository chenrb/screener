"""
stocks/services/_fetch.py - 纯 baostock 数据获取，无 Django 依赖
供 ProcessPoolExecutor worker 进程使用，避免模块导入时触发 Django 初始化
"""
import baostock as bs
import pandas as pd
import time
import logging

logger = logging.getLogger("screener.sync")

_FIELDS = (
    "date,code,open,high,low,close,preclose,volume,amount,"
    "adjustflag,turn,tradestatus,pctChg,peTTM,pbMRQ,psTTM,pcfNcfTTM,isST"
)


def worker_init():
    """ProcessPoolExecutor worker 初始化：建立独立的 baostock 连接"""
    bs.logout()
    lg = bs.login()
    if lg.error_code != '0':
        raise RuntimeError(f'Worker baostock 登录失败: {lg.error_msg}')


def fetch_stock_history(code: str, start_date: str, end_date: str, retry: int = 3) -> pd.DataFrame:
    """获取单只股票的历史日线数据（前复权），无 Django 依赖"""
    start_fmt = f"{start_date[:4]}-{start_date[4:6]}-{start_date[6:]}"
    end_fmt = f"{end_date[:4]}-{end_date[4:6]}-{end_date[6:]}"

    for attempt in range(retry):
        try:
            rs = bs.query_history_k_data_plus(
                code, _FIELDS,
                start_date=start_fmt, end_date=end_fmt,
                frequency="d", adjustflag="2",
            )
            data_list = []
            while (rs.error_code == '0') & rs.next():
                row = rs.get_row_data()
                if row[5]:
                    data_list.append({
                        'code': row[1],
                        'trade_date': row[0].replace('-', ''),
                        'open': float(row[2]) if row[2] else None,
                        'high': float(row[3]) if row[3] else None,
                        'low': float(row[4]) if row[4] else None,
                        'close': float(row[5]) if row[5] else None,
                        'preclose': float(row[6]) if row[6] else None,
                        'volume': float(row[7]) if row[7] else None,
                        'amount': float(row[8]) if row[8] else None,
                        'adjustflag': row[9],
                        'turn': float(row[10]) if row[10] else None,
                        'tradestatus': row[11],
                        'pct_chg': float(row[12]) if row[12] else None,
                        'pe_ttm': float(row[13]) if row[13] else None,
                        'pb_mrq': float(row[14]) if row[14] else None,
                        'ps_ttm': float(row[15]) if row[15] else None,
                        'pcf_ncf_ttm': float(row[16]) if row[16] else None,
                        'is_st': row[17],
                    })
            return pd.DataFrame(data_list)
        except Exception as e:
            if attempt < retry - 1:
                time.sleep(1)
            else:
                logger.error(f'获取 {code} 数据失败: {e}')
                return pd.DataFrame()
    return pd.DataFrame()
