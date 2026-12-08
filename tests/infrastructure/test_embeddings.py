import pytest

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


def test_bge_m3_provider_is_local_singleton():
    pytest.importorskip("torch")
    pytest.importorskip("langchain_huggingface")
    s = Settings(_env_file=None, embedding_provider="bge_m3")
    e1 = get_embeddings(s)
    e2 = get_embeddings(s)
    assert e1 is e2
