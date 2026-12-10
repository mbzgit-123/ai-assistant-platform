"""全局异常处理器：把各类异常统一转换为统一错误响应结构。

保证所有未捕获异常、业务异常、参数校验错误、HTTP 异常都返回
`{code, message, data, traceId}` 形态，便于前端统一处理。
"""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from shared.common.exception.base import AppException
from shared.common.exception.codes import ErrorCode
from shared.infrastructure.observability.logging import get_logger
from shared.infrastructure.observability.tracing import get_trace_id

logger = get_logger("api")


def _error_response(status_code: int, code: int, message: str) -> JSONResponse:
    """构造统一错误响应（HTTP 状态码 + 业务错误码 + 消息 + traceId）。"""
    return JSONResponse(
        status_code=status_code,
        content={
            "code": code,
            "message": message,
            "data": None,
            "traceId": get_trace_id(),
        },
    )


def register_exception_handlers(app: FastAPI) -> None:
    """向 app 注册各类异常处理器（业务异常/校验错误/HTTP 异常/兜底异常）。"""

    @app.exception_handler(AppException)
    async def handle_app_exception(request: Request, exc: AppException) -> JSONResponse:
        """业务异常：直接使用异常自带的 HTTP 状态码、错误码与消息。"""
        return _error_response(exc.http_status, exc.code.value, exc.message)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        """请求参数校验失败：统一返回 400 + BAD_REQUEST。"""
        return _error_response(400, ErrorCode.BAD_REQUEST.value, "invalid request")

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        """HTTP 层异常：按状态码映射到 NOT_FOUND / BAD_REQUEST / INTERNAL。"""
        if exc.status_code == 404:
            code = ErrorCode.NOT_FOUND.value
        elif 400 <= exc.status_code < 500:
            code = ErrorCode.BAD_REQUEST.value
        else:
            code = ErrorCode.INTERNAL.value
        return _error_response(exc.status_code, code, "http error")

    @app.exception_handler(Exception)
    async def handle_unhandled(request: Request, exc: Exception) -> JSONResponse:
        """兜底异常：记录日志后返回 500 + INTERNAL，不向客户端泄露内部细节。"""
        logger.exception("unhandled error", trace_id=get_trace_id())
        return _error_response(500, ErrorCode.INTERNAL.value, "internal error")
