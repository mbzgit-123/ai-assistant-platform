"""测试用假 LLM 适配器。

实现 `LLMPort`，但完全不联网：按预设的响应序列依次返回，超出序列则一直返回最后一条。
领域单测与本地离线开发用它替代真实 LLM，避免依赖外部 API。
"""

from shared.infrastructure.llm.port import LLMResult


class FakeLLMAdapter:
    """可预设响应的假 LLM。

    Args:
        responses: 预设的响应文本序列；未提供时默认返回 "ok"。
    """

    def __init__(self, responses: list[str] | None = None):
        self._responses = responses if responses else ["ok"]
        self._calls = 0  # 已调用次数，用于依次取用预设响应

    def chat(self, messages: list[dict[str, str]]) -> LLMResult:
        # 按调用次数取第 idx 条响应，越界时取最后一条
        idx = min(self._calls, len(self._responses) - 1)
        self._calls += 1
        return LLMResult(content=self._responses[idx])

    def stream(self, messages: list[dict[str, str]]):
        # 流式同样按序列取值，逐字符产出以模拟真实分块
        idx = min(self._calls, len(self._responses) - 1)
        self._calls += 1
        for ch in self._responses[idx]:
            yield ch
