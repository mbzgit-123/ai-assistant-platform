"""健康检查路由：供 nginx / 负载均衡 / 容器探活使用。"""

from fastapi import APIRouter

from shared.infrastructure.observability.tracing import get_trace_id
from shared.infrastructure.web.response import ok

router = APIRouter()


@router.get("/health")
async def health():
    """存活探针：进程在运行即返回 ok。"""
    return ok(data={"status": "ok"}, trace_id=get_trace_id())


@router.get("/ready")
async def ready():
    """就绪探针：服务可对外提供服务即返回 ready。"""
    return ok(data={"status": "ready"}, trace_id=get_trace_id())
