"""Tests for the OpenRTB 2.6 bid request builder."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from inmobi_agent_ads.config import SDKConfig
from inmobi_agent_ads.models import ExtractionResult
from inmobi_agent_ads.pipeline.openrtb_builder import build_bid_request


def _make_config(**overrides):
    defaults = dict(
        agent_id="test-agent",
        api_key="test-key",
        ollama_model="llama3.2:3b",
        agent_name="TestAgent",
        agent_domain="test.com",
        agent_category="travel",
        blocked_categories=["politics"],
        blocked_advertisers=["competitor.com"],
    )
    defaults.update(overrides)
    return SDKConfig(**defaults)


def _make_extraction(**overrides):
    defaults = dict(
        keywords=["beach resort Goa", "luxury hotel"],
        iab_category="IAB20-1",
        intent_score=85,
        intent_type="purchase",
        geo_city="Goa",
        geo_country="IND",
        audience_signals="luxury traveller, family",
    )
    defaults.update(overrides)
    return ExtractionResult(**defaults)


def test_basic_structure():
    config = _make_config()
    extraction = _make_extraction()
    req = build_bid_request(extraction, config, session_id="sess-1")

    assert req.id
    assert req.tmax == 150
    assert req.cur == ["USD"]
    assert len(req.imp) == 1
    assert req.imp[0].bidfloor == 3.00
    assert req.imp[0].exp == 60


def test_site_fields_from_extraction():
    config = _make_config()
    extraction = _make_extraction()
    req = build_bid_request(extraction, config, session_id="sess-1")

    assert req.site.id == "test-agent"
    assert req.site.cat == ["IAB20-1"]
    assert "beach resort Goa" in req.site.keywords
    assert req.site.content.context == 6


def test_user_geo_from_extraction():
    config = _make_config()
    extraction = _make_extraction(geo_country="IND", geo_city="Goa")
    req = build_bid_request(extraction, config, session_id="sess-1")

    assert req.user.geo.country == "IND"
    assert req.user.geo.city == "Goa"


def test_gdpr_flag_for_eea():
    config = _make_config()
    extraction = _make_extraction(geo_country="DEU")
    req = build_bid_request(extraction, config, session_id="sess-1")

    assert req.regs.ext.gdpr == 1
    assert req.regs.ext.dpdp == 0


def test_dpdp_flag_for_india():
    config = _make_config()
    extraction = _make_extraction(geo_country="IND")
    req = build_bid_request(extraction, config, session_id="sess-1")

    assert req.regs.ext.dpdp == 1


def test_bcat_from_blocked_categories():
    config = _make_config(blocked_categories=["politics", "health"])
    extraction = _make_extraction()
    req = build_bid_request(extraction, config, session_id="sess-1")

    assert "IAB11" in req.bcat
    assert "IAB7" in req.bcat


def test_badv_passthrough():
    config = _make_config(blocked_advertisers=["evil.com", "bad.com"])
    extraction = _make_extraction()
    req = build_bid_request(extraction, config, session_id="sess-1")

    assert req.badv == ["evil.com", "bad.com"]


def test_ext_fields():
    config = _make_config()
    extraction = _make_extraction(intent_score=91, intent_type="purchase")
    req = build_bid_request(extraction, config, session_id="sess-1", conversation_turn=4)

    assert req.ext.intent_score == 91
    assert req.ext.intent_type == "purchase"
    assert req.ext.conversation_turn == 4
    assert req.ext.agent_id == "test-agent"
    assert req.ext.ollama_model == "llama3.2:3b"


def test_schain_node():
    config = _make_config()
    extraction = _make_extraction()
    req = build_bid_request(extraction, config, session_id="sess-1")

    nodes = req.source.ext.schain.nodes
    assert len(nodes) == 1
    assert nodes[0].asi == "inmobi.com"
    assert nodes[0].sid == "test-agent"
