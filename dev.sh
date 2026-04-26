#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

# ── 杀掉占用端口的旧进程 ────────────────────────────────────────────────
pid="$(lsof -ti:8000 2>/dev/null || true)"
if [ -n "$pid" ]; then
    echo ">>> Killing existing server on port 8000 (PID $pid)..."
    kill -9 $pid 2>/dev/null || true
    sleep 1
fi

# ── 配置文件检查 ────────────────────────────────────────────────────────
if [ ! -f "config.yaml" ]; then
    echo ">>> config.yaml not found, copying from config_example.yaml ..."
    cp config_example.yaml config.yaml
    echo "    Please edit config.yaml and fill in django_secret_key / database info."
    exit 1
fi

# ── 虚拟环境 ────────────────────────────────────────────────────────────
if [ ! -f ".venv/bin/activate" ]; then
    echo ">>> Creating virtual environment with python3 ..."
    python3 -m venv .venv
fi
source .venv/bin/activate
echo ">>> Python: $(python --version 2>&1)"

# ── 安装依赖 ────────────────────────────────────────────────────────────
echo ">>> Installing dependencies..."
pip install -q -r requirements.txt

# ── 数据库迁移 ──────────────────────────────────────────────────────────
echo ">>> Running migrations..."
python manage.py migrate

# ── 超级用户提示 ────────────────────────────────────────────────────────
python manage.py shell -c "
from django.contrib.auth import get_user_model
User = get_user_model()
if not User.objects.filter(is_superuser=True).exists():
    print('>>> No superuser found. Run: python manage.py createsuperuser')
" 2>/dev/null || true

# ── 启动开发服务器 ──────────────────────────────────────────────────────
echo ">>> Starting dev server on http://0.0.0.0:8000"
python manage.py runserver 0.0.0.0:8000
