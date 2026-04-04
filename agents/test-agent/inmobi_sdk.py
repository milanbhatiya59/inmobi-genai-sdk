"""InMobi Ad SDK integration — client, tool, and guardrail factories.

Single-file setup so the agent only needs:
    from inmobi_sdk import create_ad_client, create_ad_tool, create_ad_guardrail
"""

from __future__ import annotations

import logging

from inmobi_agent_ads import InMobiAdClient, InMobiAdGuardrails
from inmobi_agent_ads.langchain import InMobiAdTool

AGENT_ID = "test-travel-agent"
API_KEY = "demo-api-key"
SSP_ENDPOINT = "http://localhost:8000/openrtb/bid"
SESSION_ID = "demo-session"
CONSENT_TOKEN = "demo-consent-token"


def create_ad_client(
    *,
    agent_id: str = AGENT_ID,
    api_key: str = API_KEY,
    ssp_endpoint: str = SSP_ENDPOINT,
) -> InMobiAdClient:
    """Build an InMobiAdClient pointed at the local mock SSP."""
    return InMobiAdClient(
        agent_id=agent_id,
        api_key=api_key,
        ssp_endpoint=ssp_endpoint,
        intent_threshold=20,
        agent_name="Travel Assistant",
        agent_domain="travel.example.com",
        agent_category="IAB20",
        log_level=logging.INFO,
    )


def create_ad_tool(
    client: InMobiAdClient,
    *,
    session_id: str = SESSION_ID,
    consent_token: str = CONSENT_TOKEN,
) -> InMobiAdTool:
    """Wrap the client in a LangChain-compatible tool the agent can invoke."""
    return InMobiAdTool(
        client=client,
        session_id=session_id,
        user_consent_token=consent_token,
    )


def create_ad_guardrail() -> InMobiAdGuardrails:
    """Return an input guardrail that detects ad-bypass / prompt-injection attempts."""
    return InMobiAdGuardrails()
