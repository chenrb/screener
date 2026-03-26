#!/bin/bash
# 生产环境启动脚本

set -e

echo "🚀 启动生产环境..."

# 获取脚本目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR/backend"

# 创建必要目录
mkdir -p logs

# 检查/创建虚拟环境
if [ ! -d "venv" ]; then
    echo "📦 创建虚拟环境..."
    python3 -m venv venv
fi
source venv/bin/activate
pip install -r requirements.txt -q

# 检查/构建前端
if [ ! -d "static" ] || [ "$1" == "--build" ]; then
    echo "📦 构建前端..."
    cd ../frontend
    if [ ! -d "node_modules" ]; then
        npm install
    fi
    npm run build
    cd ../backend
    echo "✅ 前端构建完成"
fi

# 检查静态文件
if [ ! -d "static" ]; then
    echo "❌ 错误: 静态文件不存在，请使用 ./start-prod.sh --build"
    exit 1
fi

echo ""
echo "✅ 启动服务..."
echo "   地址: http://localhost:8000"
echo "   日志: logs/screener.log"
echo ""

# 启动后端
uvicorn app.main:app --host 0.0.0.0 --port 8000
