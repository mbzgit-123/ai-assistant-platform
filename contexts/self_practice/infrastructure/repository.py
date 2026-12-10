"""自主练习的持久化仓储。

管理练习闭环的三张表：练习会话（PracticeSession）、题目（PracticeQuestion）、
答题（PracticeAnswer）。既支持读已学视频、查历史题目，也支持出题/批改结果的落库。
"""

import uuid

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from contexts.self_practice.domain.ports import GradeResult, Question
from shared.infrastructure.db.base import china_today_start_utc, utcnow
from shared.infrastructure.db.models.business import (
    PracticeAnswer,
    PracticeQuestion,
    PracticeSession,
)
from shared.infrastructure.db.models.sync_cache import StudentVideoProgress, Video


class PracticeRepository:
    """练习数据仓储：绑定一个 SQLAlchemy Session。"""

    def __init__(self, session: Session):
        self._session = session

    def list_completed_videos(self, student_id: str, chapter_id: str) -> list[dict]:
        """某学生在某章节下已完成的视频（用于「从已学视频出题」）。"""
        stmt = (
            select(Video)
            .join(StudentVideoProgress, StudentVideoProgress.video_id == Video.video_id)
            .where(
                StudentVideoProgress.student_id == student_id,
                StudentVideoProgress.completed_at.isnot(None),
                Video.chapter_id == chapter_id,
            )
        )
        videos = self._session.scalars(stmt).all()
        return [
            {"videoId": v.video_id, "title": v.title, "durationSeconds": v.duration_seconds}
            for v in videos
        ]

    def get_video_durations(self, video_ids: list[str]) -> dict[str, int]:
        """批量查视频时长（秒），供「按时长规划题量」使用。"""
        if not video_ids:
            return {}
        stmt = select(Video).where(Video.video_id.in_(video_ids))
        videos = self._session.scalars(stmt).all()
        return {v.video_id: v.duration_seconds for v in videos if v.duration_seconds is not None}

    def find_questions_by_video(self, video_id: str) -> list[Question]:
        """按视频查历史 active 题目（复用旧题，避免重复出题）。"""
        stmt = select(PracticeQuestion).where(
            PracticeQuestion.video_id == video_id,
            PracticeQuestion.status == "active",
        )
        rows = self._session.scalars(stmt).all()
        return [self._to_question(r) for r in rows]

    def save_session(
        self,
        practice_id: str,
        student_id: str,
        video_ids: list[str],
        course_id: str | None = None,
        course_title: str | None = None,
        session_type: str = "practice",
    ) -> None:
        """新建一条练习会话（状态 `in_progress`），`session_type` 区分练习/章节考试。"""
        self._session.add(
            PracticeSession(
                practice_id=practice_id,
                student_id=student_id,
                course_id=course_id,
                course_title=course_title,
                video_ids=video_ids,
                session_type=session_type,
                status="in_progress",
            )
        )
        self._session.commit()

    def count_today_sessions(self, student_id: str, session_type: str) -> int:
        """统计某个类型今日（中国时区自然日）已开始的会话数，用于每日限额。"""
        stmt = (
            select(func.count())
            .select_from(PracticeSession)
            .where(
                PracticeSession.student_id == student_id,
                PracticeSession.session_type == session_type,
                PracticeSession.started_at >= china_today_start_utc(),
            )
        )
        return self._session.scalar(stmt) or 0

    def save_questions(self, practice_id: str, questions: list[Question]) -> None:
        """批量落库题目（出题结果 → PracticeQuestion）。"""
        for q in questions:
            self._session.add(
                PracticeQuestion(
                    question_id=q.question_id,
                    practice_id=practice_id,
                    video_id=q.video_id,
                    question_type=q.question_type,
                    content=q.content,
                    reference_answer=q.reference_answer,
                    explanation=q.explanation,
                    status="active",
                )
            )
        self._session.commit()

    def archive_questions(self, question_ids: list[str]) -> None:
        """把被复用的旧题标记为 `reused`（归档）。

        复用旧题时会给快照分配新 question_id 落库，旧题若仍保持 active，
        `find_questions_by_video`（只查 active）会累积到多份。归档后每个视频
        始终只有一份 active 题，复用查询稳定。
        """
        if not question_ids:
            return
        stmt = (
            update(PracticeQuestion)
            .where(PracticeQuestion.question_id.in_(question_ids))
            .values(status="reused")
        )
        self._session.execute(stmt)
        self._session.commit()

    def save_answers(
        self,
        practice_id: str,
        student_id: str | None,
        answers: list[tuple[Question, dict, GradeResult]],
    ) -> None:
        """批量落库答题结果（题目 + 学生作答 + 判分，按顺序保留 order_index）。"""
        for idx, (question, answer_content, grade) in enumerate(answers):
            self._session.add(
                PracticeAnswer(
                    answer_id="a_" + uuid.uuid4().hex[:12],
                    practice_id=practice_id,
                    question_id=question.question_id,
                    student_id=student_id,
                    answer_content=answer_content,
                    is_correct=grade.is_correct,
                    score=grade.score,
                    feedback=grade.feedback,
                    order_index=idx,
                )
            )
        self._session.commit()

    def get_question(self, question_id: str) -> Question | None:
        """按 id 取单题，映射为领域 `Question`；不存在返回 None。"""
        row = self._session.get(PracticeQuestion, question_id)
        if row is None:
            return None
        return self._to_question(row)

    def get_session_student_id(self, practice_id: str) -> str | None:
        """取练习会话归属的学生 id（用于提交/批改时的归属校验）。"""
        session = self._session.get(PracticeSession, practice_id)
        return session.student_id if session else None

    def get_session(self, practice_id: str) -> PracticeSession | None:
        """按 id 取练习会话（用于状态判断与恢复），不存在返回 None。"""
        return self._session.get(PracticeSession, practice_id)

    def get_session_questions(self, practice_id: str) -> list[Question]:
        """按会话取全部题目（未提交时恢复题卷用），按创建时间升序。"""
        stmt = (
            select(PracticeQuestion)
            .where(PracticeQuestion.practice_id == practice_id)
            .order_by(PracticeQuestion.created_at.asc())
        )
        rows = self._session.scalars(stmt).all()
        return [self._to_question(r) for r in rows]

    def mark_session_submitted(self, practice_id: str, total_score: float) -> None:
        """标记会话已提交：写入状态/提交时间/总分。"""
        session = self._session.get(PracticeSession, practice_id)
        if session is None:
            return
        session.status = "submitted"
        session.submitted_at = utcnow()
        session.total_score = total_score
        self._session.commit()

    def list_sessions(self, student_id: str, session_type: str | None = None) -> list[dict]:
        """按学生列出练习历史（按开始时间倒序，可选的 `session_type` 过滤）。"""
        stmt = (
            select(PracticeSession)
            .where(PracticeSession.student_id == student_id)
            .order_by(PracticeSession.started_at.desc())
        )
        if session_type is not None:
            stmt = stmt.where(PracticeSession.session_type == session_type)
        sessions = self._session.scalars(stmt).all()
        return [
            {
                "practiceId": s.practice_id,
                "startedAt": s.started_at,
                "status": s.status,
                "sessionType": s.session_type,
                "courseTitle": s.course_title,
                "totalScore": float(s.total_score) if s.total_score is not None else 0.0,
                "questionCount": self._count_questions(s.practice_id),
            }
            for s in sessions
        ]

    def _count_questions(self, practice_id: str) -> int:
        """统计某次练习的答题条数（作为题量）。"""
        stmt = select(PracticeAnswer).where(PracticeAnswer.practice_id == practice_id)
        return len(self._session.scalars(stmt).all())

    def get_practice_result(self, practice_id: str) -> dict | None:
        """取某次练习的完整回顾：汇总统计 + 每题判分明细；不存在返回 None。"""
        session = self._session.get(PracticeSession, practice_id)
        if session is None:
            return None
        stmt = (
            select(PracticeAnswer)
            .where(PracticeAnswer.practice_id == practice_id)
            .order_by(PracticeAnswer.order_index.asc())
        )
        answers = self._session.scalars(stmt).all()
        results = []
        total = len(answers)
        correct = 0
        score = 0.0
        for a in answers:
            question = self._session.get(PracticeQuestion, a.question_id)
            if a.is_correct:
                correct += 1
            score += float(a.score or 0.0)
            results.append(
                {
                    "questionId": a.question_id,
                    "questionType": question.question_type if question else None,
                    "content": question.content if question else None,
                    "answerContent": a.answer_content,
                    "isCorrect": bool(a.is_correct),
                    "score": float(a.score or 0.0),
                    "referenceAnswer": question.reference_answer if question else None,
                    "explanation": question.explanation if question else None,
                    "feedback": a.feedback,
                }
            )
        return {
            "practiceId": practice_id,
            "submittedAt": session.submitted_at,
            "summary": {"total": total, "correct": correct, "score": score},
            "results": results,
        }

    def _to_question(self, row: PracticeQuestion) -> Question:
        """把 ORM 题目行映射为领域 `Question`（字段兜底空值）。"""
        return Question(
            question_id=row.question_id,
            video_id=row.video_id or "",
            question_type=row.question_type or "",
            content=row.content or {},
            reference_answer=row.reference_answer or {},
            explanation=row.explanation or "",
        )
