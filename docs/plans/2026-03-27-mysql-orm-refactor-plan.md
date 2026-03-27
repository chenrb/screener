# MySQL + SQLAlchemy 2.0 Async ORM 重构实现计划

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 将数据层从 SQLite + 原生 SQL 迁移到 MySQL + SQLAlchemy 2.0 async ORM + Alembic 迁移管理。

**Architecture:** 全量重写 database.py 为 async engine/session 管理，新增 ORM 模型定义文件，重构 baostock.py 中所有 DB 操作，调整 API 路由使用 AsyncSession 依赖注入，配置 Alembic 管理 schema 演进。

**Tech Stack:** SQLAlchemy 2.0 (async), aiomysql, Alembic, FastAPI Depends

**Design Doc:** `docs/plans/2026-03-27-mysql-orm-refactor-design.md`

---

### Task 1: 安装依赖 + 更新配置

**Files:**
- Modify: `backend/requirements.txt`
- Modify: `backend/config.yaml`
- Modify: `backend/app/config.py`

**Step 1: 更新 requirements.txt**

替换 `aiosqlite` 为 MySQL 相关依赖：

```
# Database
aiomysql==0.2.0
sqlalchemy[asyncio]==2.0.41
alembic==1.15.2
```

**Step 2: 更新 config.yaml**

将 `database.path` 改为 `database.url`:

```yaml
# 数据库配置
database:
  url: "mysql+aiomysql://root:qwer1q2w3e4r5t@localhost:3306/stock_data?charset=utf8mb4"
```

**Step 3: 更新 config.py**

- 将 `database_path: str` 改为 `database_url: str`
- 将 `DATABASE_PATH` property 改为 `DATABASE_URL`
- 更新 `from_yaml` 中的映射：`database_url=database.get("url", "...")`
- 删除旧 `database_path` 相关代码

**Step 4: 安装依赖**

Run: `cd backend && pip install -r requirements.txt`

**Step 5: 确认 MySQL 可连接**

Run: `python -c "import aiomysql; print('aiomysql OK')"`
Expected: `aiomysql OK`

**Step 6: Commit**

```bash
git add backend/requirements.txt backend/config.yaml backend/app/config.py
git commit -m "chore: switch database config from SQLite to MySQL"
```

---

### Task 2: 创建 SQLAlchemy ORM 模型

**Files:**
- Create: `backend/app/core/models.py`

**Step 1: 编写 ORM 模型文件**

创建 `backend/app/core/models.py`，定义 5 张表的 SQLAlchemy 2.0 声明式模型：

```python
"""
backend/app/core/models.py - SQLAlchemy ORM 模型
"""
from datetime import date, datetime
from sqlalchemy import (
    String, BigInteger, Numeric, Date, DateTime, Index, UniqueConstraint
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class StockList(Base):
    __tablename__ = "stock_list"

    code: Mapped[str] = mapped_column(String(10), primary_key=True)
    name: Mapped[str | None] = mapped_column(String(20))
    industry: Mapped[str | None] = mapped_column(String(20))
    industry_classification: Mapped[str | None] = mapped_column(String(20))
    updated_at: Mapped[datetime | None] = mapped_column(DateTime)


class DailyQuote(Base):
    __tablename__ = "daily_quotes"
    __table_args__ = (
        UniqueConstraint("code", "trade_date", name="uq_daily_quotes_code_date"),
        Index("idx_daily_quotes_trade_date", "trade_date"),
        Index("idx_daily_quotes_code", "code"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(10))
    trade_date: Mapped[date] = mapped_column(Date)
    open: Mapped[float | None] = mapped_column(Numeric(10, 3))
    high: Mapped[float | None] = mapped_column(Numeric(10, 3))
    low: Mapped[float | None] = mapped_column(Numeric(10, 3))
    close: Mapped[float | None] = mapped_column(Numeric(10, 3))
    volume: Mapped[int | None] = mapped_column(BigInteger)
    amount: Mapped[float | None] = mapped_column(Numeric(18, 3))
    pct_chg: Mapped[float | None] = mapped_column(Numeric(8, 3))
    turn: Mapped[float | None] = mapped_column(Numeric(8, 4))
    pe_ttm: Mapped[float | None] = mapped_column(Numeric(12, 3))
    pb_mrq: Mapped[float | None] = mapped_column(Numeric(12, 3))
    ps_ttm: Mapped[float | None] = mapped_column(Numeric(12, 3))
    pcf_ncf_ttm: Mapped[float | None] = mapped_column(Numeric(12, 3))


class StockSyncStatus(Base):
    __tablename__ = "stock_sync_status"

    code: Mapped[str] = mapped_column(String(10), primary_key=True)
    last_sync_date: Mapped[date | None] = mapped_column(Date)


class SectorList(Base):
    __tablename__ = "sector_list"

    sector_code: Mapped[str] = mapped_column(String(20), primary_key=True)
    sector_name: Mapped[str] = mapped_column(String(30))
    sector_type: Mapped[str | None] = mapped_column(String(20))


class StockSector(Base):
    __tablename__ = "stock_sector"
    __table_args__ = (
        UniqueConstraint("code", "sector_code", name="uq_stock_sector_code_sector"),
        Index("idx_stock_sector_code", "code"),
        Index("idx_stock_sector_sector_code", "sector_code"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(10))
    sector_code: Mapped[str] = mapped_column(String(20))
```

