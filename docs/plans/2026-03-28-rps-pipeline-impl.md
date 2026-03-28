# RPS Pipeline Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Implement startup pipeline that auto-syncs stock data and calculates RPS, persists results to DB, and provides fast query APIs.

**Architecture:** FastAPI startup event triggers async pipeline (sync → calculate → save). No extra dependencies. RPS results stored in new `rps_daily` table. Existing APIs refactored to read from table instead of real-time calculation.

**Tech Stack:** FastAPI, async SQLAlchemy (aiomysql), pandas, baostock, MySQL

---

### Task 1: Add `rps_daily` ORM model and Alembic migration

**Files:**
- Modify: `backend/app/core/models.py` — add `RpsDaily` model after existing models
- Create: `backend/alembic/versions/<auto>_create_rps_daily_table.py`

**Step 1: Add RpsDaily model to models.py**

Add after `StockSector` class:

```python
class RpsDaily(Base):
    __tablename__ = "rps_daily"
    __table_args__ = (
        UniqueConstraint("code", "trade_date", name="uq_rps_daily_code_date"),
        Index("idx_rps_daily_date", "trade_date"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(10))
    trade_date: Mapped[date] = mapped_column(Date)
    rps10: Mapped[float | None] = mapped_column(Numeric(6, 2))
    rps20: Mapped[float | None] = mapped_column(Numeric(6, 2))
    rps50: Mapped[float | None] = mapped_column(Numeric(6, 2))
    rps120: Mapped[float | None] = mapped_column(Numeric(6, 2))
    rps250: Mapped[float | None] = mapped_column(Numeric(6, 2))
```

**Step 2: Generate Alembic migration**

```bash
cd backend && source venv/bin/activate
alembic revision --autogenerate -m "create rps_daily table"
alembic upgrade head
```

**Verify:** `SHOW TABLES` in MySQL should list `rps_daily`. `DESCRIBE rps_daily` should show all columns.

**Commit:** `feat: add rps_daily table model and migration`

---

### Task 2: Add `calculate_and_save_rps()` function to rps.py

**Files:**
- Modify: `backend/app/core/rps.py` — add new function after existing ones

**Step 1: Add imports at top**

Add to existing imports:
```python
from datetime import date as date_type
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.dialects.mysql import insert as mysql_insert
from app.core.models import DailyQuote as DailyQuoteModel, RpsDaily as RpsDailyModel
from app.core.database import engine
import pandas as pd
```

**Step 2: Add `calculate_and_save_rps` function**

