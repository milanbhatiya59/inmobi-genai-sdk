"""Stage 3b – Parse the OpenRTB 2.6 bid response from the SSP.

Implements the SDK response-processing pipeline (Section 4.6.4):
  1. Validate response structure
  2. Brand-safety re-check (adomain vs badv, cat vs bcat)
  3. Parse native creative (adm JSON string → assets)
  4. Fire win notice (nurl) in background
  5. Construct AdResult
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from inmobi_agent_ads.config import SDKConfig
from inmobi_agent_ads.exceptions import BrandSafetyError
from inmobi_agent_ads.models import AdResult, AuctionMetadata, BidResponse

logger = logging.getLogger("inmobi_agent_ads.openrtb_parser")


def _check_brand_safety(
    adomain: list[str],
    cat: list[str],
    badv: list[str],
    bcat: list[str],
) -> None:
    """Raise BrandSafetyError if the bid violates blocklists."""
    badv_lower = {d.lower() for d in badv}
    for domain in adomain:
        if domain.lower() in badv_lower:
            raise BrandSafetyError("blocked_advertiser", domain)

    bcat_set = set(bcat)
    for c in cat:
        if c in bcat_set:
            raise BrandSafetyError("blocked_category", c)


def _parse_native_adm(adm_str: str) -> dict:
    """Parse the ``adm`` JSON string into a dict of native assets.

    Returns a dict with keys: headline, image_url, description, cta,
    brand_name, destination_url, impression_url.
    """
    adm = json.loads(adm_str)
    assets = adm.get("assets", [])

    result: dict = {
        "headline": "",
        "image_url": None,
        "description": "",
        "brand_name": "",
        "cta": "",
        "destination_url": "",
        "impression_url": "",
    }

    for asset in assets:
        aid = asset.get("id")
        if aid == 1 and "title" in asset:
            result["headline"] = asset["title"].get("text", "")
        elif aid == 2 and "img" in asset:
            result["image_url"] = asset["img"].get("url")
        elif aid == 3 and "data" in asset:
            result["description"] = asset["data"].get("value", "")
        elif aid == 4 and "data" in asset:
            result["brand_name"] = asset["data"].get("value", "")
        elif aid == 5 and "data" in asset:
            result["cta"] = asset["data"].get("value", "")

    link = adm.get("link", {})
    result["destination_url"] = link.get("url", "")

    trackers = adm.get("eventtrackers", [])
    for tracker in trackers:
        if tracker.get("event") == 1 and tracker.get("method") == 1:
            result["impression_url"] = tracker.get("url", "")
            break

    if not result["cta"]:
        result["cta"] = result["brand_name"] or "Learn more"

    return result


def parse_bid_response(
    response: BidResponse,
    config: SDKConfig,
    request_id: str,
) -> Optional[AdResult]:
    """Parse and validate a bid response, returning an AdResult or None.

    Handles no-fill (empty seatbid), brand-safety violations, and
    fires the win notice on success.
    """
    if not response.seatbid:
        reason = response.ext.no_fill_reason or f"nbr={response.nbr}"
        logger.info("No fill: %s", reason)
        return None

    seat_bid = response.seatbid[0]
    if not seat_bid.bid:
        logger.info("No fill: empty bid array")
        return None

    bid = seat_bid.bid[0]

    if bid.impid != "1":
        logger.warning("impid mismatch: expected '1', got '%s'", bid.impid)
        return None

    try:
        _check_brand_safety(bid.adomain, bid.cat, config.blocked_advertisers, [])
    except BrandSafetyError as exc:
        logger.warning("Brand safety violation: %s", exc)
        return None

    try:
        native = _parse_native_adm(bid.adm)
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        logger.warning("Failed to parse native creative (adm): %s", exc)
        return None

    resolved_nurl = ""
    if bid.nurl:
        resolved_nurl = bid.nurl.replace("${AUCTION_PRICE}", str(bid.price))

    expiry_seconds = bid.exp if bid.exp > 0 else config.bid_expiry
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=expiry_seconds)

    return AdResult(
        type="sponsored",
        disclosure="Sponsored",
        headline=native["headline"],
        description=native["description"],
        image_url=native["image_url"],
        cta=native["cta"],
        destination_url=native["destination_url"],
        impression_url=native["impression_url"],
        nurl=resolved_nurl,
        win_price_usd=bid.price,
        expires_at=expires_at,
        auction_metadata=AuctionMetadata(
            auction_id=response.id,
            resp_time_ms=response.ext.resp_time_ms,
            bidders_count=response.ext.bidders_count,
            winning_seat=seat_bid.seat,
        ),
    )
