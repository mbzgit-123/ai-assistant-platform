"""统一 API 响应结构。

所有接口都返回 `{code, message, data, traceId}` 四字段，前端据此统一处理成功/失败，
避免各领域各自定义响应格式。
"""

from typing import Any, Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    """标准响应体（泛型 data）。code=0 表示成功，非 0 对应 ErrorCode。"""

    code: int
    message: str
    data: T | None = None
    traceId: str | None = None  # 链路追踪 ID（由 TraceIdMiddleware 注入）


def ok(data: Any = None, trace_id: str | None = None) -> ApiResponse:
    """构造成功响应（code=0, message="success"）。"""
    return ApiResponse(code=0, message="success", data=data, traceId=trace_id)
