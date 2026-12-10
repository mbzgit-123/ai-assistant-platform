"""数据库会话管理。

提供进程内单例的 SQLAlchemy engine/session factory，以及 FastAPI 依赖注入用的
`get_session()` 生成器。DB URL 由配置决定，天然支持 SQLite（开发）与 MySQL（上线）切换。
"""

from collections.abc import Generator

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from shared.infrastructure.config import get_settings

# 进程内单例：engine 与 session factory 只创建一次
_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def create_engine_and_session_factory(url: str) -> tuple[Engine, sessionmaker[Session]]:
    """根据 DB URL 创建 engine 与 session factory。

    SQLite 需关闭同线程校验（FastAPI 多线程共享连接）；MySQL 等走默认配置。
    """
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    engine = create_engine(url, connect_args=connect_args)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    return engine, factory


def _ensure_initialized() -> None:
    """惰性初始化 engine / session factory（首次调用才建，按配置的 DB URL）。"""
    global _engine, _session_factory
    if _engine is None:
        _engine, _session_factory = create_engine_and_session_factory(
            get_settings().database_url
        )


def get_session() -> Generator[Session, None, None]:
    """FastAPI 依赖：yield 一个 Session，请求结束后自动 close。

    用法：在路由/依赖里 `db: Session = Depends(get_session)`。
    """
    _ensure_initialized()
    session = _session_factory()
    try:
        yield session
    finally:
        session.close()
