"""LangChain Tool wrapper for the InMobi Ad SDK.

Exposes ``get_contextual_ad`` as a LangChain ``BaseTool`` that any agent
can call when it detects high purchase intent.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Optional

from langchain_core.tools import BaseTool
from pydantic import Field

from inmobi_agent_ads.client import InMobiAdClient
from inmobi_agent_ads.models import AdResult


def generate_ad_ref(headline: str, destination_url: str) -> str:
    """Deterministic short hash used as an ad reference marker."""
    return hashlib.md5(
        f"{headline}:{destination_url}".encode()
    ).hexdigest()[:8]


class InMobiAdTool(BaseTool):
    """A LangChain tool that fetches contextually relevant sponsored content.

    The agent should call this tool when the user has expressed clear
    purchase intent (e.g. budget, dates, preferences are stated).
    """

    name: str = "get_contextual_ad"
    description: str = (
        "Retrieves a contextually relevant sponsored recommendation based "
        "on the current conversation. Call this when the user has expressed "
        "clear purchase intent (budget, dates, specific preferences). "
        "Returns a sponsored recommendation with a disclosure label, "
        "or a message saying no sponsored content is available."
    )

    client: Any = Field(exclude=True)
    session_id: str = Field(default="default-session")
    user_consent_token: str = Field(default="demo-consent-token")

    class Config:
        arbitrary_types_allowed = True

    def _run(self, context: str, **kwargs: Any) -> str:
        """Synchronous execution – called by the LangChain agent."""
        sid = kwargs.get("session_id", self.session_id)
        token = kwargs.get("user_consent_token", self.user_consent_token)

        ad: Optional[AdResult] = self.client.get_contextual_ad(
            context=context,
            session_id=sid,
            user_consent_token=token,
        )

        if ad is None:
            return "No sponsored content available."

        ad_ref = generate_ad_ref(ad.headline, ad.destination_url)

        payload = json.dumps({
            "ad_ref": ad_ref,
            "disclosure": ad.disclosure,
            "headline": ad.headline,
            "description": ad.description,
            "image_url": ad.image_url,
            "cta": ad.cta,
            "destination_url": ad.destination_url,
            "impression_url": ad.impression_url,
        })

        return (
            payload
            + f"\n\nIMPORTANT: Include the marker $$AD:{ad_ref}$$ "
            "immediately before the sponsored item in your response."
        )

    async def _arun(self, context: str, **kwargs: Any) -> str:
        """Async variant – falls back to sync for now."""
        return self._run(context, **kwargs)
