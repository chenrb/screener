# A股RPS选股工具

基于 CANSLIM 投资策略的强势股筛选工具，使用 baostock 免费数据源。

## 功能

- RPS（相对强度）多周期计算：10/20/50/120/250 日
- 强势股筛选：自定义 RPS 阈值
- 行业分布可视化
- 数据同步管理（股票列表、日线数据、板块数据）
- 实时同步进度推送（WebSocket）

## 技术栈

- **后端**: FastAPI + SQLite + WebSocket
- **前端**: React + TypeScript + Ant Design + Recharts
- **数据源**: baostock

## 快速开始

### 开发环境

```bash
./start-dev.sh
```

访问：
- 前端：http://localhost:5173
- 后端：http://localhost:8000
- API文档：http://localhost:8000/docs

### 生产环境

```bash
# 首次运行或前端更新后
./start-prod.sh --build

# 后续启动
./start-prod.sh
```

访问：http://localhost:8000

## 配置

编辑 `backend/config.yaml`：

```yaml
server:
  port: 8000

database:
  path: "stock_data.db"

rps:
  thresholds:
    rps250: 90
    rps120: 90
```

## 目录结构

```
screener/
├── backend/           # FastAPI 后端
│   ├── app/          # 应用代码
│   ├── config.yaml   # 配置文件
│   ├── static/       # 前端打包输出
│   └── logs/         # 日志目录
├── frontend/          # React 前端
├── docs/              # 文档
├── start-dev.sh       # 开发启动脚本
└── start-prod.sh      # 生产启动脚本
```

## API 端点

| 端点 | 描述 |
|------|------|
| GET /api/v1/stocks | 获取股票列表 |
| GET /api/v1/rps/strong-stocks | 获取强势股 |
| POST /api/v1/sync/stock-list | 同步股票列表 |
| POST /api/v1/sync/daily-quotes | 同步日线数据 |
| WS /api/v1/ws/sync-progress | 实时进度推送 |

## License

MIT
