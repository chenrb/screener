# 重构方案：FastAPI + React 架构

> 创建时间：2026-03-26
> 状态：待实施

## 背景

现有 A 股 RPS 选股工具存在以下问题：
- **阻塞性错误**：`main.py:10` 导入 `RPS_THRESHOLD_250`，但 `config.py` 未定义
- **性能瓶颈**：数据库连接管理低效、批量操作不足
- **可靠性问题**：缺乏事务保护、错误处理不完善
- **无可视化界面**：纯命令行工具

## 目标

1. 引入 FastAPI 提供 REST API
2. 引入 React 前端提供 Web 界面
3. 优化同步架构性能和可靠性
4. 支持异步任务和实时进度推送

---

## 一、项目结构

```
screener/
├── backend/                      # FastAPI 后端
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py              # FastAPI 应用入口
│   │   ├── config.py            # 配置文件
│   │   ├── dependencies.py      # 依赖注入
│   │   │
│   │   ├── api/                 # API 路由
│   │   │   ├── __init__.py
│   │   │   └── v1/
│   │   │       ├── __init__.py
│   │   │       ├── router.py    # 路由聚合
│   │   │       ├── stocks.py    # 股票相关 API
│   │   │       ├── sync.py      # 同步任务 API
│   │   │       ├── rps.py       # RPS 策略 API
│   │   │       └── sectors.py   # 板块数据 API
│   │   │
│   │   ├── core/                # 核心业务逻辑
│   │   │   ├── __init__.py
│   │   │   ├── database.py      # 数据库操作（优化版）
│   │   │   ├── baostock.py      # 数据获取（优化版）
│   │   │   └── rps.py           # RPS 计算
│   │   │
│   │   ├── models/              # Pydantic 模型
│   │   │   ├── __init__.py
│   │   │   ├── stock.py         # 股票模型
│   │   │   ├── sync.py          # 同步任务模型
│   │   │   ├── rps.py           # RPS 结果模型
│   │   │   └── sector.py        # 板块模型
│   │   │
│   │   ├── tasks/               # 异步任务
│   │   │   ├── __init__.py
│   │   │   ├── sync_manager.py  # 同步任务管理器
│   │   │   └── sync_tasks.py    # 具体同步任务
│   │   │
│   │   └── utils/               # 工具函数
│   │       ├── __init__.py
│   │       └── logging.py       # 统一日志配置
│   │
│   ├── requirements.txt
│   └── .env
│
├── frontend/                    # React 前端
│   ├── public/
│   ├── src/
│   │   ├── components/          # 通用组件
│   │   │   ├── Layout/
│   │   │   │   ├── Header.tsx
│   │   │   │   ├── Sidebar.tsx
│   │   │   │   └── Layout.tsx
│   │   │   ├── StockTable/
│   │   │   ├── RPSChart/
│   │   │   ├── ProgressBar/
│   │   │   └── StatusBadge/
│   │   │
│   │   ├── pages/               # 页面
│   │   │   ├── RPSResults/      # RPS 筛选结果页
│   │   │   │   ├── index.tsx
│   │   │   │   ├── StockList.tsx
│   │   │   │   ├── IndustryChart.tsx
│   │   │   │   └── RPSDetail.tsx
│   │   │   │
│   │   │   ├── SyncStatus/      # 同步状态页
│   │   │   │   ├── index.tsx
│   │   │   │   ├── ProgressMonitor.tsx
│   │   │   │   └── FailedRecords.tsx
│   │   │   │
│   │   │   └── SyncControl/     # 同步控制页
│   │   │       ├── index.tsx
│   │   │       ├── StockListSync.tsx
│   │   │       ├── DailyQuotesSync.tsx
│   │   │       └── SectorSync.tsx
│   │   │
│   │   ├── services/            # API 调用
│   │   │   ├── api.ts
│   │   │   ├── stockService.ts
│   │   │   ├── syncService.ts
│   │   │   └── rpsService.ts
│   │   │
│   │   ├── hooks/               # 自定义 Hooks
│   │   │   ├── useWebSocket.ts
│   │   │   ├── useSyncProgress.ts
│   │   │   └── useRPSData.ts
│   │   │
│   │   ├── types/               # TypeScript 类型
│   │   │   ├── stock.ts
│   │   │   ├── sync.ts
│   │   │   └── rps.ts
│   │   │
│   │   ├── App.tsx
│   │   ├── main.tsx
│   │   └── routes.tsx
│   │
│   ├── package.json
│   └── vite.config.ts
│
├── stock_data.db                # SQLite 数据库（保留）
└── README.md
```

