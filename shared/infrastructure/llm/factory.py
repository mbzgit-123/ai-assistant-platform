"""LLM 适配器工厂。

按 `settings.llm_provider` 返回对应的 `LLMPort` 实现，屏蔽具体构造细节，
让依赖装配处一行 `get_llm(settings)` 即可拿到可用的 LLM。
"""

from shared.infrastructure.config import Settings
from shared.infrastructure.llm.deepseek import DeepSeekAdapter
from shared.infrastructure.llm.fake import FakeLLMAdapter
from shared.infrastructure.llm.port import LLMPort


def get_llm(settings: Settings) -> LLMPort:
    """根据配置返回 LLM 实现：`deepseek` → 真实 DeepSeek；其余 → Fake（默认，供测试/离线）。"""
    if settings.llm_provider == "deepseek":
        return DeepSeekAdapter(
            api_key=settings.deepseek_api_key,
            base_url=settings.deepseek_base_url,
            model=settings.deepseek_model,
            timeout=settings.llm_timeout_seconds,
            max_retries=settings.llm_max_retries,
        )
    return FakeLLMAdapter()
