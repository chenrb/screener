from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = '同步股票列表'

    def add_arguments(self, parser):
        parser.add_argument('--force', action='store_true', help='强制全量更新')

    def handle(self, *args, **options):
        from stocks.services.baostock_sync import login, logout, sync_stock_list
        login()
        try:
            sync_stock_list(force=options['force'])
        finally:
            logout()
        self.stdout.write(self.style.SUCCESS('股票列表同步完成'))
