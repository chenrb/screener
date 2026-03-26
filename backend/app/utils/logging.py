"""
backend/app/utils/logging.py - 统一日志配置
"""
import logging
import sys

def setup_logging(level: str = "INFO"):
    """配置统一日志格式"""
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout)
        ]
    )
    return logging.getLogger("screener")


logger = setup_logging()
