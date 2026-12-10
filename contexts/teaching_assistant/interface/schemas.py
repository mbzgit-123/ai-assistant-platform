"""智能助教接口层请求模型（Pydantic schema）。"""

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    """提问请求体（非流式 `/ask` 与流式 `/ask/stream` 共用）。

    - question：用户问题（至少 1 字符）。
    - studentId：提问学生 id，用于会话归属/历史查询。
    - conversationId：会话 id，前端首问不传、后续回传服务端生成值。
    """

    question: str = Field(min_length=1)
    studentId: str | None = None
    conversationId: str | None = None
