"""销售助手 HTTP 路由层。

只做「协议翻译」：把 HTTP 请求转成 application 层调用，再把结果包成统一响应或 SSE 流。
不包含任何业务判断。
"""

import json

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from contexts.sales_assistant.application.service import SalesChatService
from contexts.sales_assistant.interface.dependencies import get_sales_chat_service
from contexts.sales_assistant.interface.schemas import SalesChatRequest
from shared.infrastructure.observability.tracing import get_trace_id
from shared.infrastructure.web.response import ok

router = APIRouter(prefix="/api/v1/sales", tags=["sales"])


@router.post("/chat")
async def chat(
    body: SalesChatRequest,
    service: SalesChatService = Depends(get_sales_chat_service),
):
    """非流式对话：一次性返回完整回复，包装为统一 `{code, message, data, traceId}`。"""
    return ok(
        data=service.chat(body.conversationId, body.message, body.source),
        trace_id=get_trace_id(),
    )


@router.post("/chat/stream")
async def chat_stream(
    body: SalesChatRequest,
    service: SalesChatService = Depends(get_sales_chat_service),
):
    """流式对话：以 SSE（text/event-stream）逐条推送事件，供前端逐字渲染。"""

    def event_stream():
        for event in service.chat_stream(body.conversationId, body.message, body.source):
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")
