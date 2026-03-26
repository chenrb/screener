# 项目整合实现计划

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 整合项目结构，统一配置，添加启动脚本，实现生产环境单服务部署

**Architecture:** 删除根目录旧代码，统一配置到 YAML，前端打包由后端静态服务，提供开发/生产启动脚本

**Tech Stack:** FastAPI StaticFiles, PyYAML, Shell Scripts

---

## Task 1: 创建统一配置文件

**Files:**
- Create: `backend/config.yaml`
- Create: `backend/logs/.gitkeep`
- Modify: `backend/requirements.txt`

**Step 1: 创建日志目录**

```bash
mkdir -p backend/logs
touch backend/logs/.gitkeep
```

**Step 2: 添加 pyyaml 依赖**

在 `backend/requirements.txt` 添加：
```
pyyaml==6.0.2
```

**Step 3: 创建 config.yaml**

```yaml
# 服务器配置
server:
  host: "0.0.0.0"
  port: 8000
  debug: false

# 数据库配置
database:
  path: "stock_data.db"

# CORS 配置
cors:
  origins:
    - "http://localhost:5173"
    - "http://127.0.0.1:5173"

# Baostock 配置
baostock:
  start_date_default: "20200101"
  max_workers: 5
  retry_count: 3

# RPS 配置
rps:
  periods: [10, 20, 50, 120, 250]
  thresholds:
    rps250: 90
    rps120: 90
    rps50: 50
    rps20: 20
    rps10: 10

# 同步配置
sync:
  stock_list_cache_days: 7

# 日志配置
logging:
  level: "INFO"
  dir: "logs"
  file: "screener.log"
  max_bytes: 10485760
  backup_count: 5
```

**Step 4: 验证配置文件**

```bash
cat backend/config.yaml
```

**Step 5: 提交**

```bash
git add backend/config.yaml backend/logs/.gitkeep backend/requirements.txt
git commit -m "feat(config): add unified YAML configuration"
```

---

## Task 2: 重写配置加载模块

**Files:**
- Modify: `backend/app/config.py`

**Step 1: 备份原配置**

```bash
cp backend/app/config.py backend/app/config.py.bak
```

**Step 2: 重写 config.py**

```python
"""
backend/app/config.py - 统一配置管理
从 YAML 文件加载配置，支持环境变量覆盖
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
    database_path: str = "stock_data.db"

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

    # 同步
    stock_list_cache_days: int = 7

    # 日志
    log_level: str = "INFO"
    log_dir: str = "logs"
    log_file: str = "screener.log"
    log_max_bytes: int = 10485760
    log_backup_count: int = 5

    # 缓存配置
    STOCK_LIST_CACHE_DAYS: int = 7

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
            print(f"配置文件不存在: {config_path}，使用默认配置")
            return cls()

        with open(config_file, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}

        # 映射 YAML 到 Settings
        server = data.get("server", {})
        database = data.get("database", {})
        cors = data.get("cors", {})
        baostock = data.get("baostock", {})
        rps = data.get("rps", {})
        sync = data.get("sync", {})
        logging_conf = data.get("logging", {})

        thresholds = rps.get("thresholds", {})

        return cls(
            server_host=server.get("host", "0.0.0.0"),
            server_port=server.get("port", 8000),
            debug=server.get("debug", False),
            database_path=database.get("path", "stock_data.db"),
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
            stock_list_cache_days=sync.get("stock_list_cache_days", 7),
            STOCK_LIST_CACHE_DAYS=sync.get("stock_list_cache_days", 7),
            log_level=logging_conf.get("level", "INFO"),
            log_dir=logging_conf.get("dir", "logs"),
            log_file=logging_conf.get("file", "screener.log"),
            log_max_bytes=logging_conf.get("max_bytes", 10485760),
            log_backup_count=logging_conf.get("backup_count", 5),
        )

    @property
    def cors_origins_list(self) -> List[str]:
        """解析 CORS 源列表"""
        return self.cors_origins

    @property
    def DATABASE_PATH(self) -> str:
        """数据库路径（兼容旧代码）"""
        # 返回绝对路径
        db_path = Path(self.database_path)
        if db_path.is_absolute():
            return str(db_path)
        # 相对于 backend 目录
        return str(Path(__file__).parent.parent / self.database_path)


# 全局配置实例
settings = Settings.from_yaml()
```