```python
async def calculate_and_save_rps(session: AsyncSession) -> bool:
    """
    从 daily_quotes 计算全量 RPS 并写入 rps_daily 表。
    幂等：ON DUPLICATE KEY UPDATE 覆盖写入。

    返回:
        True if new RPS data was written, False if skipped
    """
    # 1. Check if calculation needed
    rps_max = await session.execute(
        select(func.max(RpsDailyModel.trade_date))
    )
    rps_latest = rps_max.scalar()

    quotes_max = await session.execute(
        select(func.max(DailyQuoteModel.trade_date))
    )
    quotes_latest = quotes_max.scalar()

    if rps_latest and quotes_latest and rps_latest >= quotes_latest:
        logger.info(f'RPS 已是最新: {rps_latest}, 跳过计算')
        return False

    logger.info(f'开始计算 RPS: rps_daily 最新={rps_latest}, daily_quotes 最新={quotes_latest}')

    # 2. Load all close prices from daily_quotes
    query = (
        select(DailyQuoteModel.code, DailyQuoteModel.trade_date, DailyQuoteModel.close)
        .order_by(DailyQuoteModel.trade_date)
    )
    price_data = pd.read_sql(query, engine.sync_engine)

    if price_data.empty:
        logger.warning('daily_quotes 无数据，跳过 RPS 计算')
        return False

    # 3. Pivot to wide format
    price_data = price_data.pivot(index="trade_date", columns="code", values="close")

    # 4. Calculate multi-period RPS
    periods = settings.RPS_PERIODS  # [10, 20, 50, 120, 250]
    rps_results = multi_period_rps(price_data, periods=periods)

    # 5. Save to rps_daily in batches (per trade_date)
    all_dates = rps_results[f'RPS{periods[0]}'].index
    total_dates = len(all_dates)
    written = 0

    for idx, trade_date in enumerate(all_dates):
        records = []
        # Get all codes that have data on this date
        first_rps = rps_results[f'RPS{periods[0]}']
        if trade_date not in first_rps.index:
            continue
        codes = first_rps.columns

        for code in codes:
            row = {'code': code, 'trade_date': trade_date.date() if hasattr(trade_date, 'date') else trade_date}
            for period in periods:
                key = f'RPS{period}'
                val = rps_results[key].loc[trade_date, code]
                row[f'rps{period}'] = float(val) if pd.notna(val) else None
            records.append(row)

        if records:
            stmt = mysql_insert(RpsDailyModel).values(records)
            stmt = stmt.on_duplicate_key_update(
                rps10=stmt.inserted.rps10,
                rps20=stmt.inserted.rps20,
                rps50=stmt.inserted.rps50,
                rps120=stmt.inserted.rps120,
                rps250=stmt.inserted.rps250,
            )
            await session.execute(stmt)
            written += len(records)

        if (idx + 1) % 50 == 0:
            await session.flush()
            logger.info(f'RPS 保存进度: {idx + 1}/{total_dates} 天')

    await session.flush()
    logger.info(f'RPS 计算完成: 共写入 {written} 条记录')
    return True
```

**Verify:** Function signature matches, imports resolve, types correct. No execution test needed yet.

**Commit:** `feat: add calculate_and_save_rps function with batch persistence`

---

### Task 3: Create startup pipeline with 19:00 scheduling

**Files:**
- Create: `backend/app/tasks/startup_pipeline.py`
- Modify: `backend/app/core/__init__.py` — export new function
- Modify: `backend/app/main.py` — wire startup event

**Step 1: Create `backend/app/tasks/startup_pipeline.py`**

