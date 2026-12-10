"""会话记忆端口（Port）。

提供短生命周期键值记忆的抽象，供多轮对话保存会话状态（如销售助手的「方向/岗位」）。
实现类 `InMemoryStore` 为进程内实现；未来可换 Redis 等而不影响业务代码。
"""

from typing import Any, Protocol


class MemoryPort(Protocol):
    """键值记忆端口协议，支持 TTL 过期。"""

    def set(self, key: str, value: Any, ttl_seconds: int | None = None) -> None:
        """写入键值；ttl_seconds 为 None 表示不过期。"""

    def get(self, key: str, default: Any = None) -> Any:
        """读取键值；键不存在或已过期时返回 default。"""

    def delete(self, key: str) -> None:
        """删除指定键。"""
