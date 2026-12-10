"""自主练习的依赖装配（组合根）。

`self_practice` 是练习闭环的编排者，这里把两个生产者适配器（出题、批改）
与本上下文仓储组装进 `PracticeService`，实现消费者驱动契约的注入。
"""

from fastapi import Depends
from sqlalchemy.orm import Session

from contexts.exam_grading.infrastructure.adapter import GradingAdapter
from contexts.exam_paper_generation.infrastructure.adapter import QuestionGenerationAdapter
from contexts.self_practice.application.service import PracticeService
from contexts.self_practice.infrastructure.repository import PracticeRepository
from shared.infrastructure.config import get_settings
from shared.infrastructure.db.session import get_session
from shared.infrastructure.llm.factory import get_llm


def get_practice_service(session: Session = Depends(get_session)) -> PracticeService:
    """构造练习服务：注入出题/批改两个生产者适配器 + 本上下文仓储。"""
    llm = get_llm(get_settings())
    return PracticeService(
        QuestionGenerationAdapter(session, llm),
        GradingAdapter(session, llm),
        PracticeRepository(session),
    )
