"""销售助手领域端口（Port）。

定义销售助手对外部能力的抽象：VIP 线索上报、FAQ 知识库检索、课程分类目录。
由基础设施层适配器实现，应用层只面向这些端口编程。
"""

from typing import Protocol

from contexts.sales_assistant.domain.catalog import CourseInfo, SubjectNode
from contexts.sales_assistant.domain.faq import FaqHit
from shared.infrastructure.db.models.business import Lead


class VipReportPort(Protocol):
    """VIP 线索上报端口：留资成功后把线索上报给外部系统。"""

    def report_vip(self, lead: Lead) -> bool:
        """上报线索，返回是否成功。"""


class KnowledgeBasePort(Protocol):
    """FAQ 知识库检索端口：对用户问题做语义检索。"""

    def search(self, question: str, top_k: int = 4) -> list[FaqHit]:
        """按问题检索 top_k 条最相关的 FAQ 片段（按分数降序）。"""


class CourseCatalogPort(Protocol):
    """课程分类目录端口：对接外部教育平台的课程分类接口。"""

    def get_subject_tree(self) -> list[SubjectNode]:
        """返回学科分类树（一级 + 二级）。"""

    def get_courses(self, subject_id: str, subject_parent_id: str) -> list[CourseInfo]:
        """按二级 id + 一级 id 查询课程列表。"""
