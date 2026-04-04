"""Tests for the InMobiAdClient orchestrator.

Tests the public API surface. Full pipeline tests require Ollama + mock SSP.
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from inmobi_agent_ads.models import AdResult, AuctionMetadata


def test_ad_result_model():
    ad = AdResult(
        type="sponsored",
        disclosure="Sponsored",
        headline="Taj Goa Resort",
        description="Beach rooms from 14500/night",
        image_url="https://img.test/taj.jpg",
        cta="View offer",
        destination_url="https://track.test/clk",
        impression_url="https://track.test/imp",
        win_price_usd=4.20,
        auction_metadata=AuctionMetadata(
            auction_id="auction-1",
            resp_time_ms=87,
            bidders_count=4,
            winning_seat="dv360",
        ),
    )
    assert ad.type == "sponsored"
    assert ad.win_price_usd == 4.20
    assert ad.auction_metadata.bidders_count == 4


def test_client_init():
    from inmobi_agent_ads.client import InMobiAdClient

    client = InMobiAdClient(
        agent_id="test-agent",
        api_key="test-key",
        log_level=50,  # CRITICAL — suppress logs
    )
    assert client.config.agent_id == "test-agent"
    assert client.config.api_key == "test-key"
    assert client.config.extraction_cache_ttl == 300
    assert client.config.extraction_cache_size == 128