**Step 2: 验证模型可导入**

Run: `cd backend && python -c "from app.core.models import Base, StockList, DailyQuote, StockSyncStatus, SectorList, StockSector; print('ORM models OK')"`
Expected: `ORM models OK`

**Step 3: Commit**

```bash
git add backend/app/core/models.py
git commit -m "feat: add SQLAlchemy ORM models for all tables"
```

---

### Task 3: 重写 database.py 为 async engine + session

**Files:**
- Rewrite: `backend/app/core/database.py`

**Step 1: 重写 database.py**

完全替换为：

```python
"""
backend/app/core/database.py - 数据库引擎与会话管理
"""
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    async_sessionmaker,
    AsyncSession,
)
from collections.abc import AsyncGenerator

from app.config import settings

engine = create_async_engine(
    settings.database_url,
    pool_size=10,
    max_overflow=20,
    pool_recycle=3600,
    echo=settings.debug,
)

async_session_factory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI 依赖注入：获取异步数据库会话"""
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
```

**Step 2: 更新 core/__init__.py**

将 `from app.core.database import Database, get_db` 改为 `from app.core.database import get_db_session`，同时更新所有 re-export。

**Step 3: 验证可导入**

Run: `cd backend && python -c "from app.core.database import engine, get_db_session; print('database OK')"`
Expected: `database OK`

**Step 4: Commit**

```bash
git add backend/app/core/database.py backend/app/core/__init__.py
git commit -m "refactor: rewrite database.py to async SQLAlchemy engine+session"
```

---

### Task 4: 配置 Alembic

**Files:**
- Create: `backend/alembic.ini`
- Create: `backend/alembic/env.py`
- Create: `backend/alembic/script.py.mako`
- Create: `backend/alembic/versions/` (目录)

**Step 1: 初始化 Alembic**

Run: `cd backend && alembic init alembic`

**Step 2: 修改 alembic.ini**

将 `sqlalchemy.url` 行注释掉（从 env.py 读取）：

```ini
# sqlalchemy.url = driver://user:pass@localhost/dbname
```

**Step 3: 修改 alembic/env.py**

关键修改：
- 导入 `run_async` + `async_connect`
- 从 `app.config import settings` 读取 database_url
- 从 `app.core.models import Base` 导入 metadata 作为 `target_metadata`
- 使用 `connectable = create_async_engine(settings.database_url)`
- 在 `run_migrations_online` 中用 async 方式运行

```python
import asyncio
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.ext.asyncio import create_async_engine

from alembic import context

config = context.config
config.set_main_option("sqlalchemy.url", settings.database_url)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection):
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations():
    connectable = create_async_engine(
        settings.database_url, poolclass=pool.NullPool
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
```

注意：在 env.py 顶部需要加入正确的 import：

```python
from app.config import settings
from app.core.models import Base
```

**Step 4: 生成初始迁移文件**

Run: `cd backend && alembic revision --autogenerate -m "init tables"`
Expected: 生成 `alembic/versions/xxx_init_tables.py`，包含 5 张表的建表操作。

**Step 5: 确认 MySQL 中存在 stock_data 数据库**

如果不存在，先创建：`mysql -u root -pqwer1q2w3e4r5t -e "CREATE DATABASE IF NOT EXISTS stock_data CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"`

**Step 6: 执行迁移**

Run: `cd backend && alembic upgrade head`
Expected: 无报错，MySQL 中创建 5 张表。

**Step 7: 验证表已创建**

Run: `mysql -u root -pqwer1q2w3e4r5t -e "USE stock_data; SHOW TABLES;"`
Expected: 列出 `daily_quotes`, `stock_list`, `stock_sync_status`, `sector_list`, `stock_sector` 和 `alembic_version`。

**Step 8: Commit**

```bash
git add backend/alembic.ini backend/alembic/
git commit -m "feat: add Alembic migration configuration and initial schema"
```

---

