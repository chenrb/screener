from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = '计算 MA 均线指标'

    def handle(self, *args, **options):
        from stocks.services.ma_engine import calculate_and_save_ma
        result = calculate_and_save_ma()
        if result:
            self.stdout.write(self.style.SUCCESS('MA 计算完成'))
        else:
            self.stdout.write('MA 已是最新，跳过计算')
