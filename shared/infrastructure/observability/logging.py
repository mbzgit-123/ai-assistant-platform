"""结构化日志配置。

基于 structlog 输出 JSON 结构化日志（含日志级别、时间戳、异常堆栈、上下文变量），
统一全项目日志格式，便于生产环境采集与检索。
"""

import logging

import structlog


def configure_logging() -> None:
    """初始化 structlog：JSON 输出 + ISO 时间戳 + 异常信息 + 上下文变量合并。"""
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,  # 合并链路/请求上下文变量
            structlog.processors.add_log_level,
            structlog.processors.StackInfoRenderer(),
            structlog.dev.set_exc_info,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str):
    """返回一个以 name 命名的 structlog logger。"""
    return structlog.get_logger(name)
