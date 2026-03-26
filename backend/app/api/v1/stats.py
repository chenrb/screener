"""
backend/app/api/v1/stats.py - 统计信息API
"""
from fastapi import APIRouter

from app.core.database import get_db

router = APIRouter()


@router.get("/overview")
async def get_stats_overview():
    """获取数据库统计概览"""
    db = get_db()
    stats = db.get_stats()

    return {
        "quotes_count": stats['quotes_count'],
        "stocks_count": stats['stocks_count'],
        "sectors_count": stats['sectors_count'],
        "latest_trade_date": stats['latest_trade_date']
    }


@router.get("/industry-distribution")
async def get_industry_distribution():
    """获取行业分布"""
    db = get_db()
    distribution = db.get_industry_distribution()

    return {
        "distribution": distribution,
        "total_industries": len(distribution)
    }
