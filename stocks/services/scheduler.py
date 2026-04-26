"""
stocks/services/scheduler.py - 应用内定时调度器

Django 启动时自动启动。启动时判断当前时间：
- 早于 sync_hour → 定时到今天 sync_hour 执行
- 晚于等于 sync_hour → 立即执行
之后每天 sync_hour 循环执行 run_pipeline。

通过 socket 端口锁确保 gunicorn 多 worker 场景下只有一个调度器运行。
"""
import atexit
import os
import signal
import socket
import subprocess
import threading
import logging
from datetime import datetime, timedelta

logger = logging.getLogger("screener.sync")

_LOCK_PORT = 59876
_lock_socket = None
_active_threads: list = []


def _acquire_lock():
    """通过绑定本地端口获取进程级锁，确保跨 worker 只有一个调度器"""
    global _lock_socket
    try:
        _lock_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        _lock_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        _lock_socket.bind(('127.0.0.1', _LOCK_PORT))
        _lock_socket.listen(1)
        return True
    except OSError:
        return False


def _seconds_until_target(sync_hour):
    """计算距离下次 sync_hour 的秒数"""
    now = datetime.now()
    target = now.replace(hour=sync_hour, minute=0, second=0, microsecond=0)
    if now >= target:
        target += timedelta(days=1)
    return (target - now).total_seconds()


def _cleanup():
    """atexit / SIGTERM 时杀掉子进程，释放端口锁"""
    global _lock_socket
    # 杀掉所有子进程（ProcessPoolExecutor worker 等）
    try:
        for proc in subprocess._active if hasattr(subprocess, '_active') else []:
            try:
                proc.kill()
            except Exception:
                pass
    except Exception:
        pass
    # Windows: 用 job object 或直接杀进程树
    if os.name == 'nt':
        try:
            os.kill(os.getpid(), signal.SIGTERM)
        except Exception:
            pass
    # 释放调度器端口锁
    if _lock_socket:
        try:
            _lock_socket.close()
        except Exception:
            pass
        _lock_socket = None


atexit.register(_cleanup)


def _run_pipeline():
    """在后台线程执行 run_pipeline"""
    from django.core.management import call_command
    try:
        logger.info('调度器: 开始执行 run_pipeline')
        call_command('run_pipeline')
        logger.info('调度器: run_pipeline 执行完成')
    except Exception:
        logger.exception('调度器: run_pipeline 执行失败')


def _schedule_next(sync_hour):
    """调度下一次执行"""
    delay = _seconds_until_target(sync_hour)
    hours = delay / 3600
    logger.info(f'调度器: 下次执行将在 {hours:.1f} 小时后')
    timer = threading.Timer(delay, _task_cycle, args=(sync_hour,))
    timer.daemon = True
    timer.start()


def _task_cycle(sync_hour):
    """执行任务并调度下一次"""
    _run_pipeline()
    _schedule_next(sync_hour)


def start_scheduler():
    """启动调度器，由 AppConfig.ready() 调用"""
    if not _acquire_lock():
        logger.info('调度器: 已有另一个调度器进程在运行，跳过')
        return

    from django.conf import settings
    sync_hour = getattr(settings, 'SCHEDULER_SYNC_HOUR', 18)

    now = datetime.now()
    target = now.replace(hour=sync_hour, minute=0, second=0, microsecond=0)

    if now >= target:
        logger.info(f'调度器: 当前已过 {sync_hour}:00，立即执行同步任务')
        t = threading.Thread(target=_task_cycle, args=(sync_hour,), daemon=True)
        t.start()
        _active_threads.append(t)
    else:
        logger.info(f'调度器: 将在今日 {sync_hour}:00 执行同步任务')
        _schedule_next(sync_hour)
