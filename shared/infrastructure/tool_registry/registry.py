"""工具注册表（预留能力）。

按业务上下文（context）隔离注册可调用工具，为未来 Function Calling / 插件机制预留。
当前项目未使用，但保留统一注册入口，避免各领域各自实现工具管理。
"""

from collections.abc import Callable


class ToolRegistry:
    """按业务上下文（context）隔离的工具注册表。"""

    def __init__(self) -> None:
        # context -> {工具名 -> 可调用对象}
        self._tools: dict[str, dict[str, Callable]] = {}

    def register(self, context: str, name: str, fn: Callable) -> None:
        """在指定 context 下注册一个名为 name 的工具。"""
        self._tools.setdefault(context, {})[name] = fn

    def get(self, context: str, name: str) -> Callable:
        """按 context + name 取工具（不存在则抛 KeyError）。"""
        return self._tools[context][name]

    def list(self, context: str | None = None) -> dict:
        """列出工具；不指定 context 时返回全部，指定则只返回该 context 下的。"""
        if context is not None:
            return dict(self._tools.get(context, {}))
        return {c: dict(tools) for c, tools in self._tools.items()}
