# MySQL + SQLAlchemy 2.0 Async ORM 重构设计

## 背景

将数据存储从 SQLite + 原生 SQL 迁移到 MySQL + SQLAlchemy 2.0 async ORM。

- MySQL 地址: `localhost:3306`，数据库 `stock_data`，账号 `root/qwer1q2w3e4r5t`
- ORM: SQLAlchemy 2.0 async，驱动 `aiomysql`
- 迁移管理: Alembic

## 表结构设计

### stock_list — 股票主表

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| code | VARCHAR(10) | PK | 股票代码 |
| name | VARCHAR(20) | | 股票名称 |
| industry | VARCHAR(20) | | 行业 |
| industry_classification | VARCHAR(20) | | 证监会行业分类 |
| updated_at | DATETIME | | 最后更新时间 |

### daily_quotes — 日线行情表

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | BIGINT | AUTO_INCREMENT PK | 自增主键 |
| code | VARCHAR(10) | INDEX | 股票代码 |
| trade_date | DATE | INDEX | 交易日期 |
| open | DECIMAL(10,3) | | 开盘价 |
| high | DECIMAL(10,3) | | 最高价 |
| low | DECIMAL(10,3) | | 最低价 |
| close | DECIMAL(10,3) | | 收盘价 |
| volume | BIGINT | | 成交量 |
| amount | DECIMAL(18,3) | | 成交额 |
| pct_chg | DECIMAL(8,3) | | 涨跌幅 |
| turn | DECIMAL(8,4) | | 换手率 |
| pe_ttm | DECIMAL(12,3) | | 滚动市盈率 |
| pb_mrq | DECIMAL(12,3) | | 市净率 |
| ps_ttm | DECIMAL(12,3) | | 滚动市销率 |
| pcf_ncf_ttm | DECIMAL(12,3) | | 滚动现金流比率 |
| UNIQUE(code, trade_date) | | | 联合唯一约束 |

### stock_sync_status — 同步状态表

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| code | VARCHAR(10) | PK | 股票代码 |
| last_sync_date | DATE | | 最后同步日期 |

### sector_list — 板块表

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| sector_code | VARCHAR(20) | PK | 板块代码 |
| sector_name | VARCHAR(30) | | 板块名称 |
| sector_type | VARCHAR(20) | | 板块类型 |

### stock_sector — 股票板块关联表

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | BIGINT | AUTO_INCREMENT PK | 自增主键 |
| code | VARCHAR(10) | INDEX | 股票代码 |
| sector_code | VARCHAR(20) | INDEX | 板块代码 |
| UNIQUE(code, sector_code) | | | 联合唯一约束 |

### 删除的表

- `meta_info` — 从未使用

## 模块变更

```
backend/app/
├── core/
│   ├── database.py     → 重写：async engine + session 管理
│   ├── models.py       → 新增：SQLAlchemy ORM 模型
│   ├── baostock.py     → 重构：DB 操作改用 ORM session
│   └── rps.py          → 不变
├── api/v1/             → 调整：注入 AsyncSession
├── tasks/
│   └── sync_manager.py → 调整：async DB session
└── config.py           → 调整：MySQL 连接配置
```

### config.py 变更

`database.path` → `database.url`:
```
mysql+aiomysql://root:qwer1q2w3e4r5t@localhost:3306/stock_data
```

### database.py 重写

- `create_async_engine` + `asyncio` 连接池
- `get_db_session()` FastAPI 依赖注入
- 删除所有 SQL 拼接代码
- 保留 `load_price_data` 返回 DataFrame 的能力（用 `pd.read_sql`）

### 新增 models.py

SQLAlchemy 2.0 声明式模型，对应上述 5 张表。

### baostock.py 重构

所有 `db.save_xxx()` / `db.get_xxx()` 调用改为通过 ORM session 操作：
- `insert_new_stocks` → `session.execute(insert(StockList).values(...).on_conflict_do_nothing())`
- `save_daily_data` → `session.execute(insert(DailyQuote).values(...).on_duplicate_key_update(...))`
- `load_price_data` → `pd.read_sql(query, engine.sync_engine)`

### Alembic 配置

- `alembic.ini` + `alembic/env.py` 配置 async 模式
- 初始迁移文件从空库创建所有表
- 后续修改流程：改 ORM 模型 → `alembic revision --autogenerate` → `alembic upgrade head`

## 不变的部分

- `rps.py` — 纯计算，不涉及数据库
- `models/` Pydantic 模型 — API 层数据结构不变
- `api/v1/` 路由签名 — 对外接口不变
- 前端代码 — 不受影响
