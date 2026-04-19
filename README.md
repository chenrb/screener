# A股选股工具

基于 CANSLIM 投资策略的强势股筛选工具，使用 baostock 免费数据源，计算 RPS/RSI/MA 等技术指标。

## 功能

- **RPS（相对强度）**：多周期计算（10/20/50/120/250 日），自定义阈值筛选强势股
- **RSI（相对强弱指标）**：多周期计算（6/14 日），6 种信号类型扫描
- **MA（均线）**：多周期计算（5/10/20/30/50/120/250 日），强势回调筛选
- **强势回调筛选**：RPS → RSI → MA → 量缩 → 板块，多维度综合筛选
- **板块分析**：行业/概念板块分类，板块成分股查询
- **数据同步**：股票列表、日线行情、板块数据，多进程并发同步
- **Django Admin**：可视化管理所有数据

## 技术栈

- **后端**: Django 6 + Django REST Framework
- **数据库**: MySQL (mysqlclient)
- **数据处理**: pandas + baostock
- **部署**: gunicorn + systemd

## 快速开始

### 环境准备

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 配置

编辑 `config.yaml`：

```yaml
database:
  name: "stock_data"
  user: "root"
  password: "your_password"
  host: "127.0.0.1"
  port: 3306

baostock:
  start_date_default: "20200101"
  max_workers: 5
  retry_count: 3

rps:
  periods: [10, 20, 50, 120, 250]
  thresholds:
    rps250: 90
    rps120: 90

rsi:
  periods: [6, 14]
  oversold_threshold: 20
  overbought_threshold: 80
  midline: 50

ma:
  periods: [5, 10, 20, 30, 50, 120, 250]
```

### 初始化

```bash
python manage.py migrate
python manage.py createsuperuser
```

### 运行

```bash
# 开发服务器
python manage.py runserver 0.0.0.0:8000

# 生产环境
gunicorn screener.wsgi:application --bind 0.0.0.0:8000 --workers 2
```

### 管理后台

访问 `/admin/`，默认管理员账号：

- 用户名：`admin`
- 密码：`admin123`

## 管理命令

```bash
python manage.py sync_stock_list                  # 同步股票列表
python manage.py sync_daily_quotes                # 增量同步日线
python manage.py sync_daily_quotes --force-full   # 全量同步日线
python manage.py sync_sectors                     # 同步板块数据
python manage.py calculate_rps                    # 计算 RPS
python manage.py calculate_rsi                    # 计算 RSI
python manage.py calculate_ma                     # 计算 MA
python manage.py run_pipeline                     # 完整流水线（同步+计算）
python manage.py run_pipeline --skip-sync         # 跳过同步只算指标
```

## 目录结构

```
screener/                # Django 项目配置（settings, urls, wsgi）
stocks/                  # 主应用
├── models.py            # 8 个 Django ORM 模型
├── admin.py             # Admin 注册
├── services/            # 业务逻辑
│   ├── baostock_sync.py # 数据同步（baostock → MySQL）
│   ├── rps_engine.py    # RPS 计算
│   ├── rsi_engine.py    # RSI 计算
│   └── ma_engine.py     # MA 计算
├── api/                 # DRF 层（function-based views）
│   ├── serializers.py
│   ├── views.py
│   └── urls.py
└── management/commands/ # 管理命令
config.yaml              # 配置文件
```

## API 路由

所有路由挂载在 `/api/`：

| 路径 | 方法 | 说明 |
|------|------|------|
| `/api/stocks/` | GET | 股票列表（code/name 过滤） |
| `/api/stocks/{code}/` | GET | 股票详情 |
| `/api/stocks/{code}/history/` | GET | 价格历史 |
| `/api/stocks/search/` | GET | 搜索股票 |
| `/api/rps/strong-stocks/` | GET | RPS 强势股筛选 |
| `/api/rps/stock/{code}/history/` | GET | 个股 RPS 历史 |
| `/api/rsi/signals/` | GET | RSI 信号扫描 |
| `/api/rsi/stock/{code}/history/` | GET | 个股 RSI 历史 |
| `/api/sectors/` | GET | 板块列表 |
| `/api/sectors/{code}/stocks/` | GET | 板块成分股 |
| `/api/pullback/scan/` | GET | 强势回调筛选 |
| `/api/sync/stock-list/` | POST | 触发股票列表同步 |
| `/api/sync/daily-quotes/` | POST | 触发日线同步 |
| `/api/sync/sectors/` | POST | 触发板块同步 |
| `/api/stats/overview/` | GET | 总览统计 |

## 数据库

MySQL 共 8 张表：`stock_list`、`daily_quotes`、`stock_sync_status`、`sector_list`、`stock_sector`、`rps_daily`、`rsi_daily`、`ma_daily`

## License

MIT
