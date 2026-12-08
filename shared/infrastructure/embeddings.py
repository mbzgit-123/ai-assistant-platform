# -*- coding: utf-8 -*-
"""嵌入模型工厂：本地 BGE-M3 与阿里 DashScope 在线向量可切换。

- create_embeddings(model_name)：本地 BGE-M3（进程内单例，sales/teaching 共享）。
- get_embeddings(settings)：按 settings.embedding_provider 分派：
    - "bge_m3"（默认）→ 本地 BGE-M3；
    - "dashscope"      → 阿里在线 text-embedding（OpenAI 兼容模式，走 langchain-openai）。

默认保留 BGE-M3；切换只需在 .env 设 EMBEDDING_PROVIDER=dashscope 并配 DASHSCOPE_API_KEY。

说明：
- 用模块级单例 + 锁而非 @lru_cache：lru_cache 会把「无参调用（走默认参数）」
  和「显式传参」当成不同 cache key（实测 a is c == False），无法真正保证进程内唯一。
- torch / langchain_huggingface 延迟到本地 BGE-M3 分支内 import，避免 dashscope 模式下
  也加载 torch（这正是本地 BGE-M3 在 CPU-only 服务器上吃满 CPU 的根因）。
"""

import os
import threading
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from shared.infrastructure.config import Settings

# 本地 BGE-M3 需要：必须在 import transformers/huggingface_hub 之前设置，否则缓存 endpoint 已固定
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
# 模型已下载到本地缓存，默认强制离线加载，避免联网校验超时
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

# 本地 BGE-M3 进程内唯一实例：sales/teaching 两个 context 共享同一份权重，避免重复加载
_local_embeddings = None
_local_lock = threading.Lock()

# 阿里 DashScope 在线嵌入进程内唯一实例
_dashscope_embeddings = None
_dashscope_lock = threading.Lock()


def create_embeddings(model_name: str = "BAAI/bge-m3"):
    """创建（或返回已缓存的）本地 BGE-M3 嵌入模型单例。

    首次调用加载权重并缓存；后续调用（无论是否显式传 model_name）均返回同一实例。
    torch / langchain_huggingface 在此处才 import，dashscope 模式下不会触发。
    """
    global _local_embeddings
    if _local_embeddings is None:
        with _local_lock:
            if _local_embeddings is None:
                import torch
                from langchain_huggingface import HuggingFaceEmbeddings

                _local_embeddings = HuggingFaceEmbeddings(
                    model_name=model_name,
                    # float16 加载：内存占用减半，检索效果几乎无损
                    model_kwargs={"model_kwargs": {"torch_dtype": torch.float16}},
                    encode_kwargs={"normalize_embeddings": True},
                )
    return _local_embeddings


def _create_dashscope_embeddings(settings: "Settings"):
    """创建（或返回已缓存的）阿里 DashScope 在线嵌入单例（OpenAI 兼容模式）。"""
    global _dashscope_embeddings
    if _dashscope_embeddings is None:
        with _dashscope_lock:
            if _dashscope_embeddings is None:
                from langchain_openai import OpenAIEmbeddings

                _dashscope_embeddings = OpenAIEmbeddings(
                    model=settings.dashscope_embedding_model,
                    api_key=settings.dashscope_api_key,
                    base_url=settings.dashscope_base_url,
                    # 关键：langchain 默认 check_embedding_ctx_length=True 会把文本 tokenize 成
                    # 整数 ID 数组再发给 API（input=[[101,234,...], ...]），DashScope 兼容接口只接受
                    # str / list[str]，会报 "contents is neither str nor list of str"。关掉后直接发原始字符串。
                    check_embedding_ctx_length=False,
                    # DashScope OpenAI 兼容接口单请求最多 10 条文本（text-embedding-v4 硬限制），
                    # langchain 默认 chunk_size=1000 会把全部 FAQ/切片一次发过去 → 400 InvalidParameter
                    chunk_size=10,
                )
    return _dashscope_embeddings


def get_embeddings(settings: "Settings"):
    """按 settings.embedding_provider 返回嵌入模型（本地 BGE-M3 或阿里在线）。"""
    if settings.embedding_provider == "dashscope":
        return _create_dashscope_embeddings(settings)
    return create_embeddings(settings.embedding_model)
