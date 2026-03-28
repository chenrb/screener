# RSI 指标模块设计

## 概述

新增 RSI（Relative Strength Index）技术指标模块，支持双周期 RSI 交叉策略，结合 50 中轴过滤和超买超卖信号，用于 A 股选股。

## 信号体系

| 信号 | 条件 | 含义 |
|------|------|------|
| 金叉 | RSI(6) 上穿 RSI(14) | 买入机会 |
| 强势金叉 | 金叉 + RSI > 50 | 更可靠的买入信号 |
| 死叉 | RSI(6) 下穿 RSI(14) | 卖出机会 |
| 拒绝死叉 | RSI(6) 回踩 RSI(14) 未跌破，拐头向上 | 趋势延续确认 |
| 超卖 | RSI(14) < 20 | 买入机会 |
| 超买 | RSI(14) > 80 | 卖出机会 |
| 多头市场 | RSI 在 50 以上运行 | 只做多 |
| 空头市场 | RSI 在 50 以下运行 | 做空或观望 |

## 实现方案：独立模块

与 RPS 平行架构，独立模块、独立表、独立 API、独立页面。

## 1. 数据层

### 新增表 `rsi_daily`

| 列 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | BigInteger | PK, autoincrement | |
| code | String(10) | Unique(code, trade_date) | 股票代码 |
| trade_date | Date | | 交易日期 |
| rsi6 | Numeric(6,2) | nullable | 6日RSI |
| rsi14 | Numeric(6,2) | nullable | 14日RSI |

索引：`trade_date`

### 信号检测策略

查询时计算（不持久化信号），从 `rsi_daily` 取相邻两天的 RSI 值，在代码中判断：
- 避免信号逻辑调整时需要重算历史数据
- 单只股票数据量可控（~5000 行），查询性能无问题

## 2. 计算层（`core/rsi.py`）

### RSI 计算

使用 **Wilder 平滑法**（EMA，alpha = 1/N）：

1. 计算每日涨跌：`delta = close - prev_close`
2. 涨幅 = `max(delta, 0)`，跌幅 = `abs(min(delta, 0))`
3. 前 N 天用简单均值初始化，之后 Wilder 平滑递推
4. `RSI = 平均涨幅 / (平均涨幅 + 平均跌幅) × 100`

### 批量计算与持久化

`calculate_and_save_rsi(session)`:
- 检查 `MAX(trade_date)` 判断是否需要重算
- 从 `daily_quotes` 加载所有 close 价格
- 按股票分组计算 RSI(6) 和 RSI(14)
- 写入 `rsi_daily`（INSERT ... ON DUPLICATE KEY UPDATE）

### 信号检测

`detect_signals(rsi_rows) -> List[signal]`

逐日对比前一天判断信号类型。

### 触发时机

与 RPS 一致：
- 启动时 `startup_pipeline` 自动执行
- 手动同步行情后自动触发

## 3. API 层

### 路由：`/api/v1/rsi`

| 端点 | 方法 | 用途 |
|------|------|------|
| `/rsi/signals` | GET | 按日期查询信号筛选结果 |
| `/rsi/stock/{code}/history` | GET | 单只股票 RSI 历史数据 |
| `/rsi/status` | GET | RSI 计算状态 |

### `/rsi/signals` 查询参数

| 参数 | 类型 | 说明 |
|------|------|------|
| date | string | 目标日期（默认最新） |
| signal_type | string | all / golden_cross / strong_golden / rejected_death_cross / oversold |
| rsi_above_50 | bool | 仅返回 RSI14 > 50 的股票 |

### `/rsi/signals` 响应

```json
{
  "date": "2026-03-28",
  "count": 15,
  "stocks": [
    {
      "code": "sh.600000",
      "name": "浦发银行",
      "sector_name": "银行",
      "rsi6": 55.2,
      "rsi14": 48.1,
      "signal": "golden_cross",
      "is_above_50": true
    }
  ]
}
```

### Pydantic 模型（`models/rsi.py`）

- `RSISignalResult` — 单只股票信号结果
- `RSISignalsResponse` — 信号列表响应
- `RSIHistoryPoint` — 历史数据点（date, rsi6, rsi14）
- `RSIHistoryResponse` — 历史数据响应
- `RSIStatusResponse` — 状态响应

## 4. 前端

### 路由

`/rsi` — 新增 "RSI信号" 菜单项

### 页面布局（`pages/RSISignals/index.tsx`）

**顶部筛选区**：
- 信号类型选择器：全部 / 金叉 / 强势金叉 / 拒绝死叉 / 超卖
- 多头过滤开关：RSI14 > 50
- 日期选择器

**统计栏**：信号数量、目标日期、多头占比

**主内容区**：
- 左侧：Table（代码 / 名称 / 行业 / RSI6 / RSI14 / 信号类型 / 是否50以上）
- 右侧：行业分布饼图

### 股票详情弹窗

RSI 双线折线图：RSI(6) + RSI(14) + 50 中轴虚线 + 20/80 超买超卖区域，标注金叉/死叉点位

### 新增文件

```
frontend/src/
├── types/rsi.ts
├── services/rsiService.ts
├── hooks/useRSIData.ts
└── pages/RSISignals/
    ├── index.tsx
    └── RSIChart.tsx
```

## 5. 配置与集成

### config.yaml

```yaml
rsi:
  periods: [6, 14]
  oversold_threshold: 20
  overbought_threshold: 80
  midline: 50
```

### startup_pipeline

在 RPS 之后新增 Step 5：计算 RSI

## 文件变更总览

| 操作 | 文件 |
|------|------|
| 新增 | `core/rsi.py` |
| 新增 | `core/models.py` 中 `RsiDaily` |
| 新增 | `models/rsi.py` |
| 新增 | `api/v1/rsi.py` |
| 修改 | `api/v1/router.py` |
| 修改 | `config.yaml` |
| 修改 | `config.py` |
| 修改 | `startup_pipeline.py` |
| 新增 | `frontend/src/types/rsi.ts` |
| 新增 | `frontend/src/services/rsiService.ts` |
| 新增 | `frontend/src/hooks/useRSIData.ts` |
| 新增 | `frontend/src/pages/RSISignals/index.tsx` |
| 新增 | `frontend/src/pages/RSISignals/RSIChart.tsx` |
| 修改 | `frontend/src/routes.tsx` |
| 修改 | `frontend/src/components/Layout/Sidebar.tsx` |
