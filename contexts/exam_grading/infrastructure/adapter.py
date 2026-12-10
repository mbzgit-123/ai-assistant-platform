"""批改生产者适配器：实现 `self_practice` 定义的 `GradingPort`。

客观题（不定项/代码填空）走领域纯函数确定性判分，主观题交给 LLM 点评打分。
它是练习闭环的「生产者」，依赖方向只能指向 `shared` + `self_practice.domain.ports`。
"""

import json

from sqlalchemy.orm import Session

# cd 测试
from contexts.exam_grading.domain.grading import grade_code_fill, grade_multi_choice
from contexts.self_practice.domain.ports import GradeResult, Question
from shared.infrastructure.llm.port import LLMPort
from shared.infrastructure.observability.logging import get_logger

logger = get_logger(__name__)

_GRADING_SYSTEM_PROMPT = (
    "你是作业批改 Agent。根据参考答案要点，对学生的作答进行点评和打分。"
    "只输出一个 JSON 对象，不要输出任何其它文字或 markdown，字段："
    '"is_correct" 布尔值（作答是否基本正确）；'
    '"score" 0~1 之间的小数，1 表示完全正确、0 表示完全错误，按要点命中比例给分；'
    '"feedback" 一句话中文点评，针对学生作答指出优点与不足。'
)


class GradingAdapter:
    """批改适配器：客观题确定性判分，主观题走 LLM。"""

    def __init__(self, session: Session, llm: LLMPort):
        self._session = session
        self._llm = llm

    def grade(self, question: Question, answer_content: dict) -> GradeResult:
        """对一道题的学生作答判分，按题型分派到客观题规则或 LLM 主观判分。"""
        if question.question_type == "multi_choice":
            correct, score = grade_multi_choice(
                answer_content, question.reference_answer
            )
            return GradeResult(correct, score, "正确" if correct else "错误")
        if question.question_type == "code_fill":
            correct, score = grade_code_fill(answer_content, question.reference_answer)
            return GradeResult(correct, score, "正确" if correct else "错误")
        return self._grade_subjective(question, answer_content)

    def _grade_subjective(
        self, question: Question, answer_content: dict
    ) -> GradeResult:
        prompt = self._build_prompt(question, answer_content)
        for _ in range(2):  # 初次 + 重试一次
            result = self._llm.chat(prompt)
            try:
                data = json.loads(result.content)
            except (ValueError, TypeError):
                continue
            if isinstance(data, dict):
                score = max(0.0, min(1.0, float(data.get("score", 0.0))))
                return GradeResult(
                    is_correct=bool(data.get("is_correct", False)),
                    score=score,
                    feedback=str(data.get("feedback", "")),
                )
        logger.warning("grading_failed", question_id=question.question_id)
        return GradeResult(False, 0.0, "转人工批改")

    def _build_prompt(
        self, question: Question, answer_content: dict
    ) -> list[dict[str, str]]:
        payload = json.dumps(
            {
                "question_type": question.question_type,
                "content": question.content,
                "reference_answer": question.reference_answer,
                "answer": answer_content,
            },
            ensure_ascii=False,
        )
        return [
            {"role": "system", "content": _GRADING_SYSTEM_PROMPT},
            {"role": "user", "content": payload},
        ]