### Task 5: 重构 baostock.py 使用 ORM

**Files:**
- Rewrite: `backend/app/core/baostock.py`

这是最大的改动。baostock.py 中所有 `db = get_db()` + `db.xxx()` 调用需要改为接收 `AsyncSession` 参数的 async 函数。

**Step 1: 重构函数签名和 DB 操作**

核心变化：
- 所有涉及 DB 的函数改为 `async`，接收 `session: AsyncSession` 参数
- `sync_stock_list(session, ...)` — 用 `session.execute(select(StockList.code))` 替代 `db.get_existing_stock_codes()`，用 `session.execute(insert(StockList).values(...).on_conflict_do_nothing())` 替代 `db.insert_new_stocks()`
- `incremental_update(session, ...)` — 用 ORM 查询替代 `db.get_stock_last_sync_date()`，用 `session.execute(insert(DailyQuote).values(...).on_duplicate_key_update(...))` 替代 `db.save_daily_data()`
- `sync_sector_data(session, ...)` — 同理
- `get_price_data(session, ...)` — 用 `pd.read_sql` + sync engine 替代 `db.load_price_data()`

关键 import：
```python
from sqlalchemy import select, insert, delete, func, text
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.models import StockList, DailyQuote, StockSyncStatus, SectorList, StockSector
```

MySQL 的 upsert 语法：
```python
# INSERT ... ON DUPLICATE KEY UPDATE (MySQL)
from sqlalchemy.dialects.mysql import insert as mysql_insert

stmt = mysql_insert(DailyQuote).values(records)
stmt = stmt.on_duplicate_key_update(
    close=stmt.inserted.close,
    # ... 其他需要更新的字段
)
await session.execute(stmt)
```

StockList 的 INSERT OR IGNORE 等价：
```python
stmt = mysql_insert(StockList).values(records)
stmt = stmt.on_duplicate_key_update(code=stmt.inserted.code)  # 不更新任何字段
await session.execute(stmt)
```

**load_price_data 改造：**
```python
async def load_price_data(session: AsyncSession, codes, start_date, end_date) -> pd.DataFrame:
    query = (
        select(DailyQuote.code, DailyQuote.trade_date, DailyQuote.close)
        .where(DailyQuote.code.in_(codes))
        .where(DailyQuote.trade_date >= start_date)
        .where(DailyQuote.trade_date <= end_date)
        .order_by(DailyQuote.trade_date)
    )
    # 用 sync engine 读 pandas
    from app.core.database import engine
    df = pd.read_sql(query, engine.sync_engine)
    # pivot 逻辑不变
    ...
```

注意：`fetch_stock_history` 和 `fetch_stocks_batch` 不涉及数据库，保持同步函数不变。只有保存和查询部分需要改为 async + session。

**Step 2: 验证可导入**

Run: `cd backend && python -c "from app.core.baostock import sync_stock_list, incremental_update, sync_sector_data; print('baostock OK')"`
Expected: `baostock OK`

**Step 3: Commit**

```bash
git add backend/app/core/baostock.py
git commit -m "refactor: rewrite baostock.py to use async SQLAlchemy ORM"
```

---

### Task 6: 调整 sync_manager.py

**Files:**
- Modify: `backend/app/tasks/sync_manager.py`

**Step 1: 修改任务执行函数**

每个 `run_sync_*` 方法需要创建独立的 DB session：

```python
from app.core.database import async_session_factory

async def run_sync_stock_list(self, task_id: str, force: bool = False):
    try:
        await self.set_task_running(task_id)
        from app.core.baostock import login, logout, sync_stock_list

        login()
        async with async_session_factory() as session:
            df = await sync_stock_list(session, force=force)
        logout()
        await self.set_task_completed(task_id, f"同步完成，共 {len(df)} 只股票")
    except Exception as e:
        await self.set_task_failed(task_id, str(e))
```

同理修改 `run_sync_daily_quotes` 和 `run_sync_sectors`。

**Step 2: 验证可导入**

Run: `cd backend && python -c "from app.tasks.sync_manager import sync_manager; print('sync_manager OK')"`
Expected: `sync_manager OK`

**Step 3: Commit**

```bash
git add backend/app/tasks/sync_manager.py
git commit -m "refactor: update sync_manager to use async DB sessions"
```

---

### Task 7: 调整 API 路由

**Files:**
- Modify: `backend/app/api/v1/stocks.py`
- Modify: `backend/app/api/v1/sectors.py`
- Modify: `backend/app/api/v1/stats.py`
- Modify: `backend/app/api/v1/rps.py`
- Modify: `backend/app/api/v1/sync.py`

**Step 1: 更新 stocks.py**

