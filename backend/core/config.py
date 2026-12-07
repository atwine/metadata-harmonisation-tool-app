"""
AI provider config — exact client construction preserved from the original Streamlit app,
extended with vLLM (OpenAI-compatible self-hosted) support and per-role (chat/embedding)
provider slots so chat and embeddings can each point at a different provider/server.
"""
from __future__ import annotations
import ipaddress
import os
import re
import socket
from enum import Enum
from typing import Optional
from urllib.parse import urlsplit

from core.errors import ConfigError

# Overridable so the Docker Compose package can point the backend at the
# bundled `ollama` service (http://ollama:11434) and a smaller default model,
# without changing the defaults for a normal local/manual setup.
OLLAMA_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_DEFAULT_CHAT_MODEL = os.environ.get("OLLAMA_DEFAULT_CHAT_MODEL", "llama3.1:8b")
OLLAMA_DEFAULT_EMBEDDING_MODEL = os.environ.get("OLLAMA_DEFAULT_EMBEDDING_MODEL", "nomic-embed-text")


class AIProvider(Enum):
    OLLAMA       = "ollama"
    VLLM         = "vllm"
    OPENAI       = "openai"
    ANTHROPIC    = "anthropic"
    AZURE_OPENAI = "azure_openai"


_PROVIDER_MAP = {
    "ollama":       AIProvider.OLLAMA,
    "vllm":         AIProvider.VLLM,
    "openai":       AIProvider.OPENAI,
    "anthropic":    AIProvider.ANTHROPIC,
    "azure_openai": AIProvider.AZURE_OPENAI,
}


BAD_ADDRESS = (
    "This AI server address is not allowed. Use an http or https address of your "
    "AI server, without a user name or password in it."
)


_NAT64 = ipaddress.ip_network("64:ff9b::/96")
_IPV4_COMPATIBLE = ipaddress.ip_network("::/96")
_AWS_IPV6_CREDENTIALS = ipaddress.ip_address("fd00:ec2::254")


def _ipv4_inside(ip):
    """The IPv4 address an IPv6 address carries inside it, if any. The same IPv4
    address can be written in several IPv6 wrappings; all of them reach the same machine."""
    if ip.version == 4 or ip.is_loopback:
        return None
    if ip.ipv4_mapped is not None:
        return ip.ipv4_mapped
    if ip.sixtofour is not None:
        return ip.sixtofour
    if ip in _NAT64 or ip in _IPV4_COMPATIBLE:
        return ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)
    return None


def _never_an_ai_server(ip) -> bool:
    """Link-local addresses (169.254.x.x, fe80::) are where cloud machines serve their
    own credentials, and 0.0.0.0 means 'this machine' by a back door. Private network
    addresses (10.x, 192.168.x) stay allowed: a lab's own AI server lives there."""
    if ip.is_unspecified or ip == _AWS_IPV6_CREDENTIALS:
        return True
    ip = _ipv4_inside(ip) or ip
    return ip.is_link_local or ip.is_unspecified or ip.is_multicast or ip in ipaddress.ip_network("0.0.0.0/8")


def validate_base_url(base_url: str) -> str:
    """Returns the address (with http:// added when it was left off, as Ollama allows),
    or raises ConfigError before anything is sent to it."""
    base_url = base_url.strip()  # a space or line break left by copy and paste
    if re.search(r"\s", base_url):
        raise ConfigError(BAD_ADDRESS)
    if "://" not in base_url:
        base_url = "http://" + base_url
    try:
        parts = urlsplit(base_url)
        host = parts.hostname
        parts.port  # raises ValueError on a port that is not a number
    except ValueError:
        raise ConfigError(BAD_ADDRESS)
    if parts.scheme not in ("http", "https") or not host or parts.username or parts.password:
        raise ConfigError(BAD_ADDRESS)
    try:
        addresses = [ipaddress.ip_address(host)]
    except ValueError:
        try:
            addresses = [ipaddress.ip_address(info[4][0].split("%")[0]) for info in socket.getaddrinfo(host, None)]
        except (OSError, ValueError):
            addresses = []  # unknown name: the call itself will fail with a clear message
    if any(ip.is_unspecified for ip in addresses):
        # vLLM prints "running on http://0.0.0.0:8000" at start-up, so people paste it.
        raise ConfigError("Use 127.0.0.1 or localhost in the AI server address instead of 0.0.0.0.")
    if any(_never_an_ai_server(ip) for ip in addresses):
        raise ConfigError(BAD_ADDRESS)
    return base_url


