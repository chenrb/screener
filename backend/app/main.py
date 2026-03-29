"""
backend/app/main.py - FastAPI 应用入口
"""
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.api.v1.router import api_router
from app.utils.logging import app_logger, LoggingMiddleware

app = FastAPI(
    title="A股选股工具 API",
    description="A股选股工具API",
    version="1.0.0",
    docs_url=None,  # 禁用默认 /docs，使用本地静态资源的自定义版本
)

# 请求日志中间件
app.add_middleware(LoggingMiddleware)

# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(api_router, prefix="/api/v1")


@app.on_event("startup")
async def startup_event():
    app_logger.info(f"服务启动: {settings.server_host}:{settings.server_port}")
    app_logger.info(f"数据库: {settings.database_url}")

    # 启动异步流水线（不阻塞服务）
    import asyncio
    from app.tasks.startup_pipeline import startup_pipeline
    asyncio.create_task(startup_pipeline())


@app.get("/")
async def root():
    """根路径"""
    return {"message": "A股RPS选股工具 API", "version": "1.0.0"}


@app.get("/health")
async def health_check():
    """健康检查"""
    return {"status": "healthy"}


@app.get("/docs", include_in_schema=False)
async def custom_swagger_ui_html():
    """自定义 Swagger UI，使用本地静态资源"""
    return get_swagger_ui_html(
        openapi_url=app.openapi_url,
        title=f"{app.title} - Swagger UI",
        swagger_js_url="/static/swagger-ui/swagger-ui-bundle.js",
        swagger_css_url="/static/swagger-ui/swagger-ui.css",
    )


# 挂载 swagger-ui 静态资源（开发/生产均需要）
swagger_ui_dir = Path(__file__).parent.parent / "static" / "swagger-ui"
if swagger_ui_dir.exists():
    app.mount("/static/swagger-ui", StaticFiles(directory=str(swagger_ui_dir)), name="swagger-ui")

# 挂载前端静态文件（生产环境）
static_dir = Path(__file__).parent.parent / "static"
if static_dir.exists() and static_dir.is_dir():
    if (static_dir / "index.html").exists():
        app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")
        app_logger.info(f"静态文件已挂载: {static_dir}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app,
        host=settings.server_host,
        port=settings.server_port,
        log_level="info"
    )
