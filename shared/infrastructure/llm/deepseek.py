"""DeepSeek LLM 适配器。

基于 langchain-openai 的 `ChatOpenAI`（OpenAI 兼容协议）访问 DeepSeek，
实现 `LLMPort` 的 chat / stream，并解析 token 用量。
"""

from shared.infrastructure.llm.port import LLMResult


class DeepSeekAdapter:
    """DeepSeek 真实 LLM 客户端（懒加载，首次调用才建连）。"""

    def __init__(
        self,
        api_key: str,
        base_url: str,
        model: str,
        timeout: int,
        max_retries: int,
    ):
        self._api_key = api_key
        self._base_url = base_url
        self._model = model
        self._timeout = timeout
        self._max_retries = max_retries
        self._client = None  # 惰性初始化，避免装配期就建客户端

    def _get_client(self):
        """返回（必要时创建）底层 ChatOpenAI 客户端。"""
        if self._client is None:
            from langchain_openai import ChatOpenAI

            self._client = ChatOpenAI(
                api_key=self._api_key,
                base_url=self._base_url,
                model=self._model,
                timeout=self._timeout,
                max_retries=self._max_retries,
            )
        return self._client

    def chat(self, messages: list[dict[str, str]]) -> LLMResult:
        """一次性对话，返回完整回复 + token 用量。"""
        resp = self._get_client().invoke(messages)
        usage = getattr(resp, "usage_metadata", None) or {}
        prompt_tokens = usage.get("input_tokens", 0) if isinstance(usage, dict) else 0
        completion_tokens = usage.get("output_tokens", 0) if isinstance(usage, dict) else 0
        return LLMResult(
            content=resp.content,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
        )

    def stream(self, messages: list[dict[str, str]]):
        """流式对话，逐段产出非空文本块。"""
        for chunk in self._get_client().stream(messages):
            content = chunk.content
            if content:
                yield content
