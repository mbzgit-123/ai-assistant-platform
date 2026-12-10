"""智能助教 HTTP 路由层。

只做协议翻译：请求/响应模型绑定、查询参数校验、统一响应包装与 SSE 流式输出。
会话历史（列表/消息）与删除接口也在此暴露。
"""

import json

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse

from contexts.teaching_assistant.application.service import TeachingAssistantService
from contexts.teaching_assistant.interface.dependencies import get_teaching_assistant_service
from contexts.teaching_assistant.interface.schemas import AskRequest
from shared.infrastructure.observability.tracing import get_trace_id
from shared.infrastructure.web.response import ok

router = APIRouter(prefix="/api/v1/teaching", tags=["teaching"])


@router.post("/ask")
async def ask(
    body: AskRequest,
    service: TeachingAssistantService = Depends(get_teaching_assistant_service),
):
    """非流式问答：返回完整回答 + 溯源，包装为统一响应。"""
    return ok(
        data=service.ask(body.question, body.studentId, body.conversationId),
        trace_id=get_trace_id(),
    )


@router.post("/ask/stream")
async def ask_stream(
    body: AskRequest,
    service: TeachingAssistantService = Depends(get_teaching_assistant_service),
):
    """流式问答：SSE 逐条推送事件，供前端逐字渲染。"""

    def event_stream():
        for event in service.ask_stream(body.question, body.studentId, body.conversationId):
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.get("/conversations")
async def list_conversations(
    userId: str = Query(...),
    limit: int = Query(10, ge=1, le=100),
    offset: int = Query(0, ge=0),
    service: TeachingAssistantService = Depends(get_teaching_assistant_service),
):
    """会话历史列表（分页）：按更新时间倒序返回 `{items, total}`。"""
    return ok(data=service.list_conversations(userId, limit, offset), trace_id=get_trace_id())


@router.get("/conversations/{conversationId}")
async def list_messages(
    conversationId: str,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    service: TeachingAssistantService = Depends(get_teaching_assistant_service),
):
    """某个会话的消息列表（分页，倒序取最新一页转正序返回）。"""
    return ok(data=service.list_messages(conversationId, limit, offset), trace_id=get_trace_id())


@router.delete("/conversations/{conversationId}")
async def delete_conversation(
    conversationId: str,
    userId: str = Query(...),
    service: TeachingAssistantService = Depends(get_teaching_assistant_service),
):
    """删除某个会话（按会话 + 用户双重校验，返回删除条数）。"""
    return ok(data=service.delete_conversation(conversationId, userId), trace_id=get_trace_id())
