"""
stocks/services/financial_data.py - 财务数据获取模块
按需从 akshare 拉取三大报表、股本结构、分红、新闻数据，写入 DB 缓存。
"""
import logging
from datetime import datetime

import akshare as ak
import pandas as pd
from django.db import connection

logger = logging.getLogger("screener.financial")


# ─── Helpers ──────────────────────────────────────────────────────────

def _code_to_akshare(code: str) -> str:
    """sh.600519 → 600519"""
    return code.replace("sh.", "").replace("sz.", "")


def _upsert(table: str, rows: list[dict], unique_cols: list[str]):
    """Generic upsert via raw SQL."""
    if not rows:
        return 0
    cols = list(rows[0].keys())
    placeholders = ", ".join(["%s"] * len(cols))
    col_names = ", ".join(f"`{c}`" for c in cols)
    update_clause = ", ".join(
        f"`{c}`=VALUES(`{c}`)" for c in cols if c not in unique_cols
    )
    sql = (
        f"INSERT INTO `{table}` ({col_names}) VALUES ({placeholders}) "
        f"ON DUPLICATE KEY UPDATE {update_clause}"
    )
    with connection.cursor() as cursor:
        for row in rows:
            cursor.execute(sql, [row.get(c) for c in cols])
    return len(rows)


def _query_db(table: str, where: str, params: list) -> list[dict]:
    """Simple SELECT * query."""
    sql = f"SELECT * FROM `{table}` WHERE {where}"
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]


def _safe_float(val):
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    try:
        return float(val)
    except (ValueError, TypeError):
        return None


def _report_type_from_date(report_date_str: str) -> str:
    """从报告期字符串推断类型，如 20250930 → Q3, 20241231 → annual"""
    month = report_date_str[4:6]
    return {"03": "Q1", "06": "Q2", "09": "Q3", "12": "annual"}.get(month, "")


# ─── Income Statement ─────────────────────────────────────────────────

_INCOME_COL_MAP = {
    "报告日": "report_date",
    "营业总收入": "total_revenue",
    "营业收入": "revenue",
    "营业总成本": "total_cogs",
    "营业成本": "cogs",
    "营业利润": "operating_profit",
    "利润总额": "total_profit",
    "净利润": "net_income",
    "归属于母公司所有者的净利润": "net_income_parent",
    "基本每股收益": "eps",
    "稀释每股收益": "diluted_eps",
}


def fetch_income_statement(code: str, refresh: bool = False) -> list[dict]:
    """获取利润表数据。refresh=True 时从 akshare 重新拉取。"""
    if not refresh:
        rows = _query_db("income_statement", "code = %s ORDER BY report_date DESC", [code])
        if rows:
            return rows

    ak_code = _code_to_akshare(code)
    try:
        df = ak.stock_financial_report_sina(stock=ak_code, symbol="利润表")
    except Exception as e:
        logger.warning(f"利润表获取失败 {code}: {e}")
        return []

    if df is None or df.empty:
        return []

    rows = []
    for _, r in df.iterrows():
        mapped = {}
        for cn, db_col in _INCOME_COL_MAP.items():
            if cn in r.index:
                mapped[db_col] = _safe_float(r[cn])
        if "报告日" not in r.index or pd.isna(r.get("报告日")):
            continue
        mapped["code"] = code
        report_date_str = str(int(r["报告日"]))
        mapped["report_date"] = f"{report_date_str[:4]}-{report_date_str[4:6]}-{report_date_str[6:8]}"
        mapped["report_type"] = _report_type_from_date(report_date_str)
        mapped["gross_profit"] = (
            (mapped.get("revenue") or 0) - (mapped.get("cogs") or 0)
        ) or None
        rows.append(mapped)

    _upsert("income_statement", rows, ["code", "report_date"])
    logger.info(f"利润表同步 {code}: {len(rows)} 条")
    return rows


# ─── Balance Sheet ─────────────────────────────────────────────────────

_BALANCE_COL_MAP = {
    "报告日": "report_date",
    "资产总计": "total_assets",
    "流动资产合计": "total_current_assets",
    "非流动资产合计": "total_non_current_assets",
    "负债合计": "total_liabilities",
    "流动负债合计": "total_current_liabilities",
    "非流动负债合计": "total_non_current_liabilities",
    "所有者权益(或股东权益)合计": "total_equity",
    "归属于母公司股东权益合计": "equity_parent",
    "货币资金": "cash",
    "应收账款": "accounts_receivable",
    "存货": "inventory",
    "短期借款": "short_term_debt",
    "长期借款": "long_term_debt",
}


