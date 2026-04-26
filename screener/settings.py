"""
Django settings for screener project.
Reads configuration from config.yaml.
"""
import os
import yaml
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# ── Load config.yaml ────────────────────────────────────────────────
CONFIG_PATH = os.environ.get("CONFIG_PATH", str(BASE_DIR / "config.yaml"))
_config = {}
if Path(CONFIG_PATH).exists():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        _config = yaml.safe_load(f) or {}

SECRET_KEY = _config.get("django_secret_key", "")
if not SECRET_KEY:
    raise ValueError("Django SECRET_KEY is not set. Please set it in config.yaml or via environment variable.")

DEBUG = _config.get("django_debug", "False")

ALLOWED_HOSTS = ["*"]


# ── Database ────────────────────────────────────────────────────────
_db = _config.get("database", {})

if _db.get("name"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.mysql",
            "NAME": _db.get("name"),
            "USER": _db.get("user", ""),
            "PASSWORD": _db.get("password", ""),
            "HOST": _db.get("host", "127.0.0.1"),
            "PORT": _db.get("port", 3306),
            "OPTIONS": {"charset": "utf8mb4"},
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ── Applications ────────────────────────────────────────────────────
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "drf_spectacular",
    "stocks",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "screener.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "screener.wsgi.application"

LANGUAGE_CODE = "zh-hans"
TIME_ZONE = "Asia/Shanghai"
USE_I18N = True
USE_TZ = False

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# ── DRF ─────────────────────────────────────────────────────────────
REST_FRAMEWORK = {
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 100,
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "A股选股工具 API",
    "DESCRIPTION": "基于 CANSLIM 策略的 A 股选股系统，提供行情数据同步、技术指标计算（RPS/RSI/MA）、强势回调筛选、财务数据查询等接口。",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
}

# ── Custom settings from config.yaml ────────────────────────────────
_baostock = _config.get("baostock", {})
_akshare = _config.get("akshare", {})
_rps = _config.get("rps", {})
_rsi = _config.get("rsi", {})
_ma = _config.get("ma", {})
_logging = _config.get("logging", {})
_scheduler = _config.get("scheduler", {})

BASTOCK_START_DATE_DEFAULT = _baostock.get("start_date_default", "20200101")
BASTOCK_MAX_WORKERS = _baostock.get("max_workers", 5)
BASTOCK_RETRY_COUNT = _baostock.get("retry_count", 3)

AKSHARE_REQUEST_DELAY = _akshare.get("request_delay", 1.5)

RPS_PERIODS = _rps.get("periods", [10, 20, 50, 120, 250])
RPS_THRESHOLDS = _rps.get("thresholds", {})

RSI_PERIODS = _rsi.get("periods", [6, 14])
RSI_OVERSOLD = _rsi.get("oversold_threshold", 20.0)
RSI_OVERBOUGHT = _rsi.get("overbought_threshold", 80.0)
RSI_MIDLINE = _rsi.get("midline", 50.0)

MA_PERIODS = _ma.get("periods", [5, 10, 20, 30, 50, 120, 250])

LOG_LEVEL = _logging.get("level", "INFO")
LOG_DIR = _logging.get("dir", "logs")
LOG_MAX_BYTES = _logging.get("max_bytes", 10485760)
LOG_BACKUP_COUNT = _logging.get("backup_count", 5)
LOG_SYNC_FILE = _logging.get("sync_file", "sync.log")
LOG_ACCESS_FILE = _logging.get("access_file", "access.log")

SCHEDULER_SYNC_HOUR = _scheduler.get("sync_hour", 18)

# ── Logging ─────────────────────────────────────────────────────────
_log_dir = os.path.join(str(BASE_DIR), LOG_DIR)
os.makedirs(_log_dir, exist_ok=True)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {
            "format": "[%(asctime)s] %(levelname)s %(name)s: %(message)s",
        },
    },
    "handlers": {
        "sync_file": {
            "level": LOG_LEVEL,
            "class": "logging.handlers.RotatingFileHandler",
            "filename": os.path.join(_log_dir, LOG_SYNC_FILE),
            "maxBytes": LOG_MAX_BYTES,
            "backupCount": LOG_BACKUP_COUNT,
            "formatter": "standard",
            "encoding": "utf-8",
        },
        "console": {
            "level": LOG_LEVEL,
            "class": "logging.StreamHandler",
            "formatter": "standard",
        },
    },
    "loggers": {
        "screener.sync": {
            "handlers": ["sync_file", "console"],
            "level": LOG_LEVEL,
            "propagate": False,
        },
    },
}
