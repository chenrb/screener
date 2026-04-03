"""
backend/app/api/v1/router.py - API路由聚合
"""
from fastapi import APIRouter

from app.api.v1 import stocks, rps, rsi, sync, sectors, stats, pullback

api_router = APIRouter()

api_router.include_router(stocks.router, prefix="/stocks", tags=["股票数据"])
api_router.include_router(rps.router, prefix="/rps", tags=["RPS策略"])
api_router.include_router(rsi.router, prefix="/rsi", tags=["RSI信号"])
api_router.include_router(sync.router, prefix="/sync", tags=["同步任务"])
api_router.include_router(sectors.router, prefix="/sectors", tags=["板块数据"])
api_router.include_router(stats.router, prefix="/stats", tags=["统计信息"])
api_router.include_router(pullback.router, prefix="/pullback", tags=["强势回调"])
