"""
backend/app/utils/logging.py - 统一日志配置
- sync_logger: 数据同步日志 → logs/sync.log
- access_logger: API 请求日志 → logs/access.log
- app_logger: 应用日志（启动、配置等） → logs/app.log
"""
import logging
import sys
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional

from app.config import settings


def _ensure_log_dir(log_dir: Optional[str] = None) -> Path:
    """确保日志目录存在"""
    log_directory = Path(log_dir or settings.log_dir)
    if not log_directory.is_absolute():
        log_directory = Path(__file__).parent.parent.parent / log_directory
    log_directory.mkdir(parents=True, exist_ok=True)
    return log_directory


def _create_file_handler(log_dir: Path, filename: str) -> RotatingFileHandler:
    """创建文件轮转处理器"""
    handler = RotatingFileHandler(
        log_dir / filename,
        maxBytes=settings.log_max_bytes,
        backupCount=settings.log_backup_count,
        encoding="utf-8"
    )
    handler.setLevel(logging.DEBUG)
    handler.setFormatter(logging.Formatter(
        "%(asctime)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    ))
    return handler


def _setup_logger(name: str, log_file: str) -> logging.Logger:
    """创建 logger：控制台 + 独立文件"""
    log_dir = _ensure_log_dir()
    log_level = getattr(logging, settings.log_level.upper(), logging.INFO)

    logger = logging.getLogger(name)
    logger.setLevel(log_level)
    logger.handlers.clear()
    logger.propagate = False

    # 控制台
    console = logging.StreamHandler(sys.stdout)
    console.setLevel(logging.INFO)
    console.setFormatter(logging.Formatter(
        "%(asctime)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    ))
    logger.addHandler(console)

    # 文件
    logger.addHandler(_create_file_handler(log_dir, log_file))

    return logger


# ==================== 数据同步日志 ====================
sync_logger = _setup_logger("screener.sync", settings.log_sync_file)

# ==================== API 请求日志 ====================
access_logger = _setup_logger("screener.access", settings.log_access_file)

# ==================== 应用日志（启动、配置等） ====================
app_logger = _setup_logger("screener.app", "app.log")


# ==================== 请求日志中间件 ====================
class LoggingMiddleware:
    """FastAPI ASGI 中间件：记录请求日志"""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        method = scope.get("method", "")
        path = scope.get("path", "")
        query = scope.get("query_string", b"").decode("utf-8")

        start = time.time()

        async def send_with_log(message):
            if message["type"] == "http.response.start":
                status = message.get("status", 0)
                elapsed = f"{(time.time() - start) * 1000:.1f}ms"
                qs = f"?{query}" if query else ""
                access_logger.info(f'{method} {path}{qs} {status} {elapsed}')
            await send(message)

        await self.app(scope, receive, send_with_log)
