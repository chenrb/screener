# A股选股工具 API 接口文档

基础路径: `/api/`

---

## 目录

- [股票行情](#股票行情)
- [技术指标](#技术指标)
- [板块](#板块)
- [选股扫描](#选股扫描)
- [数据同步](#数据同步)
- [统计](#统计)
- [财务数据](#财务数据)

---

## 股票行情

### 获取股票列表

```
GET /api/stocks/
```

**参数:**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| code | string | 否 | 按代码模糊筛选 |
| name | string | 否 | 按名称模糊筛选 |
| skip | int | 否 | 跳过条数，默认 0 |
| limit | int | 否 | 返回条数，默认 100 |

**响应:**

```json
{
  "stocks": [
    {"code": "sh.600519", "name": "贵州茅台"}
  ],
  "total": 5484
}
```

### 获取股票详情

```
GET /api/stocks/{code}/
```

**响应:**

```json
{"code": "sh.600519", "name": "贵州茅台"}
```

### 搜索股票

```
GET /api/stocks/search/
```

**参数:**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| keyword | string | 否 | 按代码或名称搜索，返回前 20 条 |

**响应:**

```json
{
  "stocks": [
    {"code": "sh.600519", "name": "贵州茅台"}
  ]
}
```

### 获取价格历史

```
GET /api/stocks/{code}/history/
```

**参数:**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| start_date | string | 是 | 起始日期，格式 `YYYYMMDD` 或 `YYYY-MM-DD` |
| end_date | string | 是 | 结束日期 |

**响应:**

```json
{
  "code": "sh.600519",
  "history": [
    {"date": "20250102", "close": 1486.0},
    {"date": "20250103", "close": 1471.5}
  ]
}
```

---

## 技术指标

### RPS 强势股筛选

```
GET /api/rps/strong-stocks/
```

**参数:**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| date | string | 否 | 目标日期，默认取最新数据日 |
| rps10 | float | 否 | RPS10 最低阈值 |
| rps20 | float | 否 | RPS20 最低阈值 |
| rps50 | float | 否 | RPS50 最低阈值 |
| rps120 | float | 否 | RPS120 最低阈值 |
| rps250 | float | 否 | RPS250 最低阈值 |
| sector_code | string | 否 | 按板块筛选 |

**响应:**

```json
{
  "date": "20250411",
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

### 个股 RPS 历史

```
GET /api/rps/stock/{code}/history/
```

**参数:**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| limit | int | 否 | 返回条数，默认 100 |

**响应:**

```json
{
  "code": "sh.600519",
  "history": [
    {"date": "20250411", "rps10": 95.2, "rps20": 88.1, "rps50": 92.3, "rps120": 85.7, "rps250": 78.9}
  ]
}
```

### RSI 信号扫描

```
GET /api/rsi/signals/
```

**参数:**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| date | string | 否 | 目标日期 |
| signal_type | string | 否 | 信号类型: `golden_cross` 等 |
| rsi_above_50 | string | 否 | `true` 只返回 RSI14 >= 50 |
| sector_code | string | 否 | 按板块筛选 |

**响应:**

```json
{
  "date": "20250411",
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

### 个股 RSI 历史

```
GET /api/rsi/stock/{code}/history/
```

**参数:**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| limit | int | 否 | 返回条数，默认 100 |

**响应:**

```json
{
  "code": "sh.600519",
  "history": [
    {"date": "20250411", "rsi6": 55.2, "rsi14": 62.1}
  ]
}
```

---

## 板块

### 板块列表

```
GET /api/sectors/
```

**参数:**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| sector_type | string | 否 | 板块类型筛选 |

**响应:**

```json
{
  "sectors": [
    {"sector_code": "BK0477", "sector_name": "白酒", "sector_type": "industry"}
  ]
}
```

### 板块成分股

```
GET /api/sectors/{sector_code}/stocks/
```

**响应:**

```json
{
  "sector_code": "BK0477",
  "count": 20,
  "stocks": [
    {"code": "sh.600519", "name": "贵州茅台"}
  ]
}
```

---

## 选股扫描

### 强势回调选股

```
GET /api/pullback/scan/
```

**参数:**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| date | string | 否 | 目标日期 |
| rps_period | int | 否 | RPS 周期，默认 10 |
| rps_threshold | float | 否 | RPS 最低值，默认 85 |
| rsi_period | int | 否 | RSI 周期，默认 6 |
| rsi_min | float | 否 | RSI 下限，默认 30 |
| rsi_max | float | 否 | RSI 上限，默认 50 |
| ma_period | string | 否 | MA 类型，默认 `ma10` |
| sector_code | string | 否 | 按板块筛选 |
| search | string | 否 | 搜索模式（按代码/名称），跳过筛选管道 |

**响应:**

```json
{
  "date": "20250411",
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

---

## 数据同步

### 触发股票列表同步

```
POST /api/sync/stock-list/
```

**响应:**

```json
{"status": "started", "command": "sync_stock_list"}
```

### 触发日线数据同步

```
POST /api/sync/daily-quotes/
```

**响应:**

```json
{"status": "started", "command": "sync_daily_quotes"}
```

### 触发板块数据同步

```
POST /api/sync/sectors/
```

**响应:**

```json
{"status": "started", "command": "sync_sectors"}
```

---

## 统计

### 总览统计

```
GET /api/stats/overview/
```

**响应:**

```json
{
  "stock_count": 5484,
  "quote_count": 15800000,
  "latest_trade_date": "20250411",
  "rps_latest_date": "20250411",
  "rsi_latest_date": "20250411",
  "ma_latest_date": "20250411"
}
```

---

## 财务数据

> 财务数据采用按需获取 + DB 缓存模式。GET 默认查 DB 缓存返回，传 `?refresh=1` 从 akshare 重新拉取并更新 DB。POST sync 接口用于全量同步。

---

### 获取利润表

```
GET /api/financial/income-statement/{code}/
```

**参数:**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| refresh | string | 否 | 传 `1` 强制从 akshare 重新拉取 |

**响应:**

```json
{
  "code": "sh.600519",
  "count": 100,
  "data": [
    {
      "id": 1,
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

**字段说明:**

| 字段 | 类型 | 说明 |
|------|------|------|
| report_date | date | 报告期截止日（如 2025-09-30），非发布日期 |
| report_type | string | 报告类型: `Q1` / `Q2` / `Q3` / `annual` |
| total_revenue | decimal | 营业总收入 |
| revenue | decimal | 营业收入 |
| total_cogs | decimal | 营业总成本 |
| cogs | decimal | 营业成本 |
| gross_profit | decimal | 毛利润（revenue - cogs 计算） |
| operating_profit | decimal | 营业利润 |
| total_profit | decimal | 利润总额 |
| net_income | decimal | 净利润 |
| net_income_parent | decimal | 归母净利润 |
| eps | decimal | 基本每股收益 |
| diluted_eps | decimal | 稀释每股收益 |

---

### 获取资产负债表

```
GET /api/financial/balance-sheet/{code}/
```

**参数:**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| refresh | string | 否 | 传 `1` 强制刷新 |

**响应:**

```json
{
  "code": "sh.600519",
  "count": 100,
  "data": [
    {
      "id": 1,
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

**字段说明:**

| 字段 | 类型 | 说明 |
|------|------|------|
| total_assets | decimal | 总资产 |
| total_current_assets | decimal | 流动资产合计 |
| total_non_current_assets | decimal | 非流动资产合计 |
| total_liabilities | decimal | 总负债 |
| total_current_liabilities | decimal | 流动负债合计 |
| total_non_current_liabilities | decimal | 非流动负债合计 |
| total_equity | decimal | 所有者权益合计 |
| equity_parent | decimal | 归母所有者权益 |
| cash | decimal | 货币资金 |
| accounts_receivable | decimal | 应收账款 |
| inventory | decimal | 存货 |
| short_term_debt | decimal | 短期借款 |
| long_term_debt | decimal | 长期借款 |

---

### 获取现金流量表

```
GET /api/financial/cashflow-statement/{code}/
```

**参数:**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| refresh | string | 否 | 传 `1` 强制刷新 |

**响应:**

```json
{
  "code": "sh.600519",
  "count": 96,
  "data": [
    {
      "id": 1,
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

**字段说明:**

| 字段 | 类型 | 说明 |
|------|------|------|
| ocf | decimal | 经营活动现金流净额 |
| icf | decimal | 投资活动现金流净额 |
| fcf | decimal | 筹资活动现金流净额 |
| net_change_cash | decimal | 现金及现金等价物净增加额 |
| capex | decimal | 资本性支出（购建固定资产、无形资产支付的现金） |

---

### 获取股本结构

```
GET /api/financial/share-structure/{code}/
```

**参数:**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| refresh | string | 否 | 传 `1` 强制刷新 |

**响应:**

```json
{
  "code": "sh.600519",
  "count": 34,
  "data": [
    {
      "id": 1,
      "code": "sh.600519",
      "trade_date": "2025-06-30",
      "total_share": 1256197860,
      "float_share": 1256197860
    }
  ]
}
```

**字段说明:**

| 字段 | 类型 | 说明 |
|------|------|------|
| trade_date | date | 变更日期 |
| total_share | bigint | 总股本（股） |
| float_share | bigint | 流通股本（股） |

---

### 获取分红数据

```
GET /api/financial/dividend/{code}/
```

**参数:**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| refresh | string | 否 | 传 `1` 强制刷新 |

**响应:**

```json
{
  "code": "sh.600519",
  "count": 37,
  "data": [
    {"id": 1, "code": "sh.600519", "ex_date": "2024-07-05", "div_type": "cash", "div_amount": 30.87},
    {"id": 2, "code": "sh.600519", "ex_date": "2002-07-25", "div_type": "convert", "div_amount": 1.0},
    {"id": 3, "code": "sh.600519", "ex_date": "2003-07-14", "div_type": "stock", "div_amount": 1.0}
  ]
}
```

**字段说明:**

| 字段 | 类型 | 说明 |
|------|------|------|
| ex_date | date | 除权除息日 |
| div_type | string | 类型: `cash`（现金分红）/ `stock`（送股）/ `convert`（转增） |
| div_amount | decimal | 每股金额: 现金为每 10 股派息金额，送股/转增为每 10 股比例 |

> 同一除权日可能有多条记录（如同时派息+送股），按 `div_type` 区分。

---

### 获取个股新闻

```
GET /api/financial/stock-news/{code}/
```

**参数:**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| refresh | string | 否 | 传 `1` 强制刷新 |

**响应:**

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
      "url": "http://finance.eastmoney.com/a/202604023693557141.html",
      "pub_date": "2026-04-02 18:15:47",
      "related_codes": "sh.600519"
    }
  ]
}
```

**字段说明:**

| 字段 | 类型 | 说明 |
|------|------|------|
| title | string | 新闻标题 |
| content | text | 新闻正文 |
| source | string | 来源（东方财富） |
| url | string | 原文链接 |
| pub_date | datetime | 发布时间 |
| related_codes | string | 关联股票代码，多个用逗号分隔 |

> 数据源: 东方财富（`ak.stock_news_em`）。默认返回最近 50 条。

---

### 获取宏观新闻

```
GET /api/financial/macro-news/
```

**参数:**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| refresh | string | 否 | 传 `1` 强制刷新 |

**响应:**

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

**字段说明:**

| 字段 | 类型 | 说明 |
|------|------|------|
| title | string | 新闻标题 |
| content | text | 新闻正文 |
| source | string | 来源（CCTV 新闻联播） |
| url | string | 原文链接（CCTV 暂无直接链接） |
| pub_date | datetime | 发布时间 |
| category | string | 分类，取值见下表 |

**category 取值:**

| 值 | 说明 | 关键词示例 |
|----|------|-----------|
| `monetary_policy` | 货币政策 | 央行、利率、降准、降息、LPR、MLF |
| `economic_data` | 经济数据 | GDP、CPI、PPI、PMI、进出口、消费 |
| `market_dynamic` | 市场动态 | 股市、A股、港股、美股、债券、北向 |
| `industry_policy` | 行业政策 | 新能源、芯片、AI、碳中和、地产 |
| `""` (空) | 未分类 | 无法匹配以上关键词的新闻 |

> 数据源: CCTV 新闻联播（`ak.news_cctv`），按天获取。默认返回最近 50 条。

---

### 同步财务数据

```
POST /api/financial/sync/{data_type}/
```

强制从 akshare 全量拉取并写入 DB。

**data_type 取值:**

| 值 | 说明 |
|----|------|
| `income-statement` | 利润表 |
| `balance-sheet` | 资产负债表 |
| `cashflow-statement` | 现金流量表 |
| `share-structure` | 股本结构 |
| `dividend` | 分红 |
| `stock-news` | 个股新闻 |
| `macro-news` | 宏观新闻（无需 code） |

**请求体（macro-news 外必传）:**

```json
{"code": "sh.600519"}
```

**响应:**

```json
{"status": "ok", "count": 100}
```

**示例:**

```bash
# 同步利润表
curl -X POST http://localhost:8000/api/financial/sync/income-statement/ \
  -H 'Content-Type: application/json' \
  -d '{"code": "sh.600519"}'

# 同步宏观新闻（无需 code）
curl -X POST http://localhost:8000/api/financial/sync/macro-news/ \
  -H 'Content-Type: application/json'
```

---

## 通用说明

### 股票代码格式

统一使用 `sh.600519`（沪市）或 `sz.000858`（深市）格式。

### 缓存策略

- 财务数据（利润表/资产负债表/现金流量表/股本结构/分红）: 首次 GET 从 akshare 拉取写入 DB，后续走 DB 缓存，传 `?refresh=1` 强制更新
- 个股新闻/宏观新闻: 同上，每次拉取最新数据

### 从已有数据可计算的指标

以下指标无需 API 单独提供，可从现有数据计算：

| 指标 | 计算方式 |
|------|---------|
| 总市值 | `close × total_share` |
| 毛利率 | `gross_profit / revenue` |
| 净利率 | `net_income / total_revenue` |
| ROE | `net_income_parent / equity_parent` |
| ROA | `net_income / total_assets` |
| 资产负债率 | `total_liabilities / total_assets` |
| 流动比率 | `total_current_assets / total_current_liabilities` |
