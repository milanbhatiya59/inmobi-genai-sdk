"""Pydantic data models for every stage of the SDK pipeline."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Stage 1 – PII Stripping
# ---------------------------------------------------------------------------


class PiiReport(BaseModel):
    """Counts of PII items removed during stripping."""

    emails: int = 0
    phone_numbers: int = 0
    urls: int = 0
    credit_cards: int = 0
    aadhaar_numbers: int = 0
    ssn_numbers: int = 0
    person_names: int = 0


class PiiStripResult(BaseModel):
    stripped_text: str
    report: PiiReport


# ---------------------------------------------------------------------------
# Stage 2 – Signal Extraction (Ollama output)
# ---------------------------------------------------------------------------


class ExtractionResult(BaseModel):
    keywords: list[str] = Field(max_length=5)
    iab_category: str
    intent_score: int = Field(ge=0, le=100)
    intent_type: str  # research | comparison | purchase | none
    geo_city: Optional[str] = None
    geo_country: Optional[str] = None
    audience_signals: Optional[str] = ""


# ---------------------------------------------------------------------------
# Guardrails
# ---------------------------------------------------------------------------


class ManipulationCheckResult(BaseModel):
    detected: bool = False
    patterns_matched: list[str] = Field(default_factory=list)


class ConsentCheckResult(BaseModel):
    valid: bool = True
    reason: str = ""


class GuardrailResult(BaseModel):
    passed: bool = True
    blocked_reason: Optional[str] = None


class GuardrailCheckResult(BaseModel):
    """Result of a developer-facing ad guardrail check."""

    is_safe: bool = True
    detected_patterns: list[str] = Field(default_factory=list)
    sanitized_text: str = ""
    warning_message: str = ""


# ---------------------------------------------------------------------------
# Stage 3a – OpenRTB Bid Request (SDK → SSP)
# ---------------------------------------------------------------------------
# These mirror the OpenRTB 2.6 JSON schema with only the fields we use.


class NativeRequestAsset(BaseModel):
    id: int
    required: int = 0
    title: Optional[dict[str, Any]] = None
    img: Optional[dict[str, Any]] = None
    data: Optional[dict[str, Any]] = None


class NativeRequest(BaseModel):
    ver: str = "1.2"
    context: int = 6
    plcmttype: int = 4
    assets: list[NativeRequestAsset] = Field(default_factory=list)


class Impression(BaseModel):
    id: str = "1"
    native: dict[str, Any] = Field(default_factory=dict)
    bidfloor: float = 3.00
    bidfloorcur: str = "USD"
    secure: int = 1
    exp: int = 60
    tagid: str = "AGENT_CONV_NATIVE"
    displaymanager: str = "InMobi-AgentSDK"
    displaymanagerver: str = "1.0.0"


class ContentObject(BaseModel):
    title: str = ""
    keywords: str = ""
    cat: list[str] = Field(default_factory=list)
    language: str = "en"
    context: int = 6


class Publisher(BaseModel):
    id: str = ""
    name: str = ""


class SiteObject(BaseModel):
    id: str = ""
    name: str = ""
    domain: str = ""
    cat: list[str] = Field(default_factory=list)
    keywords: str = ""
    privacypolicy: int = 1
    publisher: Publisher = Field(default_factory=Publisher)
    content: ContentObject = Field(default_factory=ContentObject)


class GeoObject(BaseModel):
    country: str = ""
    city: str = ""
    type: int = 2


class UserObject(BaseModel):
    id: str = ""
    keywords: str = ""
    geo: GeoObject = Field(default_factory=GeoObject)


class DeviceObject(BaseModel):
    ua: str = "InMobi-AgentSDK/1.0"
    devicetype: int = 9
    language: str = "en"


class RegsExt(BaseModel):
    gdpr: int = 0
    dpdp: int = 0
    us_privacy: str = "1---"


class RegsObject(BaseModel):
    coppa: int = 0
    ext: RegsExt = Field(default_factory=RegsExt)


class SChainNode(BaseModel):
    asi: str = "inmobi.com"
    sid: str = ""
    hp: int = 1


class SChain(BaseModel):
    ver: str = "1.0"
    complete: int = 1
    nodes: list[SChainNode] = Field(default_factory=list)


class SourceExt(BaseModel):
    schain: SChain = Field(default_factory=SChain)


class SourceObject(BaseModel):
    tid: str = ""
    ext: SourceExt = Field(default_factory=SourceExt)


class BidRequestExt(BaseModel):
    intent_score: int = 0
    intent_type: str = "none"
    conversation_turn: int = 0
    agent_category: str = ""
    agent_id: str = ""
    ollama_model: str = ""


class BidRequest(BaseModel):
    id: str = ""
    at: int = 2
    tmax: int = 150
    cur: list[str] = Field(default_factory=lambda: ["USD"])
    bcat: list[str] = Field(default_factory=list)
    badv: list[str] = Field(default_factory=list)
    imp: list[Impression] = Field(default_factory=list)
    site: SiteObject = Field(default_factory=SiteObject)
    user: UserObject = Field(default_factory=UserObject)
    device: DeviceObject = Field(default_factory=DeviceObject)
    regs: RegsObject = Field(default_factory=RegsObject)
    ext: BidRequestExt = Field(default_factory=BidRequestExt)
    source: SourceObject = Field(default_factory=SourceObject)


# ---------------------------------------------------------------------------
# Stage 3b – OpenRTB Bid Response (SSP → SDK)
# ---------------------------------------------------------------------------


class BidObject(BaseModel):
    id: str = ""
    impid: str = ""
    price: float = 0.0
    adid: str = ""
    adomain: list[str] = Field(default_factory=list)
    crid: str = ""
    cat: list[str] = Field(default_factory=list)
    adm: str = ""
    nurl: str = ""
    lurl: str = ""
    exp: int = 60


class SeatBid(BaseModel):
    seat: str = ""
    bid: list[BidObject] = Field(default_factory=list)


class BidResponseExt(BaseModel):
    resp_time_ms: int = 0
    auction_type: str = ""
    bidders_count: int = 0
    no_bid_reasons: dict[str, str] = Field(default_factory=dict)
    no_fill_reason: str = ""


class BidResponse(BaseModel):
    id: str = ""
    seatbid: list[SeatBid] = Field(default_factory=list)
    cur: str = "USD"
    nbr: Optional[int] = None
    ext: BidResponseExt = Field(default_factory=BidResponseExt)


# ---------------------------------------------------------------------------
# Stage 4 – Final output to agent
# ---------------------------------------------------------------------------


class AuctionMetadata(BaseModel):
    auction_id: str = ""
    resp_time_ms: int = 0
    bidders_count: int = 0
    winning_seat: str = ""


class AdResult(BaseModel):
    """Final ad object returned to the agent developer."""

    type: str = "sponsored"
    disclosure: str = "Sponsored"
    headline: str = ""
    description: str = ""
    image_url: Optional[str] = None
    cta: str = ""
    destination_url: str = ""
    impression_url: str = ""
    nurl: str = ""
    win_price_usd: float = 0.0
    expires_at: Optional[datetime] = None
    auction_metadata: AuctionMetadata = Field(default_factory=AuctionMetadata)

    # internal tracking – not serialised to the developer
    _impression_fired: bool = False
    _nurl_fired: bool = False


class ActionAdResult(AdResult):
    """Extended ad result for CPA-based action ads (Phase 2)."""

    type: str = "action_sponsored"
    action_type: str = ""
    action_url: str = ""
    action_label: str = ""
    cpa_value_usd: float = 0.0
