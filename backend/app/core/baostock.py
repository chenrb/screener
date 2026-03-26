"""
backend/app/core/baostock.py - Baostock 数据获取模块
负责：登录管理、数据获取、增量更新
"""
import baostock as bs
import pandas as pd
import time
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Callable, Optional

from app.config import settings
from app.core.database import get_db


# ==================== 登录管理 ====================

def login():
    """登录 baostock"""
    lg = bs.login()
    if lg.error_code != '0':
        raise Exception(f'登录失败: {lg.error_msg}')
    print('baostock 登录成功')


def logout():
    """登出 baostock"""
    bs.logout()
    print('baostock 已登出')


# ==================== 交易日历 ====================

def get_trade_calendar(start_date: str, end_date: str) -> list:
    """
    获取交易日历

    参数:
        start_date: 开始日期，格式 YYYY-MM-DD 或 YYYYMMDD
        end_date: 结束日期，格式 YYYY-MM-DD 或 YYYYMMDD

    返回:
        交易日列表，格式 YYYYMMDD
    """
    if len(start_date) == 8:
        start_date = f"{start_date[:4]}-{start_date[4:6]}-{start_date[6:]}"
    if len(end_date) == 8:
        end_date = f"{end_date[:4]}-{end_date[4:6]}-{end_date[6:]}"

    rs = bs.query_trade_dates(start_date=start_date, end_date=end_date)
    trade_dates = []
    while (rs.error_code == '0') & rs.next():
        row = rs.get_row_data()
        if row[1] == '1':
            trade_dates.append(row[0].replace('-', ''))
    return trade_dates


# ==================== 股票列表 ====================

def sync_stock_list(force: bool = False, progress_callback: Callable = None) -> pd.DataFrame:
    """
    增量同步股票列表（含行业分类）

    参数:
        force: 是否强制全量更新
        progress_callback: 进度回调函数

    返回:
        股票列表 DataFrame
    """
    db = get_db()

    existing_codes = db.get_existing_stock_codes() if not force else set()

    print('正在获取股票列表...')

    today = datetime.now().strftime('%Y-%m-%d')
    rs = bs.query_all_stock(day=today)
    stock_data = []
    while (rs.error_code == '0') & rs.next():
        row = rs.get_row_data()
        code = row[0]
        if code.startswith('sh.6') or code.startswith('sz.0') or code.startswith('sz.3'):
            if code not in existing_codes:
                stock_data.append({
                    'code': code,
                    'name': row[2] if len(row) > 2 else '',
                    'list_date': ''
                })

    if not stock_data:
        print(f'股票列表已是最新，共 {len(existing_codes)} 只')
        result = db.get_stock_list()
        return result if result is not None and not result.empty else pd.DataFrame()

    print(f'发现 {len(stock_data)} 只新股票，正在获取行业分类...')

    industry_map = {}
    rs = bs.query_stock_industry()
    while (rs.error_code == '0') & rs.next():
        row = rs.get_row_data()
        industry_map[row[0]] = {
            'industry': row[2] if len(row) > 2 else '',
            'industry_classification': row[3] if len(row) > 3 else ''
        }

    for stock in stock_data:
        code = stock['code']
        if code in industry_map:
            stock['industry'] = industry_map[code]['industry']
            stock['industry_classification'] = industry_map[code]['industry_classification']
        else:
            stock['industry'] = ''
            stock['industry_classification'] = ''

    df = pd.DataFrame(stock_data)
    inserted = db.insert_new_stocks(df)
    print(f'新增 {inserted} 只股票，共 {len(existing_codes) + inserted} 只')

    result = db.get_stock_list()
    return result if result is not None and not result.empty else df


# ==================== 日线数据获取 ====================

