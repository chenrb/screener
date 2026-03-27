"""
backend/app/tasks/sync_manager.py - 异步任务管理器
负责：任务创建、状态跟踪、WebSocket进度推送
"""
import asyncio
from datetime import datetime
from typing import Dict, List, Optional, Callable
from dataclasses import dataclass, field
from fastapi import WebSocket

from app.models.sync import TaskStatus
from app.core.database import async_session_factory


@dataclass
class TaskDetail:
    """任务详情"""
    task_id: str
    task_type: str
    status: TaskStatus = TaskStatus.PENDING
    progress: int = 0
    message: str = ""
    error: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None
    params: Dict = field(default_factory=dict)


class SyncTaskManager:
    """同步任务管理器"""

    def __init__(self):
        self.tasks: Dict[str, TaskDetail] = {}
        self.active_connections: List[WebSocket] = []
        self._cancel_flags: Dict[str, bool] = {}

    # ==================== WebSocket 管理 ====================

    async def connect(self, websocket: WebSocket):
        """接受WebSocket连接"""
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        """断开WebSocket连接"""
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast_progress(self, message: dict):
        """广播进度消息到所有连接的客户端"""
        for connection in self.active_connections[:]:  # 使用切片避免迭代时修改
            try:
                await connection.send_json(message)
            except Exception:
                # 连接已断开，移除它
                self.active_connections.remove(connection)

    # ==================== 任务管理 ====================

    def create_task(self, task_type: str, **kwargs) -> str:
        """创建新任务"""
        task_id = f"{task_type}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
        self.tasks[task_id] = TaskDetail(
            task_id=task_id,
            task_type=task_type,
            params=kwargs
        )
        self._cancel_flags[task_id] = False
        return task_id

    def get_task(self, task_id: str) -> Optional[TaskDetail]:
        """获取任务详情"""
        return self.tasks.get(task_id)

    def get_all_tasks(self) -> List[TaskDetail]:
        """获取所有任务"""
        return list(self.tasks.values())

    def cancel_task(self, task_id: str) -> bool:
        """标记任务为取消"""
        if task_id in self.tasks:
            self._cancel_flags[task_id] = True
            return True
        return False

    def is_cancelled(self, task_id: str) -> bool:
        """检查任务是否被取消"""
        return self._cancel_flags.get(task_id, False)

    # ==================== 进度更新 ====================

    async def update_progress(
        self,
        task_id: str,
        progress: int,
        message: str,
        **extra
    ):
        """更新任务进度并广播"""
        task = self.tasks.get(task_id)
        if task:
            task.progress = progress
            task.message = message

            await self.broadcast_progress({
                "task_id": task_id,
                "task_type": task.task_type,
                "status": task.status.value,
                "progress": progress,
                "message": message,
                "timestamp": datetime.now().isoformat(),
                **extra
            })

    async def set_task_running(self, task_id: str):
        """设置任务为运行中"""
        task = self.tasks.get(task_id)
        if task:
            task.status = TaskStatus.RUNNING
            await self.update_progress(task_id, 0, "任务开始执行")

    async def set_task_completed(self, task_id: str, message: str = "任务完成"):
        """设置任务为已完成"""
        task = self.tasks.get(task_id)
        if task:
            task.status = TaskStatus.COMPLETED
            task.completed_at = datetime.now()
            await self.update_progress(task_id, 100, message)

    async def set_task_failed(self, task_id: str, error: str):
        """设置任务为失败"""
        task = self.tasks.get(task_id)
        if task:
            task.status = TaskStatus.FAILED
            task.error = error
            task.completed_at = datetime.now()
            await self.update_progress(task_id, task.progress, f"任务失败: {error}")

    # ==================== 同步任务执行 ====================

    async def run_sync_stock_list(self, task_id: str, force: bool = False):
        """执行股票列表同步"""
        try:
            await self.set_task_running(task_id)
            await self.update_progress(task_id, 10, "正在登录 baostock...")

            if self.is_cancelled(task_id):
                await self.set_task_failed(task_id, "任务已取消")
                return

            from app.core.baostock import login, logout, sync_stock_list

            login()
            await self.update_progress(task_id, 30, "正在获取股票列表...")

            if self.is_cancelled(task_id):
                logout()
                await self.set_task_failed(task_id, "任务已取消")
                return

            async with async_session_factory() as session:
                df = await sync_stock_list(session, force=force, progress_callback=lambda c, t: None)
                await session.commit()
            await self.update_progress(task_id, 90, f"已获取 {len(df)} 只股票")

            logout()
            await self.set_task_completed(task_id, f"同步完成，共 {len(df)} 只股票")

        except Exception as e:
            await self.set_task_failed(task_id, str(e))

    async def run_sync_daily_quotes(
        self,
        task_id: str,
        start_date: str = None,
        end_date: str = None,
        force: bool = False,
        max_workers: int = 5
    ):
        """执行日线数据同步"""
        try:
            await self.set_task_running(task_id)
            await self.update_progress(task_id, 5, "正在登录 baostock...")

            if self.is_cancelled(task_id):
                await self.set_task_failed(task_id, "任务已取消")
                return

            from app.core.baostock import login, logout, incremental_update
            from app.config import settings

            login()

            async def progress_callback(completed: int, total: int):
                progress = int(5 + (completed / total) * 90)
                message = f"正在同步 {completed}/{total} 只股票..."
                await self.update_progress(task_id, progress, message, completed=completed, total=total)

                if self.is_cancelled(task_id):
                    raise asyncio.CancelledError("任务已取消")

            await self.update_progress(task_id, 10, "开始增量更新...")

            async with async_session_factory() as session:
                await incremental_update(
                    session,
                    end_date=end_date,
                    force_full=force,
                    start_date_default=start_date or settings.start_date_default,
                    max_workers=max_workers,
                    progress_callback=progress_callback,
                )
                await session.commit()

            logout()
            await self.set_task_completed(task_id, "日线数据同步完成")

        except asyncio.CancelledError:
            logout()
            await self.set_task_failed(task_id, "任务已取消")
        except Exception as e:
            await self.set_task_failed(task_id, str(e))

    async def run_sync_sectors(self, task_id: str):
        """执行板块数据同步"""
        try:
            await self.set_task_running(task_id)
            await self.update_progress(task_id, 10, "正在登录 baostock...")

            if self.is_cancelled(task_id):
                await self.set_task_failed(task_id, "任务已取消")
                return

            from app.core.baostock import login, logout, sync_sector_data

            login()

            async def sector_progress_callback(current: int, total: int, message: str):
                progress = int(10 + (current / total) * 80)
                await self.update_progress(task_id, progress, message)

            async with async_session_factory() as session:
                await sync_sector_data(session, progress_callback=sector_progress_callback)
                await session.commit()

            logout()
            await self.set_task_completed(task_id, "板块数据同步完成")

        except Exception as e:
            await self.set_task_failed(task_id, str(e))


# 全局任务管理器实例
sync_manager = SyncTaskManager()