def fetch_balance_sheet(code: str, refresh: bool = False) -> list[dict]:
    """获取资产负债表数据。"""
    if not refresh:
        rows = _query_db("balance_sheet", "code = %s ORDER BY report_date DESC", [code])
        if rows:
            return rows

    ak_code = _code_to_akshare(code)
    try:
        df = ak.stock_financial_report_sina(stock=ak_code, symbol="资产负债表")
    except Exception as e:
        logger.warning(f"资产负债表获取失败 {code}: {e}")
        return []

    if df is None or df.empty:
        return []

    rows = []
    for _, r in df.iterrows():
        mapped = {}
        for cn, db_col in _BALANCE_COL_MAP.items():
            if cn in r.index:
                mapped[db_col] = _safe_float(r[cn])
        if "报告日" not in r.index or pd.isna(r.get("报告日")):
            continue
        mapped["code"] = code
        report_date_str = str(int(r["报告日"]))
        mapped["report_date"] = f"{report_date_str[:4]}-{report_date_str[4:6]}-{report_date_str[6:8]}"
        mapped["report_type"] = _report_type_from_date(report_date_str)
        rows.append(mapped)

    _upsert("balance_sheet", rows, ["code", "report_date"])
    logger.info(f"资产负债表同步 {code}: {len(rows)} 条")
    return rows


# ─── Cashflow Statement ───────────────────────────────────────────────

_CASHFLOW_COL_MAP = {
    "报告日": "report_date",
    "经营活动产生的现金流量净额": "ocf",
    "投资活动产生的现金流量净额": "icf",
    "筹资活动产生的现金流量净额": "fcf",
    "现金及现金等价物净增加额": "net_change_cash",
}


def fetch_cashflow_statement(code: str, refresh: bool = False) -> list[dict]:
    """获取现金流量表数据。"""
    if not refresh:
        rows = _query_db("cashflow_statement", "code = %s ORDER BY report_date DESC", [code])
        if rows:
            return rows

    ak_code = _code_to_akshare(code)
    try:
        df = ak.stock_financial_report_sina(stock=ak_code, symbol="现金流量表")
    except Exception as e:
        logger.warning(f"现金流量表获取失败 {code}: {e}")
        return []

    if df is None or df.empty:
        return []

    rows = []
    for _, r in df.iterrows():
        mapped = {}
        for cn, db_col in _CASHFLOW_COL_MAP.items():
            if cn in r.index:
                mapped[db_col] = _safe_float(r[cn])
        if "报告日" not in r.index or pd.isna(r.get("报告日")):
            continue
        mapped["code"] = code
        report_date_str = str(int(r["报告日"]))
        mapped["report_date"] = f"{report_date_str[:4]}-{report_date_str[4:6]}-{report_date_str[6:8]}"
        mapped["report_type"] = _report_type_from_date(report_date_str)
        # capex: 固定资产、无形资产等支付的现金
        for capex_col in ["购建固定资产、无形资产和其他长期资产支付的现金"]:
            if capex_col in r.index:
                mapped["capex"] = _safe_float(r[capex_col])
                break
        rows.append(mapped)

    _upsert("cashflow_statement", rows, ["code", "report_date"])
    logger.info(f"现金流量表同步 {code}: {len(rows)} 条")
    return rows


# ─── Share Structure ──────────────────────────────────────────────────

def fetch_share_structure(code: str, refresh: bool = False) -> list[dict]:
    """从 akshare stock_share_change_cninfo 获取股本变更数据。"""
    if not refresh:
        rows = _query_db("share_structure", "code = %s ORDER BY trade_date DESC", [code])
        if rows:
            return rows

    ak_code = _code_to_akshare(code)
    try:
        df = ak.stock_share_change_cninfo(symbol=ak_code)
    except Exception as e:
        logger.warning(f"股本结构获取失败 {code}: {e}")
        return []

    if df is None or df.empty:
        return []

    rows = []
    for _, r in df.iterrows():
        change_date = r.get("变动日期")
        if change_date is None or pd.isna(change_date):
            continue
        total_share = _safe_float(r.get("总股本"))
        if total_share is None:
            continue
        float_share = _safe_float(r.get("已流通股份"))
        date_str = str(change_date)[:10]
        rows.append({
            "code": code,
            "trade_date": date_str,
            "total_share": int(total_share * 10000) if total_share else None,
            "float_share": int(float_share * 10000) if float_share else None,
        })

    _upsert("share_structure", rows, ["code", "trade_date"])
    logger.info(f"股本结构同步 {code}: {len(rows)} 条")
    return rows


# ─── Dividend ──────────────────────────────────────────────────────────

def fetch_dividend(code: str, refresh: bool = False) -> list[dict]:
    """获取分红数据。每条原始记录按 cash/stock/convert 拆分为独立行。"""
    if not refresh:
        rows = _query_db("dividend", "code = %s ORDER BY ex_date DESC", [code])
        if rows:
            return rows

    ak_code = _code_to_akshare(code)
    try:
        df = ak.stock_dividend_cninfo(symbol=ak_code)
    except Exception as e:
        logger.warning(f"分红数据获取失败 {code}: {e}")
        return []

    if df is None or df.empty:
        return []

    rows = []
    for _, r in df.iterrows():
        ex_date = r.get("除权日")
        if ex_date is None or pd.isna(ex_date):
            continue
        ex_date_str = str(ex_date)[:10]

        # 派息 → cash
        cash_amount = _safe_float(r.get("派息比例"))
        if cash_amount and cash_amount > 0:
            rows.append({
                "code": code,
                "ex_date": ex_date_str,
                "div_type": "cash",
                "div_amount": cash_amount,
            })

        # 送股 → stock
        stock_amount = _safe_float(r.get("送股比例"))
        if stock_amount and stock_amount > 0:
            rows.append({
                "code": code,
                "ex_date": ex_date_str,
                "div_type": "stock",
                "div_amount": stock_amount,
            })

        # 转增 → convert
        convert_amount = _safe_float(r.get("转增比例"))
        if convert_amount and convert_amount > 0:
            rows.append({
                "code": code,
                "ex_date": ex_date_str,
                "div_type": "convert",
                "div_amount": convert_amount,
            })

    _upsert("dividend", rows, ["code", "ex_date", "div_type"])
    logger.info(f"分红同步 {code}: {len(rows)} 条")
    return rows


