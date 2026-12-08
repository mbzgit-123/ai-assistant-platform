# -*- coding: utf-8 -*-
"""BGE-M3 嵌入模型工厂（进程内单例，sales/teaching 共享同一份权重）。

teaching_assistant / sales_assistant 均通过 shared 获取嵌入模型，
遵守 .importlinter 的 contexts-leaf-independent 契约。

用模块级单例 + 锁而非 @lru_cache：lru_cache 会把「无参调用（走默认参数）」
和「显式传参」当成不同 cache key（实测 a is c == False），无法真正保证
进程内只有一份模型权重。
"""

import os
import threading

# 必须在 import transformers/huggingface_hub 之前设置，否则缓存 endpoint 已固定
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
# 模型已下载到本地缓存，默认强制离线加载，避免联网校验超时
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

import torch
from langchain_huggingface import HuggingFaceEmbeddings

# 进程内唯一实例：sales/teaching 两个 context 共享同一份 BGE-M3，避免重复加载占用内存
_embeddings: HuggingFaceEmbeddings | None = None
_embeddings_lock = threading.Lock()


def create_embeddings(model_name: str = "BAAI/bge-m3") -> HuggingFaceEmbeddings:
    """创建（或返回已缓存的）BGE-M3 嵌入模型单例。

    首次调用加载权重并缓存；后续调用（无论是否显式传 model_name）均返回同一实例。
    """
    global _embeddings
    if _embeddings is None:
        with _embeddings_lock:
            if _embeddings is None:
                _embeddings = HuggingFaceEmbeddings(
                    model_name=model_name,
                    # float16 加载：内存占用减半，检索效果几乎无损
                    model_kwargs={"model_kwargs": {"torch_dtype": torch.float16}},
                    encode_kwargs={"normalize_embeddings": True},
                )
    return _embeddings