---

## 二、API 设计

### 2.1 端点列表

**基础路径**: `/api/v1`

| 模块 | 端点 | 方法 | 功能 |
|------|------|------|------|
| **股票数据** | `/stocks` | GET | 获取股票列表 |
| | `/stocks/{code}` | GET | 获取股票详情 |
| | `/stocks/{code}/history` | GET | 获取历史行情 |
| | `/stocks/search` | GET | 搜索股票 |
| **RPS 策略** | `/rps/calculate` | POST | 计算 RPS |
| | `/rps/strong-stocks` | GET | 获取强势股 |
| | `/rps/results/{date}` | GET | 获取指定日期 RPS |
| **同步任务** | `/sync/stock-list` | POST | 触发股票列表同步 |
| | `/sync/daily-quotes` | POST | 触发日线数据同步 |
| | `/sync/sectors` | POST | 触发板块数据同步 |
| | `/sync/status` | GET | 获取同步状态 |
| | `/sync/status/{task_id}` | GET | 获取任务详情 |
| | `/sync/history` | GET | 获取同步历史 |
| **进度推送** | `/ws/sync-progress` | WebSocket | 实时进度推送 |
| **板块数据** | `/sectors` | GET | 获取所有板块 |
| | `/sectors/{sector_code}/stocks` | GET | 获取板块股票 |
| **统计信息** | `/stats/overview` | GET | 数据库统计 |
| | `/stats/industry-distribution` | GET | 行业分布 |

### 2.2 核心路由示例

**sync.py**:
```python
from fastapi import APIRouter, BackgroundTasks
from app.tasks.sync_manager import SyncTaskManager
from app.models.sync import SyncTaskRequest, TaskResponse

router = APIRouter(prefix="/sync", tags=["同步任务"])
sync_manager = SyncTaskManager()

@router.post("/stock-list", response_model=TaskResponse)
async def sync_stock_list(background_tasks: BackgroundTasks, force: bool = False):
    task_id = sync_manager.create_task("stock_list", force=force)
    background_tasks.add_task(sync_manager.run_sync_stock_list, task_id, force)
    return TaskResponse(task_id=task_id, status="pending")

@router.post("/daily-quotes", response_model=TaskResponse)
async def sync_daily_quotes(background_tasks: BackgroundTasks, request: SyncTaskRequest):
    task_id = sync_manager.create_task("daily_quotes", **request.dict())
    background_tasks.add_task(sync_manager.run_sync_daily_quotes, task_id, **request.dict())
    return TaskResponse(task_id=task_id, status="pending")
```

**rps.py**:
```python
from fastapi import APIRouter, Query
from app.models.rps import StrongStocksResponse
from app.core.rps import multi_period_rps, filter_strong_stocks
from app.core.database import get_db

router = APIRouter(prefix="/rps", tags=["RPS策略"])

@router.get("/strong-stocks", response_model=StrongStocksResponse)
async def get_strong_stocks(
    rps120_threshold: float = Query(90, ge=0, le=100),
    date: str = Query(None)
):
    db = get_db()
    codes = db.get_all_stock_codes()
    price_data = db.load_price_data(codes, start_date="20230101", end_date=date)
    rps_results = multi_period_rps(price_data, periods=[10, 20, 50, 120])
    strong_stocks, latest_date = filter_strong_stocks(rps_results, rps120_threshold)
    # ... 返回结果
```

---

## 三、前端页面设计

### 3.1 RPS 筛选结果页 (`/rps-results`)

```
┌─────────────────────────────────────────────────────────┐
│  Header: Logo | 导航 | 用户信息                          │
├─────────────────────────────────────────────────────────┤
│  Sidebar │  主内容区                                     │
│           │                                              │
│  - RPS    │  [日期选择器] [阈值调整] [刷新按钮]          │
│  - 同步   │                                              │
│  - 统计   │  强势股数量: 45 只 | 最新日期: 2026-03-26    │
│           │                                              │
│           │  ┌──────────────────────────────────────┐   │
│           │  │  股票列表表格                        │   │
│           │  │  [代码] [名称] [行业] [RPS120] ...  │   │
│           │  └──────────────────────────────────────┘   │
│           │                                              │
│           │  ┌──────────────────────────────────────┐   │
│           │  │  行业分布图表 (饼图/柱状图)          │   │
│           │  └──────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────┘
```

### 3.2 同步状态监控页 (`/sync-status`)

