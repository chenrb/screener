from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = '同步板块数据'

    def handle(self, *args, **options):
        from stocks.services.baostock_sync import login, logout, sync_sector_data
        login()
        try:
            result = sync_sector_data()
            self.stdout.write(f"行业: {result['industries']}, "
                              f"HS300: {result['hs300']}, "
                              f"SZ50: {result['sz50']}, "
                              f"ZZ500: {result['zz500']}")
        finally:
            logout()
        self.stdout.write(self.style.SUCCESS('板块数据同步完成'))
