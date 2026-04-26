#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

# ── 系统类型检测 ────────────────────────────────────────────────────────
OS_TYPE="$(uname -s 2>/dev/null || echo "Windows")"
if [[ "$OS_TYPE" == "MINGW"* || "$OS_TYPE" == "MSYS"* || "$OS_TYPE" == "CYGWIN"* || "$OS_TYPE" == "Windows"* ]]; then
    IS_WINDOWS=true
    VENV_ACTIVATE=".venv/Scripts/activate"
else
    IS_WINDOWS=false
    VENV_ACTIVATE=".venv/bin/activate"
fi

# ── 查找 Python 解释器 ─────────────────────────────────────────────────
# Windows (MSYS2/Git Bash) 下排除 /usr/bin/python3（MSYS2 自带）和
# Windows Store 空壳别名，只认 Windows 原生 Python
find_python() {
    local candidates
    if [ "$IS_WINDOWS" = true ]; then
        # Windows 下优先查 py launcher，再查 python
        candidates="py python"
    else
        candidates="python3 python"
    fi
    for cmd in $candidates; do
        if command -v "$cmd" &>/dev/null && "$cmd" --version &>/dev/null; then
            # 排除 MSYS2 自带的 /usr/bin/python*
            local resolved
            resolved="$(command -v "$cmd")"
            if [ "$IS_WINDOWS" = true ] && [[ "$resolved" == /usr/* ]]; then
                continue
            fi
            echo "$cmd"
            return 0
        fi
    done
    return 1
}
PYTHON="$(find_python)" || {
    echo "ERROR: Python not found. Please install Python 3.10+ first."
    exit 1
}
echo ">>> Using Python: $PYTHON ($($PYTHON --version 2>&1))"

# ── 虚拟环境 ────────────────────────────────────────────────────────────
if [ -f "$VENV_ACTIVATE" ]; then
    echo ">>> Found existing virtual environment, activating..."
elif [ -d ".venv" ]; then
    echo ">>> .venv directory exists but activate script missing, recreating..."
    rm -rf .venv
    $PYTHON -m venv .venv
    echo ">>> Virtual environment created."
else
    echo ">>> No virtual environment found, creating..."
    $PYTHON -m venv .venv
    echo ">>> Virtual environment created."
fi
source "$VENV_ACTIVATE"

# ── 安装依赖 ────────────────────────────────────────────────────────────
echo ">>> Installing dependencies..."
pip install -q -r requirements.txt

# ── 配置文件检查 ────────────────────────────────────────────────────────
if [ ! -f "config.yaml" ]; then
    echo ">>> config.yaml not found, copying from config_example.yaml ..."
    cp config_example.yaml config.yaml
    echo "    Please edit config.yaml and fill in django_secret_key / database info."
    exit 1
fi

# ── 数据库迁移 ──────────────────────────────────────────────────────────
echo ">>> Running migrations..."
python manage.py migrate

# ── 创建超级用户提示 ────────────────────────────────────────────────────
python manage.py shell -c "
from django.contrib.auth import get_user_model
User = get_user_model()
if not User.objects.filter(is_superuser=True).exists():
    print('>>> No superuser found. Run: python manage.py createsuperuser')
" 2>/dev/null || true

# ── 收集静态文件 ────────────────────────────────────────────────────────
echo ">>> Collecting static files..."
python manage.py collectstatic --noinput 2>/dev/null || true

# ── 启动开发服务器 ──────────────────────────────────────────────────────
echo ">>> Starting dev server on http://0.0.0.0:8000"
python manage.py runserver 0.0.0.0:8000
