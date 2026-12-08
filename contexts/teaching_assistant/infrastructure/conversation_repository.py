import uuid

from sqlalchemy import and_, delete, func, select
from sqlalchemy.orm import Session

from shared.infrastructure.db.models.business import ConversationMessage


class ConversationRepository:
    def __init__(self, session: Session):
        self._session = session

    def record_exchange(
        self,
        conversation_id: str,
        user_id: str | None,
        question: str,
        reply: str,
        sources: list[dict],
    ) -> None:
        self._session.add(
            ConversationMessage(
                message_id="msg_" + uuid.uuid4().hex[:12],
                conversation_id=conversation_id,
                user_id=user_id,
                role="user",
                message=question,
                sources=None,
                source="teaching",
            )
        )
        self._session.add(
            ConversationMessage(
                message_id="msg_" + uuid.uuid4().hex[:12],
                conversation_id=conversation_id,
                user_id=user_id,
                role="assistant",
                message=reply,
                sources=sources,
                source="teaching",
            )
        )
        self._session.commit()

    def list_conversations(
        self, user_id: str | None, limit: int = 10, offset: int = 0
    ) -> dict:
        base = and_(
            ConversationMessage.source == "teaching",
            ConversationMessage.user_id == user_id,
        )
        # 会话分页：按每个会话最后一条消息 id 倒序，再聚合统计条数
        page_stmt = (
            select(
                ConversationMessage.conversation_id.label("conversation_id"),
                func.max(ConversationMessage.id).label("last_id"),
                func.count(ConversationMessage.id).label("message_count"),
            )
            .where(base)
            .group_by(ConversationMessage.conversation_id)
            .order_by(func.max(ConversationMessage.id).desc())
            .limit(limit)
            .offset(offset)
        )
        page_rows = list(self._session.execute(page_stmt).all())

        total = self._session.execute(
            select(func.count(func.distinct(ConversationMessage.conversation_id))).where(base)
        ).scalar_one()

        if not page_rows:
            return {"items": [], "total": total}

        conv_ids = [r.conversation_id for r in page_rows]
        last_ids = [r.last_id for r in page_rows]

        # 每会话第一条用户消息作为标题
        first_user: dict[str, str] = {}
        title_stmt = (
            select(ConversationMessage.conversation_id, ConversationMessage.message)
            .where(
                ConversationMessage.conversation_id.in_(conv_ids),
                ConversationMessage.role == "user",
            )
            .order_by(ConversationMessage.id.asc())
        )
        for conv_id, msg in self._session.execute(title_stmt).all():
            first_user.setdefault(conv_id, msg)

        # 每会话最后一条消息（含时间）
        last_stmt = select(
            ConversationMessage.id,
            ConversationMessage.message,
            ConversationMessage.created_at,
        ).where(ConversationMessage.id.in_(last_ids))
        last_by_id = {row.id: row for row in self._session.execute(last_stmt).all()}

        items = []
        for r in page_rows:
            last = last_by_id.get(r.last_id)
            items.append(
                {
                    "conversationId": r.conversation_id,
                    "title": (first_user.get(r.conversation_id) or "")[:50],
                    "lastMessage": (last.message if last else "")[:50],
                    "messageCount": r.message_count,
                    "updatedAt": last.created_at.isoformat() if last and last.created_at else None,
                }
            )
        return {"items": items, "total": total}

    def delete_conversation(self, conversation_id: str, user_id: str | None) -> int:
        """删除某个会话的全部消息（按会话 + 用户 + 来源三重限定，防止越权删他人会话）。"""
        stmt = delete(ConversationMessage).where(
            ConversationMessage.conversation_id == conversation_id,
            ConversationMessage.user_id == user_id,
            ConversationMessage.source == "teaching",
        )
        result = self._session.execute(stmt)
        self._session.commit()
        return result.rowcount

    def list_messages(
        self, conversation_id: str, limit: int = 50, offset: int = 0
    ) -> dict:
        base = ConversationMessage.conversation_id == conversation_id
        total = self._session.execute(
            select(func.count(ConversationMessage.id)).where(base)
        ).scalar_one()

        # 倒序取最新一页，再转正序返回（前端按 offset 加载更早消息）
        stmt = (
            select(ConversationMessage)
            .where(base)
            .order_by(ConversationMessage.id.desc())
            .limit(limit)
            .offset(offset)
        )
        rows = list(self._session.execute(stmt).scalars().all())
        rows.reverse()
        items = [
            {
                "role": r.role,
                "content": r.message,
                "sources": r.sources,
                "createdAt": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ]
        return {"items": items, "total": total}
