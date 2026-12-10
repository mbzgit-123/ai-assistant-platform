"""统一异常体系。

以 `AppException` 为基类，派生出带默认错误码与 HTTP 状态码的语义化异常。
领域/应用层抛出这些异常，接口层（`api/handlers.py`）统一捕获并转为标准响应体，
避免每个领域各自处理异常映射逻辑。
"""

from shared.common.exception.codes import ErrorCode


class AppException(Exception):
    """应用异常基类。

    携带业务错误码（`code`）与 HTTP 状态码（`http_status`），未显式传入时使用子类默认值。
    """

    default_code = ErrorCode.INTERNAL
    default_http_status = 500

    def __init__(
        self,
        message: str,
        code: ErrorCode | None = None,
        http_status: int | None = None,
    ):
        self.code = code if code is not None else self.default_code
        self.message = message
        self.http_status = http_status if http_status is not None else self.default_http_status
        super().__init__(message)


class BadRequestError(AppException):
    """客户端请求错误（参数校验失败、业务规则不满足等），HTTP 400。"""

    default_code = ErrorCode.BAD_REQUEST
    default_http_status = 400


class UnauthorizedError(AppException):
    """未认证（缺少或无效凭证），HTTP 401。"""

    default_code = ErrorCode.UNAUTHORIZED
    default_http_status = 401


class ForbiddenError(AppException):
    """已认证但无权限访问，HTTP 403。"""

    default_code = ErrorCode.FORBIDDEN
    default_http_status = 403


class NotFoundError(AppException):
    """请求的资源不存在，HTTP 404。"""

    default_code = ErrorCode.NOT_FOUND
    default_http_status = 404


class InternalError(AppException):
    """未知内部错误，HTTP 500。"""

    default_code = ErrorCode.INTERNAL
    default_http_status = 500


class LLMUnavailableError(AppException):
    """LLM 服务不可用，HTTP 503（对应 ErrorCode.LLM_UNAVAILABLE）。"""

    default_code = ErrorCode.LLM_UNAVAILABLE
    default_http_status = 503
