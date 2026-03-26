"""
backend/app/core/database.py - SQLite数据库模块
负责：数据库初始化、数据存储、查询
"""
import sqlite3
import pandas as pd
from datetime import datetime
from typing import Optional, List, Dict

from app.config import settings


class Database:
    """数据库管理器"""

    def __init__(self, db_path: str = None):
        self.db_path = db_path or settings.DATABASE_PATH
        self._init_db()

    def _get_connection(self):
        """获取数据库连接，并设置PRAGMA优化"""
        conn = sqlite3.connect(self.db_path)
        conn.execute('PRAGMA journal_mode = DELETE')
        conn.execute('PRAGMA synchronous = NORMAL')
        conn.execute('PRAGMA cache_size = -64000')
        conn.execute('PRAGMA temp_store = MEMORY')
        return conn

    def _init_db(self):
        """初始化数据库表结构"""
        conn = self._get_connection()
        cursor = conn.cursor()

        # 日线行情表（全字段，前复权）
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS daily_quotes (
                code TEXT NOT NULL,
                trade_date TEXT NOT NULL,
                open REAL,
                high REAL,
                low REAL,
                close REAL NOT NULL,
                preclose REAL,
                volume REAL,
                amount REAL,
                adjustflag TEXT,
                turn REAL,
                tradestatus TEXT,
                pct_chg REAL,
                pe_ttm REAL,
                pb_mrq REAL,
                ps_ttm REAL,
                pcf_ncf_ttm REAL,
                is_st TEXT,
                PRIMARY KEY (code, trade_date)
            ) WITHOUT ROWID
        ''')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_trade_date ON daily_quotes(trade_date)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_code ON daily_quotes(code)')

        # 股票列表表（含行业分类）
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS stock_list (
                code TEXT PRIMARY KEY,
                name TEXT,
                list_date TEXT,
                industry TEXT,
                industry_classification TEXT,
                updated_at TEXT
            )
        ''')

        # 股票同步状态表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS stock_sync_status (
                code TEXT PRIMARY KEY,
                last_sync_date TEXT,
                updated_at TEXT
            )
        ''')

        # 元数据表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS meta_info (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        ''')

        # 板块表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS sector_list (
                sector_code TEXT PRIMARY KEY,
                sector_name TEXT NOT NULL,
                sector_type TEXT NOT NULL,
                updated_at TEXT
            )
        ''')

        # 股票-板块关系表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS stock_sector (
                code TEXT NOT NULL,
                sector_code TEXT NOT NULL,
                updated_at TEXT,
                PRIMARY KEY (code, sector_code)
            )
        ''')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_stock_sector_code ON stock_sector(code)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_stock_sector_sector ON stock_sector(sector_code)')

        conn.commit()
        conn.close()

    # ==================== 日线数据操作 ====================

    def save_daily_data(self, df: pd.DataFrame):
        """批量保存日线数据（全字段）"""
        if df.empty:
            return

        conn = self._get_connection()
        cursor = conn.cursor()

        records = [(
            row['code'],
            row['trade_date'],
            row.get('open'),
            row.get('high'),
            row.get('low'),
            row.get('close'),
            row.get('preclose'),
            row.get('volume'),
            row.get('amount'),
            row.get('adjustflag'),
            row.get('turn'),
            row.get('tradestatus'),
            row.get('pct_chg'),
            row.get('pe_ttm'),
            row.get('pb_mrq'),
            row.get('ps_ttm'),
            row.get('pcf_ncf_ttm'),
            row.get('is_st')
        ) for _, row in df.iterrows()]

        cursor.executemany('''
            INSERT OR REPLACE INTO daily_quotes
            (code, trade_date, open, high, low, close, preclose, volume, amount,
             adjustflag, turn, tradestatus, pct_chg, pe_ttm, pb_mrq, ps_ttm, pcf_ncf_ttm, is_st)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', records)

        conn.commit()
        conn.close()

    def save_daily_data_with_status(self, df: pd.DataFrame, codes: List[str], sync_date: str):
        """事务保护：保存日线数据 + 更新同步状态（原子性）"""
        if df.empty:
            return

        conn = self._get_connection()
        try:
            cursor = conn.cursor()

            # 保存日线数据
            records = [(
                row['code'],
                row['trade_date'],
                row.get('open'),
                row.get('high'),
                row.get('low'),
                row.get('close'),
                row.get('preclose'),
                row.get('volume'),
                row.get('amount'),
                row.get('adjustflag'),
                row.get('turn'),
                row.get('tradestatus'),
                row.get('pct_chg'),
                row.get('pe_ttm'),
                row.get('pb_mrq'),
                row.get('ps_ttm'),
                row.get('pcf_ncf_ttm'),
                row.get('is_st')
            ) for _, row in df.iterrows()]

            cursor.executemany('''
                INSERT OR REPLACE INTO daily_quotes
                (code, trade_date, open, high, low, close, preclose, volume, amount,
                 adjustflag, turn, tradestatus, pct_chg, pe_ttm, pb_mrq, ps_ttm, pcf_ncf_ttm, is_st)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', records)

            # 更新同步状态
            now = datetime.now().strftime('%Y%m%d')
            status_records = [(code, sync_date, now) for code in codes]
            cursor.executemany('''
                INSERT OR REPLACE INTO stock_sync_status (code, last_sync_date, updated_at)
                VALUES (?, ?, ?)
            ''', status_records)

            conn.commit()
        except Exception as e:
            conn.rollback()
            raise e
        finally:
            conn.close()

    def load_price_data(self, codes: List[str], start_date: str, end_date: str) -> pd.DataFrame:
        """查询价格数据，返回透视表格式（index=日期, columns=股票代码）"""
        conn = self._get_connection()

        placeholders = ','.join(['?' for _ in codes])
        query = f'''
            SELECT code, trade_date, close
            FROM daily_quotes
            WHERE code IN ({placeholders})
            AND trade_date >= ? AND trade_date <= ?
            ORDER BY trade_date
        '''

        df = pd.read_sql_query(query, conn, params=codes + [start_date, end_date])
        conn.close()

        if df.empty:
            return pd.DataFrame()

        df['trade_date'] = pd.to_datetime(df['trade_date'])
        pivot_df = df.pivot(index='trade_date', columns='code', values='close')
        pivot_df = pivot_df.sort_index()

        return pivot_df

    def get_latest_trade_date(self) -> Optional[str]:
        """获取数据库中最新的交易日期"""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT MAX(trade_date) FROM daily_quotes")
        result = cursor.fetchone()
        conn.close()
        return result[0] if result and result[0] else None

    def count_records(self) -> int:
        """统计记录数"""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM daily_quotes")
        count = cursor.fetchone()[0]
        conn.close()
        return count

    # ==================== 股票列表操作 ====================

    def save_stock_list(self, df: pd.DataFrame):
        """保存股票列表（含行业分类）"""
        if df.empty:
            return

        conn = self._get_connection()
        cursor = conn.cursor()
        now = datetime.now().strftime('%Y%m%d')

        records = [(
            row['code'],
            row.get('name'),
            row.get('list_date'),
            row.get('industry'),
            row.get('industry_classification'),
            now
        ) for _, row in df.iterrows()]

        cursor.executemany('''
            INSERT OR REPLACE INTO stock_list
            (code, name, list_date, industry, industry_classification, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', records)

        conn.commit()
        conn.close()

    def get_stock_list(self) -> Optional[pd.DataFrame]:
        """获取股票列表"""
        conn = self._get_connection()
        df = pd.read_sql_query("SELECT * FROM stock_list", conn)
        conn.close()
        return df if not df.empty else None

    def get_stock_list_age(self) -> Optional[int]:
        """获取股票列表更新天数"""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT updated_at FROM stock_list LIMIT 1")
        result = cursor.fetchone()
        conn.close()
        if result and result[0]:
            last_update = datetime.strptime(result[0], '%Y%m%d')
            return (datetime.now() - last_update).days
        return None

    def get_existing_stock_codes(self) -> set:
        """获取已存在的股票代码集合"""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT code FROM stock_list")
        codes = {row[0] for row in cursor.fetchall()}
        conn.close()
        return codes

    def get_all_stock_codes(self) -> List[str]:
        """获取所有股票代码列表"""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT code FROM stock_list")
        codes = [row[0] for row in cursor.fetchall()]
        conn.close()
        return codes

    def insert_new_stocks(self, df: pd.DataFrame) -> int:
        """增量插入新股票（不覆盖已有）- 使用executemany优化"""
        if df.empty:
            return 0

        conn = self._get_connection()
        cursor = conn.cursor()
        now = datetime.now().strftime('%Y%m%d')

        # 使用 df.values.tolist() 替代 iterrows() 提高性能
        required_cols = ['code', 'name', 'list_date', 'industry', 'industry_classification']
        df_clean = df.reindex(columns=required_cols, fill_value='')

        records = [
            (row[0], row[1], row[2], row[3], row[4], now)
            for row in df_clean.values.tolist()
        ]

        # executemany + INSERT OR IGNORE 自动处理重复
        cursor.executemany('''
            INSERT OR IGNORE INTO stock_list
            (code, name, list_date, industry, industry_classification, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', records)

        inserted = cursor.rowcount
        conn.commit()
        conn.close()
        return inserted

    def get_stock_by_code(self, code: str) -> Optional[Dict]:
        """获取单只股票信息"""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT code, name, industry, industry_classification FROM stock_list WHERE code = ?",
            (code,)
        )
        row = cursor.fetchone()
        conn.close()
        if row:
            return {
                'code': row[0],
                'name': row[1],
                'industry': row[2],
                'industry_classification': row[3]
            }
        return None

    # ==================== 同步状态操作 ====================

    def get_stock_last_sync_date(self, code: str) -> Optional[str]:
        """获取单只股票最后同步日期"""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT last_sync_date FROM stock_sync_status WHERE code=?",
            (code,)
        )
        result = cursor.fetchone()
        conn.close()
        return result[0] if result else None

    def batch_get_sync_status(self, codes: List[str]) -> Dict[str, str]:
        """批量获取股票同步状态"""
        if not codes:
            return {}
        conn = self._get_connection()
        placeholders = ','.join(['?' for _ in codes])
        query = f"SELECT code, last_sync_date FROM stock_sync_status WHERE code IN ({placeholders})"
        cursor = conn.cursor()
        cursor.execute(query, codes)
        result = {row[0]: row[1] for row in cursor.fetchall()}
        conn.close()
        return result

    def batch_update_sync_status(self, codes: List[str], sync_date: str):
        """批量更新股票同步状态"""
        conn = self._get_connection()
        cursor = conn.cursor()
        now = datetime.now().strftime('%Y%m%d')

        records = [(code, sync_date, now) for code in codes]
        cursor.executemany('''
            INSERT OR REPLACE INTO stock_sync_status (code, last_sync_date, updated_at)
            VALUES (?, ?, ?)
        ''', records)

        conn.commit()
        conn.close()

    # ==================== 板块数据操作 ====================

    def save_sectors(self, sectors: List[tuple]):
        """保存板块列表"""
        if not sectors:
            return

        conn = self._get_connection()
        cursor = conn.cursor()
        now = datetime.now().strftime('%Y%m%d')

        records = [(s[0], s[1], s[2], now) for s in sectors]
        cursor.executemany('''
            INSERT OR REPLACE INTO sector_list (sector_code, sector_name, sector_type, updated_at)
            VALUES (?, ?, ?, ?)
        ''', records)

        conn.commit()
        conn.close()

    def save_stock_sectors(self, stock_sectors: List[tuple]):
        """保存股票-板块关系"""
        if not stock_sectors:
            return

        conn = self._get_connection()
        cursor = conn.cursor()
        now = datetime.now().strftime('%Y%m%d')

        records = [(s[0], s[1], now) for s in stock_sectors]
        cursor.executemany('''
            INSERT OR REPLACE INTO stock_sector (code, sector_code, updated_at)
            VALUES (?, ?, ?)
        ''', records)

        conn.commit()
        conn.close()

    def get_sectors_by_stock(self, code: str) -> List[tuple]:
        """获取股票所属板块"""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT s.sector_code, s.sector_name, s.sector_type
            FROM sector_list s
            JOIN stock_sector ss ON s.sector_code = ss.sector_code
            WHERE ss.code = ?
        ''', (code,))
        result = cursor.fetchall()
        conn.close()
        return result

    def get_stocks_by_sector(self, sector_code: str) -> List[str]:
        """获取板块内的股票代码列表"""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT code FROM stock_sector WHERE sector_code = ?",
            (sector_code,)
        )
        result = [row[0] for row in cursor.fetchall()]
        conn.close()
        return result

    def get_all_sectors(self) -> List[tuple]:
        """获取所有板块"""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT sector_code, sector_name, sector_type FROM sector_list")
        result = cursor.fetchall()
        conn.close()
        return result

    def clear_stock_sectors(self, sector_type: str = None):
        """清除股票-板块关系（可选按类型）"""
        conn = self._get_connection()
        cursor = conn.cursor()
        if sector_type:
            cursor.execute('''
                DELETE FROM stock_sector WHERE sector_code IN
                (SELECT sector_code FROM sector_list WHERE sector_type = ?)
            ''', (sector_type,))
        else:
            cursor.execute("DELETE FROM stock_sector")
        conn.commit()
        conn.close()

    # ==================== 统计信息 ====================

    def get_stats(self) -> Dict:
        """获取数据库统计信息"""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT COUNT(*) FROM daily_quotes")
        quotes_count = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM stock_list")
        stocks_count = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM sector_list")
        sectors_count = cursor.fetchone()[0]

        cursor.execute("SELECT MAX(trade_date) FROM daily_quotes")
        latest_date = cursor.fetchone()[0]

        conn.close()

        return {
            'quotes_count': quotes_count,
            'stocks_count': stocks_count,
            'sectors_count': sectors_count,
            'latest_trade_date': latest_date
        }

    def get_industry_distribution(self) -> List[Dict]:
        """获取行业分布统计"""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT industry, COUNT(*) as count
            FROM stock_list
            WHERE industry IS NOT NULL AND industry != ''
            GROUP BY industry
            ORDER BY count DESC
            LIMIT 50
        ''')
        result = [{'industry': row[0], 'count': row[1]} for row in cursor.fetchall()]
        conn.close()
        return result


# 模块级单例
_db_instance = None


def get_db() -> Database:
    """获取数据库实例（单例模式）"""
    global _db_instance
    if _db_instance is None:
        _db_instance = Database()
    return _db_instance
