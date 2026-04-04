"""SDK configuration dataclass with sensible defaults."""

from __future__ import annotations

from pydantic import BaseModel, Field

SDK_VERSION = "1.0.0"
SDK_NAME = "InMobi-AgentSDK"
DEFAULT_OLLAMA_HOST = "http://localhost:11434"
DEFAULT_SSP_ENDPOINT = "http://localhost:8000/openrtb/bid"
DEFAULT_TMAX = 150
DEFAULT_BID_FLOOR = 3.00
DEFAULT_BID_EXPIRY = 60
DEFAULT_INTENT_THRESHOLD = 70
DEFAULT_FREQUENCY_CAP = 2


class SDKConfig(BaseModel):
    """All configuration parameters accepted by InMobiAdClient."""

    agent_id: str
    api_key: str

    # Ollama
    ollama_model: str = "llama3.2:3b"
    ollama_host: str = DEFAULT_OLLAMA_HOST
    ollama_timeout: float = 5.0

    # SSP / Exchange
    ssp_endpoint: str = DEFAULT_SSP_ENDPOINT
    tmax: int = DEFAULT_TMAX

    # Auction
    bid_floor: float = DEFAULT_BID_FLOOR
    bid_floor_currency: str = "USD"
    bid_expiry: int = DEFAULT_BID_EXPIRY
    currency: list[str] = Field(default_factory=lambda: ["USD"])

    # Guardrails
    intent_threshold: int = DEFAULT_INTENT_THRESHOLD
    frequency_cap: int = DEFAULT_FREQUENCY_CAP
    blocked_categories: list[str] = Field(default_factory=list)
    blocked_advertisers: list[str] = Field(default_factory=list)

    # Extraction optimisation
    extraction_cache_ttl: int = 300
    extraction_cache_size: int = 128

    # Agent metadata (from Developer Portal)
    agent_name: str = ""
    agent_domain: str = ""
    agent_category: str = ""

    class Config:
        frozen = False
