"""
backend/app/config.py - 统一配置管理
从 YAML 文件加载配置,支持环境变量覆盖
"""
from pydantic_settings import BaseSettings
from typing import List, Optional
import yaml
from pathlib import Path
import os


class Settings(BaseSettings):
    """应用配置"""

    # 服务器
    server_host: str = "0.0.0.0"
    server_port: int = 8000
    debug: bool = False

    # 数据库
    database_url: str = "mysql+aiomysql://root:qwer1q2w3e4r5t@localhost:3306/stock_data?charset=utf8mb4"

    # CORS
    cors_origins: List[str] = ["http://localhost:5173"]

    # Baostock
    start_date_default: str = "20200101"
    max_workers: int = 5
    retry_count: int = 3

    # RPS
    rps_periods: List[int] = [10, 20, 50, 120, 250]
    rps_threshold_250: float = 90.0
    rps_threshold_120: float = 90.0
    rps_threshold_50: float = 50.0
    rps_threshold_20: float = 20.0
    rps_threshold_10: float = 10.0

    # RSI
    rsi_periods: List[int] = [6, 14]
    rsi_oversold_threshold: float = 20.0
    rsi_overbought_threshold: float = 80.0
    rsi_midline: float = 50.0

    # MA (均线)
    ma_periods: List[int] = [5, 10, 20, 30, 50, 120, 250]

    # 同步
    stock_list_cache_days: int = 7

    # 日志
    log_level: str = "INFO"
    log_dir: str = "logs"
    log_max_bytes: int = 10485760
    log_backup_count: int = 5
    log_sync_file: str = "sync.log"
    log_access_file: str = "access.log"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

    @classmethod
    def from_yaml(cls, config_path: Optional[str] = None) -> "Settings":
        """从 YAML 文件加载配置"""
        if config_path is None:
            config_path = os.environ.get(
                "CONFIG_PATH",
                str(Path(__file__).parent.parent / "config.yaml")
            )

        config_file = Path(config_path)
        if not config_file.exists():
            print(f"配置文件不存在: {config_path},使用默认配置")
            return cls()

        with open(config_file, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}

        # 映射 YAML 到 Settings
        server = data.get("server", {})
        database = data.get("database", {})
        cors = data.get("cors", {})
        baostock = data.get("baostock", {})
        rps = data.get("rps", {})
        rsi = data.get("rsi", {})
        sync = data.get("sync", {})
        logging_conf = data.get("logging", {})

        thresholds = rps.get("thresholds", {})

        return cls(
            server_host=server.get("host", "0.0.0.0"),
            server_port=server.get("port", 8000),
            debug=server.get("debug", False),
            database_url=database.get("url", "mysql+aiomysql://root:qwer1q2w3e4r5t@localhost:3306/stock_data?charset=utf8mb4"),
            cors_origins=cors.get("origins", ["http://localhost:5173"]),
            start_date_default=baostock.get("start_date_default", "20200101"),
            max_workers=baostock.get("max_workers", 5),
            retry_count=baostock.get("retry_count", 3),
            rps_periods=rps.get("periods", [10, 20, 50, 120, 250]),
            rps_threshold_250=thresholds.get("rps250", 90.0),
            rps_threshold_120=thresholds.get("rps120", 90.0),
            rps_threshold_50=thresholds.get("rps50", 50.0),
            rps_threshold_20=thresholds.get("rps20", 20.0),
            rps_threshold_10=thresholds.get("rps10", 10.0),
            rsi_periods=rsi.get("periods", [6, 14]),
            rsi_oversold_threshold=rsi.get("oversold_threshold", 20.0),
            rsi_overbought_threshold=rsi.get("overbought_threshold", 80.0),
            rsi_midline=rsi.get("midline", 50.0),
            ma_periods=data.get("ma", {}).get("periods", [5, 10, 20, 30, 50, 120, 250]),
            stock_list_cache_days=sync.get("stock_list_cache_days", 7),
            log_level=logging_conf.get("level", "INFO"),
            log_dir=logging_conf.get("dir", "logs"),
            log_max_bytes=logging_conf.get("max_bytes", 10485760),
            log_backup_count=logging_conf.get("backup_count", 5),
            log_sync_file=logging_conf.get("sync_file", "sync.log"),
            log_access_file=logging_conf.get("access_file", "access.log"),
        )

    @property
    def cors_origins_list(self) -> List[str]:
        """解析 CORS 源列表"""
        return self.cors_origins



# 全局配置实例
settings = Settings.from_yaml()
