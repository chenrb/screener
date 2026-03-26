"""
backend/app/config.py - FastAPI 配置
使用 pydantic-settings 管理配置
"""
from pydantic_settings import BaseSettings
from typing import List
import os


class Settings(BaseSettings):
    """应用配置"""

    # 数据库配置
    DATABASE_PATH: str = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
        'stock_data.db'
    )

    # CORS 配置
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def cors_origins_list(self) -> List[str]:
        """解析 CORS 源列表"""
        return [origin.strip() for origin in self.CORS_ORIGINS.split(',')]

    # 数据获取配置
    START_DATE_DEFAULT: str = '20200101'
    MAX_WORKERS: int = 5
    RETRY_COUNT: int = 3

    # RPS 计算周期
    RPS_PERIODS: List[int] = [10, 20, 50, 120, 250]

    # 筛选阈值
    RPS_THRESHOLD_250: float = 90.0
    RPS_THRESHOLD_120: float = 90.0
    RPS_THRESHOLD_50: float = 50.0
    RPS_THRESHOLD_20: float = 20.0
    RPS_THRESHOLD_10: float = 10.0

    # 缓存配置
    STOCK_LIST_CACHE_DAYS: int = 7

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


# 全局配置实例
settings = Settings()
