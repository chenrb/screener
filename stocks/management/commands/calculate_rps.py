from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = '计算 RPS 指标'

    def handle(self, *args, **options):
        from stocks.services.rps_engine import calculate_and_save_rps
        result = calculate_and_save_rps()
        if result:
            self.stdout.write(self.style.SUCCESS('RPS 计算完成'))
        else:
            self.stdout.write('RPS 已是最新，跳过计算')