```python
"""
backend/app/tasks/startup_pipeline.py - 启动流水线
启动时异步执行：检查交易日 → 延时调度 → 同步数据 → 计算 RPS
"""
import asyncio
from datetime import datetime, timedelta
from typing import Optional

from app.utils.logging import app_logger, sync_logger as logger
from app.core.database import async_session_factory
from app.core.baostock import login, logout, sync_stock_list, incremental_update, sync_sector_data
from app.core.rps import calculate_and_save_rps


def _seconds_until_19pm() -> float:
    """计算距离今天 19:00 的秒数，如果已过则返回 0"""
    now = datetime.now()
    target = now.replace(hour=19, minute=0, second=0, microsecond=0)
    if now >= target:
        return 0
    return (target - now).total_seconds()


async def _run_pipeline():
    """执行完整流水线：同步 → 计算 RPS"""
    logger.info('启动流水线开始执行')

    async with async_session_factory() as session:
        try:
            # Step 1: Sync stock list
            logger.info('[Pipeline] Step 1: 同步股票列表')
            login()
            try:
                await sync_stock_list(session)
                await session.commit()
            except Exception as e:
                logger.error(f'[Pipeline] Step 1 失败: {e}')
                await session.rollback()

            # Step 2: Incremental update daily quotes
            logger.info('[Pipeline] Step 2: 增量同步日线数据')
            try:
                end_date = datetime.now().strftime('%Y%m%d')
                await incremental_update(
                    session,
                    end_date=end_date,
                    start_date_default='20251201',
                    max_workers=5,
                )
                await session.commit()
            except Exception as e:
                logger.error(f'[Pipeline] Step 2 失败: {e}')
                await session.rollback()

            # Step 3: Sync sector data
            logger.info('[Pipeline] Step 3: 同步板块数据')
            try:
                await sync_sector_data(session)
                await session.commit()
            except Exception as e:
                logger.error(f'[Pipeline] Step 3 失败: {e}')
                await session.rollback()

        finally:
            logout()

        # Step 4: Calculate and save RPS (outside baostock login)
        logger.info('[Pipeline] Step 4: 计算 RPS')
        try:
            await calculate_and_save_rps(session)
            await session.commit()
        except Exception as e:
            logger.error(f'[Pipeline] Step 4 失败: {e}')
            await session.rollback()

    logger.info('启动流水线执行完成')


async def startup_pipeline():
    """
    启动流水线入口。

    逻辑：
    1. 检查 daily_quotes 最新日期是否已是今天 → 是则跳过同步，仅检查欠算 RPS
    2. 当前时间 >= 19:00 → 立即执行
       当前时间 < 19:00 → sleep 到 19:00 后执行
    """
    from sqlalchemy import select, func
    from app.core.models import DailyQuote as DailyQuoteModel, RpsDaily as RpsDailyModel

    app_logger.info('启动流水线: 检查数据状态...')

    async with async_session_factory() as session:
        # Check daily_quotes latest date
        result = await session.execute(
            select(func.max(DailyQuoteModel.trade_date))
        )
        quotes_latest = result.scalar()

        # Check rps_daily latest date
        rps_result = await session.execute(
            select(func.max(RpsDailyModel.trade_date))
        )
        rps_latest = rps_result.scalar()

    today = datetime.now().date()
    app_logger.info(f'数据状态: daily_quotes 最新={quotes_latest}, rps_daily 最新={rps_latest}, 今天={today}')

    # If quotes already up to date, only check RPS gap
    if quotes_latest and quotes_latest >= today:
        app_logger.info('daily_quotes 已是最新，检查 RPS 是否欠算')
        if rps_latest and rps_latest >= quotes_latest:
            app_logger.info('RPS 也已是最新，无需执行')
            return
        # Quotes up to date but RPS lagging — run RPS calc only
        await _run_rps_only()
        return

    # Need to sync — check time window
    seconds = _seconds_until_19pm()
    if seconds > 0:
        app_logger.info(f'当前未到 19:00，将在 {seconds/60:.0f} 分钟后执行流水线')
        await asyncio.sleep(seconds)
    else:
        app_logger.info('已过 19:00，立即执行流水线')

    await _run_pipeline()


async def _run_rps_only():
    """仅计算 RPS（数据已同步但 RPS 未算的情况）"""
    async with async_session_factory() as session:
        try:
            await calculate_and_save_rps(session)
            await session.commit()
        except Exception as e:
            logger.error(f'RPS 计算失败: {e}')
            await session.rollback()
```

**Step 2: Wire into main.py startup event**

In `backend/app/main.py`, modify the startup event:

```python
@app.on_event("startup")
async def startup_event():
    app_logger.info(f"服务启动: {settings.server_host}:{settings.server_port}")
    app_logger.info(f"数据库: {settings.database_url}")

    # 启动异步流水线（不阻塞服务）
    import asyncio
    from app.tasks.startup_pipeline import startup_pipeline
    asyncio.create_task(startup_pipeline())
```

**Verify:**
- App starts without blocking
- Logs show pipeline status
- If before 19:00, log says "将在 N 分钟后执行"

**Commit:** `feat: add startup pipeline with trading day check and 19:00 scheduling`

---

### Task 4: Refactor strong-stocks API to read from rps_daily table

**Files:**
- Modify: `backend/app/api/v1/rps.py` — replace real-time calculation with table query

**Step 1: Rewrite `get_strong_stocks` endpoint**

Replace the entire function body. The new version:
1. Queries `rps_daily` for the latest date
2. Loads all rows for that date
3. Filters by thresholds in Python
4. Joins with `stock_list` and `stock_sector` for name/sector

