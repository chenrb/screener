#!/usr/bin/env bash
set -e

# ── Config check ──────────────────────────────────────────────────
if [ ! -f "$CONFIG_PATH" ]; then
    echo "ERROR: config.yaml not found at $CONFIG_PATH"
    echo "  Mount your config file or set CONFIG_PATH env variable."
    exit 1
fi

# ── Run migrations ────────────────────────────────────────────────
echo ">>> Running database migrations..."
python manage.py migrate

# ── Collect static files ──────────────────────────────────────────
echo ">>> Collecting static files..."
python manage.py collectstatic --noinput 2>/dev/null || true

# ── Execute CMD ───────────────────────────────────────────────────
exec "$@"
