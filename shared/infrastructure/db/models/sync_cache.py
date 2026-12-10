"""同步缓存表 ORM 模型。

存放从外部教育平台同步过来的「基础数据」表（课程、章节、视频、学生、学习进度等），
由同步任务写入、各领域只读使用——例如出题直读章节/视频内容，学情分析只读学习进度。
"""

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Integer, Numeric, String, Text
from sqlalchemy.dialects.mysql import LONGTEXT
from sqlalchemy.orm import Mapped, mapped_column

from shared.infrastructure.db.base import Base, utcnow


class Course(Base):
    """课程（同步自外部平台）。"""

    __tablename__ = "course"

    course_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    category_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    name: Mapped[str] = mapped_column(String(256))
    price: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    duration_hours: Mapped[int | None] = mapped_column(Integer, nullable=True)
    highlights: Mapped[str | None] = mapped_column(Text, nullable=True)  # 课程亮点
    direction: Mapped[str | None] = mapped_column(String(64), nullable=True)  # 一级方向
    position: Mapped[str | None] = mapped_column(String(64), nullable=True)  # 二级岗位
    synced_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow)


class Chapter(Base):
    """章节（含 Markdown 课件正文，出题/答疑的知识来源）。"""

    __tablename__ = "chapter"

    chapter_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    course_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    document_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    title: Mapped[str] = mapped_column(String(256))
    content_md: Mapped[str | None] = mapped_column(
        Text().with_variant(LONGTEXT(), "mysql"), nullable=True  # 章节 Markdown 全文，MySQL 用 LONGTEXT
    )
    synced_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow)


class Video(Base):
    """视频（章节下的子视频，含时长，用于出题按时长定题量）。"""

    __tablename__ = "video"

    video_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    chapter_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    title: Mapped[str] = mapped_column(String(256))
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    mp4_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    sort_order: Mapped[int | None] = mapped_column(Integer, nullable=True)
    synced_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow)


class VideoAnnotation(Base):
    """视频内容标注（用首/尾句锚定视频在章节正文中的内容区间，供出题切片）。"""

    __tablename__ = "video_annotation"

    video_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    chapter_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    start_sentence: Mapped[str | None] = mapped_column(Text, nullable=True)  # 起始锚点句
    end_sentence: Mapped[str | None] = mapped_column(Text, nullable=True)  # 结束锚点句
    fallback_range: Mapped[str | None] = mapped_column(String(64), nullable=True)  # 兜底：标题区间 "起~止"
    annotated_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    annotated_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow)


class Student(Base):
    """学生（同步自外部平台）。"""

    __tablename__ = "student"

    student_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    education: Mapped[str | None] = mapped_column(String(32), nullable=True)  # 学历
    major: Mapped[str | None] = mapped_column(String(64), nullable=True)  # 专业
    vip_flag: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    synced_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow)


class StudentCourse(Base):
    """学生选课关系（学情分析据此统计选课数）。"""

    __tablename__ = "student_course"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    student_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    course_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    purchased_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow)


class StudentVideoProgress(Base):
    """学生视频学习进度（练习准入据此判断「已完成视频」，学情分析据此统计完成数）。"""

    __tablename__ = "student_video_progress"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    student_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    video_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    chapter_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)  # 完成时间（非空即已完成）
    synced_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow)
