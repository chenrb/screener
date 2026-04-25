from django.apps import AppConfig


class StocksConfig(AppConfig):
    name = 'stocks'

    def ready(self):
        import os
        import sys

        # 仅在服务进程（runserver / gunicorn）中启动调度器，管理命令不启动
        argv_str = ' '.join(sys.argv).lower()
        if 'runserver' not in argv_str and 'gunicorn' not in argv_str:
            return

        # 跳过 runserver 的 autoreloader 父进程，只在实际服务进程启动
        if 'runserver' in argv_str and not os.environ.get('RUN_MAIN'):
            return

        from stocks.services.scheduler import start_scheduler
        start_scheduler()