def normalise_openai_compat_base_url(base_url: str) -> str:
    """vLLM (and other OpenAI-compatible servers) serve under /v1 — accept either
    'http://host:8000' or 'http://host:8000/v1' from the user."""
    base = (base_url or "").rstrip("/")
    if not base:
        raise ConfigError("Base URL is required")
    base = validate_base_url(base)
    if not base.endswith("/v1"):
        base += "/v1"
    return base


# The address is checked once, before the first call. A server that answers "go to this
# other address instead" (a redirect) would skip that check, so redirects are not followed.

# Seconds to wait for an AI server when the caller has no Timeout setting (listing models).
DEFAULT_TIMEOUT = 30


def ollama_client(base_url: str, timeout: float = DEFAULT_TIMEOUT):
    import ollama
    client = ollama.Client(host=validate_base_url(base_url), follow_redirects=False, timeout=timeout)
    # The library attaches OLLAMA_API_KEY from this computer's environment to every request.
    # The address here can come from a request, so that key must not travel with it.
    client._client.headers.pop("authorization", None)
    return client


def openai_compat_client(base_url: str, api_key: str | None, timeout: float = DEFAULT_TIMEOUT):
    """For vLLM, which does not require a key unless launched with --api-key."""
    import openai
    return openai.OpenAI(
        api_key=api_key or "not-needed",
        base_url=normalise_openai_compat_base_url(base_url),
        http_client=openai.DefaultHttpxClient(follow_redirects=False),
        **_time_limit(timeout),
    )


def _time_limit(timeout: float) -> dict:
    """The app retries a failed call itself (AIProviderWrapper._retry), so the library must
    not retry as well: that would turn a 5 second Timeout into 15 seconds per attempt."""
    return {"timeout": timeout, "max_retries": 0}


class ModelConfig:
    """A single provider+model configuration for one role (chat or embedding)."""

    def __init__(
        self,
        provider: AIProvider,
        model: str,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        request_timeout: int = 30,
        azure_api_version: Optional[str] = None,
        azure_deployment: Optional[str] = None,
    ):
        self.provider          = provider
        self.model              = model
        self.api_key           = api_key
        self.base_url          = base_url or (OLLAMA_BASE_URL if provider == AIProvider.OLLAMA else None)
        self.request_timeout   = request_timeout
        self.azure_api_version = azure_api_version or "2024-02-01"
        self.azure_deployment  = azure_deployment

    @classmethod
    def from_slot(cls, slot, request_timeout: int) -> "ModelConfig":
        """slot is a ProviderSlot Pydantic model."""
        return cls(
            provider=_PROVIDER_MAP[slot.provider],
            model=slot.model,
            api_key=slot.api_key,
            base_url=slot.base_url,
            request_timeout=request_timeout,
            azure_api_version=slot.azure_api_version,
            azure_deployment=slot.azure_deployment,
        )

    def get_client(self):
        if self.provider == AIProvider.OLLAMA:
            client = ollama_client(self.base_url, self.request_timeout)
            client.list()  # liveness check — raises if Ollama not running
            return client

        elif self.provider == AIProvider.VLLM:
            return openai_compat_client(self.base_url or "", self.api_key, self.request_timeout)

        elif self.provider == AIProvider.OPENAI:
            import openai
            if not re.match(r"^sk-[A-Za-z0-9_-]{20,}$", self.api_key or ""):
                raise ConfigError("Invalid OpenAI API key format")
            # No base_url on purpose: an OpenAI key is only ever sent to OpenAI.
            return openai.OpenAI(api_key=self.api_key, **_time_limit(self.request_timeout))

        elif self.provider == AIProvider.ANTHROPIC:
            import anthropic
            if not re.match(r"^sk-ant-[A-Za-z0-9_-]{20,}$", self.api_key or ""):
                raise ConfigError("Invalid Anthropic API key format")
            # No base_url on purpose: an Anthropic key is only ever sent to Anthropic.
            return anthropic.Anthropic(api_key=self.api_key, **_time_limit(self.request_timeout))

        elif self.provider == AIProvider.AZURE_OPENAI:
            import openai
            # Azure does not publish a key format, so only obvious mistakes are refused.
            if not re.match(r"^\S{16,}$", self.api_key or ""):
                raise ConfigError("Invalid Azure OpenAI API key format")
            return openai.AzureOpenAI(
                api_key=self.api_key,
                azure_endpoint=validate_base_url(self.base_url or ""),
                api_version=self.azure_api_version or "2024-02-01",
                http_client=openai.DefaultHttpxClient(follow_redirects=False),
                **_time_limit(self.request_timeout),
            )

        raise ConfigError(f"Unknown provider: {self.provider}")
