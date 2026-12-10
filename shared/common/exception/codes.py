"""统一错误码定义。

采用「业务码 + HTTP 语义」的编码方式：前 3 位对齐 HTTP 状态码（如 400/401/404/500），
后 2 位为细分位。所有领域通过 `ErrorCode` 表达业务错误，由接口层统一映射为 HTTP 状态码
与响应体 `{code, message, data}` 中的 code 字段。
"""

from enum import IntEnum


class ErrorCode(IntEnum):
    """全局错误码枚举。

    约定：0 表示成功；4xxxx 表示客户端错误（可按需扩展细分位）；5xxxx 表示服务端错误。
    """

    SUCCESS = 0
    BAD_REQUEST = 40000  # 参数/业务校验失败
    UNAUTHORIZED = 40100  # 未认证
    FORBIDDEN = 40300  # 已认证但无权限
    NOT_FOUND = 40400  # 资源不存在
    INTERNAL = 50000  # 未知内部错误
    LLM_UNAVAILABLE = 50001  # LLM 服务不可用
