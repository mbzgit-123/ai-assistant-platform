"""进程内键值记忆实现。

`InMemoryStore` 实现 `MemoryPort`：数据只存活于当前进程，进程重启即清空，
适用于会话状态这类无需持久化的短生命周期记忆。用单调时钟计算过期时间。
"""

import time
from typing import Any


class InMemoryStore:
    """进程内 KV 存储，支持 TTL 过期（惰性删除）。"""

    def __init__(self):
        # value -> (值, 过期时刻单调时钟秒数；None 表示永不过期)
        self._store: dict[str, tuple[Any, float | None]] = {}

    def set(self, key: str, value: Any, ttl_seconds: int | None = None) -> None:
        """写入键值；ttl_seconds 为 None 表示永不过期。"""
        expire_at = time.monotonic() + ttl_seconds if ttl_seconds is not None else None
        self._store[key] = (value, expire_at)

    def get(self, key: str, default: Any = None) -> Any:
        """读取键值；不存在或已过期返回 default（过期项惰性删除）。"""
        if key not in self._store:
            return default
        value, expire_at = self._store[key]
        if expire_at is not None and time.monotonic() >= expire_at:
            del self._store[key]
            return default
        return value

    def delete(self, key: str) -> None:
        """删除指定键（不存在则忽略）。"""
        self._store.pop(key, None)
