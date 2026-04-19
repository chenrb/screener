"""
stocks/services/akshare_sync.py - AKShare 数据同步模块
负责：从东方财富获取总股本、流通股本数据
"""
import time
import logging

import akshare as ak
from django.conf import settings

from stocks.models import StockList

logger = logging.getLogger("screener.sync")

BATCH_SIZE = 100


def _parse_stock_info(df):
    """解析 stock_individual_info_em 返回的 item-value 长格式 DataFrame"""
    if df is None or df.empty:
        return None, None
    info = dict(zip(df["item"], df["value"]))
    total = info.get("总股本")
    circulating = info.get("流通股")
    # 转为整数（AKShare 可能返回字符串或 float）
    try:
        total = int(float(total)) if total else None
    except (ValueError, TypeError):
        total = None
    try:
        circulating = int(float(circulating)) if circulating else None
    except (ValueError, TypeError):
        circulating = None
    return total, circulating


def sync_stock_capital(force=False):
    """
    同步所有股票的总股本和流通股本。

    Args:
        force: 为 True 时全量更新（包括已有数据的股票），否则跳过已有数据的股票

    Returns:
        dict: {'total': 总数, 'updated': 更新数, 'skipped': 跳过数, 'failed': 失败数}
    """
    delay = settings.AKSHARE_REQUEST_DELAY

    if force:
        stocks = list(StockList.objects.all())
    else:
        stocks = list(StockList.objects.filter(total_shares__isnull=True))

    total = len(stocks)
    logger.info(f"开始同步股本数据，共 {total} 只股票（force={force}）")

    updated = 0
    skipped = 0
    failed = 0
    batch = []

    for i, stock in enumerate(stocks, 1):
        # 去掉 sh./sz. 前缀
        code = stock.code.replace("sh.", "").replace("sz.", "")

        try:
            df = ak.stock_individual_info_em(symbol=code)
            total_shares, circulating_shares = _parse_stock_info(df)

            if total_shares is not None:
                stock.total_shares = total_shares
                stock.circulating_shares = circulating_shares
                batch.append(stock)
                updated += 1
            else:
                skipped += 1

        except Exception as e:
            failed += 1
            logger.warning(f"[{i}/{total}] {stock.code} 获取失败: {e}")

        # 批量写入
        if len(batch) >= BATCH_SIZE:
            StockList.objects.bulk_update(batch, ["total_shares", "circulating_shares"])
            logger.info(
                f"[{i}/{total}] 批量写入 {len(batch)} 只，"
                f"已更新 {updated}，失败 {failed}，跳过 {skipped}"
            )
            batch = []

        time.sleep(delay)

    # 写入剩余
    if batch:
        StockList.objects.bulk_update(batch, ["total_shares", "circulating_shares"])
        logger.info(f"批量写入最后 {len(batch)} 只")

    result = {
        "total": total,
        "updated": updated,
        "skipped": skipped,
        "failed": failed,
    }
    logger.info(f"股本同步完成: {result}")
    return result
