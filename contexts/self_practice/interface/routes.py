"""自主练习 HTTP 路由层。

暴露练习闭环的完整 API：可练视频、开始/生成练习、章节考试、提交、批改、
历史回顾与单次详情。只做协议翻译，业务在 application 层。
"""

from fastapi import APIRouter, Depends

from contexts.self_practice.application.service import PracticeService
from contexts.self_practice.interface.dependencies import get_practice_service
from contexts.self_practice.interface.schemas import (
    GeneratePracticeRequest,
    GradePracticeRequest,
    StartChapterExamRequest,
    StartPracticeRequest,
    SubmitPracticeRequest,
)
from shared.infrastructure.observability.tracing import get_trace_id
from shared.infrastructure.web.response import ok

router = APIRouter(prefix="/api/v1/practice", tags=["practice"])


@router.get("/available-videos")
async def available_videos(
    studentId: str,
    chapterId: str,
    service: PracticeService = Depends(get_practice_service),
):
    """返回某章节下已完成的、可用于出题的视频列表。"""
    videos = service.available_videos(studentId, chapterId)
    return ok(data={"videos": videos}, trace_id=get_trace_id())


@router.post("/start")
async def start_practice(
    body: StartPracticeRequest,
    service: PracticeService = Depends(get_practice_service),
):
    """从已学视频开始一次练习（`confirm`/`regenerate` 控制复用旧题还是重出）。"""
    result = service.start_practice(body.studentId, body.chapterId, body.videoIds, body.confirm, body.regenerate)
    return ok(data=result, trace_id=get_trace_id())


@router.post("/generate")
async def generate_practice(
    body: GeneratePracticeRequest,
    service: PracticeService = Depends(get_practice_service),
):
    """从文档直读出题（不查库、不切片），生成一次练习。"""
    videos = [v.model_dump() for v in body.videos]
    result = service.generate_practice(
        body.studentId,
        body.courseDocument,
        videos,
        course_id=body.courseId,
        course_title=body.courseTitle,
    )
    return ok(data=result, trace_id=get_trace_id())


@router.post("/chapter-exam")
async def start_chapter_exam(
    body: StartChapterExamRequest,
    service: PracticeService = Depends(get_practice_service),
):
    """章节考试：融合章节视频要点后按固定题量出题。"""
    videos = [v.model_dump() for v in body.videos]
    result = service.start_chapter_exam(
        body.studentId,
        body.chapterId,
        videos,
        course_id=body.courseId,
        course_title=body.courseTitle,
    )
    return ok(data=result, trace_id=get_trace_id())


@router.post("/submit")
async def submit_practice(
    body: SubmitPracticeRequest,
    service: PracticeService = Depends(get_practice_service),
):
    """提交作答并判分（练习提交入口）。"""
    answers = [a.model_dump() for a in body.answers]
    result = service.submit_practice(body.practiceId, answers)
    return ok(data=result, trace_id=get_trace_id())


@router.post("/grade")
async def grade_practice(
    body: GradePracticeRequest,
    service: PracticeService = Depends(get_practice_service),
):
    """批改作答（独立批改入口，支持主观题人工/LLM 判分）。"""
    answers = [a.model_dump() for a in body.answers]
    result = service.grade_practice(body.practiceId, answers)
    return ok(data=result, trace_id=get_trace_id())


@router.get("/history")
async def practice_history(
    studentId: str,
    sessionType: str | None = None,
    service: PracticeService = Depends(get_practice_service),
):
    """练习历史（可按 `sessionType` 过滤练习/章节考试）。"""
    result = service.get_history(studentId, sessionType)
    return ok(data=result, trace_id=get_trace_id())


@router.get("/{practiceId}/resume")
async def resume_practice(
    practiceId: str,
    service: PracticeService = Depends(get_practice_service),
):
    """恢复未完成的练习/考试：按 practiceId 取回题目，供前端断点续做。"""
    result = service.resume_practice(practiceId)
    return ok(data=result, trace_id=get_trace_id())


@router.get("/{practiceId}")
async def get_practice(
    practiceId: str,
    service: PracticeService = Depends(get_practice_service),
):
    """单次练习详情/回顾。"""
    result = service.get_practice(practiceId)
    return ok(data=result, trace_id=get_trace_id())
