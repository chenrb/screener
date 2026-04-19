from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = '增量同步日线数据'

    def add_arguments(self, parser):
        parser.add_argument('--start-date', type=str, default=None, help='起始日期 YYYYMMDD')
        parser.add_argument('--end-date', type=str, default=None, help='结束日期 YYYYMMDD')
        parser.add_argument('--force-full', action='store_true', help='强制全量更新')
        parser.add_argument('--max-workers', type=int, default=None, help='并发进程数')

    def handle(self, *args, **options):
        from stocks.services.baostock_sync import login, logout, incremental_update
        login()
        try:
            incremental_update(
                end_date=options['end_date'],
                force_full=options['force_full'],
                start_date_default=options['start_date'],
                max_workers=options['max_workers'],
            )
        finally:
            logout()
        self.stdout.write(self.style.SUCCESS('日线数据同步完成'))
