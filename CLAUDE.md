# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A股RPS（相对强度）选股工具，基于CANSLIM投资策略筛选强势股。使用 baostock 免费数据源。

## Architecture

```
screener/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI 入口 + 静态文件服务
│   │   ├── config.py            # 配置加载（YAML）
│   │   ├── api/v1/              # API 路由
│   │   ├── core/                # 核心业务逻辑
│   │   ├── models/              # Pydantic 模型
│   │   ├── tasks/               # 异步任务
│   │   └── utils/               # 工具函数
│   ├── config.yaml              # 统一配置文件
│   ├── static/                  # 前端打包输出
│   └── logs/                    # 日志目录
│
├── frontend/
│   └── src/                     # React 前端
│
├── docs/
│   └── plans/                   # 设计文档
│
├── start-dev.sh                 # 开发环境启动
└── start-prod.sh                # 生产环境启动
```

## Commands

```bash
# 开发环境（前后端分离）
./start-dev.sh

# 生产环境（后端服务静态文件）
./start-prod.sh --build

# 手动启动后端
cd backend && source venv/bin/activate
uvicorn app.main:app --reload --port 8000

# 手动启动前端
cd frontend && npm run dev

# 构建前端
cd frontend && npm run build
```

## Configuration

配置文件：`backend/config.yaml`

关键配置：
- `server.port`: 服务端口
- `database.path`: 数据库路径
- `rps.thresholds`: RPS 筛选阈值
- `logging.level`: 日志级别

## Modules

| 模块 | 职责 |
|------|------|
| `backend/app/config.py` | YAML 配置加载 |
| `backend/app/main.py` | FastAPI 应用 + 静态文件服务 |
| `backend/app/api/v1/` | REST API 路由 |
| `backend/app/core/database.py` | SQLite 数据库操作 |
| `backend/app/core/baostock.py` | 数据获取 |
| `backend/app/core/rps.py` | RPS 策略计算 |
| `backend/app/tasks/sync_manager.py` | 异步任务管理 |

## Database Schema

### daily_quotes（日线行情表）
- `code` / `trade_date` - 股票代码 / 交易日期
- `open` / `high` / `low` / `close` - 开高低收
- `volume` / `amount` - 成交量 / 成交额
- `pct_chg` / `turn` - 涨跌幅 / 换手率

### stock_list（股票列表）
- `code` / `name` / `industry` - 代码 / 名称 / 行业

## Baostock API

- 文档: http://baostock.com/baostock/index.php/Python_API%E6%96%87%E6%A1%A3
- 无需token，数据每日17:30后更新