def fetch_stock_history(
    code: str,
    start_date: str,
    end_date: str,
    retry: int = None
) -> pd.DataFrame:
    """
    获取单只股票的历史日线数据（前复权）

    参数:
        code: 股票代码，格式 sh.600000
        start_date: 开始日期，格式 YYYYMMDD
        end_date: 结束日期，格式 YYYYMMDD
        retry: 重试次数

    返回:
        DataFrame，包含完整日线数据
    """
    if retry is None:
        retry = settings.RETRY_COUNT

    start_fmt = f"{start_date[:4]}-{start_date[4:6]}-{start_date[6:]}"
    end_fmt = f"{end_date[:4]}-{end_date[4:6]}-{end_date[6:]}"

    fields = "date,code,open,high,low,close,preclose,volume,amount,adjustflag,turn,tradestatus,pctChg,peTTM,pbMRQ,psTTM,pcfNcfTTM,isST"

    for attempt in range(retry):
        try:
            rs = bs.query_history_k_data_plus(
                code,
                fields,
                start_date=start_fmt,
                end_date=end_fmt,
                frequency="d",
                adjustflag="2"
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
                        'is_st': row[17]
                    })

            return pd.DataFrame(data_list)

        except Exception as e:
            if attempt < retry - 1:
                time.sleep(1)
            else:
                print(f'获取 {code} 数据失败: {e}')
                return pd.DataFrame()

    return pd.DataFrame()


def fetch_stocks_batch(
    codes: list,
    start_date: str,
    end_date: str,
    max_workers: int = None,
    progress_callback: Callable = None
) -> pd.DataFrame:
    """
    并发获取多只股票的历史数据

    参数:
        codes: 股票代码列表
        start_date: 开始日期
        end_date: 结束日期
        max_workers: 最大并发数
        progress_callback: 进度回调函数 callback(completed, total)

    返回:
        合并后的 DataFrame
    """
    if max_workers is None:
        max_workers = settings.MAX_WORKERS

    all_data = []
    completed = 0
    total = len(codes)

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(fetch_stock_history, code, start_date, end_date): code
            for code in codes
        }

        for future in as_completed(futures):
            code = futures[future]
            try:
                df = future.result()
                if not df.empty:
                    all_data.append(df)
            except Exception as e:
                print(f'{code} 获取失败: {e}')

            completed += 1
            if progress_callback:
                progress_callback(completed, total)

    if all_data:
        return pd.concat(all_data, ignore_index=True)
    return pd.DataFrame()


# ==================== 增量更新 ====================

def incremental_update(
    end_date: str = None,
    force_full: bool = False,
    start_date_default: str = None,
    max_workers: int = None,
    progress_callback: Callable = None
) -> bool:
    """
    增量更新数据（按股票维度）

    参数:
        end_date: 结束日期，默认为今天
        force_full: 是否强制全量更新
        start_date_default: 全量更新的起始日期
        max_workers: 并发数
        progress_callback: 进度回调函数

    返回:
        是否有新数据更新
    """
    if start_date_default is None:
        start_date_default = settings.START_DATE_DEFAULT
    if max_workers is None:
        max_workers = settings.MAX_WORKERS

    db = get_db()

    if end_date is None:
        end_date = datetime.now().strftime('%Y%m%d')

    stocks_df = sync_stock_list()
    codes = stocks_df['code'].tolist()

    print(f'开始增量更新 {len(codes)} 只股票，结束日期: {end_date}')

    update_tasks = {}

    for code in codes:
        if force_full:
            start_date = start_date_default
        else:
            last_sync = db.get_stock_last_sync_date(code)
            if last_sync:
                start_date = (datetime.strptime(last_sync, '%Y%m%d') + timedelta(days=1)).strftime('%Y%m%d')
            else:
                start_date = start_date_default

        if start_date <= end_date:
            if start_date not in update_tasks:
                update_tasks[start_date] = []
            update_tasks[start_date].append(code)

    if not update_tasks:
        print('所有股票数据已是最新')
        return False

    total_codes = sum(len(v) for v in update_tasks.values())
    print(f'需更新 {total_codes} 只股票的数据')

    total_count = 0
    processed = 0

    for start_date, code_list in update_tasks.items():
        print(f'处理 {start_date} -> {end_date}，共 {len(code_list)} 只股票')

        def progress_cb(completed, total):
            nonlocal processed
            processed += 1
            if processed % 100 == 0:
                print(f'已处理 {processed}/{total_codes} 只股票')
            if progress_callback:
                progress_callback(processed, total_codes)

        df = fetch_stocks_batch(
            code_list,
            start_date,
            end_date,
            max_workers=max_workers,
            progress_callback=progress_cb
        )

        if not df.empty:
            db.save_daily_data(df)
            total_count += len(df)
            db.batch_update_sync_status(code_list, end_date)

    print(f'增量更新完成，共获取 {total_count} 条记录')
    return True


