"""自主练习领域端口（Port）。

这是练习闭环的**契约核心**：`self_practice` 作为编排者，在这里定义出题与批改两个端口，
由 `exam_paper_generation` / `exam_grading` 两个生产者上下文实现（消费者驱动契约）。
生产者的依赖方向只能指向本文件（+ shared），禁止反向。
"""

from dataclasses import dataclass
from typing import Protocol


@dataclass
class Question:
    """一道题目（出题生产者产出、练习编排者消费的共享类型）。"""

    question_id: str
    video_id: str  # 归属视频；合并出题/章节考试时为空串
    question_type: str  # multi_choice | short_answer | scenario | code_fill
    content: dict  # 题干（含 stem/options/code/scenario 等，按题型不同）
    reference_answer: dict  # 参考答案（correct/points/answers 等）
    explanation: str  # 解析


@dataclass
class GradeResult:
    """一道题的判分结果。"""

    is_correct: bool
    score: float  # 0~1 之间
    feedback: str  # 点评/反馈


class QuestionGenerationPort(Protocol):
    """出题端口：由 `exam_paper_generation` 实现。"""

    def plan_counts(self, video_ids: list[str]) -> dict[str, int]:
        """按视频时长规划每个视频的默认题量，返回 {video_id: 题数}。"""

    def generate_by_video(self, video_id: str, count: int) -> list[Question]:
        """按单个视频（锚点切片内容）生成 count 道题。"""

    def generate_from_document(self, course_document: str) -> list[Question]:
        """由前端传入的文档直读出题（不查库、不切片）。"""

    def generate_chapter_exam(self, course_document: str) -> list[Question]:
        """章节考试：对融合后的章节文档按固定 20/5/1/1 出题。"""


class GradingPort(Protocol):
    """批改端口：由 `exam_grading` 实现。"""

    def grade(self, question: Question, answer_content: dict) -> GradeResult:
        """对一道题的学生作答判分。"""
