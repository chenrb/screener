"""
backend/app/api/v1/sync.py - 同步任务API
"""
from fastapi import APIRouter, BackgroundTasks, Query, WebSocket, WebSocketDisconnect, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from datetime import datetime

from app.core.database import get_db_session
from app.core.models import (
    StockList as StockListModel,
    DailyQuote as DailyQuoteModel,
)
from app.tasks.sync_manager import sync_manager
from app.models.sync import SyncTaskRequest, SingleStockSyncRequest, TaskResponse, TaskStatus, SyncStatusResponse

router = APIRouter()


@router.post("/stock-list", response_model=TaskResponse)
async def trigger_sync_stock_list(
    background_tasks: BackgroundTasks,
    force: bool = Query(False),
):
    """触发股票列表同步"""
    task_id = sync_manager.create_task("stock_list", force=force)
    background_tasks.add_task(sync_manager.run_sync_stock_list, task_id, force)
    return TaskResponse(task_id=task_id, status=TaskStatus.PENDING)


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


@router.post("/daily-quotes/{code}")
async def sync_single_stock_quotes(
    code: str,
    request: SingleStockSyncRequest,
    session: AsyncSession = Depends(get_db_session),
):
    """同步单只股票日线数据"""
    from app.core.baostock import login, logout, sync_single_stock
    from fastapi import HTTPException

    # Validate stock exists
    stock = await session.get(StockListModel, code)
    if stock is None:
        raise HTTPException(status_code=404, detail=f"股票 {code} 不存在")

    login()
    try:
        sd = request.start_date.replace('-', '') if request.start_date else None
        ed = request.end_date.replace('-', '') if request.end_date else None
        result = await sync_single_stock(session, code, sd, ed)
        await session.commit()
        return result
    except Exception as e:
        await session.rollback()
        raise e
    finally:
        logout()


@router.post("/sectors", response_model=TaskResponse)
async def trigger_sync_sectors(background_tasks: BackgroundTasks):
    """触发板块数据同步"""
    task_id = sync_manager.create_task("sectors")
    background_tasks.add_task(sync_manager.run_sync_sectors, task_id)
    return TaskResponse(task_id=task_id, status=TaskStatus.PENDING)


@router.get("/status", response_model=SyncStatusResponse)
async def get_sync_status(session: AsyncSession = Depends(get_db_session)):
    """获取同步状态"""
    stocks_count = (
        await session.execute(select(func.count()).select_from(StockListModel))
    ).scalar() or 0

    quotes_count = (
        await session.execute(select(func.count()).select_from(DailyQuoteModel))
    ).scalar() or 0

    latest_trade_date_result = await session.execute(
        select(func.max(DailyQuoteModel.trade_date))
    )
    latest_trade_date = latest_trade_date_result.scalar()
    latest_date_str = latest_trade_date.strftime("%Y%m%d") if latest_trade_date else None

    return SyncStatusResponse(
        stocks_count=stocks_count,
        quotes_count=quotes_count,
        latest_trade_date=latest_date_str,
        last_sync_date=latest_date_str,
    )


@router.get("/status/{task_id}")
async def get_task_status(task_id: str):
    """获取任务详情"""
    task = sync_manager.get_task(task_id)
    if task is None:
        return {"task_id": task_id, "status": "not_found", "message": "任务不存在"}

    return {
        "task_id": task.task_id,
        "task_type": task.task_type,
        "status": task.status.value,
        "progress": task.progress,
        "message": task.message,
        "error": task.error,
        "created_at": task.created_at.isoformat() if task.created_at else None,
        "completed_at": task.completed_at.isoformat() if task.completed_at else None,
    }


@router.get("/history")
async def get_sync_history():
    """获取同步历史"""
    tasks = sync_manager.get_all_tasks()
    return {
        "history": [
            {
                "task_id": t.task_id,
                "task_type": t.task_type,
                "status": t.status.value,
                "progress": t.progress,
                "message": t.message,
                "created_at": t.created_at.isoformat() if t.created_at else None,
            }
            for t in tasks
        ],
        "total": len(tasks),
    }


@router.post("/cancel/{task_id}")
async def cancel_task(task_id: str):
    """取消任务"""
    success = sync_manager.cancel_task(task_id)
    if success:
        return {"task_id": task_id, "message": "取消请求已发送"}
    return {"task_id": task_id, "message": "任务不存在"}


# WebSocket 端点在 router.py 中单独定义
# 这里提供 WebSocket 处理函数
async def websocket_progress(websocket: WebSocket):
    """WebSocket 进度推送"""
    await sync_manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_json()
            if data.get("action") == "cancel":
                task_id = data.get("task_id")
                if task_id:
                    sync_manager.cancel_task(task_id)
            elif data.get("action") == "ping":
                await websocket.send_json({"action": "pong"})
    except WebSocketDisconnect:
        sync_manager.disconnect(websocket)