**Step 3: 删除备份文件**

```bash
rm backend/app/config.py.bak
```

**Step 4: 验证语法**

```bash
cd backend && python -m py_compile app/config.py && echo "✓ 语法正确"
```

**Step 5: 提交**

```bash
git add backend/app/config.py
git commit -m "feat(config): rewrite config loader to support YAML"
```

---

## Task 3: 更新日志模块

**Files:**
- Modify: `backend/app/utils/logging.py`

**Step 1: 重写 logging.py**

```python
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

    # 确保日志目录存在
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
```

**Step 2: 验证语法**

```bash
cd backend && python -m py_compile app/utils/logging.py && echo "✓ 语法正确"
```

**Step 3: 提交**

```bash
git add backend/app/utils/logging.py
git commit -m "feat(logging): add rotating file handler and YAML config support"
```

---

## Task 4: 更新 FastAPI 主入口

**Files:**
- Modify: `backend/app/main.py`

**Step 1: 读取当前 main.py**

```bash
head -50 backend/app/main.py
```

**Step 2: 更新 main.py**

```python
"""
backend/app/main.py - FastAPI 应用入口
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from app.config import settings
from app.api.v1.router import api_router
from app.utils.logging import logger

# 创建应用
app = FastAPI(
    title="A股RPS选股工具 API",
    description="基于CANSLIM投资策略的强势股筛选API",
    version="1.0.0",
)

# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册 API 路由
app.include_router(api_router, prefix="/api/v1")


@app.on_event("startup")
async def startup_event():
    """应用启动时执行"""
    logger.info(f"服务启动: {settings.server_host}:{settings.server_port}")
    logger.info(f"数据库: {settings.DATABASE_PATH}")


@app.get("/")
async def root():
    """根路径 - API 信息"""
    return {
        "name": "A股RPS选股工具 API",
        "version": "1.0.0",
        "docs": "/docs",
        "static": "前端静态文件（生产环境）"
    }


@app.get("/health")
async def health_check():
    """健康检查"""
    return {"status": "healthy"}


# 挂载静态文件（生产环境）
# 前端打包后放在 backend/static/ 目录
static_dir = Path(__file__).parent.parent / "static"
if static_dir.exists() and static_dir.is_dir():
    # 检查是否有 index.html
    if (static_dir / "index.html").exists():
        app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")
        logger.info(f"静态文件已挂载: {static_dir}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app,
        host=settings.server_host,
        port=settings.server_port,
        log_level="info"
    )
```

**Step 3: 验证语法**

```bash
cd backend && python -m py_compile app/main.py && echo "✓ 语法正确"
```

**Step 4: 验证应用加载**

```bash
cd backend && python -c "from app.main import app; print('✓ 应用加载成功')"
```

**Step 5: 提交**

```bash
git add backend/app/main.py
git commit -m "feat(main): add static file serving for production"
```

---

## Task 5: 修改前端打包配置

**Files:**
- Modify: `frontend/vite.config.ts`

**Step 1: 更新 vite.config.ts**

```typescript
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  build: {
    // 打包输出到 backend/static 目录
    outDir: '../backend/static',
    // 打包前清空输出目录
    emptyOutDir: true,
    // 静态资源目录
    assetsDir: 'assets',
  },
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
      '/ws': {
        target: 'ws://localhost:8000',
        ws: true,
      },
    },
  },
})
```

**Step 2: 构建前端**

```bash
cd frontend && npm run build
```

**Step 3: 验证输出**

```bash
ls -la ../backend/static/
```

**Step 4: 提交**

```bash
git add frontend/vite.config.ts
git commit -m "feat(vite): change build output to backend/static"
```

---

## Task 6: 创建启动脚本

