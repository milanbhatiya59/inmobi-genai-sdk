"""Stage 3a – Build the OpenRTB 2.6 bid request from extraction signals.

This module encodes all field-ownership rules from the PROJECT_DESCRIPTION
spec (Section 4.4).  SDK-owned fields come from the local Ollama extraction
and SDK config.  SSP-owned fields are set to placeholders or omitted.
"""

from __future__ import annotations

import hashlib
import json
import uuid

from inmobi_agent_ads.config import SDK_VERSION, SDKConfig
from inmobi_agent_ads.models import (
    BidRequest,
    BidRequestExt,
    ContentObject,
    DeviceObject,
    Impression,
    ExtractionResult,
    GeoObject,
    Publisher,
    RegsExt,
    RegsObject,
    SChain,
    SChainNode,
    SiteObject,
    SourceExt,
    SourceObject,
    UserObject,
)
from inmobi_agent_ads.utils.geo import dpdp_flag, gdpr_flag
from inmobi_agent_ads.utils.iab_categories import blocked_names_to_bcat

# The native ad request template per OpenRTB Native 1.2.
# context=6 ("social / chat"), plcmttype=4 ("recommendation widget").
_NATIVE_REQUEST_TEMPLATE: dict = {
    "ver": "1.2",
    "context": 6,
    "plcmttype": 4,
    "assets": [
        {"id": 1, "required": 1, "title": {"len": 60}},
        {"id": 2, "required": 1, "img": {"type": 3, "w": 300, "h": 200}},
        {"id": 3, "required": 1, "data": {"type": 2, "len": 100}},
        {"id": 4, "required": 1, "data": {"type": 1}},
        {"id": 5, "data": {"type": 11}},
    ],
}


def _hash_user_id(session_id: str, agent_id: str) -> str:
    """Produce a SHA-256 anonymous user hash from session + agent IDs."""
    raw = f"{agent_id}:{session_id}"
    return hashlib.sha256(raw.encode()).hexdigest()


def build_bid_request(
    extraction: ExtractionResult,
    config: SDKConfig,
    session_id: str,
    conversation_turn: int = 0,
) -> BidRequest:
    """Construct a complete OpenRTB 2.6 bid request.

    All SDK-owned fields are filled from *extraction* and *config*.
    SSP-owned fields get placeholder values that the exchange will override.
    """
    request_id = str(uuid.uuid4())
    keywords_str = ", ".join(extraction.keywords)
    cat = [extraction.iab_category] if extraction.iab_category else []

    bcat = blocked_names_to_bcat(config.blocked_categories)

    content_title = ""
    if extraction.keywords:
        content_title = f"User intent: {extraction.keywords[0]}"

    imp = Impression(
        id="1",
        native={"ver": "1.2", "request": json.dumps(_NATIVE_REQUEST_TEMPLATE)},
        bidfloor=config.bid_floor,
        bidfloorcur=config.bid_floor_currency,
        secure=1,
        exp=config.bid_expiry,
        tagid="AGENT_CONV_NATIVE",
        displaymanager="InMobi-AgentSDK",
        displaymanagerver=SDK_VERSION,
    )

    site = SiteObject(
        id=config.agent_id,
        name=config.agent_name or config.agent_id,
        domain=config.agent_domain,
        cat=cat,
        keywords=keywords_str,
        privacypolicy=1,
        publisher=Publisher(id="", name=""),
        content=ContentObject(
            title=content_title,
            keywords=keywords_str,
            cat=cat,
            language="en",
            context=6,
        ),
    )

    user = UserObject(
        id=_hash_user_id(session_id, config.agent_id),
        keywords=extraction.audience_signals or "",
        geo=GeoObject(
            country=extraction.geo_country or "",
            city=extraction.geo_city or "",
            type=2,
        ),
    )

    device = DeviceObject(
        ua=f"InMobi-AgentSDK/{SDK_VERSION}",
        devicetype=9,
        language="en",
    )

    regs = RegsObject(
        coppa=0,
        ext=RegsExt(
            gdpr=gdpr_flag(extraction.geo_country),
            dpdp=dpdp_flag(extraction.geo_country),
            us_privacy="1---",
        ),
    )

    ext = BidRequestExt(
        intent_score=extraction.intent_score,
        intent_type=extraction.intent_type,
        conversation_turn=conversation_turn,
        agent_category=config.agent_category,
        agent_id=config.agent_id,
        ollama_model=config.ollama_model,
    )

    source = SourceObject(
        tid=request_id,
        ext=SourceExt(
            schain=SChain(
                ver="1.0",
                complete=1,
                nodes=[
                    SChainNode(
                        asi="inmobi.com",
                        sid=config.agent_id,
                        hp=1,
                    )
                ],
            )
        ),
    )

    return BidRequest(
        id=request_id,
        at=2,
        tmax=config.tmax,
        cur=config.currency,
        bcat=bcat,
        badv=config.blocked_advertisers,
        imp=[imp],
        site=site,
        user=user,
        device=device,
        regs=regs,
        ext=ext,
        source=source,
    )
