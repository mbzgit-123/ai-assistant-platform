"""链路追踪（Trace ID）。

用 contextvars 保存贯穿一次请求的 trace id，中间件从请求头读取或生成新的 trace id，
并在响应头回写，便于跨服务/跨日志关联同一次请求。
"""

import contextvars
import uuid

from starlette.middleware.base import BaseHTTPMiddleware

# 当前请求的 trace id（contextvars 保证并发请求各自隔离）
_trace_id_var: contextvars.ContextVar[str] = contextvars.ContextVar(
    "trace_id", default=""
)


def get_trace_id() -> str:
    """返回当前上下文的 trace id（无则空字符串）。"""
    return _trace_id_var.get()


class TraceIdMiddleware(BaseHTTPMiddleware):
    """为每个 HTTP 请求注入 trace id：优先取请求头 `X-Trace-Id`，否则生成新 id。"""

    async def dispatch(self, request, call_next):
        trace_id = request.headers.get("X-Trace-Id")
        if not trace_id:
            trace_id = uuid.uuid4().hex
        token = _trace_id_var.set(trace_id)  # 写入当前请求上下文
        try:
            response = await call_next(request)
        finally:
            _trace_id_var.reset(token)  # 请求结束恢复上下文，避免串扰
        response.headers["X-Trace-Id"] = trace_id
        return response
