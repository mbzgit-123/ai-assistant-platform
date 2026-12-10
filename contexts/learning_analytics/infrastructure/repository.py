"""学情分析的只读数据仓储（实现 `LearningDataPort`）。

聚合来自同步缓存表（选课/章节/视频/学习进度）与练习表（答题记录）的数据，
为画像、趋势、薄弱点计算提供原始统计与明细。本仓储**只读**，不产生任何写操作。
"""

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from contexts.learning_analytics.domain.ports import AnswerRecord
from shared.infrastructure.db.models.business import (
    PracticeAnswer,
    PracticeQuestion,
    PracticeSession,
)
from shared.infrastructure.db.models.sync_cache import (
    Chapter,
    StudentCourse,
    StudentVideoProgress,
    Video,
)


class LearningRepository:
    """学情数据仓储：绑定一个 SQLAlchemy Session，仅提供读查询。"""

    def __init__(self, session: Session):
        self._session = session

    def enrolled_course_count(self, student_id: str) -> int:
        """已选课程数（`StudentCourse` 中该学生的记录条数）。"""
        stmt = select(func.count()).select_from(StudentCourse).where(
            StudentCourse.student_id == student_id
        )
        return self._session.execute(stmt).scalar_one()

    def completed_video_count(self, student_id: str) -> int:
        """已完成视频数（`StudentVideoProgress.completed_at` 非空）。"""
        stmt = select(func.count()).select_from(StudentVideoProgress).where(
            StudentVideoProgress.student_id == student_id,
            StudentVideoProgress.completed_at.isnot(None),
        )
        return self._session.execute(stmt).scalar_one()

    def enrolled_video_count(self, student_id: str) -> int:
        """已选课程下的总视频数（选课 → 章节 → 视频三级 join 去重计数）。"""
        stmt = (
            select(func.count(func.distinct(Video.video_id)))
            .select_from(StudentCourse)
            .join(Chapter, Chapter.course_id == StudentCourse.course_id)
            .join(Video, Video.chapter_id == Chapter.chapter_id)
            .where(StudentCourse.student_id == student_id)
        )
        return self._session.execute(stmt).scalar_one()

    def answer_records(self, student_id: str) -> list[AnswerRecord]:
        """学生全部答题记录（联答题→题目→会话，映射为领域 `AnswerRecord`）。"""
        stmt = (
            select(
                PracticeQuestion.question_type,
                PracticeQuestion.video_id,
                PracticeSession.course_id,
                PracticeSession.course_title,
                PracticeAnswer.is_correct,
                PracticeAnswer.score,
                PracticeAnswer.answered_at,
            )
            .select_from(PracticeAnswer)
            .join(PracticeQuestion, PracticeQuestion.question_id == PracticeAnswer.question_id)
            .join(PracticeSession, PracticeSession.practice_id == PracticeAnswer.practice_id)
            .where(PracticeAnswer.student_id == student_id)
        )
        rows = self._session.execute(stmt).all()
        return [
            AnswerRecord(
                question_type=r.question_type,
                video_id=r.video_id,
                course_id=r.course_id,
                course_title=r.course_title,
                is_correct=r.is_correct,
                score=float(r.score) if r.score is not None else None,
                answered_at=r.answered_at,
            )
            for r in rows
        ]

    def last_completed_at(self, student_id: str) -> datetime | None:
        """最近一次完成视频的时间（无完成记录返回 None）。"""
        stmt = select(func.max(StudentVideoProgress.completed_at)).where(
            StudentVideoProgress.student_id == student_id
        )
        return self._session.execute(stmt).scalar_one_or_none()
