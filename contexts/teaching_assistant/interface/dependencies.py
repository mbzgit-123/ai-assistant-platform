"""智能助教的依赖装配（组合根）。

把 `TeachingAssistantService` 所需的 LLM、检索器（Milvus 单例）与会话记录仓储组装起来。
检索器进程级懒加载，避免每次请求重建 BGE-M3 / Milvus 集合。
"""

from fastapi import Depends
from sqlalchemy.orm import Session

from contexts.teaching_assistant.application.service import TeachingAssistantService
from contexts.teaching_assistant.infrastructure.conversation_repository import ConversationRepository
from contexts.teaching_assistant.infrastructure.knowledge_base import (
    MilvusKnowledgeBase,
    default_milvus_uri,
)
from shared.infrastructure.config import get_settings
from shared.infrastructure.db.session import get_session
from shared.infrastructure.embeddings import get_embeddings
from shared.infrastructure.llm.factory import get_llm

_retrieval: MilvusKnowledgeBase | None = None


def _get_retrieval() -> MilvusKnowledgeBase:
    """懒加载 BGE-M3 + Milvus 检索单例（进程常驻，实例化即 load 集合）。"""
    global _retrieval
    if _retrieval is None:
        settings = get_settings()
        _retrieval = MilvusKnowledgeBase(
            uri=default_milvus_uri(),
            embedding=get_embeddings(settings),
            retrieval_mode=settings.retrieval_mode,
            top_k=5,
        )
    return _retrieval


def get_teaching_assistant_service(session: Session = Depends(get_session)) -> TeachingAssistantService:
    """构造助教服务：每请求一个新的会话记录仓储 session，LLM/检索复用单例。"""
    llm = get_llm(get_settings())
    return TeachingAssistantService(
        llm=llm,
        retrieval=_get_retrieval(),
        conversation_record=ConversationRepository(session),
    )