将所有 `db = get_db()` + 同步调用改为 `session: AsyncSession = Depends(get_db_session)` + async ORM 查询。

示例：
```python
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.core.database import get_db_session
from app.core.models import StockList as StockListModel

@router.get("", response_model=StockList)
async def get_stocks(
    session: AsyncSession = Depends(get_db_session),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    industry: Optional[str] = Query(None)
):
    # total count
    count_q = select(func.count()).select_from(StockListModel)
    if industry:
        count_q = count_q.where(StockListModel.industry.contains(industry))
    total = (await session.execute(count_q)).scalar()

    # paginated query
    q = select(StockListModel)
    if industry:
        q = q.where(StockListModel.industry.contains(industry))
    q = q.offset(skip).limit(limit)
    result = (await session.execute(q)).scalars().all()

    stocks = [
        Stock(code=s.code, name=s.name, industry=s.industry,
              industry_classification=s.industry_classification)
        for s in result
    ]
    return StockList(stocks=stocks, total=total)
```

`get_stock_by_code` → `session.get(StockListModel, code)`

`get_stock_history` → 用 async query 查 DailyQuote

`search_stocks` → `select(StockListModel).where(code.contains(keyword) | name.contains(keyword))`

**Step 2: 更新 sectors.py**

同理，`get_sectors` 和 `get_sector_stocks` 改用 async session。

**Step 3: 更新 stats.py**

`get_stats_overview` 和 `get_industry_distribution` 改用 async query：

```python
from sqlalchemy import select, func
from app.core.models import DailyQuote as DailyQuoteModel, StockList as StockListModel, SectorList as SectorListModel

@router.get("/overview")
async def get_stats_overview(session: AsyncSession = Depends(get_db_session)):
    quotes_count = (await session.execute(select(func.count()).select_from(DailyQuoteModel))).scalar()
    stocks_count = (await session.execute(select(func.count()).select_from(StockListModel))).scalar()
    sectors_count = (await session.execute(select(func.count()).select_from(SectorListModel))).scalar()
    latest = (await session.execute(select(func.max(DailyQuoteModel.trade_date)))).scalar()
    return {"quotes_count": quotes_count, "stocks_count": stocks_count,
            "sectors_count": sectors_count, "latest_trade_date": str(latest) if latest else None}
```

**Step 4: 更新 rps.py**

`get_strong_stocks` 中 `db.get_all_stock_codes()` 和 `db.load_price_data()` 改用 async session。

**Step 5: 更新 sync.py**

`get_sync_status` 中 `db.get_stats()` 改用 async session。

**Step 6: 验证可导入**

Run: `cd backend && python -c "from app.api.v1.router import api_router; print('routes OK')"`
Expected: `routes OK`

**Step 7: Commit**

```bash
git add backend/app/api/v1/
git commit -m "refactor: update all API routes to use async SQLAlchemy sessions"
```

---

### Task 8: 更新 main.py 和清理旧代码

**Files:**
- Modify: `backend/app/main.py`
- Modify: `backend/app/core/__init__.py`

**Step 1: 更新 main.py startup**

将 startup 事件中的 `settings.DATABASE_PATH` 改为 `settings.database_url`。

**Step 2: 更新 core/__init__.py**

确保 re-export 正确：
```python
from app.core.database import get_db_session
from app.core.models import Base, StockList, DailyQuote, StockSyncStatus, SectorList, StockSector
```

**Step 3: 删除旧 SQLite 数据库文件**

Run: `rm -f backend/stock_data.db`（如果存在）

**Step 4: 端到端验证**

Run: `cd backend && uvicorn app.main:app --reload --port 8000`
Expected: 启动无报错，访问 `http://localhost:8000/health` 返回 `{"status": "healthy"}`

**Step 5: Commit**

```bash
git add backend/app/main.py backend/app/core/__init__.py
git commit -m "chore: update main.py and clean up old SQLite references"
```

---

### Task 9: 端到端功能验证

**Step 1: 验证同步股票列表**

Run: `curl -X POST "http://localhost:8000/api/v1/sync/stock-list?force=true"`
Expected: 返回 `{"task_id": "stock_list_...", "status": "pending"}`

**Step 2: 验证股票查询**

Run: `curl "http://localhost:8000/api/v1/stocks?limit=5"`
Expected: 返回股票列表 JSON

**Step 3: 验证统计接口**

Run: `curl "http://localhost:8000/api/v1/stats/overview"`
Expected: 返回统计数据

**Step 4: 修正问题（如有）**

根据测试结果修复任何导入错误或查询问题。

**Step 5: 最终 Commit**

```bash
git add -A
git commit -m "fix: resolve issues found during end-to-end testing"
```