def get_price_data(
    codes: list,
    start_date: str = None,
    end_date: str = None
) -> pd.DataFrame:
    """
    获取价格数据（增量更新 + 数据库加载）

    参数:
        codes: 股票代码列表
        start_date: 开始日期
        end_date: 结束日期

    返回:
        价格透视表（index=日期, columns=股票代码）
    """
    if start_date is None:
        start_date = settings.START_DATE_DEFAULT
    if end_date is None:
        end_date = datetime.now().strftime('%Y%m%d')

    db = get_db()

    incremental_update(end_date)

    print('从数据库加载数据...')
    price_data = db.load_price_data(codes, start_date, end_date)

    if not price_data.empty:
        print(f'加载完成: {len(price_data)} 个交易日, {len(price_data.columns)} 只股票')
    else:
        print('警告: 未加载到任何数据')

    return price_data


# ==================== 板块数据同步 ====================

def sync_sector_data(progress_callback: Callable = None) -> dict:
    """
    同步板块数据（行业分类 + 指数成分）

    板块类型:
    - industry: 证监会行业分类
    - index_hs300: 沪深300成分
    - index_sz50: 上证50成分
    - index_zz500: 中证500成分
    """
    db = get_db()
    print('开始同步板块数据...')

    if progress_callback:
        progress_callback(0, 4, "正在获取行业分类...")

    # 1. 同步行业分类
    print('正在获取行业分类...')
    rs = bs.query_stock_industry()
    industry_data = []
    stock_industry = []

    while (rs.error_code == '0') & rs.next():
        row = rs.get_row_data()
        code = row[1]
        industry = row[3] if len(row) > 3 else ''
        classification = row[4] if len(row) > 4 else ''

        if industry:
            sector_code = industry[:3] if len(industry) >= 3 else industry
            sector_name = industry[3:] if len(industry) > 3 else industry

            industry_data.append((sector_code, sector_name, classification))
            stock_industry.append((code, sector_code))

    unique_industries = list(set(industry_data))
    db.save_sectors(unique_industries)
    print(f'行业分类: {len(unique_industries)} 个板块')

    db.clear_stock_sectors('证监会行业分类')
    db.save_stock_sectors(stock_industry)
    print(f'股票-行业关系: {len(stock_industry)} 条')

    if progress_callback:
        progress_callback(1, 4, "正在获取沪深300成分...")

    # 2. 同步沪深300成分
    print('正在获取沪深300成分...')
    rs = bs.query_hs300_stocks()
    hs300_stocks = []
    while (rs.error_code == '0') & rs.next():
        row = rs.get_row_data()
        hs300_stocks.append((row[1], 'index_hs300'))
    db.save_sectors([('index_hs300', '沪深300', '指数成分')])
    db.save_stock_sectors(hs300_stocks)
    print(f'沪深300: {len(hs300_stocks)} 只')

    if progress_callback:
        progress_callback(2, 4, "正在获取上证50成分...")

    # 3. 同步上证50成分
    print('正在获取上证50成分...')
    rs = bs.query_sz50_stocks()
    sz50_stocks = []
    while (rs.error_code == '0') & rs.next():
        row = rs.get_row_data()
        sz50_stocks.append((row[1], 'index_sz50'))
    db.save_sectors([('index_sz50', '上证50', '指数成分')])
    db.save_stock_sectors(sz50_stocks)
    print(f'上证50: {len(sz50_stocks)} 只')

    if progress_callback:
        progress_callback(3, 4, "正在获取中证500成分...")

    # 4. 同步中证500成分
    print('正在获取中证500成分...')
    rs = bs.query_zz500_stocks()
    zz500_stocks = []
    while (rs.error_code == '0') & rs.next():
        row = rs.get_row_data()
        zz500_stocks.append((row[1], 'index_zz500'))
    db.save_sectors([('index_zz500', '中证500', '指数成分')])
    db.save_stock_sectors(zz500_stocks)
    print(f'中证500: {len(zz500_stocks)} 只')

    if progress_callback:
        progress_callback(4, 4, "板块数据同步完成")

    print('板块数据同步完成')
    return {
        'industries': len(unique_industries),
        'hs300': len(hs300_stocks),
        'sz50': len(sz50_stocks),
        'zz500': len(zz500_stocks)
    }
