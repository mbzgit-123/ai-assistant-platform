"""销售助手的持久化仓储。

实现线索（Lead）的落库。销售助手只有「留资写线索」这一个持久化需求，
课程/FAQ 数据走外部接口与向量库，故仓储保持轻量。
"""

import uuid

from sqlalchemy.orm import Session

from shared.infrastructure.db.models.business import Lead


class SalesRepository:
    """销售数据仓储：负责线索的写入。"""

    def __init__(self, session: Session):
        self._session = session

    def save_lead(
        self,
        contact: str,
        direction: str,
        position: str | None,
        remark: str | None,
        source: str,
    ) -> Lead:
        """保存一条留资线索并返回（内部生成 lead_id 并 commit）。"""
        lead = Lead(
            lead_id="lead_" + uuid.uuid4().hex[:12],
            contact=contact,
            direction=direction,
            position=position,
            remark=remark,
            source=source,
        )
        self._session.add(lead)
        self._session.commit()
        return lead
