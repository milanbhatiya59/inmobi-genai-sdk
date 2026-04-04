"""InMobi Agent Ads SDK – A native Python monetization library for GenAI agents."""

from inmobi_agent_ads.client import InMobiAdClient
from inmobi_agent_ads.config import SDKConfig
from inmobi_agent_ads.guardrails.ad_guardrails import InMobiAdGuardrails
from inmobi_agent_ads.models import AdResult, ActionAdResult, ExtractionResult
from inmobi_agent_ads.prompt import get_ad_system_prompt_extension

__all__ = [
    "InMobiAdClient",
    "InMobiAdGuardrails",
    "SDKConfig",
    "AdResult",
    "ActionAdResult",
    "ExtractionResult",
    "get_ad_system_prompt_extension",
]

__version__ = "1.0.0"
