from fastapi import APIRouter, Header, Query

from core.ai_provider import extract_ollama_names
from core.errors import ai_error_message, log_failure
from core.config import OLLAMA_BASE_URL, OLLAMA_DEFAULT_CHAT_MODEL, OLLAMA_DEFAULT_EMBEDDING_MODEL, ollama_client, openai_compat_client
from models.schemas import AIConfig, AITestResponse, OllamaModelsResponse, ProviderInfo, SlotTestResult

router = APIRouter()

PROVIDERS: list[ProviderInfo] = [
    ProviderInfo(
        id="ollama",
        name="Ollama (Local)",
        requires_api_key=False,
        requires_base_url=True,
        default_base_url=OLLAMA_BASE_URL,
        supports_embeddings=True,
        default_chat_model=OLLAMA_DEFAULT_CHAT_MODEL,
        default_embedding_model=OLLAMA_DEFAULT_EMBEDDING_MODEL,
    ),
    ProviderInfo(
        id="vllm",
        name="vLLM (Self-hosted)",
        requires_api_key=False,
        requires_base_url=True,
        supports_embeddings=True,
        note="OpenAI-compatible server. Point at the host, e.g. http://192.0.2.10:8000 — /v1 is added automatically.",
    ),
    ProviderInfo(
        id="openai",
        name="OpenAI",
        requires_api_key=True,
        api_key_pattern="sk-[A-Za-z0-9_-]{20,}",
        supports_embeddings=True,
        default_chat_model="gpt-4o-mini",
        default_embedding_model="text-embedding-3-small",
    ),
    ProviderInfo(
        id="anthropic",
        name="Anthropic",
        requires_api_key=True,
        api_key_pattern="sk-ant-[A-Za-z0-9_-]{20,}",
        supports_embeddings=False,
        note=(
            "Anthropic does not have an embeddings API. "
            "Use a different provider for the embedding model."
        ),
    ),
    ProviderInfo(
        id="azure_openai",
        name="Azure OpenAI",
        requires_api_key=True,
        requires_base_url=True,
        requires_deployment=True,
        supports_embeddings=True,
    ),
]


@router.get("/providers", response_model=list[ProviderInfo])
async def get_providers():
    return PROVIDERS


# The two routes below wait for an AI server, so they are plain functions: FastAPI runs
# those on a worker thread, and the rest of the app keeps answering while they wait.
@router.post("/test", response_model=AITestResponse)
def test_connection(config: AIConfig):
    from core.ai_provider import AIProviderWrapper
    try:
        wrapper = AIProviderWrapper(config)
        result = wrapper.validate_connection()
    except Exception as e:
        log_failure("ai connection test", e)
        return AITestResponse(
            connected=False,
            chat=SlotTestResult(connected=False, message=ai_error_message(e)),
            embedding=None,
        )

    chat = result["chat"]
    embedding = result["embedding"]
    overall = chat.connected and (embedding is None or embedding.connected)
    return AITestResponse(
        connected=overall,
        chat=SlotTestResult(connected=chat.connected, message=chat.message),
        embedding=(
            SlotTestResult(connected=embedding.connected, message=embedding.message)
            if embedding is not None
            else None
        ),
    )


# POST, not GET: the app refuses POST from other websites, so a page elsewhere cannot make
# the app wait on an address of its choosing.
@router.post("/models", response_model=OllamaModelsResponse)
def list_models(
    provider: str = Query(...),
    base_url: str = Query(""),
    api_key: str = Header("", alias="X-Api-Key"),
):
    """Lists available models for a live-fetchable provider (Ollama, vLLM)."""
    try:
        if provider == "ollama":
            client = ollama_client(base_url or OLLAMA_BASE_URL)
            resp   = client.list()
            items  = resp.get("models") if isinstance(resp, dict) else getattr(resp, "models", None) or []
            return OllamaModelsResponse(models=sorted(extract_ollama_names(items)))

        elif provider == "vllm":
            if not base_url.strip():
                return OllamaModelsResponse(models=[])
            client = openai_compat_client(base_url, api_key)
            resp = client.models.list()
            return OllamaModelsResponse(models=sorted(m.id for m in resp.data))

        return OllamaModelsResponse(models=[])
    except Exception:
        return OllamaModelsResponse(models=[])
