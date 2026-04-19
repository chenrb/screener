"""
stocks/services/baostock_sync.py - Baostock 数据同步模块
负责：登录管理、数据获取、增量更新
"""
import baostock as bs
import pandas as pd
import time
import threading
import logging
from datetime import datetime, timedelta, date
from concurrent.futures import ProcessPoolExecutor, as_completed

from django.conf import settings
from django.db import connection, transaction

from stocks.models import StockList, DailyQuote, StockSyncStatus, SectorList, StockSector

logger = logging.getLogger("screener.sync")

# baostock 不是线程安全的，所有 API 调用必须串行
_bs_lock = threading.Lock()


# ==================== 登录管理 ====================

def login():
    """登录 baostock"""
    lg = bs.login()
    if lg.error_code != '0':
        raise Exception(f'登录失败: {lg.error_msg}')
    logger.info('baostock 登录成功')


def logout():
    """登出 baostock"""
    bs.logout()
    logger.info('baostock 已登出')


def _worker_init():
    """ProcessPoolExecutor worker 初始化：建立独立的 baostock 连接"""
    bs.logout()
    lg = bs.login()
    if lg.error_code != '0':
        raise RuntimeError(f'Worker baostock 登录失败: {lg.error_msg}')


# ==================== 交易日历 ====================

def get_trade_calendar(start_date: str, end_date: str) -> list:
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

def sync_stock_list(force: bool = False) -> pd.DataFrame:
    """增量同步股票列表"""
    if force:
        existing_codes = set()
    else:
        existing_codes = set(StockList.objects.values_list('code', flat=True))

    logger.info('正在获取股票列表...')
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
                })

    if not stock_data:
        logger.info(f'股票列表已是最新，共 {len(existing_codes)} 只')
        return pd.DataFrame(list(StockList.objects.values('code', 'name')))

    logger.info(f'发现 {len(stock_data)} 只新股票')

    now = datetime.now()
    records = [
        StockList(code=s['code'], name=s['name'], updated_at=now)
        for s in stock_data
    ]
    # INSERT OR IGNORE on duplicate PK
    with transaction.atomic():
        for rec in records:
            StockList.objects.get_or_create(
                code=rec.code,
                defaults={'name': rec.name, 'updated_at': rec.updated_at},
            )

    logger.info(f'新增 {len(records)} 只股票，共 {len(existing_codes) + len(records)} 只')
    return pd.DataFrame(list(StockList.objects.values('code', 'name')))


# ==================== 日线数据获取 ====================

