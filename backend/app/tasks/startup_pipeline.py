"""
backend/app/tasks/startup_pipeline.py - 启动流水线
启动时异步执行：检查交易日 → 延时调度 → 同步数据 → 计算 RPS/RSI
"""
import asyncio
from datetime import datetime

from app.utils.logging import app_logger, sync_logger as logger
from app.core.database import async_session_factory
from app.core.baostock import login, logout, get_trade_calendar, sync_stock_list, incremental_update, sync_sector_data
from app.core.rps import calculate_and_save_rps
from app.core.rsi import calculate_and_save_rsi
from app.core.ma import calculate_and_save_ma


def _is_trade_day(date_str: str) -> bool:
    """通过 baostock 交易日历判断是否为交易日（需要已 login）"""
    trade_days = get_trade_calendar(date_str, date_str)
    return len(trade_days) > 0


def _seconds_until_19pm() -> float:
    """计算距离今天 19:00 的秒数，如果已过则返回 0"""
    now = datetime.now()
    target = now.replace(hour=19, minute=0, second=0, microsecond=0)
    if now >= target:
        return 0
    return (target - now).total_seconds()


async def _run_pipeline():
    """执行完整流水线：同步 → 计算 RPS"""
    logger.info('启动流水线开始执行')

    async with async_session_factory() as session:
        try:
            # Step 1: Sync stock list
            logger.info('[Pipeline] Step 1: 同步股票列表')
            login()
            try:
                await sync_stock_list(session)
                await session.commit()
            except Exception as e:
                logger.error(f'[Pipeline] Step 1 失败: {e}')
                await session.rollback()

            # Step 2: Incremental update daily quotes
            logger.info('[Pipeline] Step 2: 增量同步日线数据')
            try:
                end_date = datetime.now().strftime('%Y%m%d')
                await incremental_update(
                    session,
                    end_date=end_date,
                    start_date_default='20251201',
                    max_workers=5,
                )
                await session.commit()
            except Exception as e:
                logger.error(f'[Pipeline] Step 2 失败: {e}')
                await session.rollback()

            # Step 3: Sync sector data
            logger.info('[Pipeline] Step 3: 同步板块数据')
            try:
                await sync_sector_data(session)
                await session.commit()
            except Exception as e:
                logger.error(f'[Pipeline] Step 3 失败: {e}')
                await session.rollback()

        finally:
            logout()

        # Step 4: Calculate and save RPS (outside baostock login)
        logger.info('[Pipeline] Step 4: 计算 RPS')
        try:
            await calculate_and_save_rps(session)
            await session.commit()
        except Exception as e:
            logger.error(f'[Pipeline] Step 4 失败: {e}')
            await session.rollback()

        # Step 5: Calculate and save RSI
        logger.info('[Pipeline] Step 5: 计算 RSI')
        try:
            await calculate_and_save_rsi(session)
            await session.commit()
        except Exception as e:
            logger.error(f'[Pipeline] Step 5 失败: {e}')
            await session.rollback()

        # Step 6: Calculate and save MA
        logger.info('[Pipeline] Step 6: 计算 MA')
        try:
            await calculate_and_save_ma(session)
            await session.commit()
        except Exception as e:
            logger.error(f'[Pipeline] Step 6 失败: {e}')
            await session.rollback()

    logger.info('启动流水线执行完成')


async def _check_sector_health():
    """检查板块数据是否缺失，返回 True 表示需要同步"""
    from sqlalchemy import select, func
    from app.core.models import StockSector as StockSectorModel

    async with async_session_factory() as session:
        result = await session.execute(
            select(func.count(StockSectorModel.id))
        )
        count = result.scalar()
        if count == 0:
            logger.warning('板块数据缺失 (stock_sector 为空)，需要同步')
            return True
    return False


