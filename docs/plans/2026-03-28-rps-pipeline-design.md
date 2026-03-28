# RPS 数据同步与计算流水线设计

## 背景

- 本地运行，开机时间不确定，不适合传统定时任务
- 已有 2025-12-01 至 2026-03-27 的日线数据，未计算 RPS
- RPS 目前实时计算，每次请求全量重算，响应慢且无法查询历史

## 方案：启动时异步流水线

启动时后台跑一条流水线，不阻塞 API 服务。无需引入额外依赖（无 APScheduler/Celery）。

### 执行时机规则

baostock 数据每日 17:30 后更新，因此流水线安排在 **当天 19:00 之后** 执行：

1. **判断是否交易日**：查询数据库 `daily_quotes` 最新日期，若已等于或晚于今天则跳过（今天非交易日或已执行）
2. **判断当前时间**：
   - 当前 >= 19:00 → 立即执行流水线
   - 当前 < 19:00 → 用 `asyncio.create_task(delay_until_19pm())` 延迟到 19:00 执行
3. **非交易日**：不执行同步和计算，但启动时仍检查是否欠算历史数据（rps_daily 落后于 daily_quotes）

## 1. 新增数据库表

```sql
CREATE TABLE rps_daily (
    code        VARCHAR(10)   NOT NULL,
    trade_date  DATE          NOT NULL,
    rps10       DECIMAL(6,2),
    rps20       DECIMAL(6,2),
    rps50       DECIMAL(6,2),
    rps120      DECIMAL(6,2),
    rps250      DECIMAL(6,2),
    PRIMARY KEY (code, trade_date),
    INDEX idx_rps_daily_date (trade_date)
);
```

- 主键 (code, trade_date) 保证幂等，MySQL ON DUPLICATE KEY UPDATE
- 每天 ~5000 行，一年约 120 万行

## 2. 启动流水线

```
FastAPI startup
  │
  └─ asyncio.create_task(startup_pipeline())
        │
        ▼
  检查：daily_quotes 最新日期是否已是今天？
        │
        ├─ 是 → 说明今天已执行或非交易日，跳过同步，仅检查是否欠算 RPS
        │
        └─ 否 → 检查当前时间
              │
              ├─ >= 19:00 → 立即执行同步流水线
              │
              └─ < 19:00 → asyncio.sleep 到 19:00 后执行
                    │
                    ▼
  Step 1: sync_stock_list()          # 增量同步股票列表（幂等）
        ▼
  Step 2: incremental_update()       # 补全日线数据，start_date=20251201
        │                            # stock_sync_status 控制幂等，已同步的跳过
        ▼
  Step 3: sync_sector_data()         # 同步板块数据（幂等）
        ▼
  Step 4: calculate_and_save_rps()   # 计算全量 RPS 写入 rps_daily
        │                            # 检查最新日期，已算过则跳过
        ▼
  Done: 日志记录完成
```

关键点：
- **交易日判断**：查 daily_quotes 最新日期，若等于今天则跳过（已同步或非交易日）
- **19:00 时间窗口**：baostock 数据 17:30 更新，留 1.5 小时余量到 19:00
- 每步 try/catch，某步失败不阻塞后续步骤
- Step 4 启动前检查 rps_daily 最新日期是否等于 daily_quotes 最新日期，相等则跳过
- asyncio.create_task() 不阻塞服务启动
- 即使跳过同步，仍检查是否欠算历史 RPS

## 3. RPS 计算与持久化

```
calculate_and_save_rps():
    1. 查 rps_daily.MAX(trade_date) 作为已算截止日
    2. 查 daily_quotes 全量 close，pivot 为宽表
    3. 对每个周期调用 calculate_rps()
    4. 按天分组，批量 INSERT ... ON DUPLICATE KEY UPDATE（每批 ~5000 行）
```

幂等保证：同一天的 RPS 值重复计算结果一致，ON DUPLICATE KEY UPDATE 覆盖写入。

## 4. API 调整

| 接口 | 变更 | 说明 |
|------|------|------|
| GET /rps/strong-stocks | 改为查表 | 查 rps_daily 最新日期 + 阈值筛选，毫秒级响应 |
| GET /rps/stock/{code}/history | 新增 | 查某只股票历史 RPS 序列，用于画线 |
| GET /rps/status | 新增 | 返回 RPS 计算状态（最新日期、覆盖股票数、是否需要重算） |
| POST /sync/* | 不变 | 手动触发同步，同步完成后自动触发 RPS 计算 |

strong-stocks 改造：从实时全量计算改为单表查询 + Python 阈值筛选 + 关联名称/板块。

## 5. 新增依赖

无。纯 Python + asyncio + 已有 SQLAlchemy。

## 6. Alembic 迁移

新增一个 migration 创建 rps_daily 表。