def fetch_stock_history(code: str, start_date: str, end_date: str, retry: int = None) -> pd.DataFrame:
    """获取单只股票的历史日线数据（前复权）"""
    if retry is None:
        retry = settings.BASTOCK_RETRY_COUNT

    start_fmt = f"{start_date[:4]}-{start_date[4:6]}-{start_date[6:]}"
    end_fmt = f"{end_date[:4]}-{end_date[4:6]}-{end_date[6:]}"

    fields = "date,code,open,high,low,close,preclose,volume,amount,adjustflag,turn,tradestatus,pctChg,peTTM,pbMRQ,psTTM,pcfNcfTTM,isST"

    for attempt in range(retry):
        try:
            with _bs_lock:
                rs = bs.query_history_k_data_plus(
                    code, fields,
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


def _save_stock_data(code: str, df: pd.DataFrame, end_date: str) -> int:
    """将单只股票的数据写入数据库，返回写入条数"""
    if df.empty:
        return 0

    sql = """
    INSERT INTO daily_quotes (code, trade_date, open, high, low, close, volume, amount, pct_chg, turn, pe_ttm, pb_mrq, ps_ttm, pcf_ncf_ttm)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    ON DUPLICATE KEY UPDATE
        open=VALUES(open), high=VALUES(high), low=VALUES(low), close=VALUES(close),
        volume=VALUES(volume), amount=VALUES(amount), pct_chg=VALUES(pct_chg), turn=VALUES(turn),
        pe_ttm=VALUES(pe_ttm), pb_mrq=VALUES(pb_mrq), ps_ttm=VALUES(ps_ttm), pcf_ncf_ttm=VALUES(pcf_ncf_ttm)
    """
    params = []
    for _, row in df.iterrows():
        td = str(row['trade_date'])
        trade_date = date(int(td[:4]), int(td[4:6]), int(td[6:8]))
        params.append((
            row['code'], trade_date,
            row.get('open') if pd.notna(row.get('open')) else None,
            row.get('high') if pd.notna(row.get('high')) else None,
            row.get('low') if pd.notna(row.get('low')) else None,
            row.get('close') if pd.notna(row.get('close')) else None,
            int(row['volume']) if pd.notna(row.get('volume')) else None,
            row.get('amount') if pd.notna(row.get('amount')) else None,
            row.get('pct_chg') if pd.notna(row.get('pct_chg')) else None,
            row.get('turn') if pd.notna(row.get('turn')) else None,
            row.get('pe_ttm') if pd.notna(row.get('pe_ttm')) else None,
            row.get('pb_mrq') if pd.notna(row.get('pb_mrq')) else None,
            row.get('ps_ttm') if pd.notna(row.get('ps_ttm')) else None,
            row.get('pcf_ncf_ttm') if pd.notna(row.get('pcf_ncf_ttm')) else None,
        ))

    end_date_obj = date(int(end_date[:4]), int(end_date[4:6]), int(end_date[6:8]))

    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.executemany(sql, params)
        StockSyncStatus.objects.update_or_create(
            code=code,
            defaults={'last_sync_date': end_date_obj},
        )

    return len(params)


def sync_single_stock(code: str, start_date: str = None, end_date: str = None) -> dict:
    """同步单只股票的日线数据"""
    if end_date is None:
        end_date = datetime.now().strftime('%Y%m%d')

    if start_date is None:
        sync_status = StockSyncStatus.objects.filter(code=code).first()
        if sync_status and sync_status.last_sync_date:
            last_sync = sync_status.last_sync_date.strftime('%Y%m%d')
            start_date = (datetime.strptime(last_sync, '%Y%m%d') + timedelta(days=1)).strftime('%Y%m%d')
        else:
            start_date = settings.BASTOCK_START_DATE_DEFAULT

    if start_date > end_date:
        return {"code": code, "records": 0, "message": "数据已是最新"}

    df = fetch_stock_history(code, start_date, end_date)
    if df.empty:
        return {"code": code, "records": 0, "message": "无新数据"}

    count = _save_stock_data(code, df, end_date)
    return {"code": code, "records": count}


# ==================== 增量更新 ====================

def incremental_update(
    end_date: str = None,
    force_full: bool = False,
    start_date_default: str = None,
    max_workers: int = None,
) -> bool:
    """增量更新数据（多进程并发拉取，逐只入库并提交）"""
    if start_date_default is None:
        start_date_default = settings.BASTOCK_START_DATE_DEFAULT
    if max_workers is None:
        max_workers = settings.BASTOCK_MAX_WORKERS
    if end_date is None:
        end_date = datetime.now().strftime('%Y%m%d')

    stocks_df = sync_stock_list()
    codes = stocks_df['code'].tolist()

    logger.info(f'开始增量更新 {len(codes)} 只股票，结束日期: {end_date}')

    # 计算每只股票的起始日期
    code_start_dates = {}
    for code in codes:
        if force_full:
            code_start_dates[code] = start_date_default
        else:
            sync_status = StockSyncStatus.objects.filter(code=code).first()
            if sync_status and sync_status.last_sync_date:
                last_sync = sync_status.last_sync_date.strftime('%Y%m%d')
                code_start_dates[code] = (datetime.strptime(last_sync, '%Y%m%d') + timedelta(days=1)).strftime('%Y%m%d')
            else:
                code_start_dates[code] = start_date_default

    code_start_dates = {c: s for c, s in code_start_dates.items() if s <= end_date}

    if not code_start_dates:
        logger.info('所有股票数据已是最新')
        return False

    total = len(code_start_dates)
    logger.info(f'需更新 {total} 只股票的数据，并发进程数: {max_workers}')

    completed = 0
    success_count = 0
    fail_count = 0
    total_records = 0

    with ProcessPoolExecutor(max_workers=max_workers, initializer=_worker_init) as executor:
        futures = {
            executor.submit(fetch_stock_history, code, sd, end_date): code
            for code, sd in code_start_dates.items()
        }
        for future in as_completed(futures):
            code = futures[future]
            completed += 1
            try:
                df = future.result()
                if not df.empty:
                    count = _save_stock_data(code, df, end_date)
                    total_records += count
                    success_count += 1
                    logger.info(f'[{completed}/{total}] {code} 同步完成，{count} 条记录')
                else:
                    logger.info(f'[{completed}/{total}] {code} 无新数据')
            except Exception as e:
                fail_count += 1
                logger.error(f'[{completed}/{total}] {code} 同步失败: {e}')

    logger.info(f'增量更新完成: 成功 {success_count}, 失败 {fail_count}, 共 {total_records} 条记录')
    return total_records > 0


# ==================== 板块数据同步 ====================

def sync_sector_data() -> dict:
    """同步板块数据（行业分类 + 指数成分）"""
    logger.info('开始同步板块数据...')

    # 1. 同步行业分类
    logger.info('正在获取行业分类...')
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

    # Save sector list (INSERT OR IGNORE)
    sector_records = [
        {'sector_code': s[0], 'sector_name': s[1], 'sector_type': s[2]}
        for s in unique_industries
    ]
    if sector_records:
        with transaction.atomic():
            for rec in sector_records:
                SectorList.objects.get_or_create(
                    sector_code=rec['sector_code'],
                    defaults={'sector_name': rec['sector_name'], 'sector_type': rec['sector_type']},
                )
    logger.info(f'行业分类: {len(unique_industries)} 个板块')

    # Save stock-industry mappings (validate before deleting old data)
    stock_industry_records = [
        {'code': s[0], 'sector_code': s[1]}
        for s in stock_industry
    ]
    if stock_industry_records:
        with transaction.atomic():
            # Only delete old mappings after confirming we have new data
            industry_sector_codes = SectorList.objects.filter(
                sector_type='证监会行业分类'
            ).values_list('sector_code', flat=True)
            if industry_sector_codes:
                StockSector.objects.filter(sector_code__in=industry_sector_codes).delete()

            sql = """
            INSERT INTO stock_sector (code, sector_code)
            VALUES (%s, %s)
            ON DUPLICATE KEY UPDATE code=VALUES(code)
            """
            params = [(s['code'], s['sector_code']) for s in stock_industry_records]
            with connection.cursor() as cursor:
                cursor.executemany(sql, params)
        logger.info(f'股票-行业关系: {len(stock_industry)} 条')
    else:
        logger.warning('行业分类数据为空，保留已有映射不覆盖')

    # 2. 同步沪深300成分
    logger.info('正在获取沪深300成分...')
    rs = bs.query_hs300_stocks()
    hs300_stocks = []
    while (rs.error_code == '0') & rs.next():
        row = rs.get_row_data()
        hs300_stocks.append((row[1], 'index_hs300'))

    with transaction.atomic():
        SectorList.objects.update_or_create(
            sector_code='index_hs300',
            defaults={'sector_name': '沪深300', 'sector_type': '指数成分'},
        )
        if hs300_stocks:
            sql = "INSERT INTO stock_sector (code, sector_code) VALUES (%s, %s) ON DUPLICATE KEY UPDATE code=VALUES(code)"
            with connection.cursor() as cursor:
                cursor.executemany(sql, hs300_stocks)
    logger.info(f'沪深300: {len(hs300_stocks)} 只')

    # 3. 同步上证50成分
    logger.info('正在获取上证50成分...')
    rs = bs.query_sz50_stocks()
    sz50_stocks = []
    while (rs.error_code == '0') & rs.next():
        row = rs.get_row_data()
        sz50_stocks.append((row[1], 'index_sz50'))

    with transaction.atomic():
        SectorList.objects.update_or_create(
            sector_code='index_sz50',
            defaults={'sector_name': '上证50', 'sector_type': '指数成分'},
        )
        if sz50_stocks:
            sql = "INSERT INTO stock_sector (code, sector_code) VALUES (%s, %s) ON DUPLICATE KEY UPDATE code=VALUES(code)"
            with connection.cursor() as cursor:
                cursor.executemany(sql, sz50_stocks)
    logger.info(f'上证50: {len(sz50_stocks)} 只')

    # 4. 同步中证500成分
    logger.info('正在获取中证500成分...')
    rs = bs.query_zz500_stocks()
    zz500_stocks = []
    while (rs.error_code == '0') & rs.next():
        row = rs.get_row_data()
        zz500_stocks.append((row[1], 'index_zz500'))

    with transaction.atomic():
        SectorList.objects.update_or_create(
            sector_code='index_zz500',
            defaults={'sector_name': '中证500', 'sector_type': '指数成分'},
        )
        if zz500_stocks:
            sql = "INSERT INTO stock_sector (code, sector_code) VALUES (%s, %s) ON DUPLICATE KEY UPDATE code=VALUES(code)"
            with connection.cursor() as cursor:
                cursor.executemany(sql, zz500_stocks)
    logger.info(f'中证500: {len(zz500_stocks)} 只')

    logger.info('板块数据同步完成')
    return {
        'industries': len(unique_industries),
        'hs300': len(hs300_stocks),
        'sz50': len(sz50_stocks),
        'zz500': len(zz500_stocks),
    }