async def _run_rps_only():
    """仅计算 RPS + RSI（数据已同步但指标未算的情况）"""
    # Check if sector data is missing and sync if needed
    try:
        if await _check_sector_health():
            logger.info('检测到板块数据缺失，执行板块同步...')
            async with async_session_factory() as session:
                login()
                try:
                    await sync_sector_data(session)
                    await session.commit()
                    logger.info('板块数据同步完成')
                except Exception as e:
                    logger.error(f'板块同步失败: {e}')
                    await session.rollback()
                finally:
                    logout()
    except Exception as e:
        logger.error(f'板块健康检查失败: {e}')

    async with async_session_factory() as session:
        try:
            await calculate_and_save_rps(session)
            await session.commit()
        except Exception as e:
            logger.error(f'RPS 计算失败: {e}')
            await session.rollback()
        try:
            await calculate_and_save_rsi(session)
            await session.commit()
        except Exception as e:
            logger.error(f'RSI 计算失败: {e}')
            await session.rollback()
        try:
            await calculate_and_save_ma(session)
            await session.commit()
        except Exception as e:
            logger.error(f'MA 计算失败: {e}')
            await session.rollback()


async def startup_pipeline():
    """
    启动流水线入口。

    逻辑：
    1. 检查 daily_quotes 最新日期是否已是今天 → 是则跳过同步，仅检查欠算 RPS
    2. 当前时间 >= 19:00 → 立即执行
       当前时间 < 19:00 → sleep 到 19:00 后执行
    """
    from sqlalchemy import select, func
    from app.core.models import DailyQuote as DailyQuoteModel, RpsDaily as RpsDailyModel, RsiDaily as RsiDailyModel, MaDaily as MaDailyModel

    app_logger.info('启动流水线: 检查数据状态...')

    async with async_session_factory() as session:
        # Check daily_quotes latest date
        result = await session.execute(
            select(func.max(DailyQuoteModel.trade_date))
        )
        quotes_latest = result.scalar()

        # Check rps_daily latest date
        rps_result = await session.execute(
            select(func.max(RpsDailyModel.trade_date))
        )
        rps_latest = rps_result.scalar()

        # Check rsi_daily latest date
        rsi_result = await session.execute(
            select(func.max(RsiDailyModel.trade_date))
        )
        rsi_latest = rsi_result.scalar()

        # Check ma_daily latest date
        ma_result = await session.execute(
            select(func.max(MaDailyModel.trade_date))
        )
        ma_latest = ma_result.scalar()

    today = datetime.now().date()
    today_str = today.strftime('%Y%m%d')

    # 通过 baostock 判断今天是否为交易日
    login()
    try:
        is_trade_day = _is_trade_day(today_str)
    finally:
        logout()

    app_logger.info(f'数据状态: daily_quotes 最新={quotes_latest}, rps_daily 最新={rps_latest}, rsi_daily 最新={rsi_latest}, ma_daily 最新={ma_latest}, 今天={today} ({"交易日" if is_trade_day else "非交易日"})')

    # 判断 RPS、RSI、MA 是否都已最新
    rps_up_to_date = rps_latest and quotes_latest and rps_latest >= quotes_latest
    rsi_up_to_date = rsi_latest and quotes_latest and rsi_latest >= quotes_latest
    ma_up_to_date = ma_latest and quotes_latest and ma_latest >= quotes_latest

    # 非交易日：无新数据，只检查 RPS/RSI/MA 是否欠算
    if not is_trade_day:
        app_logger.info('今天非交易日，无新数据，检查 RPS/RSI/MA 是否欠算')
        if rps_up_to_date and rsi_up_to_date and ma_up_to_date:
            app_logger.info('RPS、RSI 和 MA 均已是最新，无需执行')
            return
        if quotes_latest:
            await _run_rps_only()
            return
        app_logger.info('无数据，等待下一个交易日同步')
        return

    # 交易日 — 检查 quotes 是否已同步到今天
    if quotes_latest and quotes_latest >= today:
        app_logger.info('daily_quotes 已是最新，检查 RPS/RSI/MA 是否欠算')
        if rps_up_to_date and rsi_up_to_date and ma_up_to_date:
            app_logger.info('RPS、RSI 和 MA 均已是最新，无需执行')
            return
        # Quotes up to date but RPS/RSI/MA lagging — run calc only
        await _run_rps_only()
        return

    # Need to sync — check time window (baostock data available after 17:30)
    seconds = _seconds_until_19pm()
    if seconds > 0:
        app_logger.info(f'当前未到 19:00，将在 {seconds/60:.0f} 分钟后执行流水线')
        await asyncio.sleep(seconds)
    else:
        app_logger.info('已过 19:00，立即执行流水线')

    await _run_pipeline()
