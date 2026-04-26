# A股选股工具 API 接口文档

基于 CANSLIM 策略的 A 股选股系统，提供行情数据同步、技术指标计算（RPS/RSI/MA）、强势回调筛选、财务数据查询等接口。

基础路径: `/api/`

---

## 目录

- [股票行情](#股票行情)
- [RPS 指标](#RPS-指标)
- [RSI 指标](#RSI-指标)
- [板块](#板块)
- [选股扫描](#选股扫描)
- [数据同步](#数据同步)
- [统计](#统计)
- [财务数据](#财务数据)

---

## 股票行情

### 股票列表

```
GET /api/stocks/
```

**参数:**

| 参数 | 位置 | 类型 | 必填 | 说明 |
|------|------|------|------|------|
| code | query | string | 否 | 按代码模糊筛选 |
| limit | query | integer | 否 | 返回条数（默认 100） |
| name | query | string | 否 | 按名称模糊筛选 |
| skip | query | integer | 否 | 跳过条数（默认 0） |

**响应** (`200`):

```json
{
  "stocks": [
    {
      "code": "sh.600519",
      "name": "贵州茅台"
    },
    {
      "code": "sz.000858",
      "name": "五粮液"
    }
  ],
  "total": 5484
}
```

| 字段 | 类型 | 可空 | 说明 |
|------|------|------|------|
| stocks | object[] |  |  |
| total | integer |  |  |

### 搜索股票

```
GET /api/stocks/search/
```

**参数:**

| 参数 | 位置 | 类型 | 必填 | 说明 |
|------|------|------|------|------|
| keyword | query | string | 否 | 按代码或名称搜索（最多 20 条） |

**响应** (`200`):

```json
{
  "stocks": [
    {
      "code": "sh.600519",
      "name": "贵州茅台"
    },
    {
      "code": "sz.000858",
      "name": "五粮液"
    }
  ]
}
```

| 字段 | 类型 | 可空 | 说明 |
|------|------|------|------|
| stocks | object[] |  |  |

### 股票详情

```
GET /api/stocks/{code}/
```

**参数:**

| 参数 | 位置 | 类型 | 必填 | 说明 |
|------|------|------|------|------|
| code | path | string | **是** |  |

**响应** (`200`):

```json
{
  "code": "sh.600519",
  "name": "贵州茅台"
}
```

| 字段 | 类型 | 可空 | 说明 |
|------|------|------|------|
| code | string |  |  |
| name | string | 可空 |  |

### 股票历史行情

```
GET /api/stocks/{code}/history/
```

**参数:**

| 参数 | 位置 | 类型 | 必填 | 说明 |
|------|------|------|------|------|
| code | path | string | **是** |  |
| end_date | query | string | **是** | 结束日期（YYYYMMDD 或 YYYY-MM-DD） |
| start_date | query | string | **是** | 起始日期（YYYYMMDD 或 YYYY-MM-DD） |

**响应** (`200`):

```json
{
  "code": "sh.600519",
  "history": [
    {
      "date": "20260401",
      "close": 1486.0
    },
    {
      "date": "20260402",
      "close": 1471.5
    }
  ]
}
```

| 字段 | 类型 | 可空 | 说明 |
|------|------|------|------|
| code | string |  |  |
| history | object[] |  |  |

---

## RPS 指标

### 个股 RPS 历史

```
GET /api/rps/stock/{code}/history/
```

**参数:**

| 参数 | 位置 | 类型 | 必填 | 说明 |
|------|------|------|------|------|
| code | path | string | **是** |  |
| limit | query | integer | 否 | 返回条数（默认 100） |

**响应** (`200`):

```json
{
  "code": "sh.600519",
  "history": [
    {
      "date": "20260424",
      "rps10": 95.2,
      "rps20": 88.1,
      "rps50": 92.3,
      "rps120": 85.7,
      "rps250": 78.9
    }
  ]
}
```

| 字段 | 类型 | 可空 | 说明 |
|------|------|------|------|
| code | string |  |  |
| history | object[] |  |  |

### RPS 强势股筛选

```
GET /api/rps/strong-stocks/
```

**参数:**

| 参数 | 位置 | 类型 | 必填 | 说明 |
|------|------|------|------|------|
| date | query | string | 否 | 目标日期（默认最新） |
| rps10 | query | number | 否 | RPS10 阈值（大于等于） |
| rps120 | query | number | 否 | RPS120 阈值（大于等于） |
| rps20 | query | number | 否 | RPS20 阈值（大于等于） |
| rps250 | query | number | 否 | RPS250 阈值（大于等于） |
| rps50 | query | number | 否 | RPS50 阈值（大于等于） |
| sector_code | query | string | 否 | 板块代码筛选 |

**响应** (`200`):

```json
{
  "date": "20260424",
  "count": 42,
  "stocks": [
    {
      "code": "sh.600519",
      "name": "贵州茅台",
      "sector_name": "白酒",
      "rps10": 95.2,
      "rps20": 88.1,
      "rps50": 92.3,
      "rps120": 85.7,
      "rps250": 78.9,
      "close": 1486.0,
      "pct_chg": 1.23
    }
  ]
}
```

| 字段 | 类型 | 可空 | 说明 |
|------|------|------|------|
| date | string |  |  |
| count | integer |  |  |
| stocks | object[] |  |  |

---

## RSI 指标

### RSI 信号扫描

```
GET /api/rsi/signals/
```

**参数:**

| 参数 | 位置 | 类型 | 必填 | 说明 |
|------|------|------|------|------|
| date | query | string | 否 | 目标日期（默认最新） |
| rsi_above_50 | query | boolean | 否 | 仅返回 RSI14 >= 50 |
| sector_code | query | string | 否 | 板块代码筛选 |
| signal_type | query | string | 否 | 信号类型（如 golden_cross） |

**响应** (`200`):

```json
{
  "date": "20260424",
  "count": 15,
  "signals": [
    {
      "code": "sh.600519",
      "name": "贵州茅台",
      "sector_name": "白酒",
      "rsi6": 55.2,
      "rsi14": 62.1,
      "signal": "golden_cross",
      "close": 1486.0,
      "pct_chg": 1.23
    }
  ]
}
```

| 字段 | 类型 | 可空 | 说明 |
|------|------|------|------|
| date | string |  |  |
| count | integer |  |  |
| signals | object[] |  |  |

### 个股 RSI 历史

```
GET /api/rsi/stock/{code}/history/
```

**参数:**

| 参数 | 位置 | 类型 | 必填 | 说明 |
|------|------|------|------|------|
| code | path | string | **是** |  |
| limit | query | integer | 否 | 返回条数（默认 100） |

**响应** (`200`):

```json
{
  "code": "sh.600519",
  "history": [
    {
      "date": "20260424",
      "rsi6": 55.2,
      "rsi14": 62.1
    }
  ]
}
```

| 字段 | 类型 | 可空 | 说明 |
|------|------|------|------|
| code | string |  |  |
| history | object[] |  |  |

---

## 板块

### 板块列表

```
GET /api/sectors/
```

**参数:**

| 参数 | 位置 | 类型 | 必填 | 说明 |
|------|------|------|------|------|
| sector_type | query | string | 否 | 板块类型筛选 |

**响应** (`200`):

```json
{
  "sectors": [
    {
      "sector_code": "BK0477",
      "sector_name": "白酒",
      "sector_type": "industry"
    }
  ]
}
```

| 字段 | 类型 | 可空 | 说明 |
|------|------|------|------|
| sectors | object[] |  |  |

### 板块成分股

```
GET /api/sectors/{sector_code}/stocks/
```

**参数:**

| 参数 | 位置 | 类型 | 必填 | 说明 |
|------|------|------|------|------|
| sector_code | path | string | **是** |  |

**响应** (`200`):

```json
{
  "sector_code": "BK0477",
  "count": 20,
  "stocks": [
    {
      "code": "sh.600519",
      "name": "贵州茅台"
    }
  ]
}
```

| 字段 | 类型 | 可空 | 说明 |
|------|------|------|------|
| sector_code | string |  |  |
| stocks | object[] |  |  |
| count | integer |  |  |

---

## 选股扫描

### 强势回调选股扫描

```
GET /api/pullback/scan/
```

多级筛选：RPS 高位 → RSI 回调区间 → 站上均线 → 量缩 → 板块过滤

**参数:**

| 参数 | 位置 | 类型 | 必填 | 说明 |
|------|------|------|------|------|
| date | query | string | 否 | 目标日期（默认最新） |
| ma_period | query | string | 否 | 均线字段（默认 ma10） |
| rps_period | query | integer | 否 | RPS 周期（默认 10） |
| rps_threshold | query | number | 否 | RPS 阈值（默认 85） |
| rsi_max | query | number | 否 | RSI 上限（默认 50） |
| rsi_min | query | number | 否 | RSI 下限（默认 30） |
| rsi_period | query | integer | 否 | RSI 周期（默认 6） |
| search | query | string | 否 | 按代码/名称搜索个股 |
| sector_code | query | string | 否 | 板块代码筛选 |

**响应** (`200`):

```json
{
  "date": "20260424",
  "count": 8,
  "stocks": [
    {
      "code": "sz.000858",
      "name": "五粮液",
      "sector_name": "白酒",
      "rps_value": 90.5,
      "rsi_value": 38.2,
      "ma_type": "ma10",
      "ma_value": 145.6,
      "close": 146.2,
      "pct_chg": -0.52,
      "pct_chg_5d": 2.31,
      "pct_chg_10d": -1.15,
      "volume_ratio": 0.72,
      "is_pullback": true
    }
  ]
}
```

| 字段 | 类型 | 可空 | 说明 |
|------|------|------|------|
| date | string |  |  |
| count | integer |  |  |
| stocks | object[] |  |  |

---

## 数据同步

### 触发日线数据同步

```
POST /api/sync/daily-quotes/
```

**响应** (`200`):

```json
{
  "status": "started",
  "command": "sync_daily_quotes"
}
```

| 字段 | 类型 | 可空 | 说明 |
|------|------|------|------|
| status | string |  |  |
| command | string |  |  |

### 触发完整流水线（同步+计算）

```
POST /api/sync/pipeline/
```

**响应** (`200`):

```json
{
  "status": "started",
  "command": "run_pipeline"
}
```

| 字段 | 类型 | 可空 | 说明 |
|------|------|------|------|
| status | string |  |  |
| command | string |  |  |

### 触发板块数据同步

```
POST /api/sync/sectors/
```

**响应** (`200`):

```json
{
  "status": "started",
  "command": "sync_sectors"
}
```

| 字段 | 类型 | 可空 | 说明 |
|------|------|------|------|
| status | string |  |  |
| command | string |  |  |

### 触发股票列表同步

```
POST /api/sync/stock-list/
```

**响应** (`200`):

```json
{
  "status": "started",
  "command": "sync_stock_list"
}
```

| 字段 | 类型 | 可空 | 说明 |
|------|------|------|------|
| status | string |  |  |
| command | string |  |  |

---

## 统计

### 总览统计

```
GET /api/stats/overview/
```

**响应** (`200`):

```json
{
  "stock_count": 5484,
  "quote_count": 15800000,
  "latest_trade_date": "20260424",
  "rps_latest_date": "20260424",
  "rsi_latest_date": "20260424",
  "ma_latest_date": "20260424"
}
```

| 字段 | 类型 | 可空 | 说明 |
|------|------|------|------|
| stock_count | integer |  |  |
| quote_count | integer |  |  |
| latest_trade_date | string | 可空 |  |
| rps_latest_date | string | 可空 |  |
| rsi_latest_date | string | 可空 |  |
| ma_latest_date | string | 可空 |  |

---

## 财务数据

### 查询资产负债表

```
GET /api/financial/balance-sheet/{code}/
```

**参数:**

| 参数 | 位置 | 类型 | 必填 | 说明 |
|------|------|------|------|------|
| code | path | string | **是** |  |
| refresh | query | string | 否 | 传 1 强制从 akshare 重新拉取 |

**响应** (`200`):

```json
{
  "code": "sh.600519",
  "count": 100,
  "data": [
    {
      "code": "sh.600519",
      "report_date": "2025-09-30",
      "report_type": "Q3",
      "total_assets": 304738184929.86,
      "total_current_assets": 256587161700.86,
      "total_non_current_assets": 48151023229.0,
      "total_liabilities": 39033160057.01,
      "total_current_liabilities": 38763379268.53,
      "total_non_current_liabilities": 269780788.48,
      "total_equity": 265705024872.85,
      "equity_parent": 257069964386.23,
      "cash": 51753057846.45,
      "accounts_receivable": 25617037.29,
      "inventory": 43759634446.08,
      "short_term_debt": null,
      "long_term_debt": null
    }
  ]
}
```

| 字段 | 类型 | 可空 | 说明 |
|------|------|------|------|
| code | string | 可空 |  |
| count | integer |  |  |
| data | object[] |  |  |

### 查询现金流量表

```
GET /api/financial/cashflow-statement/{code}/
```

**参数:**

| 参数 | 位置 | 类型 | 必填 | 说明 |
|------|------|------|------|------|
| code | path | string | **是** |  |
| refresh | query | string | 否 | 传 1 强制从 akshare 重新拉取 |

**响应** (`200`):

```json
{
  "code": "sh.600519",
  "count": 96,
  "data": [
    {
      "code": "sh.600519",
      "report_date": "2025-09-30",
      "report_type": "Q3",
      "ocf": 38196802155.27,
      "icf": -5423368095.74,
      "fcf": -43243803506.28,
      "net_change_cash": -10467626915.55,
      "capex": 2794491843.78
    }
  ]
}
```

| 字段 | 类型 | 可空 | 说明 |
|------|------|------|------|
| code | string | 可空 |  |
| count | integer |  |  |
| data | object[] |  |  |

### 查询分红数据

```
GET /api/financial/dividend/{code}/
```

查询分红

**参数:**

| 参数 | 位置 | 类型 | 必填 | 说明 |
|------|------|------|------|------|
| code | path | string | **是** |  |
| refresh | query | string | 否 | 传 1 强制从 akshare 重新拉取 |

**响应** (`200`):

```json
{
  "code": "sh.600519",
  "count": 37,
  "data": [
    {
      "code": "sh.600519",
      "ex_date": "2024-07-05",
      "div_type": "cash",
      "div_amount": 30.87
    },
    {
      "code": "sh.600519",
      "ex_date": "2002-07-25",
      "div_type": "convert",
      "div_amount": 1.0
    }
  ]
}
```

| 字段 | 类型 | 可空 | 说明 |
|------|------|------|------|
| code | string | 可空 |  |
| count | integer |  |  |
| data | object[] |  |  |

### 查询利润表

```
GET /api/financial/income-statement/{code}/
```

**参数:**

| 参数 | 位置 | 类型 | 必填 | 说明 |
|------|------|------|------|------|
| code | path | string | **是** |  |
| refresh | query | string | 否 | 传 1 强制从 akshare 重新拉取 |

**响应** (`200`):

```json
{
  "code": "sh.600519",
  "count": 100,
  "data": [
    {
      "code": "sh.600519",
      "report_date": "2025-09-30",
      "report_type": "Q3",
      "total_revenue": 130903889634.88,
      "revenue": 128453707655.86,
      "total_cogs": 41426154052.85,
      "cogs": 11183972073.77,
      "gross_profit": 117269735582.09,
      "operating_profit": 89489694566.48,
      "total_profit": 89403444454.68,
      "net_income": 66898804746.17,
      "net_income_parent": 64626746712.18,
      "eps": 51.53,
      "diluted_eps": 51.53
    }
  ]
}
```

| 字段 | 类型 | 可空 | 说明 |
|------|------|------|------|
| code | string | 可空 |  |
| count | integer |  |  |
| data | object[] |  |  |

### 查询宏观新闻

```
GET /api/financial/macro-news/
```

**参数:**

| 参数 | 位置 | 类型 | 必填 | 说明 |
|------|------|------|------|------|
| refresh | query | string | 否 | 传 1 强制从 akshare 重新拉取 |

**响应** (`200`):

```json
{
  "count": 13,
  "data": [
    {
      "id": 1,
      "title": "一季度铁路投资稳步增长 客运量创新高",
      "content": "据国家统计局...",
      "source": "CCTV",
      "url": "",
      "pub_date": "2026-04-12",
      "category": "economic_data"
    }
  ]
}
```

| 字段 | 类型 | 可空 | 说明 |
|------|------|------|------|
| code | string | 可空 |  |
| count | integer |  |  |
| data | object[] |  |  |

### 查询股本结构

```
GET /api/financial/share-structure/{code}/
```

**参数:**

| 参数 | 位置 | 类型 | 必填 | 说明 |
|------|------|------|------|------|
| code | path | string | **是** |  |
| refresh | query | string | 否 | 传 1 强制从 akshare 重新拉取 |

**响应** (`200`):

```json
{
  "code": "sh.600519",
  "count": 34,
  "data": [
    {
      "code": "sh.600519",
      "trade_date": "2025-06-30",
      "total_share": 1256197860,
      "float_share": 1256197860
    }
  ]
}
```

| 字段 | 类型 | 可空 | 说明 |
|------|------|------|------|
| code | string | 可空 |  |
| count | integer |  |  |
| data | object[] |  |  |

### 查询个股新闻

```
GET /api/financial/stock-news/{code}/
```

**参数:**

| 参数 | 位置 | 类型 | 必填 | 说明 |
|------|------|------|------|------|
| code | path | string | **是** |  |
| refresh | query | string | 否 | 传 1 强制从 akshare 重新拉取 |

**响应** (`200`):

```json
{
  "code": "sh.600519",
  "count": 10,
  "data": [
    {
      "id": 1,
      "title": "贵州茅台：截至3月底累计回购股份79.42万股",
      "content": "贵州茅台公告称...",
      "source": "南方财经网",
      "url": "http://finance.eastmoney.com/a/xxx.html",
      "pub_date": "2026-04-02 18:15:47",
      "related_codes": "sh.600519"
    }
  ]
}
```

| 字段 | 类型 | 可空 | 说明 |
|------|------|------|------|
| code | string | 可空 |  |
| count | integer |  |  |
| data | object[] |  |  |

### 按股票同步财务数据

```
POST /api/financial/sync/{data_type}/
```

data_type 可选: income-statement, balance-sheet, cashflow-statement, share-structure, dividend, stock-news, macro-news

**参数:**

| 参数 | 位置 | 类型 | 必填 | 说明 |
|------|------|------|------|------|
| data_type | path | string | **是** |  |

**请求体** (`application/json`):

| 字段 | 类型 | 说明 |
|------|------|------|
| code | string | 股票代码（macro-news 可不传） |

**响应** (`200`):

```json
{
  "status": "ok",
  "count": 100
}
```

| 字段 | 类型 | 可空 | 说明 |
|------|------|------|------|
| status | string |  |  |
| count | integer |  |  |

---

## 通用说明

### 股票代码格式

统一使用 `sh.600519`（沪市）或 `sz.000858`（深市）格式。

### 在线文档

- Swagger UI: `/api/docs/`
- ReDoc: `/api/redoc/`
- OpenAPI Schema: `/api/schema/`
