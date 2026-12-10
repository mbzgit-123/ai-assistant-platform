"""学情分析领域端口（Port）。

定义学情分析对外部只读数据源的抽象：学生选课/进度统计、答题记录。
学情分析只读消费这些数据，不产生写操作。
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass
class AnswerRecord:
    """一条答题记录（学情分析的最小数据单元）。"""

    question_type: str | None = None
    video_id: str | None = None
    course_id: str | None = None  # 归属课程（趋势/薄弱点按课程聚合）
    course_title: str | None = None
    is_correct: bool | None = None  # None 表示未判定（主观题可能无对错）
    score: float | None = None
    answered_at: datetime | None = None


class LearningDataPort(Protocol):
    """学情数据只读端口：从仓储/缓存表汇总学生学习数据。"""

    def enrolled_course_count(self, student_id: str) -> int:
        """已选课程数。"""

    def completed_video_count(self, student_id: str) -> int:
        """已完成视频数。"""

    def enrolled_video_count(self, student_id: str) -> int:
        """已选课程下的总视频数。"""

    def answer_records(self, student_id: str) -> list[AnswerRecord]:
        """学生全部答题记录（供画像/趋势/薄弱点计算）。"""

    def last_completed_at(self, student_id: str) -> datetime | None:
        """最近一次完成视频的时间（无则 None）。"""