# ─── Stock News ────────────────────────────────────────────────────────

def fetch_stock_news(code: str, refresh: bool = False) -> list[dict]:
    """获取个股新闻。related_codes 支持逗号分隔多股票。"""
    if not refresh:
        rows = _query_db(
            "stock_news",
            "related_codes LIKE %s ORDER BY pub_date DESC LIMIT 50",
            [f"%{code}%"],
        )
        if rows:
            return rows

    ak_code = _code_to_akshare(code)
    try:
        df = ak.stock_news_em(symbol=ak_code)
    except Exception as e:
        logger.warning(f"个股新闻获取失败 {code}: {e}")
        return []

    if df is None or df.empty:
        return []

    rows = []
    for _, r in df.iterrows():
        pub_date = r.get("发布时间")
        if pub_date is None or pd.isna(pub_date):
            continue
        url = str(r.get("新闻链接", ""))[:500]
        # 查 DB 是否已有该新闻（可能关联其他股票）
        existing = _query_db("stock_news", "url = %s", [url])
        if existing:
            existing_codes = existing[0].get("related_codes", "")
            codes_set = set(existing_codes.split(",")) if existing_codes else set()
            codes_set.add(code)
            new_codes = ",".join(sorted(codes_set))
            rows.append({
                "title": str(r.get("新闻标题", ""))[:200],
                "content": str(r.get("新闻内容", "")),
                "source": str(r.get("文章来源", ""))[:50],
                "url": url,
                "pub_date": str(pub_date)[:19],
                "related_codes": new_codes,
            })
        else:
            rows.append({
                "title": str(r.get("新闻标题", ""))[:200],
                "content": str(r.get("新闻内容", "")),
                "source": str(r.get("文章来源", ""))[:50],
                "url": url,
                "pub_date": str(pub_date)[:19],
                "related_codes": code,
            })

    _upsert("stock_news", rows, ["url"])
    logger.info(f"个股新闻同步 {code}: {len(rows)} 条")
    return rows


# ─── Macro News ────────────────────────────────────────────────────────

_MACRO_CATEGORY_KEYWORDS = {
    "monetary_policy": ["央行", "利率", "降准", "降息", "加息", "货币政策", "LPR", "MLF",
                        "逆回购", "流动性", "信贷", "社融", "外汇", "汇率"],
    "economic_data": ["GDP", "CPI", "PPI", "PMI", "通胀", "通缩", "进出口", "贸易",
                      "消费", "投资", "工业增加值", "就业", "失业", "居民收入"],
    "market_dynamic": ["股市", "A股", "港股", "美股", "债券", "基金", "期货", "黄金",
                       "原油", "比特币", "纳斯达克", "沪指", "深成指", "创业板",
                       "北交所", "上市", "退市", "融资", "北向", "南向"],
    "industry_policy": ["新能源", "芯片", "半导体", "人工智能", "AI", "5G", "碳中和",
                        "环保", "房产", "地产", "保障房", "新能源车", "光伏", "风电",
                        "生物医药", "医保", "集采", "教育", "医疗", "互联网"],
}


def _classify_macro_news(title: str) -> str:
    """根据标题关键词分类宏观新闻。"""
    for category, keywords in _MACRO_CATEGORY_KEYWORDS.items():
        for kw in keywords:
            if kw in title:
                return category
    return ""


def fetch_macro_news(refresh: bool = False) -> list[dict]:
    """获取宏观新闻（CCTV）。"""
    if not refresh:
        rows = _query_db("macro_news", "1=1 ORDER BY pub_date DESC LIMIT 50", [])
        if rows:
            return rows

    today = datetime.now().strftime("%Y%m%d")
    try:
        df = ak.news_cctv(date=today)
    except Exception as e:
        logger.warning(f"宏观新闻获取失败: {e}")
        return []

    if df is None or df.empty:
        return []

    rows = []
    for _, r in df.iterrows():
        pub_date = r.get("date")
        if pub_date is None or pd.isna(pub_date):
            continue
        date_str = str(pub_date)
        title = str(r.get("title", ""))
        rows.append({
            "title": title[:200],
            "content": str(r.get("content", "")),
            "source": "CCTV",
            "url": "",
            "pub_date": f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:8]}",
            "category": _classify_macro_news(title),
        })

    _upsert("macro_news", rows, ["title", "pub_date"])
    logger.info(f"宏观新闻同步: {len(rows)} 条")
    return rows
