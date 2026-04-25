# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A股选股工具，基于 baostock（行情数据）+ akshare（财务数据）同步数据，计算 RPS/RSI/MA 技术指标，用于 CANSLIM 策略筛选。Django Admin 管理数据，DRF 暴露 REST API。

技术栈：Django 6 + Django REST Framework + MySQL (mysqlclient) + pandas + baostock + akshare

## Commands

```bash
source venv/bin/activate                          # 激活虚拟环境

python manage.py runserver 0.0.0.0:8000           # 开发服务器
gunicorn screener.wsgi:application --bind 0.0.0.0:8000 --workers 2  # 生产环境

python manage.py makemigrations stocks             # 生成迁移
python manage.py migrate                          # 执行迁移
python manage.py createsuperuser                  # 创建管理员

python manage.py sync_stock_list                  # 同步股票列表
python manage.py sync_daily_quotes                # 增量同步日线
python manage.py sync_daily_quotes --force-full   # 全量同步
python manage.py sync_sectors                     # 同步板块数据
python manage.py sync_stock_capital               # 同步股本数据（akshare）
python manage.py calculate_rps                    # 计算 RPS
python manage.py calculate_rsi                    # 计算 RSI
python manage.py calculate_ma                     # 计算 MA
python manage.py run_pipeline                     # 完整流水线（同步+计算）
python manage.py run_pipeline --skip-sync         # 跳过同步只算指标
```

管理命令参数：`sync_daily_quotes` 支持 `--start-date`、`--end-date`、`--max-workers`；`run_pipeline` 支持 `--force`；`sync_stock_capital` 支持 `--force`。

## Architecture

```
screener/                # Django 项目配置（settings, urls, wsgi）
stocks/                  # 主应用
├── models.py            # 15 个 Django ORM 模型
├── admin.py             # Admin 注册
├── services/            # 业务逻辑
│   ├── baostock_sync.py # 行情数据同步（baostock → MySQL）
│   ├── akshare_sync.py  # 股本数据同步（akshare → MySQL）
│   ├── financial_data.py# 财务数据同步（akshare → MySQL）
│   ├── rps_engine.py    # RPS 计算
│   ├── rsi_engine.py    # RSI 计算 + 信号检测
│   ├── ma_engine.py     # MA 计算
│   └── scheduler.py     # 定时调度器（threading.Timer）
├── api/                 # DRF 层（function-based views）
│   ├── serializers.py
│   ├── views.py
│   └── urls.py
└── management/commands/ # 管理命令（thin wrappers around services）
```

配置：`config.yaml` → Django settings（`pyyaml` 加载，`CONFIG_PATH` 环境变量可覆盖路径）。环境变量覆盖：`DATABASE_URL`、`DJANGO_SECRET_KEY`、`DJANGO_DEBUG`、`MYSQL_*`。未配置数据库时回退到 SQLite3。`config.yaml` 已 gitignore，模板见 `config_example.yaml`。

### Data Flow

1. **行情同步**：baostock → `ProcessPoolExecutor`（默认 5 worker）多进程并发拉取 → raw SQL `INSERT ... ON DUPLICATE KEY UPDATE` 幂等写入
2. **财务同步**：akshare → 限速拉取（`request_delay` 间隔）→ raw SQL 幂等写入 + ORM `bulk_update`
3. **指标计算**：`pd.read_sql` 全量加载收盘价 → pivot 宽表 → 计算 → 批量 raw SQL 幂等写入
4. **API 查询**：DRF function-based views，`PageNumberPagination`（page_size=100），JSON only

### Key Patterns

- baostock API 通过 `threading.Lock` 保证线程安全，多进程场景每个 worker 独立连接
- 增量同步：`StockSyncStatus` 记录每只股票最后同步日期，默认从 `20200101` 开始
- 指标引擎全量重算：每次从 `daily_quotes` 重新计算，不依赖历史指标数据
- 财务数据懒加载：API 首次请求或 `?refresh=1` 时从 akshare 拉取并缓存到 DB
- 同步触发 API 在后台 daemon thread 执行管理命令，立即返回响应
- 时区 `Asia/Shanghai`，`USE_TZ = False`（naive datetime）
- 所有写操作均通过 `INSERT ... ON DUPLICATE KEY UPDATE` 保证幂等
- 定时调度：Django 启动时自动启动调度器（`scheduler.py`），`threading.Timer` 实现每天定时执行 `run_pipeline`；通过 socket 端口锁保证 gunicorn 多 worker 下只运行一个调度器

## API 路由

所有路由挂载在 `/api/`：

