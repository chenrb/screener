"""
backend/app/api/v1/sync.py - 同步任务API
"""
from fastapi import APIRouter, BackgroundTasks, Query
from datetime import datetime

from app.core.database import get_db
from app.core.baostock import login, logout, sync_stock_list, incremental_update, sync_sector_data
from app.models.sync import SyncTaskRequest, TaskResponse, TaskStatus, SyncStatusResponse

router = APIRouter()


@router.post("/stock-list", response_model=TaskResponse)
async def trigger_sync_stock_list(
    background_tasks: BackgroundTasks,
    force: bool = Query(False)
):
    """触发股票列表同步"""
    task_id = f"stock_list_{datetime.now().strftime('%Y%m%d%H%M%S')}"

    def run_sync():
        try:
            login()
            sync_stock_list(force=force)
            logout()
        except Exception as e:
            print(f"同步失败: {e}")

    background_tasks.add_task(run_sync)

    return TaskResponse(task_id=task_id, status=TaskStatus.PENDING)


@router.post("/daily-quotes", response_model=TaskResponse)
async def trigger_sync_daily_quotes(
    background_tasks: BackgroundTasks,
    request: SyncTaskRequest
):
    """触发日线数据同步"""
    task_id = f"daily_quotes_{datetime.now().strftime('%Y%m%d%H%M%S')}"

    def run_sync():
        try:
            login()
            incremental_update(
                end_date=request.end_date,
                force_full=request.force,
                max_workers=request.max_workers or 5
            )
            logout()
        except Exception as e:
            print(f"同步失败: {e}")

    background_tasks.add_task(run_sync)

    return TaskResponse(task_id=task_id, status=TaskStatus.PENDING)


@router.post("/sectors", response_model=TaskResponse)
async def trigger_sync_sectors(background_tasks: BackgroundTasks):
    """触发板块数据同步"""
    task_id = f"sectors_{datetime.now().strftime('%Y%m%d%H%M%S')}"

    def run_sync():
        try:
            login()
            sync_sector_data()
            logout()
        except Exception as e:
            print(f"同步失败: {e}")

    background_tasks.add_task(run_sync)

    return TaskResponse(task_id=task_id, status=TaskStatus.PENDING)


@router.get("/status", response_model=SyncStatusResponse)
async def get_sync_status():
    """获取同步状态"""
    db = get_db()
    stats = db.get_stats()

    return SyncStatusResponse(
        stocks_count=stats['stocks_count'],
        quotes_count=stats['quotes_count'],
        latest_trade_date=stats['latest_trade_date'],
        last_sync_date=stats['latest_trade_date']
    )


@router.get("/status/{task_id}")
async def get_task_status(task_id: str):
    """获取任务详情（简化版，实际需要任务管理器）"""
    return {
        "task_id": task_id,
        "status": "completed",
        "message": "任务已完成（简化响应）"
    }


@router.get("/history")
async def get_sync_history():
    """获取同步历史"""
    # TODO: 实现同步历史记录
    return {
        "history": [],
        "message": "功能开发中"
    }
