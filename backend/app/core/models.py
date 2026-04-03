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


class RsiDaily(Base):
    __tablename__ = "rsi_daily"
    __table_args__ = (
        UniqueConstraint("code", "trade_date", name="uq_rsi_daily_code_date"),
        Index("idx_rsi_daily_date", "trade_date"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(10))
    trade_date: Mapped[date] = mapped_column(Date)
    rsi6: Mapped[float | None] = mapped_column(Numeric(6, 2))
    rsi14: Mapped[float | None] = mapped_column(Numeric(6, 2))


class MaDaily(Base):
    __tablename__ = "ma_daily"
    __table_args__ = (
        UniqueConstraint("code", "trade_date", name="uq_ma_daily_code_date"),
        Index("idx_ma_daily_date", "trade_date"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(10))
    trade_date: Mapped[date] = mapped_column(Date)
    ma5: Mapped[float | None] = mapped_column(Numeric(10, 3))
    ma10: Mapped[float | None] = mapped_column(Numeric(10, 3))
    ma20: Mapped[float | None] = mapped_column(Numeric(10, 3))
    ma30: Mapped[float | None] = mapped_column(Numeric(10, 3))
    ma50: Mapped[float | None] = mapped_column(Numeric(10, 3))
    ma120: Mapped[float | None] = mapped_column(Numeric(10, 3))
    ma250: Mapped[float | None] = mapped_column(Numeric(10, 3))
