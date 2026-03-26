# 项目整合设计方案

> 创建时间：2026-03-27
> 状态：已批准

## 目标

1. 清理原始代码，整合进 backend
2. 统一配置文件到 YAML
3. 前端打包成静态文件，由后端服务
4. 提供一键启动脚本

## 目录结构

### 删除文件/目录

```
- config.py          # 根目录旧配置
- main.py            # CLI 入口（已迁移到 Web）
- db/                # 已迁移到 backend/app/core/database.py
- fetcher/           # 已迁移到 backend/app/core/baostock.py
- strategy/          # 已迁移到 backend/app/core/rps.py
- requirements.txt   # 根目录依赖（合并到 backend）
- REFACTOR_PLAN.md   # 移动到 docs/plans/
```

### 最终目录结构

```
screener/
├── .gitignore
├── README.md
├── CLAUDE.md
│
├── docs/
│   ├── plans/
│   │   └── 2026-03-27-consolidate-design.md
│   ├── api.md
│   └── deployment.md
│
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py              # 添加静态文件服务
│   │   ├── config.py            # 读取 YAML 配置
│   │   ├── api/
│   │   ├── core/
│   │   ├── models/
│   │   ├── tasks/
│   │   └── utils/
│   ├── static/                  # 前端打包输出
│   ├── logs/                    # 日志目录
│   │   └── .gitkeep
│   ├── config.yaml              # 统一配置
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   ├── vite.config.ts           # 修改输出路径
│   └── package.json
│
├── start-dev.sh
└── start-prod.sh
```

## 配置文件设计

### backend/config.yaml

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

### backend/app/config.py

```python
from pydantic_settings import BaseSettings
from typing import List
import yaml
from pathlib import Path

class Settings(BaseSettings):
    server_host: str = "0.0.0.0"
    server_port: int = 8000
    database_path: str = "stock_data.db"
    cors_origins: List[str] = ["http://localhost:5173"]

    # Baostock
    start_date_default: str = "20200101"
    max_workers: int = 5
    retry_count: int = 3

    # RPS
    rps_periods: List[int] = [10, 20, 50, 120, 250]
    rps_threshold_250: float = 90
    rps_threshold_120: float = 90

    # Logging
    log_level: str = "INFO"
    log_dir: str = "logs"

    class Config:
        env_file = ".env"

    @classmethod
    def from_yaml(cls, path: str = None):
        if path is None:
            path = Path(__file__).parent.parent / "config.yaml"
        with open(path) as f:
            data = yaml.safe_load(f)

        return cls(
            server_host=data.get("server", {}).get("host", "0.0.0.0"),
            server_port=data.get("server", {}).get("port", 8000),
            database_path=data.get("database", {}).get("path", "stock_data.db"),
            cors_origins=data.get("cors", {}).get("origins", []),
            # ... 其他字段映射
        )

settings = Settings.from_yaml()
```

## 前端打包配置

### frontend/vite.config.ts

```typescript
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  build: {
    outDir: '../backend/static',
    emptyOutDir: true,
  },
  server: {
    port: 5173,
    proxy: {
      '/api': { target: 'http://localhost:8000', changeOrigin: true },
      '/ws': { target: 'ws://localhost:8000', ws: true },
    },
  },
})
```

### backend/app/main.py 静态文件服务

```python
from fastapi.staticfiles import StaticFiles
from pathlib import Path

# ... 现有代码 ...

# 挂载静态文件（生产环境）
static_dir = Path(__file__).parent.parent / "static"
if static_dir.exists():
    app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")
```

## 启动脚本

### start-dev.sh

```bash
#!/bin/bash
echo "🚀 启动开发环境..."

cd backend
[ ! -d "venv" ] && python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt -q

cd ../frontend
[ ! -d "node_modules" ] && npm install

cd ../backend
source venv/bin/activate
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000 &
BACKEND_PID=$!

cd ../frontend
npm run dev &
FRONTEND_PID=$!

echo "✅ 开发环境已启动"
echo "   后端: http://localhost:8000 (PID: $BACKEND_PID)"
echo "   前端: http://localhost:5173 (PID: $FRONTEND_PID)"
echo "   API文档: http://localhost:8000/docs"
echo "按 Ctrl+C 停止"

trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null" EXIT
wait
```

### start-prod.sh

```bash
#!/bin/bash
echo "🚀 启动生产环境..."

cd backend
mkdir -p logs

[ ! -d "venv" ] && python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt -q

if [ ! -d "static" ] || [ "$1" == "--build" ]; then
    echo "📦 构建前端..."
    cd ../frontend
    npm install -q
    npm run build
    cd ../backend
fi

echo "✅ 启动服务 (日志: logs/)"
uvicorn app.main:app --host 0.0.0.0 --port 8000 >> logs/access.log 2>&1
```

## .gitignore 更新

```
# Logs
backend/logs/*.log
*.log

# 环境变量
.env
*.env.local

# 依赖
venv/
node_modules/

# 构建产物
backend/static/
frontend/dist/
```

## 迁移步骤

1. 删除旧文件（config.py, main.py, db/, fetcher/, strategy/）
2. 创建 config.yaml 配置文件
3. 重写 backend/app/config.py 读取 YAML
4. 更新 backend/app/main.py 添加静态文件服务
5. 修改 frontend/vite.config.ts 输出路径
6. 创建启动脚本（start-dev.sh, start-prod.sh）
7. 更新 .gitignore
8. 更新 README.md 和 CLAUDE.md
9. 构建前端并验证
