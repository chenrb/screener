"""
config.py - 项目配置
"""
import os

# 数据库配置
DB_PATH = os.path.join(os.path.dirname(__file__), 'stock_data.db')

# 数据获取配置
START_DATE_DEFAULT = '20200101'  # 默认起始日期
MAX_WORKERS = 5                   # 并发数（baostock建议不超过5）
RETRY_COUNT = 3                   # 重试次数

# RPS计算周期
RPS_PERIODS = [10, 20, 50, 120]

# 筛选阈值
RPS_THRESHOLD_120 = 90  # RPS120 阈值
RPS_THRESHOLD_50 = 50  # RPS50 阈值
RPS_THRESHOLD_20 = 20  # RPS20 阈值
RPS_THRESHOLD_10 = 10  # RPS10 阈值

# 缓存配置
STOCK_LIST_CACHE_DAYS = 7  # 股票列表缓存天数
