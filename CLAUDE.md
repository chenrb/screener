# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A股RPS/RSI 选股工具，基于CANSLIM投资策略筛选强势股。使用 baostock 免费数据源。技术栈：FastAPI + SQLAlchemy (async MySQL) + Alembic | React 19 + TypeScript - Vite - Ant Design 6

## Commands

```bash
# 开发环境（前后端分离，后端 --reload，前端 dev server）
./start-dev.sh

# 生产环境（后端服务静态前端）
./start-prod.sh --build

# 手动启动后端
cd backend && source venv/bin/activate
uvicorn app.main:app --reload --port 8000

# 手动启动前端
cd frontend && npm run dev

# 构建前端（输出到 backend/static/）
cd frontend && npm run build

# 数据库迁移
cd backend && source venv/bin/activate
alembic upgrade head                          # 应用所有迁移
alembic revision --autogenerate -m "描述" # 生成新迁移
# 后端依赖
cd backend && python -m venv venv && source venv/bin/activate && pip install -r requirements.txt

# 前端依赖
cd frontend && npm install
```

## Architecture

**后端关键模式：**

- 异步 SQLAlchemy + `aiomysql`，通过 `get_db_session()` 依赖注入
- 计算引擎（RPS/RSI）使用**同步引擎** (`pymysql`) 执行 pandas 操作，避免 async/greenlet 冲突
- 所有写入操作使用 MySQL `ON DUPLICATE KEY UPDATE` 保证幂等性
- baostock API 调用通过 `threading.Lock` 保证线程安全
- 启动时自动运行 pipeline：检查交易日 → 同步数据 → 计算 RPS → 计算 RSI
- WebSocket 端点 `/api/v1/ws/sync-progress` 实时推送同步进度

**前端关键模式：**

- Vite 构建输出到 `../backend/static`，生产环境由后端服务静态文件
- 开发模式 Vite proxy：`/api` → `http://localhost:8000`，`/ws` → `ws://localhost:8000`
- API 服务层统一使用 Axios 实例（baseURL `/api/v1`）
- 自定义 hooks：`useRPSData`、`useRSIData`、`useWebSocket` 封装数据获取和 WebSocket 连接

## API 路由

所有路由挂载在 `/api/v1`：

| 前缀 | 文件 | 主要端点 |
|------|------|---------|
| `/stocks` | `stocks.py` | 列表、详情、历史、搜索 |
| `/rps` | `rps.py` | 计算RPS、强势股筛选、个股历史 |
| `/rsi` | `rsi.py` | RSI信号列表、个股历史 |
| `/sync` | `sync.py` | 触发同步（股票列表/行情/板块）、任务状态、取消 |
| `/sectors` | `sectors.py` | 行业列表、板块成分股 |
| `/stats` | `stats.py` | 总览统计、行业分布 |
| `/ws/sync-progress` | `router.py` | WebSocket 实时进度推送 |

## Database Schema (MySQL, Alembic 管理)

7 张表：`stock_list`、`daily_quotes`、`stock_sync_status`、`sector_list`、`stock_sector`、`rps_daily`、`rsi_daily`

关键唯一约束：`daily_quotes(code, trade_date)`、`rps_daily(code, trade_date)`、`rsi_daily(code, trade_date)`

## Configuration

配置文件：`backend/config.yaml`，环境变量覆盖：`backend/.env`

关键配置项：`server`、`database`、`rps`、`rsi`、`baostock`、`logging`

## Baostock API

- 文档: http://baostock.com/baostock/index.php/Python_API%E6%96%87%E6%A1%F
- 无需 token，数据每日 17:30 后更新
