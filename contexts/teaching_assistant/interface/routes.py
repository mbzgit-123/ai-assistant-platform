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
    return ok(
        data=service.ask(body.question, body.studentId, body.conversationId),
        trace_id=get_trace_id(),
    )


@router.post("/ask/stream")
async def ask_stream(
    body: AskRequest,
    service: TeachingAssistantService = Depends(get_teaching_assistant_service),
):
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
    return ok(data=service.list_conversations(userId, limit, offset), trace_id=get_trace_id())


@router.get("/conversations/{conversationId}")
async def list_messages(
    conversationId: str,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    service: TeachingAssistantService = Depends(get_teaching_assistant_service),
):
    return ok(data=service.list_messages(conversationId, limit, offset), trace_id=get_trace_id())


@router.delete("/conversations/{conversationId}")
async def delete_conversation(
    conversationId: str,
    userId: str = Query(...),
    service: TeachingAssistantService = Depends(get_teaching_assistant_service),
):
    return ok(data=service.delete_conversation(conversationId, userId), trace_id=get_trace_id())
