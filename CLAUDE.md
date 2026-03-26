# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A股RPS（相对强度）选股工具，基于CANSLIM投资策略筛选强势股。使用 baostock 免费数据源。

## Architecture

```
rps/
├── main.py              # 入口文件
├── config.py            # 配置参数
├── db/
│   ├── __init__.py
│   └── cache.py         # SQLite缓存层
├── fetcher/
│   ├── __init__.py
│   └── baostock.py      # Baostock数据获取
├── strategy/
│   ├── __init__.py
│   └── rps.py           # RPS策略计算
└── stock_data.db        # SQLite数据库
```

**数据流**:
```
Baostock API → fetcher/baostock.py → db/cache.py → strategy/rps.py → main.py
```

## Commands

```bash
# 激活虚拟环境
source venv/bin/activate

# 运行主程序
python main.py

# 语法检查
python -m py_compile main.py config.py db/cache.py fetcher/baostock.py strategy/rps.py

# 查看数据库
sqlite3 stock_data.db ".schema"
sqlite3 stock_data.db "SELECT COUNT(*) FROM daily_quotes;"
```

## Modules

| 模块 | 职责 |
|------|------|
| `config.py` | 配置参数（数据库路径、并发数、RPS阈值等） |
| `db/cache.py` | 数据库操作（表结构、CRUD、同步状态） |
| `fetcher/baostock.py` | 数据获取（登录、股票列表、日线数据、增量更新） |
| `strategy/rps.py` | 策略计算（RPS计算、强势股筛选） |
| `main.py` | 入口文件（流程编排） |

## Database Schema

### daily_quotes（日线行情表）
- `code` / `trade_date` - 股票代码 / 交易日期
- `open` / `high` / `low` / `close` - 开高低收
- `preclose` / `volume` / `amount` - 前收 / 成交量 / 成交额
- `turn` / `pct_chg` - 换手率 / 涨跌幅
- `pe_ttm` / `pb_mrq` - 市盈率 / 市净率

### stock_list（股票列表）
- `code` / `name` / `industry` - 代码 / 名称 / 行业

### stock_sync_status（同步状态）
- `code` / `last_sync_date` - 代码 / 最后同步日期

## Baostock API

- 文档: http://baostock.com/baostock/index.php/Python_API%E6%96%87%E6%A1%A3
- 无需token，数据每日17:30后更新