```
┌─────────────────────────────────────────────────────────┐
│  同步状态监控                                            │
├─────────────────────────────────────────────────────────┤
│  当前任务                                                │
│  ┌────────────────────────────────────────────────────┐ │
│  │ 股票列表同步    ████████████░░░░  75%   [取消]     │ │
│  │ 日线数据同步    ██░░░░░░░░░░░░░░  15%   [取消]     │ │
│  └────────────────────────────────────────────────────┘ │
│                                                          │
│  历史同步记录                                            │
│  ┌────────────────────────────────────────────────────┐ │
│  │ 时间         类型        状态    记录数  耗时      │ │
│  │ 2026-03-26   日线同步    成功    5230    12m30s   │ │
│  │ 2026-03-25   板块同步    成功    180     2m15s    │ │
│  └────────────────────────────────────────────────────┘ │
│                                                          │
│  失败记录                                                │
│  ┌────────────────────────────────────────────────────┐ │
│  │ sh.600001 - 网络超时 - 2026-03-26 14:30:22        │ │
│  └────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────┘
```

### 3.3 同步控制页 (`/sync-control`)

```
┌─────────────────────────────────────────────────────────┐
│  手动触发同步                                            │
├─────────────────────────────────────────────────────────┤
│  ┌──────────────────┐  ┌──────────────────┐            │
│  │  股票列表同步    │  │  板块数据同步    │            │
│  │  最后同步: 2天前 │  │  最后同步: 5天前 │            │
│  │  [开始同步]      │  │  [开始同步]      │            │
│  └──────────────────┘  └──────────────────┘            │
│                                                          │
│  ┌──────────────────────────────────────────────────┐   │
│  │  日线数据同步                                    │   │
│  │  开始日期: [20200101 ▼]                          │   │
│  │  结束日期: [2026-03-26 ▼]                        │   │
│  │  □ 强制全量更新                                  │   │
│  │  并发数: [5] (建议不超过5)                       │   │
│  │  [开始同步]                                      │   │
│  └──────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────┘
```

---

## 四、数据库优化

### 4.1 批量查询优化

```python
# 在 database.py 中添加
def batch_get_sync_status(self, codes: List[str]) -> Dict[str, str]:
    """批量获取股票同步状态（5000次查询→1次）"""
    conn = self._get_connection()
    placeholders = ','.join(['?' for _ in codes])
    query = f"SELECT code, last_sync_date FROM stock_sync_status WHERE code IN ({placeholders})"
    cursor = conn.cursor()
    cursor.execute(query, codes)
    result = {row[0]: row[1] for row in cursor.fetchall()}
    conn.close()
    return result
```

### 4.2 事务保护

```python
def save_daily_data_with_status(self, df: pd.DataFrame, codes: List[str], sync_date: str):
    """事务保护：数据+状态原子性"""
    conn = self._get_connection()
    try:
        cursor = conn.cursor()
        # 保存日线数据
        cursor.executemany(...)
        # 更新同步状态
        cursor.executemany(...)
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise
    finally:
        conn.close()
```

### 4.3 插入优化

```python
def insert_new_stocks(self, df: pd.DataFrame):
    """使用 executemany 替代循环插入"""
    if df.empty:
        return 0

    conn = self._get_connection()
    cursor = conn.cursor()
    now = datetime.now().strftime('%Y%m%d')

    # 使用 df.values.tolist() 替代 iterrows()
    records = [
        (row[0], row[1], row[2], row[3], row[4], now)
        for row in df[['code', 'name', 'list_date', 'industry', 'industry_classification']].values.tolist()
    ]

    cursor.executemany('''
        INSERT OR IGNORE INTO stock_list
        (code, name, list_date, industry, industry_classification, updated_at)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', records)

    inserted = cursor.rowcount
    conn.commit()
    conn.close()
    return inserted
```

---

## 五、异步任务与进度推送

### 5.1 任务管理器

