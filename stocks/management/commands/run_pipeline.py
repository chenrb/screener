"""
run_pipeline - 完整流水线（替代原 startup_pipeline.py）

用法：
    python manage.py run_pipeline
    python manage.py run_pipeline --skip-sync   # 跳过同步，只计算指标
    python manage.py run_pipeline --force        # 强制全量同步
"""
import logging
from datetime import datetime

from django.core.management.base import BaseCommand
from django.db import models

logger = logging.getLogger("screener.sync")


class Command(BaseCommand):
    help = '运行完整数据同步和计算流水线'

    def add_arguments(self, parser):
        parser.add_argument('--skip-sync', action='store_true', help='跳过数据同步，只计算指标')
        parser.add_argument('--force', action='store_true', help='强制全量同步')

    def handle(self, *args, **options):
        from stocks.models import DailyQuote, RpsDaily, RsiDaily, MaDaily, StockSector
        from stocks.services.baostock_sync import (
            login, logout, get_trade_calendar,
            sync_stock_list, incremental_update, sync_sector_data,
        )
        from stocks.services.rps_engine import calculate_and_save_rps
        from stocks.services.rsi_engine import calculate_and_save_rsi
        from stocks.services.ma_engine import calculate_and_save_ma

        skip_sync = options['skip_sync']
        force = options['force']

        self.stdout.write('启动流水线...')

        # 检查数据状态
        quotes_latest = DailyQuote.objects.aggregate(
            max_date__max=models.Max('trade_date')
        )['max_date__max']
        rps_latest = RpsDaily.objects.aggregate(
            max_date__max=models.Max('trade_date')
        )['max_date__max']
        rsi_latest = RsiDaily.objects.aggregate(
            max_date__max=models.Max('trade_date')
        )['max_date__max']
        ma_latest = MaDaily.objects.aggregate(
            max_date__max=models.Max('trade_date')
        )['max_date__max']

        today = datetime.now().date()
        today_str = today.strftime('%Y%m%d')

        # 判断是否为交易日
        login()
        try:
            is_trade_day = len(get_trade_calendar(today_str, today_str)) > 0
        finally:
            logout()

        self.stdout.write(f'数据状态: quotes={quotes_latest}, rps={rps_latest}, '
                          f'rsi={rsi_latest}, ma={ma_latest}, today={today} '
                          f'({"交易日" if is_trade_day else "非交易日"})')

        rps_up_to_date = rps_latest and quotes_latest and rps_latest >= quotes_latest
        rsi_up_to_date = rsi_latest and quotes_latest and rsi_latest >= quotes_latest
        ma_up_to_date = ma_latest and quotes_latest and ma_latest >= quotes_latest

        # 非交易日且指标都最新 → 跳过
        if not is_trade_day and rps_up_to_date and rsi_up_to_date and ma_up_to_date:
            self.stdout.write('非交易日且指标均为最新，无需执行')
            return

        # 只算指标的情况
        if skip_sync or (quotes_latest and quotes_latest >= today):
            self.stdout.write('跳过同步，检查指标是否需要计算...')
            # 检查板块健康
            sector_count = StockSector.objects.count()
            if sector_count == 0:
                self.stdout.write('板块数据缺失，执行同步...')
                login()
                try:
                    sync_sector_data()
                finally:
                    logout()
            self._calculate_all()
            return

        # 完整流水线
        self.stdout.write('执行完整流水线...')
        login()
        try:
            # Step 1: 同步股票列表
            self.stdout.write('[1/6] 同步股票列表...')
            sync_stock_list(force=force)

            # Step 2: 增量同步日线
            self.stdout.write('[2/6] 增量同步日线数据...')
            incremental_update(
                end_date=today_str,
                start_date_default='20251201' if not force else '20200101',
                max_workers=5,
            )

            # Step 3: 同步板块
            self.stdout.write('[3/6] 同步板块数据...')
            sync_sector_data()
        finally:
            logout()

        # Step 4-6: 计算（不需要 baostock）
        self._calculate_all()
        self.stdout.write(self.style.SUCCESS('流水线执行完成'))

    def _calculate_all(self):
        from stocks.services.rps_engine import calculate_and_save_rps
        from stocks.services.rsi_engine import calculate_and_save_rsi
        from stocks.services.ma_engine import calculate_and_save_ma

        self.stdout.write('[4/6] 计算 RPS...')
        calculate_and_save_rps()

        self.stdout.write('[5/6] 计算 RSI...')
        calculate_and_save_rsi()

        self.stdout.write('[6/6] 计算 MA...')
        calculate_and_save_ma()
