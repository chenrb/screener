from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = '计算 RSI 指标'

    def handle(self, *args, **options):
        from stocks.services.rsi_engine import calculate_and_save_rsi
        result = calculate_and_save_rsi()
        if result:
            self.stdout.write(self.style.SUCCESS('RSI 计算完成'))
        else:
            self.stdout.write('RSI 已是最新，跳过计算')
