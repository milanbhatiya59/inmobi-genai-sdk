"""Mock auction simulator.

Performs SSP enrichment (per Section 4.4.3) and runs a mock
second-price auction against the creative bank.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import random
import uuid

from creative_bank import Creative, find_creative

BEACON_SECRET = "inmobi-beacon-secret-key"
SSP_BASE_URL = "http://localhost:8000"


def _compute_beacon_hmac(auction_id: str, ad_id: str, event: str) -> str:
    msg = f"{auction_id}:{ad_id}:{event}"
    return hmac.new(
        BEACON_SECRET.encode(), msg.encode(), hashlib.sha256
    ).hexdigest()


def _build_native_adm(creative: Creative, auction_id: str, ad_id: str) -> str:
    """Build a Native 1.2 ``adm`` JSON string from a creative."""
    imp_hash = _compute_beacon_hmac(auction_id, ad_id, "impression")

    adm = {
        "ver": "1.2",
        "assets": [
            {"id": 1, "title": {"text": creative.title}},
            {
                "id": 2,
                "img": {
                    "type": 3,
                    "url": creative.image_url,
                    "w": 300,
                    "h": 200,
                },
            },
            {"id": 3, "data": {"type": 2, "value": creative.description}},
            {"id": 4, "data": {"type": 1, "value": creative.brand_name}},
            {"id": 5, "data": {"type": 11, "value": creative.cta_text}},
        ],
        "link": {
            "url": (
                f"https://track.mock-ssp.local/clk"
                f"?id={auction_id}&redir={creative.click_url}"
            ),
        },
        "eventtrackers": [
            {
                "event": 1,
                "method": 1,
                "url": (
                    f"{SSP_BASE_URL}/beacon"
                    f"?auction_id={auction_id}&ad_id={ad_id}"
                    f"&event=impression&hash={imp_hash}"
                ),
            }
        ],
    }
    return json.dumps(adm)


def run_auction(bid_request: dict) -> dict:
    """Simulate a full SSP auction cycle.

    1. SSP enrichment (stamp IDs, resolve publisher, extend schain)
    2. Find matching creative
    3. Simulate second-price auction
    4. Return OpenRTB 2.6 bid response
    """
    auction_id = f"auction-{uuid.uuid4().hex[:12]}"
    resp_time = random.randint(30, 100)

    # Simulate ~20% no-fill
    if random.random() < 0.20:
        return {
            "id": auction_id,
            "seatbid": [],
            "nbr": 0,
            "ext": {
                "resp_time_ms": resp_time,
                "bidders_count": 0,
                "no_fill_reason": "no_matching_campaigns",
            },
        }

    site_cat = bid_request.get("site", {}).get("cat", [])
    badv = bid_request.get("badv", [])
    bid_floor = (
        bid_request.get("imp", [{}])[0].get("bidfloor", 3.00)
        if bid_request.get("imp")
        else 3.00
    )

    creative = find_creative(site_cat, badv)
    if creative is None:
        return {
            "id": auction_id,
            "seatbid": [],
            "nbr": 0,
            "ext": {
                "resp_time_ms": resp_time,
                "bidders_count": 0,
                "no_fill_reason": "no_creative_match",
            },
        }

    # Simulate price – random within the creative's range, above floor
    min_price = max(creative.price_range[0], bid_floor)
    max_price = creative.price_range[1]
    if min_price > max_price:
        max_price = min_price + 1.0
    win_price = round(random.uniform(min_price, max_price), 2)

    bid_id = f"bid-{uuid.uuid4().hex[:8]}"
    ad_id = f"adv-{creative.adomain.replace('.', '-')}-001"
    adm = _build_native_adm(creative, auction_id, ad_id)

    # SSP enrichment – stamp IDs, extend schain
    source = bid_request.get("source", {})
    schain = source.get("ext", {}).get("schain", {})
    schain_nodes = schain.get("nodes", [])
    schain_nodes.append({
        "asi": "exchange.inmobi.com",
        "sid": "ssp-node-001",
        "hp": 1,
    })

    bidders_count = random.randint(1, 5)

    return {
        "id": auction_id,
        "seatbid": [
            {
                "seat": f"dsp-seat-{random.choice(['dv360', 'ttd', 'inmobi', 'xandr'])}",
                "bid": [
                    {
                        "id": bid_id,
                        "impid": "1",
                        "price": win_price,
                        "adid": ad_id,
                        "adomain": [creative.adomain],
                        "crid": f"creative-{creative.adomain.replace('.', '-')}-v1",
                        "cat": site_cat,
                        "adm": adm,
                        "nurl": (
                            f"https://track.mock-ssp.local/win"
                            f"?id={auction_id}&price=${{AUCTION_PRICE}}"
                        ),
                        "exp": 60,
                    }
                ],
            }
        ],
        "cur": "USD",
        "ext": {
            "resp_time_ms": resp_time,
            "auction_type": "second_price",
            "bidders_count": bidders_count,
            "no_bid_reasons": {},
        },
    }