**Files:**
- Create: `start-dev.sh`
- Create: `start-prod.sh`

**Step 1: 创建 start-dev.sh**

```bash
#!/bin/bash
# 开发环境启动脚本

set -e

echo "🚀 启动开发环境..."

# 获取脚本目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# 检查后端依赖
echo "📦 检查后端依赖..."
cd backend
if [ ! -d "venv" ]; then
    echo "  创建虚拟环境..."
    python3 -m venv venv
fi
source venv/bin/activate
pip install -r requirements.txt -q
cd ..

# 检查前端依赖
echo "📦 检查前端依赖..."
cd frontend
if [ ! -d "node_modules" ]; then
    echo "  安装依赖..."
    npm install
fi
cd ..

# 启动后端
echo "🔧 启动后端服务..."
cd backend
source venv/bin/activate
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000 &
BACKEND_PID=$!
cd ..

# 等待后端启动
sleep 2

# 启动前端
echo "🔧 启动前端服务..."
cd frontend
npm run dev &
FRONTEND_PID=$!
cd ..

echo ""
echo "✅ 开发环境已启动"
echo ""
echo "   后端:    http://localhost:8000 (PID: $BACKEND_PID)"
echo "   前端:    http://localhost:5173 (PID: $FRONTEND_PID)"
echo "   API文档: http://localhost:8000/docs"
echo ""
echo "按 Ctrl+C 停止所有服务"
echo ""

# 捕获退出信号
trap "echo '🛑 停止服务...'; kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; exit 0" SIGINT SIGTERM

# 等待
wait
```

**Step 2: 创建 start-prod.sh**

```bash
#!/bin/bash
# 生产环境启动脚本

set -e

echo "🚀 启动生产环境..."

# 获取脚本目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR/backend"

# 创建必要目录
mkdir -p logs

# 检查/创建虚拟环境
if [ ! -d "venv" ]; then
    echo "📦 创建虚拟环境..."
    python3 -m venv venv
fi
source venv/bin/activate
pip install -r requirements.txt -q

# 检查/构建前端
if [ ! -d "static" ] || [ "$1" == "--build" ]; then
    echo "📦 构建前端..."
    cd ../frontend
    if [ ! -d "node_modules" ]; then
        npm install
    fi
    npm run build
    cd ../backend
    echo "✅ 前端构建完成"
fi

# 检查静态文件
if [ ! -d "static" ]; then
    echo "❌ 错误: 静态文件不存在，请使用 ./start-prod.sh --build"
    exit 1
fi

echo ""
echo "✅ 启动服务..."
echo "   地址: http://localhost:8000"
echo "   日志: logs/screener.log"
echo ""

# 启动后端
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

**Step 3: 添加执行权限**

```bash
chmod +x start-dev.sh start-prod.sh
```

**Step 4: 验证脚本**

```bash
ls -la start-*.sh
```

**Step 5: 提交**

```bash
git add start-dev.sh start-prod.sh
git commit -m "feat(scripts): add development and production start scripts"
```

---

## Task 7: 更新 .gitignore

**Files:**
- Modify: `.gitignore`

**Step 1: 更新 .gitignore**

```gitignore
# Virtual environment
venv/
.venv/
env/

# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
*.egg-info/
dist/
build/

# IDE
.idea/
.vscode/
*.swp
*.swo

# OS
.DS_Store
Thumbs.db
.claude/

# Database
*.db
*.db-wal
*.db-shm

# Worktrees
.worktrees/

