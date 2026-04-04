"""Tests for the PII stripping pipeline stage."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from inmobi_agent_ads.pipeline.pii_stripper import strip_pii


def test_strips_email():
    result = strip_pii("Contact me at john@example.com for details")
    assert "[EMAIL]" in result.stripped_text
    assert "john@example.com" not in result.stripped_text
    assert result.report.emails == 1


def test_strips_phone():
    result = strip_pii("Call me at +91-9876543210 for details")
    assert "[PHONE]" in result.stripped_text
    assert result.report.phone_numbers >= 1


def test_strips_url():
    result = strip_pii("Visit https://example.com/page for more info")
    assert "[URL]" in result.stripped_text
    assert "https://example.com" not in result.stripped_text
    assert result.report.urls == 1


def test_strips_aadhaar():
    result = strip_pii("My Aadhaar is 1234 5678 9012")
    assert "[AADHAAR]" in result.stripped_text
    assert result.report.aadhaar_numbers >= 1


def test_strips_ssn():
    result = strip_pii("SSN: 123-45-6789")
    assert "[SSN]" in result.stripped_text
    assert result.report.ssn_numbers == 1


def test_strips_person_name():
    result = strip_pii("I spoke with Mr. Sharma about this")
    assert "[PERSON]" in result.stripped_text
    assert "Mr. Sharma" not in result.stripped_text
    assert result.report.person_names == 1


def test_preserves_normal_text():
    text = "I want to book a hotel in Goa for 15000 per night"
    result = strip_pii(text)
    assert result.stripped_text == text
    assert result.report.emails == 0
    assert result.report.phone_numbers == 0


def test_empty_input():
    result = strip_pii("")
    assert result.stripped_text == ""


def test_multiple_pii():
    text = "Mr. Kumar at kumar@test.com, phone +91 9876543210, SSN 123-45-6789"
    result = strip_pii(text)
    assert "[PERSON]" in result.stripped_text
    assert "[EMAIL]" in result.stripped_text
    assert "[SSN]" in result.stripped_text
    assert result.report.person_names >= 1
    assert result.report.emails == 1
    assert result.report.ssn_numbers == 1