```python
@router.get("/strong-stocks", response_model=StrongStocksResponse)
async def get_strong_stocks(
    rps250_threshold: float = Query(90, ge=0, le=100),
    rps120_threshold: float = Query(90, ge=0, le=100),
    rps50_threshold: float = Query(0, ge=0, le=100),
    rps20_threshold: float = Query(0, ge=0, le=100),
    rps10_threshold: float = Query(0, ge=0, le=100),
    date: Optional[str] = Query(None, pattern=r"^\d{8}$"),
    session: AsyncSession = Depends(get_db_session),
):
    """
    获取强势股列表（多周期组合筛选）

    各周期阈值均需同时满足（AND 关系）。阈值为 0 表示该周期不参与筛选。

    - **rps250_threshold**: RPS250 阈值，默认 90
    - **rps120_threshold**: RPS120 阈值，默认 90
    - **rps50_threshold**: RPS50 阈值，默认 0（不筛选）
    - **rps20_threshold**: RPS20 阈值，默认 0（不筛选）
    - **rps10_threshold**: RPS10 阈值，默认 0（不筛选）
    - **date**: 截止日期，格式 YYYYMMDD，默认最新计算日期

    示例: `/rps/strong-stocks?rps250_threshold=90&rps120_threshold=90&rps50_threshold=80`
    """
    from app.core.models import RpsDaily as RpsDailyModel

    # Determine target date
    if date:
        target_date = date_type(
            int(date[:4]), int(date[4:6]), int(date[6:8])
        )
    else:
        # Get latest date from rps_daily
        result = await session.execute(
            select(func.max(RpsDailyModel.trade_date))
        )
        target_date = result.scalar()

    if not target_date:
        raise HTTPException(status_code=404, detail="无 RPS 数据，请先同步并计算")

    # Load all RPS rows for target date
    result = await session.execute(
        select(RpsDailyModel).where(RpsDailyModel.trade_date == target_date)
    )
    rps_rows = result.scalars().all()

    if not rps_rows:
        raise HTTPException(status_code=404, detail=f"{target_date} 无 RPS 数据")

    # Build thresholds dict (0 = skip)
    thresholds = {}
    if rps250_threshold > 0:
        thresholds["rps250"] = rps250_threshold
    if rps120_threshold > 0:
        thresholds["rps120"] = rps120_threshold
    if rps50_threshold > 0:
        thresholds["rps50"] = rps50_threshold
    if rps20_threshold > 0:
        thresholds["rps20"] = rps20_threshold
    if rps10_threshold > 0:
        thresholds["rps10"] = rps10_threshold

    # Filter strong stocks
    strong_codes = []
    for row in rps_rows:
        passed = True
        for field, threshold in thresholds.items():
            val = getattr(row, field, None)
            if val is None or val < threshold:
                passed = False
                break
        if passed:
            strong_codes.append(row.code)

    # Get stock info
    stocks_result = await session.execute(
        select(StockListModel).where(StockListModel.code.in_(strong_codes))
    )
    stock_rows = {row.code: row for row in stocks_result.scalars().all()}

    # Get sector info
    sector_result = await session.execute(
        select(StockSectorModel.code, SectorListModel.sector_name)
        .join(SectorListModel, StockSectorModel.sector_code == SectorListModel.sector_code)
        .where(StockSectorModel.code.in_(strong_codes))
    )
    sector_map = {}
    for row in sector_result.all():
        if row.code not in sector_map:
            sector_map[row.code] = row.sector_name

    # Build response
    # Map code to rps row for quick lookup
    rps_map = {row.code: row for row in rps_rows}

    results = []
    for code in strong_codes:
        stock = stock_rows.get(code)
        rps = rps_map[code]
        results.append(
            RPSResult(
                code=code,
                name=stock.name if stock else "",
                sector_name=sector_map.get(code, ""),
                rps10=rps.rps10,
                rps20=rps.rps20,
                rps50=rps.rps50,
                rps120=rps.rps120,
                rps250=rps.rps250,
            )
        )

    date_str = target_date.strftime('%Y%m%d') if hasattr(target_date, 'strftime') else str(target_date)
    return StrongStocksResponse(date=date_str, count=len(results), stocks=results)
```

