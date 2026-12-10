"""智能助教领域端口（Port）。

定义答疑场景对外部能力的抽象：课件向量检索、会话记录持久化。
由基础设施层适配器实现（Milvus 检索、ConversationRepository）。
"""

from typing import Protocol

from contexts.teaching_assistant.domain.chunks import RetrievedChunk


class RetrievalPort(Protocol):
    """课件检索端口：对学员问题做向量检索。"""

    def search(self, question: str, top_k: int) -> list[RetrievedChunk]:
        """检索 top_k 条最相关的课件切片。"""


class ConversationRecordPort(Protocol):
    """会话记录端口：持久化答疑对话并支持分页查询 / 删除。"""

    def record_exchange(
        self,
        conversation_id: str,
        user_id: str | None,
        question: str,
        reply: str,
        sources: list[dict],
    ) -> None:
        """记录一轮问答（user + assistant 两条消息）。"""

    def list_conversations(
        self, user_id: str | None, limit: int, offset: int
    ) -> dict:
        """分页列出会话（按最近更新排序），返回 {items, total}。"""

    def list_messages(self, conversation_id: str, limit: int, offset: int) -> dict:
        """分页列出某会话的消息（新→旧按 offset 取页），返回 {items, total}。"""

    def delete_conversation(self, conversation_id: str, user_id: str | None) -> int:
        """删除某会话，返回删除的消息条数。"""