```python
# backend/app/tasks/sync_manager.py
import asyncio
from datetime import datetime
from typing import Dict
from fastapi import WebSocket

class SyncTaskManager:
    def __init__(self):
        self.tasks: Dict[str, TaskDetail] = {}
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def broadcast_progress(self, message: dict):
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except:
                pass

    def create_task(self, task_type: str, **kwargs) -> str:
        task_id = f"{task_type}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
        self.tasks[task_id] = TaskDetail(
            task_id=task_id,
            task_type=task_type,
            status="pending",
            created_at=datetime.now(),
            **kwargs
        )
        return task_id

    async def run_sync_stock_list(self, task_id: str, force: bool = False):
        task = self.tasks[task_id]
        task.status = "running"

        try:
            await self._update_progress(task_id, 10, "正在获取股票列表...")
            # ... 同步逻辑
            await self._update_progress(task_id, 100, "同步完成")
            task.status = "completed"
        except Exception as e:
            task.status = "failed"
            task.error = str(e)

    async def _update_progress(self, task_id: str, progress: int, message: str, **kwargs):
        task = self.tasks[task_id]
        task.progress = progress
        task.message = message
        await self.broadcast_progress({
            "task_id": task_id,
            "status": task.status,
            "progress": progress,
            "message": message,
            "timestamp": datetime.now().isoformat(),
            **kwargs
        })
```

### 5.2 WebSocket 端点

```python
# backend/app/api/v1/router.py
from fastapi import WebSocket, WebSocketDisconnect

@router.websocket("/ws/sync-progress")
async def websocket_progress(websocket: WebSocket):
    await sync_manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_json()
            if data.get("action") == "cancel":
                sync_manager.cancel_task(data["task_id"])
    except WebSocketDisconnect:
        sync_manager.disconnect(websocket)
```

### 5.3 前端 WebSocket Hook

```typescript
// frontend/src/hooks/useWebSocket.ts
import { useEffect, useState } from 'react';

interface ProgressMessage {
  task_id: string;
  status: 'pending' | 'running' | 'completed' | 'failed';
  progress: number;
  message: string;
}

export function useSyncProgress() {
  const [progress, setProgress] = useState<Map<string, ProgressMessage>>(new Map());
  const [isConnected, setIsConnected] = useState(false);

  useEffect(() => {
    const ws = new WebSocket('ws://localhost:8000/api/v1/ws/sync-progress');

    ws.onopen = () => setIsConnected(true);
    ws.onmessage = (event) => {
      const data: ProgressMessage = JSON.parse(event.data);
      setProgress(prev => new Map(prev).set(data.task_id, data));
    };
    ws.onclose = () => setIsConnected(false);

    return () => ws.close();
  }, []);

  return { progress, isConnected };
}
```

---

## 六、实现步骤

### Phase 1: 后端基础（Day 1-2）
- [ ] 创建 `backend/` 目录结构
- [ ] 迁移现有代码到 `core/`，修复导入错误
- [ ] 实现 FastAPI 入口和 CORS 配置
- [ ] 创建 Pydantic 模型

### Phase 2: 核心 API（Day 3-4）
- [ ] 实现 `/api/v1/stocks` 路由
- [ ] 实现 `/api/v1/rps/strong-stocks`
- [ ] 实现 `/api/v1/sectors`

### Phase 3: 数据库优化（Day 5）
- [ ] 添加 `batch_get_sync_status()` 方法
- [ ] 优化 `insert_new_stocks()` 使用 executemany
- [ ] 添加事务保护
- [ ] 统一 logging

### Phase 4: 异步任务（Day 6-7）
- [ ] 实现 `SyncTaskManager` 类
- [ ] 重构同步函数支持进度回调
- [ ] 实现 WebSocket 端点

### Phase 5: 前端开发（Day 8-12）
- [ ] 初始化 React + TypeScript + Vite
- [ ] 安装 antd + axios + react-router-dom + recharts
- [ ] 实现 Layout（Header + Sidebar）
- [ ] 实现 RPS 结果页
- [ ] 实现同步状态页（WebSocket）
- [ ] 实现同步控制页

### Phase 6: 测试与集成（Day 13-14）
- [ ] 后端 API 测试
- [ ] 前端组件测试
- [ ] 端到端测试

---

## 七、技术栈

**后端**：
- FastAPI 0.100+
- Pydantic 2.0
- SQLite
- WebSocket

**前端**：
- React 18 + TypeScript
- Vite
- Ant Design 5.x
- Recharts
- Axios
- react-router-dom 6

---

## 八、验证方式

```bash
# 后端
cd backend && pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# 前端
cd frontend && npm install && npm run dev

# 访问
open http://localhost:5173
```

---

## 九、关键文件清单

| 文件 | 职责 |
|------|------|
| `backend/app/tasks/sync_manager.py` | 异步任务管理、进度推送 |
| `backend/app/api/v1/sync.py` | 同步 API 端点 |
| `backend/app/core/database.py` | 数据库操作（优化版）|
| `frontend/src/hooks/useWebSocket.ts` | WebSocket 连接 |
| `frontend/src/pages/RPSResults/index.tsx` | RPS 结果页 |