# Logs
backend/logs/*.log
*.log

# 环境变量
.env
*.env.local

# 构建产物
backend/static/
frontend/dist/

# Node
node_modules/
```

**Step 2: 提交**

```bash
git add .gitignore
git commit -m "chore: update .gitignore for new structure"
```

---

## Task 8: 删除旧文件

**Files:**
- Delete: `config.py`
- Delete: `main.py`
- Delete: `db/`
- Delete: `fetcher/`
- Delete: `strategy/`
- Delete: `requirements.txt` (根目录)
- Move: `REFACTOR_PLAN.md` → `docs/plans/`

**Step 1: 删除旧文件**

```bash
rm -f config.py main.py requirements.txt
rm -rf db/ fetcher/ strategy/
```

**Step 2: 移动重构计划**

```bash
mv REFACTOR_PLAN.md docs/plans/ 2>/dev/null || true
```

**Step 3: 验证删除**

```bash
ls -la *.py 2>/dev/null || echo "✓ 根目录已无 .py 文件"
```

**Step 4: 提交**

```bash
git add -A
git commit -m "chore: remove old CLI files, project consolidated to backend/"
```

---

## Task 9: 更新文档

**Files:**
- Modify: `README.md`
- Modify: `CLAUDE.md`

**Step 1: 更新 README.md**

```markdown
# A股RPS选股工具

基于 CANSLIM 投资策略的强势股筛选工具，使用 baostock 免费数据源。

## 功能

- RPS（相对强度）多周期计算：10/20/50/120/250 日
- 强势股筛选：自定义 RPS 阈值
- 行业分布可视化
- 数据同步管理（股票列表、日线数据、板块数据）
- 实时同步进度推送（WebSocket）

## 技术栈

- **后端**: FastAPI + SQLite + WebSocket
- **前端**: React + TypeScript + Ant Design + Recharts
- **数据源**: baostock

## 快速开始

### 开发环境

```bash
./start-dev.sh
```

访问：
- 前端：http://localhost:5173
- 后端：http://localhost:8000
- API文档：http://localhost:8000/docs

### 生产环境

```bash
# 首次运行或前端更新后
./start-prod.sh --build

# 后续启动
./start-prod.sh
```

访问：http://localhost:8000

## 配置

编辑 `backend/config.yaml`：

```yaml
server:
  port: 8000

database:
  path: "stock_data.db"

rps:
  thresholds:
    rps250: 90
    rps120: 90
```

## 目录结构

```
screener/
├── backend/           # FastAPI 后端
│   ├── app/          # 应用代码
│   ├── config.yaml   # 配置文件
│   ├── static/       # 前端打包输出
│   └── logs/         # 日志目录
├── frontend/          # React 前端
├── docs/              # 文档
├── start-dev.sh       # 开发启动脚本
└── start-prod.sh      # 生产启动脚本
```

## API 端点

| 端点 | 描述 |
|------|------|
| GET /api/v1/stocks | 获取股票列表 |
| GET /api/v1/rps/strong-stocks | 获取强势股 |
| POST /api/v1/sync/stock-list | 同步股票列表 |
| POST /api/v1/sync/daily-quotes | 同步日线数据 |
| WS /api/v1/ws/sync-progress | 实时进度推送 |

## License

MIT
```

**Step 2: 更新 CLAUDE.md**

```markdown
# CLAUDE.md

This file provides guidance to Claude Code when working with code in this repository.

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
```

**Step 3: 提交**

```bash
git add README.md CLAUDE.md
git commit -m "docs: update README and CLAUDE.md for new structure"
```

---

## Task 10: 验证整合结果

**Step 1: 构建前端**

```bash
cd frontend && npm run build && cd ..
```

**Step 2: 验证静态文件**

```bash
ls -la backend/static/
```

**Step 3: 启动生产环境测试**

```bash
./start-prod.sh &
sleep 3
curl http://localhost:8000/health
curl http://localhost:8000/api/v1/stats/overview
pkill -f "uvicorn app.main:app"
```

**Step 4: 最终提交**

```bash
git status
git add -A
git commit -m "feat: complete project consolidation"
```

---

## 完成检查清单

- [ ] config.yaml 创建完成
- [ ] config.py 重写完成，支持 YAML
- [ ] logging.py 更新完成
- [ ] main.py 添加静态文件服务
- [ ] vite.config.ts 输出路径修改
- [ ] start-dev.sh 创建完成
- [ ] start-prod.sh 创建完成
- [ ] .gitignore 更新
- [ ] 旧文件删除完成
- [ ] 文档更新完成
- [ ] 前端构建成功
- [ ] 生产环境验证通过