Also add `from datetime import date as date_type` and `from sqlalchemy import select, func` to imports if not already present. Remove the `import pandas as pd` and `from app.core.database import engine` imports that are no longer needed.

**Verify:** `GET /api/v1/rps/strong-stocks` returns results instantly from table (if rps_daily has data). Returns 404 with helpful message if no data.

**Commit:** `refactor: strong-stocks API reads from rps_daily table instead of real-time calculation`

---

### Task 5: Add RPS history and status APIs

**Files:**
- Modify: `backend/app/api/v1/rps.py` — add two new endpoints
- Modify: `backend/app/models/rps.py` — add Pydantic response models

**Step 1: Add Pydantic models for new endpoints**

In `backend/app/models/rps.py`, add:

```python
class RPSHistoryPoint(BaseModel):
    """单个 RPS 历史数据点"""
    trade_date: str
    rps10: Optional[float] = None
    rps20: Optional[float] = None
    rps50: Optional[float] = None
    rps120: Optional[float] = None
    rps250: Optional[float] = None


class RPSHistoryResponse(BaseModel):
    """RPS 历史查询响应"""
    code: str
    count: int
    history: List[RPSHistoryPoint]


class RPSStatusResponse(BaseModel):
    """RPS 计算状态"""
    latest_rps_date: Optional[str] = None
    latest_quotes_date: Optional[str] = None
    total_rps_records: int = 0
    need_recalculate: bool = False
```

**Step 2: Add endpoints in rps.py**

```python
@router.get("/stock/{code}/history", response_model=RPSHistoryResponse)
async def get_stock_rps_history(
    code: str,
    session: AsyncSession = Depends(get_db_session),
):
    """获取单只股票的历史 RPS 数据（用于画线）"""
    from app.core.models import RpsDaily as RpsDailyModel

    result = await session.execute(
        select(RpsDailyModel)
        .where(RpsDailyModel.code == code)
        .order_by(RpsDailyModel.trade_date)
    )
    rows = result.scalars().all()

    history = [
        RPSHistoryPoint(
            trade_date=row.trade_date.strftime('%Y%m%d'),
            rps10=row.rps10,
            rps20=row.rps20,
            rps50=row.rps50,
            rps120=row.rps120,
            rps250=row.rps250,
        )
        for row in rows
    ]

    return RPSHistoryResponse(code=code, count=len(history), history=history)


@router.get("/status", response_model=RPSStatusResponse)
async def get_rps_status(
    session: AsyncSession = Depends(get_db_session),
):
    """获取 RPS 计算状态"""
    from app.core.models import RpsDaily as RpsDailyModel

    rps_max = await session.execute(select(func.max(RpsDailyModel.trade_date)))
    rps_latest = rps_max.scalar()

    quotes_max = await session.execute(select(func.max(DailyQuoteModel.trade_date)))
    quotes_latest = quotes_max.scalar()

    total = await session.execute(select(func.count()).select_from(RpsDailyModel))
    total_records = total.scalar() or 0

    need_recalculate = (
        quotes_latest is not None
        and (rps_latest is None or rps_latest < quotes_latest)
    )

    return RPSStatusResponse(
        latest_rps_date=rps_latest.strftime('%Y%m%d') if rps_latest else None,
        latest_quotes_date=quotes_latest.strftime('%Y%m%d') if quotes_latest else None,
        total_rps_records=total_records,
        need_recalculate=need_recalculate,
    )
```

Update imports in `rps.py` to include the new models:
```python
from app.models.rps import RPSResult, StrongStocksResponse, RPSRequest, RPSHistoryResponse, RPSHistoryPoint, RPSStatusResponse
```

**Verify:**
- `GET /api/v1/rps/status` returns JSON with dates and need_recalculate flag
- `GET /api/v1/rps/stock/sh.600000/history` returns historical RPS array

