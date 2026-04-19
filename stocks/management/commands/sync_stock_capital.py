from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = '同步股票总股本和流通股本（数据源：AKShare/东方财富）'

    def add_arguments(self, parser):
        parser.add_argument('--force', action='store_true', help='强制全量更新（包括已有数据的股票）')

    def handle(self, *args, **options):
        from stocks.services.akshare_sync import sync_stock_capital

        result = sync_stock_capital(force=options['force'])
        self.stdout.write(self.style.SUCCESS(
            f"股本同步完成: 共 {result['total']} 只，"
            f"更新 {result['updated']}，失败 {result['failed']}，跳过 {result['skipped']}"
        ))
