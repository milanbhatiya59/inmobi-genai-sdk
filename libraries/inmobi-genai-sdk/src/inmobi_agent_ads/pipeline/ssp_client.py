"""HTTP client for posting OpenRTB bid requests to the InMobi SSP/Exchange.

Uses httpx synchronous client (matching LangChain's sync tool model).
"""

from __future__ import annotations

import logging

import httpx

from inmobi_agent_ads.config import SDKConfig
from inmobi_agent_ads.exceptions import SSPError, SSPTimeoutError
from inmobi_agent_ads.models import BidRequest, BidResponse

logger = logging.getLogger("inmobi_agent_ads.ssp_client")


def post_bid_request(
    bid_request: BidRequest,
    config: SDKConfig,
) -> BidResponse:
    """POST an OpenRTB bid request to the SSP and return the parsed response.

    Raises:
        SSPTimeoutError: if the SSP does not respond within ``tmax`` ms.
        SSPError: on any other HTTP or parsing error.
    """
    url = config.ssp_endpoint
    timeout_seconds = config.tmax / 1000.0

    payload = bid_request.model_dump(mode="json")

    headers = {
        "Content-Type": "application/json",
        "X-Api-Key": config.api_key,
        "X-Agent-Id": config.agent_id,
    }

    try:
        resp = httpx.post(
            url,
            json=payload,
            headers=headers,
            timeout=timeout_seconds,
        )
    except httpx.TimeoutException as exc:
        raise SSPTimeoutError(
            detail=f"SSP did not respond within {config.tmax}ms"
        ) from exc
    except httpx.ConnectError as exc:
        raise SSPError(detail=f"Cannot connect to SSP at {url}: {exc}") from exc
    except httpx.HTTPError as exc:
        raise SSPError(detail=f"HTTP error contacting SSP: {exc}") from exc

    if resp.status_code != 200:
        raise SSPError(
            status_code=resp.status_code,
            detail=resp.text[:500],
        )

    try:
        data = resp.json()
        return BidResponse(**data)
    except Exception as exc:
        raise SSPError(detail=f"Failed to parse SSP response: {exc}") from exc
