"""业务表 ORM 模型。

存放各领域在运行过程中产生的「业务数据」表（区别于 sync_cache 的「同步缓存」表）。
这些表由 Alembic 迁移管理，模型定义即表结构契约。
"""

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Index, Integer, JSON, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from shared.infrastructure.db.base import Base, utcnow


class Lead(Base):
    """销售线索（留资）。销售助手抽取联系方式后落库，并可能触发 VIP 上报。"""

    __tablename__ = "lead"

    lead_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    student_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    contact: Mapped[str] = mapped_column(String(64))  # 电话/微信
    direction: Mapped[str] = mapped_column(String(64))  # 一级方向（如 人工智能）
    position: Mapped[str | None] = mapped_column(String(64), nullable=True)  # 二级岗位
    remark: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str | None] = mapped_column(String(32), nullable=True)  # 来源渠道
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow)
    vip_reported: Mapped[bool | None] = mapped_column(Boolean, default=False)  # 是否已上报 VIP


class PracticeSession(Base):
    """一次练习 / 章节考试的会话（出题时创建，提交判分后更新）。"""

    __tablename__ = "practice_session"

    practice_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    student_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    course_id: Mapped[str | None] = mapped_column(String(64), nullable=True)  # 归属课程（学情聚合用）
    course_title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    video_ids: Mapped[list | None] = mapped_column(JSON, nullable=True)  # 本次覆盖的视频 id 列表
    started_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    total_score: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    status: Mapped[str | None] = mapped_column(String(16), nullable=True)
    session_type: Mapped[str | None] = mapped_column(String(16), nullable=True)  # practice / chapter_exam


class PracticeQuestion(Base):
    """练习/考试题目（出题后落库，判分与回顾据此读取）。"""

    __tablename__ = "practice_question"
    __table_args__ = (
        Index("ix_practice_question_video_type", "video_id", "question_type"),  # 按视频+题型复用查询
    )

    question_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    practice_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    video_id: Mapped[str | None] = mapped_column(String(64), nullable=True)  # 归属视频（合并出题为空）
    question_type: Mapped[str | None] = mapped_column(String(16), nullable=True)  # multi_choice / short_answer / code_fill / scenario
    content: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # 题干（含选项/代码/场景）
    reference_answer: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # 参考答案
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)  # 解析
    status: Mapped[str | None] = mapped_column(String(16), nullable=True)
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow)


class PracticeAnswer(Base):
    """学生作答记录（判分后落库，供回顾与学情分析）。"""

    __tablename__ = "practice_answer"

    answer_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    practice_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    question_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    student_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    answer_content: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # 内部作答结构（selected/answers/text）
    is_correct: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    score: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)  # 主观题点评
    answered_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow)
    order_index: Mapped[int | None] = mapped_column(Integer, nullable=True)


class ConversationMessage(Base):
    """会话消息（答疑/营销对话的持久化记录，支持分页历史与删除）。"""

    __tablename__ = "conversation_message"
    __table_args__ = (
        Index("ix_conversation_message_conv", "conversation_id"),  # 按会话查询消息
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),  # MySQL 用 BIGINT，SQLite 退化为 INTEGER
        primary_key=True,
        autoincrement=True,
    )
    message_id: Mapped[str] = mapped_column(String(64), unique=True)
    conversation_id: Mapped[str] = mapped_column(String(64))
    user_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    role: Mapped[str] = mapped_column(String(16))  # user / assistant
    message: Mapped[str] = mapped_column(Text)
    sources: Mapped[list | None] = mapped_column(JSON, nullable=True)  # 溯源引用（答疑）
    source: Mapped[str] = mapped_column(String(16))  # 来源上下文：sales / teaching
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow)
