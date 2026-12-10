"""FastAPI 应用装配入口（组合根）。

创建应用实例，挂载 CORS 与 TraceId 中间件、注册全局异常处理器、
并汇总各上下文的路由。生产以 `api.main:app` 作为 uvicorn/systemd 入口。
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.handlers import register_exception_handlers
from api.routes.health import router as health_router
from contexts.learning_analytics.interface.routes import router as analytics_router
from contexts.sales_assistant.interface.routes import router as sales_router
from contexts.self_practice.interface.routes import router as practice_router
from contexts.teaching_assistant.interface.routes import router as teaching_router
from shared.infrastructure.observability.logging import configure_logging
from shared.infrastructure.observability.tracing import TraceIdMiddleware


def create_app() -> FastAPI:
    """构建并返回配置好的 FastAPI 应用（中间件 + 异常处理 + 全部路由）。"""
    configure_logging()
    app = FastAPI()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(TraceIdMiddleware)
    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(analytics_router)
    app.include_router(practice_router)
    app.include_router(sales_router)
    app.include_router(teaching_router)
    return app


app = create_app()
