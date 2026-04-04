"""Tests for the OpenRTB 2.6 bid response parser."""

import json
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from inmobi_agent_ads.config import SDKConfig
from inmobi_agent_ads.models import BidResponse
from inmobi_agent_ads.pipeline.openrtb_parser import parse_bid_response


def _make_config(**overrides):
    defaults = dict(
        agent_id="test-agent",
        api_key="test-key",
        blocked_advertisers=[],
    )
    defaults.update(overrides)
    return SDKConfig(**defaults)


def _make_adm():
    return json.dumps({
        "ver": "1.2",
        "assets": [
            {"id": 1, "title": {"text": "Test Ad Headline"}},
            {"id": 2, "img": {"type": 3, "url": "https://img.test/ad.jpg", "w": 300, "h": 200}},
            {"id": 3, "data": {"type": 2, "value": "Test description"}},
            {"id": 4, "data": {"type": 1, "value": "TestBrand"}},
            {"id": 5, "data": {"type": 11, "value": "Click here"}},
        ],
        "link": {"url": "https://track.test/clk?id=test"},
        "eventtrackers": [
            {"event": 1, "method": 1, "url": "https://track.test/imp?id=test"},
        ],
    })


def _make_response(**overrides):
    data = {
        "id": "auction-123",
        "seatbid": [
            {
                "seat": "dsp-test",
                "bid": [
                    {
                        "id": "bid-1",
                        "impid": "1",
                        "price": 4.20,
                        "adid": "adv-1",
                        "adomain": ["test.com"],
                        "crid": "cr-1",
                        "cat": ["IAB20"],
                        "adm": _make_adm(),
                        "nurl": "",
                        "exp": 60,
                    }
                ],
            }
        ],
        "cur": "USD",
        "ext": {
            "resp_time_ms": 50,
            "auction_type": "second_price",
            "bidders_count": 3,
        },
    }
    data.update(overrides)
    return BidResponse(**data)


def test_successful_parse():
    config = _make_config()
    response = _make_response()
    ad = parse_bid_response(response, config, request_id="req-1")

    assert ad is not None
    assert ad.headline == "Test Ad Headline"
    assert ad.description == "Test description"
    assert ad.cta == "Click here"
    assert ad.image_url == "https://img.test/ad.jpg"
    assert ad.destination_url == "https://track.test/clk?id=test"
    assert ad.impression_url == "https://track.test/imp?id=test"
    assert ad.win_price_usd == 4.20
    assert ad.disclosure == "Sponsored"


def test_no_fill():
    config = _make_config()
    response = BidResponse(
        id="auction-456",
        seatbid=[],
        nbr=0,
        ext={"resp_time_ms": 100, "no_fill_reason": "no_campaigns"},
    )
    ad = parse_bid_response(response, config, request_id="req-2")
    assert ad is None


def test_brand_safety_blocks():
    config = _make_config(blocked_advertisers=["test.com"])
    response = _make_response()
    ad = parse_bid_response(response, config, request_id="req-3")
    assert ad is None


def test_impid_mismatch():
    config = _make_config()
    response = _make_response()
    response.seatbid[0].bid[0].impid = "99"
    ad = parse_bid_response(response, config, request_id="req-4")
    assert ad is None


def test_auction_metadata():
    config = _make_config()
    response = _make_response()
    ad = parse_bid_response(response, config, request_id="req-5")

    assert ad is not None
    assert ad.auction_metadata.auction_id == "auction-123"
    assert ad.auction_metadata.resp_time_ms == 50
    assert ad.auction_metadata.bidders_count == 3
    assert ad.auction_metadata.winning_seat == "dsp-test"
