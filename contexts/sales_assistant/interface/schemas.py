"""销售助手接口层请求/响应模型（Pydantic schema）。

仅承载 HTTP 入参校验与反序列化，业务语义下沉到 application 层。
"""

from pydantic import BaseModel


class SalesChatRequest(BaseModel):
    """销售对话请求体（非流式 `/chat` 与流式 `/chat/stream` 共用）。

    - conversationId：多轮会话 id，前端首次不传、后续回传服务端生成值。
    - message：用户本轮输入（必填）。
    - source：流量来源标识，默认 `web`，用于线索留资归因。
    """

    conversationId: str | None = None
    message: str
    source: str = "web"
