"""Audit items 11, 12 and 13: key formats, the Azure embedding deployment, and the embedding cache."""

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from core.ai_provider import AIProviderWrapper
from core.config import AIProvider, ModelConfig
from core.errors import ConfigError
from models.schemas import AIConfig
from routers.ai_config import PROVIDERS


@pytest.mark.parametrize(
    "key",
    ["sk-" + "a1" * 24, "sk-proj-" + "Ab1_-" * 10, "sk-svcacct-" + "Zz9-_" * 12],
)
def test_openai_keys_in_use_today_are_accepted(key):
    ModelConfig(AIProvider.OPENAI, "gpt-4o-mini", api_key=key).get_client()


@pytest.mark.parametrize("key", ["a1" * 16, "A1b2C3d4" * 10 + "JQQJ"])
def test_azure_keys_old_and_new_are_accepted(key):
    ModelConfig(AIProvider.AZURE_OPENAI, "m", api_key=key, base_url="https://x.openai.azure.com").get_client()


@pytest.mark.parametrize(
    "provider,key",
    [
        (AIProvider.OPENAI, ""),
        (AIProvider.OPENAI, "not a key"),
        (AIProvider.OPENAI, "sk-short"),
        (AIProvider.AZURE_OPENAI, ""),
        (AIProvider.AZURE_OPENAI, "has spaces in it " * 3),
    ],
)
def test_keys_that_are_clearly_wrong_are_still_refused(provider, key):
    with pytest.raises(ConfigError):
        ModelConfig(provider, "m", api_key=key, base_url="https://x.openai.azure.com").get_client()


def test_pattern_shown_to_the_page_accepts_a_project_key():
    import re

    pattern = next(p.api_key_pattern for p in PROVIDERS if p.id == "openai")
    assert re.fullmatch(pattern, "sk-proj-" + "Ab1_-" * 10)


class FakeEmbeddings:
    def __init__(self, size):
        self.size, self.models = size, []

    def create(self, model, input):
        self.models.append(model)
        return SimpleNamespace(data=[SimpleNamespace(embedding=[0.1] * self.size) for _ in input])


def wrapper_with_fake(slot, size=3):
    w = AIProviderWrapper(AIConfig(chat={"provider": "ollama", "model": "x"}, embedding=slot))
    fake = FakeEmbeddings(size)
    w._embed_client = SimpleNamespace(embeddings=fake)
    return w, fake


AZURE = {
    "provider": "azure_openai",
    "model": "text-embedding-3-small",
    "api_key": "a" * 32,
    "base_url": "https://x.openai.azure.com",
    "azure_deployment": "my-embed-deployment",
}


@pytest.fixture(autouse=True)
def empty_cache():
    AIProviderWrapper._EMBED_CACHE.clear()
    yield
    AIProviderWrapper._EMBED_CACHE.clear()


def test_azure_embedding_uses_the_deployment_name():
    w, fake = wrapper_with_fake(AZURE)
    w.generate_embedding("one")
    w.generate_embeddings_batch(["two", "three"])
    assert fake.models == ["my-embed-deployment", "my-embed-deployment"]


def test_azure_embedding_without_a_deployment_uses_the_model_name():
    w, fake = wrapper_with_fake({**AZURE, "azure_deployment": None})
    w.generate_embedding("one")
    assert fake.models == ["text-embedding-3-small"]


def test_switching_embedding_model_does_not_reuse_the_other_models_vectors():
    big, _ = wrapper_with_fake({"provider": "vllm", "model": "big", "base_url": "http://a"}, size=5)
    small, _ = wrapper_with_fake({"provider": "vllm", "model": "small", "base_url": "http://a"}, size=3)
    assert len(big.generate_embedding("blood pressure")) == 5
    assert len(small.generate_embedding("blood pressure")) == 3
    assert [len(v) for v in small.generate_embeddings_batch(["blood pressure", "age"])] == [3, 3]


def test_same_model_still_uses_the_cache():
    w, fake = wrapper_with_fake({"provider": "vllm", "model": "big", "base_url": "http://a"})
    w.generate_embedding("age")
    w.generate_embedding("age")
    assert len(fake.models) == 1


def test_cache_stops_growing(monkeypatch):
    monkeypatch.setattr("core.ai_provider.EMBED_CACHE_MAX", 10)
    w, _ = wrapper_with_fake({"provider": "vllm", "model": "big", "base_url": "http://a"})
    for i in range(25):
        w.generate_embedding(f"text {i}")
    assert len(AIProviderWrapper._EMBED_CACHE) <= 10


def test_a_sixteen_character_azure_key_is_accepted():
    ModelConfig(AIProvider.AZURE_OPENAI, "m", api_key="Ab1-Ab1_Ab1.Ab1+", base_url="https://x.openai.azure.com").get_client()
