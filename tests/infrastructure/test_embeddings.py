import pytest

import shared.infrastructure.embeddings as embeddings
from shared.infrastructure.config import Settings
from shared.infrastructure.embeddings import get_embeddings


def test_default_provider_is_dashscope():
    assert Settings(_env_file=None).embedding_provider == "dashscope"


def test_dashscope_provider_is_singleton():
    s = Settings(
        _env_file=None,
        embedding_provider="dashscope",
        dashscope_api_key="sk-test",
    )
    e1 = get_embeddings(s)
    e2 = get_embeddings(s)
    assert e1 is e2
    assert e1.model == "text-embedding-v4"


def test_bge_m3_provider_is_local_singleton(monkeypatch):
    pytest.importorskip("torch")
    langchain_huggingface = pytest.importorskip("langchain_huggingface")
    # 仅验证分派 + 单例逻辑，不真正加载 BGE-M3 权重（CI runner 无本地缓存，会离线加载失败）
    monkeypatch.setattr(
        langchain_huggingface,
        "HuggingFaceEmbeddings",
        lambda **kwargs: object(),
    )
    # 强制从 None 起步并让 monkeypatch 在测试后还原，避免污染本地真实集成测试
    monkeypatch.setattr(embeddings, "_local_embeddings", None)
    s = Settings(_env_file=None, embedding_provider="bge_m3")
    e1 = get_embeddings(s)
    e2 = get_embeddings(s)
    assert e1 is e2
