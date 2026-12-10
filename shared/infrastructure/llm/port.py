"""LLM 调用端口（Port）。

这是全项目访问大模型的唯一抽象：各领域只依赖 `LLMPort`，不关心底层是 DeepSeek、
DashScope 还是测试用的 Fake。实现类（DeepSeekAdapter / FakeLLMAdapter）由工厂按配置装配。
"""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Protocol


@dataclass
class LLMResult:
    """一次 LLM 调用的结果：回复文本 + token 用量（用于成本/观测）。"""

    content: str
    prompt_tokens: int = 0
    completion_tokens: int = 0


class LLMPort(Protocol):
    """大模型端口协议。所有 LLM 适配器必须实现这两个方法。"""

    def chat(self, messages: list[dict[str, str]]) -> LLMResult:
        """一次性对话：传入消息列表，返回完整回复。"""

    def stream(self, messages: list[dict[str, str]]) -> Iterator[str]:
        """流式对话：逐段产出回复文本（用于 SSE 流式响应）。"""