| 路径 | 方法 | 说明 |
|------|------|------|
| `/api/stocks/` | GET | 股票列表（code/name 过滤，skip/limit 分页） |
| `/api/stocks/{code}/` | GET | 股票详情 |
| `/api/stocks/{code}/history/` | GET | 价格历史（start_date/end_date 必填） |
| `/api/stocks/search/` | GET | 搜索股票（keyword，最多 20 条） |
| `/api/rps/strong-stocks/` | GET | RPS 强势股筛选（多周期阈值+板块） |
| `/api/rps/stock/{code}/history/` | GET | 个股 RPS 历史 |
| `/api/rsi/signals/` | GET | RSI 信号扫描（6 种信号类型） |
| `/api/rsi/stock/{code}/history/` | GET | 个股 RSI 历史 |
| `/api/sectors/` | GET | 板块列表（sector_type 过滤） |
| `/api/sectors/{code}/stocks/` | GET | 板块成分股 |
| `/api/pullback/scan/` | GET | 强势回调筛选（RPS→RSI→MA→量缩→板块） |
| `/api/sync/stock-list/` | POST | 触发股票列表同步 |
| `/api/sync/daily-quotes/` | POST | 触发日线同步 |
| `/api/sync/sectors/` | POST | 触发板块同步 |
| `/api/sync/pipeline/` | POST | 触发完整流水线（同步+计算） |
| `/api/stats/overview/` | GET | 总览统计 |
| `/api/financial/income-statement/{code}/` | GET | 利润表（?refresh=1 强制刷新） |
| `/api/financial/balance-sheet/{code}/` | GET | 资产负债表 |
| `/api/financial/cashflow-statement/{code}/` | GET | 现金流量表 |
| `/api/financial/share-structure/{code}/` | GET | 股本结构 |
| `/api/financial/dividend/{code}/` | GET | 分红数据 |
| `/api/financial/stock-news/{code}/` | GET | 个股新闻 |
| `/api/financial/macro-news/` | GET | 宏观新闻 |
| `/api/financial/sync/{data_type}/` | POST | 触发财务数据同步 |

## Database (MySQL)

15 张表，分两组：

**行情与指标（8 张）**：`stock_list`、`daily_quotes`、`stock_sync_status`、`sector_list`、`stock_sector`、`rps_daily`、`rsi_daily`、`ma_daily`

**财务数据（7 张）**：`share_structure`、`income_statement`、`balance_sheet`、`cashflow_statement`、`dividend`、`stock_news`、`macro_news`

唯一约束：`daily_quotes(code, trade_date)`、`rps_daily(code, trade_date)`、`rsi_daily(code, trade_date)`、`ma_daily(code, trade_date)`、`share_structure(code, trade_date)`、`income_statement(code, report_date)`、`balance_sheet(code, report_date)`、`cashflow_statement(code, report_date)`、`dividend(code, ex_date, div_type)`

## Configuration (config.yaml)

| 配置项 | 说明 |
|--------|------|
| `database.*` | MySQL 连接（环境变量 `MYSQL_*` 可覆盖） |
| `baostock.start_date_default` | 默认 `20200101` |
| `baostock.max_workers` | 并发 worker 数（默认 5） |
| `baostock.retry_count` | 重试次数（默认 3） |
| `akshare.request_delay` | 请求间隔秒数（默认 1.5） |
| `rps.periods` | 计算周期：10, 20, 50, 120, 250 |
| `rps.thresholds` | 各周期默认阈值（rps250=90, rps120=90, ...） |
| `rsi.periods` | 计算周期：6, 14 |
| `rsi.oversold_threshold` | 超卖阈值（默认 20） |
| `rsi.overbought_threshold` | 超买阈值（默认 80） |
| `ma.periods` | 计算周期：5, 10, 20, 30, 50, 120, 250 |
| `logging.*` | 日志级别、目录、文件大小、备份数 |
| `scheduler.sync_hour` | 每日同步时间（默认 18，0-23） |
| `django_secret_key` | 必填，缺失会抛 ValueError |
| `django_debug` | DEBUG 模式 |

## Deployment

生产环境通过 systemd user service 部署：`mystock-screener.service`（gunicorn，`CONFIG_PATH` 环境变量指定配置文件）。

## External APIs

- **Baostock**: http://baostock.com/baostock/index.php/Python_API%E6%96%87%E6%A1%A3 — 无需 token，数据每日 17:30 后更新，前复权 `adjustflag=2`，仅同步 sh.6xx / sz.0xx / sz.3xx
- **AKShare**: 用于财务数据（利润表、资产负债表、现金流量表、股本、分红、新闻），需注意限速

## Notes

- 无测试套件（`stocks/tests.py` 仅有 Django boilerplate）
- `akshare` 包被使用但未列入 `requirements.txt`
