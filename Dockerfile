# ── Usage ───────────────────────────────────────────────────────────────
#
# 构建镜像:
#   docker build -t screener .
#
# 运行容器:
#   docker run -d --name screener \
#     -p 8000:8000 \
#     -v /path/to/config.yaml:/app/config.yaml:ro \
#     -v /path/to/logs:/app/logs \
#     -e DJANGO_SECRET_KEY=your-secret-key \
#     -e DJANGO_DEBUG=false \
#     -e GUNICORN_WORKERS=2 \
#     screener
#
# 环境变量:
#   DJANGO_SECRET_KEY   — Django 密钥（必填）
#   DJANGO_DEBUG        — 调试模式，默认 false
#   CONFIG_PATH         — 配置文件路径，默认 /app/config.yaml
#   GUNICORN_WORKERS    — gunicorn worker 数，默认 2
#   MYSQL_HOST          — 数据库主机（覆盖 config.yaml）
#   MYSQL_PORT          — 数据库端口
#   MYSQL_USER          — 数据库用户
#   MYSQL_PASSWORD      — 数据库密码
#   MYSQL_DATABASE      — 数据库名
#
# 配置文件:
#   通过 -v 挂载 config.yaml 到容器内，路径对应 CONFIG_PATH。
#   config.yaml 包含数据库连接、baostock/akshare 参数、日志等配置。
#   模板参见 config_example.yaml。
#
# ── Stage 1: builder ──────────────────────────────────────────────
FROM python:3.14-slim AS builder

WORKDIR /build

RUN apt-get update && apt-get install -y --no-install-recommends \
    default-libmysqlclient-dev \
    build-essential \
    pkg-config \
 && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# ── Stage 2: runtime ──────────────────────────────────────────────
FROM python:3.14-slim

# mysqlclient runtime dependency
RUN apt-get update && apt-get install -y --no-install-recommends \
    default-mysql-client \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY --from=builder /install /usr/local

COPY . .

# Create logs directory
RUN mkdir -p logs

# Collect static files (requires config.yaml, skip if absent)
RUN if [ -f config.yaml ]; then \
      DJANGO_SECRET_KEY=build python manage.py collectstatic --noinput 2>/dev/null || true; \
    fi

EXPOSE 8000

ENV CONFIG_PATH=/app/config.yaml
ENV DJANGO_SECRET_KEY=""
ENV DJANGO_DEBUG=false

COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

ENTRYPOINT ["/entrypoint.sh"]
CMD ["gunicorn", "screener.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--timeout", "120"]
