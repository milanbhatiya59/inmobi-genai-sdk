"""FastAPI backend for the test-agent chat UI.

Exposes POST /chat which runs the LangGraph agent and returns the LLM
response together with sideband ad metadata for frontend beacon tracking.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import re
from typing import Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from langchain_core.messages import AIMessage, HumanMessage
from pydantic import BaseModel

from agent import build_agent

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(name)s %(levelname)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("agent_server")

BEACON_SECRET = "inmobi-beacon-secret-key"
SSP_BASE_URL = "http://localhost:8000"

agent, guardrail, ad_client = build_agent()
chat_histories: dict[str, list] = {}

app = FastAPI(title="Test Agent Backend", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    message: str
    session_id: str = "default"


class SidebandAd(BaseModel):
    ad_ref: str
    headline: str
    description: str
    image_url: Optional[str] = None
    cta: str
    destination_url: str
    disclosure: str
    beacon_url: str


class ChatResponse(BaseModel):
    reply: str
    ads: list[SidebandAd] = []


def _compute_beacon_hmac(auction_id: str, ad_id: str, event: str) -> str:
    msg = f"{auction_id}:{ad_id}:{event}"
    return hmac.new(
        BEACON_SECRET.encode(), msg.encode(), hashlib.sha256
    ).hexdigest()


AD_REF_RE = re.compile(r"\$\$AD:([a-f0-9]{8})\$\$")


def _extract_tool_ads(messages: list) -> list[dict]:
    """Pull JSON ad payloads from tool response messages."""
    ads: list[dict] = []
    for msg in messages:
        content = getattr(msg, "content", "")
        if not isinstance(content, str):
            continue
        if '"ad_ref"' in content:
            try:
                payload = content.split("\n\nIMPORTANT")[0]
                ads.append(json.loads(payload))
            except (json.JSONDecodeError, IndexError):
                pass
    return ads


def _build_sideband(tool_ads: list[dict]) -> list[SidebandAd]:
    """Build SidebandAd objects with HMAC-signed beacon URLs."""
    sideband: list[SidebandAd] = []
    for ad in tool_ads:
        imp_url = ad.get("impression_url", "")
        auction_id = ""
        ad_id = ""

        if "auction_id=" in imp_url:
            for part in imp_url.split("?")[1].split("&"):
                k, _, v = part.partition("=")
                if k == "auction_id":
                    auction_id = v
                elif k == "ad_id":
                    ad_id = v

        if auction_id and ad_id:
            h = _compute_beacon_hmac(auction_id, ad_id, "impression")
            beacon_url = (
                f"{SSP_BASE_URL}/beacon"
                f"?auction_id={auction_id}&ad_id={ad_id}"
                f"&event=impression&hash={h}"
            )
        else:
            beacon_url = imp_url

        sideband.append(
            SidebandAd(
                ad_ref=ad["ad_ref"],
                headline=ad["headline"],
                description=ad.get("description", ""),
                image_url=ad.get("image_url"),
                cta=ad.get("cta", "Learn more"),
                destination_url=ad.get("destination_url", ""),
                disclosure=ad.get("disclosure", "Sponsored"),
                beacon_url=beacon_url,
            )
        )
    return sideband


@app.post("/chat")
async def chat(req: ChatRequest) -> ChatResponse:
    messages = chat_histories.setdefault(req.session_id, [])

    user_input = req.message
    check = guardrail.check(user_input)
    if not check.is_safe:
        logger.info("Guardrail sanitized: %s", check.warning_message)
        user_input = check.sanitized_text

    messages.append(HumanMessage(content=user_input))

    result = agent.invoke({"messages": messages})

    all_msgs = result["messages"]
    raw_content = all_msgs[-1].content
    if isinstance(raw_content, list):
        assistant_text = "".join(
            block.get("text", "") if isinstance(block, dict) else str(block)
            for block in raw_content
        )
    else:
        assistant_text = raw_content

    tool_ads = _extract_tool_ads(all_msgs)
    sideband = _build_sideband(tool_ads)

    messages.append(AIMessage(content=assistant_text))

    return ChatResponse(reply=assistant_text, ads=sideband)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "service": "agent-backend"}
