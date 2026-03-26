"""
backend/app/utils/logging.py - 统一日志配置
"""
import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional

from app.config import settings


def setup_logging(
    level: Optional[str] = None,
    log_dir: Optional[str] = None,
    log_file: Optional[str] = None
) -> logging.Logger:
    """配置统一日志格式"""
    log_level = level or settings.log_level
    log_directory = Path(log_dir or settings.log_dir)
    log_filename = log_file or settings.log_file

    # 确保日志目录存在（相对于 backend 目录）
    if not log_directory.is_absolute():
        log_directory = Path(__file__).parent.parent.parent / log_directory
    log_directory.mkdir(parents=True, exist_ok=True)

    # 创建日志器
    logger = logging.getLogger("screener")
    logger.setLevel(getattr(logging, log_level.upper(), logging.INFO))

    # 清除现有处理器
    logger.handlers.clear()

    # 日志格式
    formatter = logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # 控制台处理器
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # 文件处理器（带轮转）
    file_handler = RotatingFileHandler(
        log_directory / log_filename,
        maxBytes=settings.log_max_bytes,
        backupCount=settings.log_backup_count,
        encoding="utf-8"
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger


# 全局日志器
logger = setup_logging()
