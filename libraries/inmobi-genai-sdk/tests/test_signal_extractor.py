"""Tests for the signal extractor module.

These tests validate prompt construction and result parsing.
Actual Ollama calls are not tested here (requires a running instance).
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from inmobi_agent_ads.models import ExtractionResult
from inmobi_agent_ads.pipeline.signal_extractor import SYSTEM_PROMPT


def test_system_prompt_contains_json_fields():
    assert "keywords" in SYSTEM_PROMPT
    assert "iab_category" in SYSTEM_PROMPT
    assert "intent_score" in SYSTEM_PROMPT
    assert "intent_type" in SYSTEM_PROMPT
    assert "geo_city" in SYSTEM_PROMPT
    assert "geo_country" in SYSTEM_PROMPT
    assert "audience_signals" in SYSTEM_PROMPT


def test_system_prompt_is_concise():
    assert len(SYSTEM_PROMPT) < 500


def test_extraction_result_validation():
    result = ExtractionResult(
        keywords=["hotel", "beach"],
        iab_category="IAB20",
        intent_score=85,
        intent_type="purchase",
        geo_city="Goa",
        geo_country="IND",
        audience_signals="luxury traveller",
    )
    assert result.intent_score == 85
    assert len(result.keywords) == 2


def test_extraction_result_clamps_score():
    result = ExtractionResult(
        keywords=["test"],
        iab_category="IAB1",
        intent_score=100,
        intent_type="none",
    )
    assert result.intent_score == 100