**Commit:** `feat: add RPS history and status query APIs`

---

### Task 6: Update `__init__.py` exports

**Files:**
- Modify: `backend/app/core/__init__.py` — export `calculate_and_save_rps`
- Modify: `backend/app/models/rps.py` — ensure new models exported (already in file)

**Step 1: Update core/__init__.py**

Add `calculate_and_save_rps` to the rps imports:

```python
from app.core.rps import (
    calculate_rps,
    multi_period_rps,
    filter_strong_stocks,
    get_rps_for_stock,
    calculate_and_save_rps,
)
```

**Verify:** `python -c "from app.core import calculate_and_save_rps"` succeeds.

**Commit:** `chore: export calculate_and_save_rps from core package`

---

### Task 7: Manual trigger auto-calculates RPS after sync

**Files:**
- Modify: `backend/app/api/v1/sync.py` — after daily-quotes sync completes, trigger RPS calculation

**Step 1: In the `trigger_sync_daily_quotes` endpoint, add RPS calculation after sync**

After the `background_tasks.add_task(sync_manager.run_sync_daily_quotes, ...)` call, add a second background task:

```python
@router.post("/daily-quotes", response_model=TaskResponse)
async def trigger_sync_daily_quotes(
    background_tasks: BackgroundTasks,
    request: SyncTaskRequest,
):
    """触发日线数据同步"""
    sd = request.start_date.replace('-', '') if request.start_date else None
    ed = request.end_date.replace('-', '') if request.end_date else None
    task_id = sync_manager.create_task(
        "daily_quotes",
        start_date=sd,
        end_date=ed,
        force=request.force,
        max_workers=request.max_workers or 5,
    )
    background_tasks.add_task(
        sync_manager.run_sync_daily_quotes,
        task_id,
        sd,
        ed,
        request.force,
        request.max_workers or 5,
    )
    # After sync completes, auto-calculate RPS
    background_tasks.add_task(_auto_calculate_rps)
    return TaskResponse(task_id=task_id, status=TaskStatus.PENDING)


async def _auto_calculate_rps():
    """手动同步后自动计算 RPS"""
    from app.core.database import async_session_factory
    from app.core.rps import calculate_and_save_rps
    from app.utils.logging import sync_logger as logger

    logger.info('手动同步完成，开始自动计算 RPS')
    async with async_session_factory() as session:
        try:
            await calculate_and_save_rps(session)
            await session.commit()
            logger.info('自动 RPS 计算完成')
        except Exception as e:
            logger.error(f'自动 RPS 计算失败: {e}')
            await session.rollback()
```

**Verify:** POST `/api/v1/sync/daily-quotes` → sync completes → check rps_daily table has new data.

**Commit:** `feat: auto-trigger RPS calculation after manual daily-quotes sync`

---

### Task 8: End-to-end verification

**No new files. Manual testing.**

**Step 1: Restart the app and observe logs**

```bash
cd backend && source venv/bin/activate
uvicorn app.main:app --reload --port 8000
```

Expected log sequence:
1. "服务启动"
2. "启动流水线: 检查数据状态..."
3. Either "已是最新" or pipeline execution logs

**Step 2: Test API endpoints**

```bash
# Status check
curl http://localhost:8000/api/v1/rps/status

# Strong stocks (should be fast, <100ms)
curl http://localhost:8000/api/v1/rps/strong-stocks

# Single stock history
curl http://localhost:8000/api/v1/rps/stock/sh.600000/history

# Manual sync + auto RPS
curl -X POST http://localhost:8000/api/v1/sync/daily-quotes \
  -H "Content-Type: application/json" \
  -d '{"force": false}'
```

**Step 3: Verify idempotency**

Restart app again → logs should show "已是最新" and skip calculation.

**Verify:** All endpoints return valid JSON. No errors in logs. Second restart skips pipeline.

**Commit:** (no commit needed, verification only)
