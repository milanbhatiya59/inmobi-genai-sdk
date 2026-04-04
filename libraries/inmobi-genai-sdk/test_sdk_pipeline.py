"""SDK Pipeline Latency Test -- measures every stage independently.

Bypasses LangChain and the demo agent entirely. Calls each SDK pipeline
stage directly with time.perf_counter() to produce a per-stage latency
breakdown.

Tests the multi-layer extraction optimisation:
  Layer 1: Similarity cache
  Layer 2: Fast regex/keyword extractor
  Layer 3: Ollama LLM (with optimised prompt + regex hints)

Prerequisites:
  1. Ollama running:  ollama serve  (with llama3.2:3b pulled)
  2. Mock SSP running: cd ../mock-ssp && uvicorn main:app --port 8000
  3. SDK installed:    uv pip install -e .
  4. Run:              python test_sdk_pipeline.py
"""

from __future__ import annotations

import sys
import time
from dataclasses import dataclass, field
from typing import Optional

import httpx

from inmobi_agent_ads.client import InMobiAdClient
from inmobi_agent_ads.config import SDKConfig
from inmobi_agent_ads.guardrails.engine import GuardrailEngine
from inmobi_agent_ads.models import AdResult, ExtractionResult
from inmobi_agent_ads.pipeline.extraction_cache import ExtractionCache
from inmobi_agent_ads.pipeline.fast_extractor import fast_extract
from inmobi_agent_ads.pipeline.openrtb_builder import build_bid_request
from inmobi_agent_ads.pipeline.openrtb_parser import parse_bid_response
from inmobi_agent_ads.pipeline.pii_stripper import strip_pii
from inmobi_agent_ads.pipeline.signal_extractor import extract_signals
from inmobi_agent_ads.pipeline.smart_extractor import reset_cache, smart_extract
from inmobi_agent_ads.pipeline.ssp_client import post_bid_request

# ──────────────────────────────────────────────────────────────────────
# Configuration
# ──────────────────────────────────────────────────────────────────────

OLLAMA_HOST = "http://localhost:11434"
OLLAMA_MODEL = "llama3.2:3b"
SSP_ENDPOINT = "http://localhost:8000/openrtb/bid"

CONFIG = SDKConfig(
    agent_id="latency-test",
    api_key="test-api-key",
    ollama_model=OLLAMA_MODEL,
    ollama_host=OLLAMA_HOST,
    ollama_timeout=30.0,
    ssp_endpoint=SSP_ENDPOINT,
    tmax=5000,
    intent_threshold=50,
    frequency_cap=100,
    blocked_categories=["politics", "adult"],
    blocked_advertisers=[],
    bid_floor=3.00,
    bid_expiry=60,
    agent_name="LatencyTestAgent",
    agent_domain="test.local",
    agent_category="travel",
)

# ──────────────────────────────────────────────────────────────────────
# Test cases
# ──────────────────────────────────────────────────────────────────────

TEST_CASES = [
    (
        "LOW INTENT",
        "I heard Goa is nice",
    ),
    (
        "MEDIUM INTENT",
        "I'm thinking about visiting Goa next month, maybe a beach hotel",
    ),
    (
        "HIGH INTENT",
        "I want a beachside hotel in Goa under 15000 per night for this weekend, "
        "2 adults, preferably with pool and breakfast included",
    ),
]

# ──────────────────────────────────────────────────────────────────────
# Stage result tracking
# ──────────────────────────────────────────────────────────────────────


@dataclass
class StageResult:
    name: str
    time_ms: float
    status: str
    stopped: bool = False


@dataclass
class TestResult:
    label: str
    input_text: str
    stages: list[StageResult] = field(default_factory=list)
    total_ms: float = 0.0
    e2e_ms: float = 0.0
    ad_result: Optional[AdResult] = None


# ──────────────────────────────────────────────────────────────────────
# Startup checks
# ──────────────────────────────────────────────────────────────────────


def check_ollama() -> bool:
    try:
        r = httpx.get(f"{OLLAMA_HOST}/api/tags", timeout=5.0)
        models = [m["name"] for m in r.json().get("models", [])]
        if any(OLLAMA_MODEL in m for m in models):
            print(f"  Ollama ............ OK ({OLLAMA_HOST}, model {OLLAMA_MODEL} available)")
            return True
        print(f"  Ollama ............ FAIL (model {OLLAMA_MODEL} not found)")
        print(f"                     Available: {models}")
        print(f"                     Fix: ollama pull {OLLAMA_MODEL}")
        return False
    except Exception as exc:
        print(f"  Ollama ............ FAIL ({exc})")
        print(f"                     Fix: ollama serve")
        return False


def check_ssp() -> bool:
    try:
        r = httpx.get(f"{SSP_ENDPOINT.rsplit('/', 2)[0]}/health", timeout=5.0)
        if r.status_code == 200:
            print(f"  Mock SSP .......... OK ({SSP_ENDPOINT})")
            return True
        print(f"  Mock SSP .......... FAIL (HTTP {r.status_code})")
        return False
    except Exception as exc:
        print(f"  Mock SSP .......... FAIL ({exc})")
        print(f"                     Fix: cd ../mock-ssp && uvicorn main:app --port 8000")
        return False


def warm_up_ollama() -> None:
    """Send a throwaway request so the model is loaded into memory."""
    print("\n  Warming up Ollama (loading model into memory)...", end="", flush=True)
    t0 = time.perf_counter()
    try:
        httpx.post(
            f"{OLLAMA_HOST}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": "hello",
                "system": "reply with one word",
                "stream": False,
                "options": {"num_predict": 4},
            },
            timeout=60.0,
        )
        elapsed = (time.perf_counter() - t0) * 1000
        print(f" done ({elapsed:.0f}ms)")
    except Exception as exc:
        print(f" failed ({exc})")


# ──────────────────────────────────────────────────────────────────────
# Run a single test case stage-by-stage
# ──────────────────────────────────────────────────────────────────────


def run_test(label: str, input_text: str) -> TestResult:
    result = TestResult(label=label, input_text=input_text)
    pipeline_start = time.perf_counter()

    # Stage 1 -- PII Strip
    t0 = time.perf_counter()
    pii_result = strip_pii(input_text)
    t1 = time.perf_counter()
    pii_count = sum([
        pii_result.report.emails,
        pii_result.report.phone_numbers,
        pii_result.report.urls,
        pii_result.report.credit_cards,
        pii_result.report.aadhaar_numbers,
        pii_result.report.ssn_numbers,
        pii_result.report.person_names,
    ])
    result.stages.append(StageResult(
        name="PII Strip",
        time_ms=(t1 - t0) * 1000,
        status=f"OK ({pii_count} items removed)",
    ))

    # Stage 2a -- Fast Regex Extraction
    t0 = time.perf_counter()
    fast_result = fast_extract(pii_result.stripped_text)
    t1 = time.perf_counter()
    result.stages.append(StageResult(
        name="Fast Regex Extract",
        time_ms=(t1 - t0) * 1000,
        status=(
            f"confidence={fast_result.confidence:.2f}, "
            f"signals={fast_result.signals_found}, "
            f"score={fast_result.result.intent_score}"
        ),
    ))

    # Stage 2b -- Smart Extraction (cache -> regex -> LLM orchestrator)
    t0 = time.perf_counter()
    try:
        extraction = smart_extract(pii_result.stripped_text, CONFIG)
        t1 = time.perf_counter()
        if extraction is None:
            result.stages.append(StageResult(
                name="Smart Extraction",
                time_ms=(t1 - t0) * 1000,
                status="NONE (all layers failed)",
                stopped=True,
            ))
            result.total_ms = (t1 - pipeline_start) * 1000
            return result
        result.stages.append(StageResult(
            name="Smart Extraction",
            time_ms=(t1 - t0) * 1000,
            status=(
                f"OK (score={extraction.intent_score}, "
                f"cat={extraction.iab_category}, "
                f"type={extraction.intent_type})"
            ),
        ))
    except Exception as exc:
        t1 = time.perf_counter()
        result.stages.append(StageResult(
            name="Smart Extraction",
            time_ms=(t1 - t0) * 1000,
            status=f"ERROR ({exc})",
            stopped=True,
        ))
        result.total_ms = (t1 - pipeline_start) * 1000
        return result

    # Stage 3 -- Guardrails
    guardrail_engine = GuardrailEngine()
    t0 = time.perf_counter()
    guard = guardrail_engine.run(
        context=input_text,
        extraction=extraction,
        config=CONFIG,
        session_id="latency-test-session",
        user_consent_token="test-consent-valid",
    )
    t1 = time.perf_counter()
    if not guard.passed:
        result.stages.append(StageResult(
            name="Guardrails",
            time_ms=(t1 - t0) * 1000,
            status=f"BLOCKED ({guard.blocked_reason})",
            stopped=True,
        ))
        result.total_ms = (t1 - pipeline_start) * 1000
        return result
    result.stages.append(StageResult(
        name="Guardrails",
        time_ms=(t1 - t0) * 1000,
        status="PASS",
    ))

    # Stage 4 -- OpenRTB Build
    t0 = time.perf_counter()
    bid_request = build_bid_request(
        extraction=extraction,
        config=CONFIG,
        session_id="latency-test-session",
        conversation_turn=1,
    )
    t1 = time.perf_counter()
    result.stages.append(StageResult(
        name="OpenRTB Build",
        time_ms=(t1 - t0) * 1000,
        status=f"OK (req_id={bid_request.id[:12]}...)",
    ))

    # Stage 5 -- SSP POST
    t0 = time.perf_counter()
    try:
        bid_response = post_bid_request(bid_request, CONFIG)
        t1 = time.perf_counter()
        has_fill = bool(bid_response.seatbid)
        result.stages.append(StageResult(
            name="SSP POST",
            time_ms=(t1 - t0) * 1000,
            status=f"OK ({'FILL' if has_fill else 'NO FILL'})",
        ))
    except Exception as exc:
        t1 = time.perf_counter()
        result.stages.append(StageResult(
            name="SSP POST",
            time_ms=(t1 - t0) * 1000,
            status=f"ERROR ({exc})",
            stopped=True,
        ))
        result.total_ms = (t1 - pipeline_start) * 1000
        return result

    # Stage 6 -- Response Parse
    t0 = time.perf_counter()
    ad = parse_bid_response(
        response=bid_response,
        config=CONFIG,
        request_id=bid_request.id,
    )
    t1 = time.perf_counter()
    if ad is None:
        result.stages.append(StageResult(
            name="Response Parse",
            time_ms=(t1 - t0) * 1000,
            status="OK (no fill / filtered)",
        ))
    else:
        headline_preview = ad.headline[:40] + ("..." if len(ad.headline) > 40 else "")
        result.stages.append(StageResult(
            name="Response Parse",
            time_ms=(t1 - t0) * 1000,
            status=f'OK (headline="{headline_preview}")',
        ))
        result.ad_result = ad

    result.total_ms = (time.perf_counter() - pipeline_start) * 1000
    return result


# ──────────────────────────────────────────────────────────────────────
# Cache hit test -- re-run the same input to measure cache performance
# ──────────────────────────────────────────────────────────────────────


def run_cache_test(input_text: str) -> float:
    """Run smart_extract on already-cached input and return latency in ms."""
    t0 = time.perf_counter()
    smart_extract(input_text, CONFIG)
    t1 = time.perf_counter()
    return (t1 - t0) * 1000


# ──────────────────────────────────────────────────────────────────────
# Run the full e2e pipeline via InMobiAdClient for comparison
# ──────────────────────────────────────────────────────────────────────


def run_e2e(input_text: str) -> tuple[float, Optional[AdResult]]:
    import logging
    logging.disable(logging.CRITICAL)

    client = InMobiAdClient(
        agent_id="latency-test",
        api_key="test-api-key",
        ollama_model=OLLAMA_MODEL,
        ollama_host=OLLAMA_HOST,
        ollama_timeout=30.0,
        ssp_endpoint=SSP_ENDPOINT,
        tmax=5000,
        intent_threshold=50,
        frequency_cap=100,
        blocked_categories=["politics", "adult"],
        agent_name="LatencyTestAgent",
        agent_domain="test.local",
        agent_category="travel",
        log_level=logging.CRITICAL,
    )

    t0 = time.perf_counter()
    ad = client.get_contextual_ad(
        context=input_text,
        session_id="e2e-test-session",
        user_consent_token="test-consent-valid",
    )
    t1 = time.perf_counter()

    logging.disable(logging.NOTSET)
    return (t1 - t0) * 1000, ad


# ──────────────────────────────────────────────────────────────────────
# Display
# ──────────────────────────────────────────────────────────────────────

COL_NAME = 24
COL_TIME = 12
COL_STATUS = 60


def print_result(result: TestResult) -> None:
    preview = result.input_text[:60] + ("..." if len(result.input_text) > 60 else "")
    print(f"\n{'=' * 3} Test: {result.label} {'=' * (65 - len(result.label))}")
    print(f'Input: "{preview}"')
    print()
    print(f"  {'Stage':<{COL_NAME}} {'Time (ms)':>{COL_TIME}}   Status")
    print(f"  {'-' * COL_NAME}  {'-' * COL_TIME}   {'-' * COL_STATUS}")

    stage_total = 0.0
    for i, stage in enumerate(result.stages, 1):
        stage_total += stage.time_ms
        print(f"  {f'{i}. {stage.name}':<{COL_NAME}} {stage.time_ms:>{COL_TIME}.1f}   {stage.status}")
        if stage.stopped:
            print(f"  {'-- pipeline stopped --':^{COL_NAME + COL_TIME + COL_STATUS}}")
            break

    print(f"  {'-' * COL_NAME}  {'-' * COL_TIME}")
    print(f"  {'TOTAL (staged)':<{COL_NAME}} {stage_total:>{COL_TIME}.1f} ms")

    if result.e2e_ms > 0:
        print(f"  {'TOTAL (e2e client)':<{COL_NAME}} {result.e2e_ms:>{COL_TIME}.1f} ms")

    if result.ad_result:
        ad = result.ad_result
        print(f"\n  Ad Result: {ad.headline}")
        print(f"             {ad.description[:70]}{'...' if len(ad.description) > 70 else ''}")
        print(f"             price=${ad.win_price_usd:.2f}, seat={ad.auction_metadata.winning_seat}")
    print()


def print_summary(results: list[TestResult], cache_times: dict[str, float]) -> None:
    print(f"\n{'=' * 3} SUMMARY {'=' * 63}")
    print()

    header = f"  {'Stage':<{COL_NAME}}"
    for r in results:
        header += f"  {r.label:>16}"
    print(header)
    print(f"  {'-' * COL_NAME}" + f"  {'-' * 16}" * len(results))

    all_stage_names: list[str] = []
    for r in results:
        for s in r.stages:
            if s.name not in all_stage_names:
                all_stage_names.append(s.name)

    for stage_name in all_stage_names:
        row = f"  {stage_name:<{COL_NAME}}"
        for r in results:
            found = False
            for s in r.stages:
                if s.name == stage_name:
                    suffix = ""
                    if s.stopped:
                        suffix = " *"
                    row += f"  {s.time_ms:>13.1f} ms{suffix}"
                    found = True
                    break
            if not found:
                row += f"  {'--':>16}"
        print(row)

    row_total = f"  {'TOTAL (staged)':<{COL_NAME}}"
    for r in results:
        row_total += f"  {r.total_ms:>13.1f} ms"
    print(f"  {'-' * COL_NAME}" + f"  {'-' * 16}" * len(results))
    print(row_total)

    row_e2e = f"  {'TOTAL (e2e client)':<{COL_NAME}}"
    for r in results:
        if r.e2e_ms > 0:
            row_e2e += f"  {r.e2e_ms:>13.1f} ms"
        else:
            row_e2e += f"  {'--':>16}"
    print(row_e2e)

    row_cache = f"  {'Cache re-hit':<{COL_NAME}}"
    for r in results:
        ct = cache_times.get(r.label)
        if ct is not None:
            row_cache += f"  {ct:>13.3f} ms"
        else:
            row_cache += f"  {'--':>16}"
    print(row_cache)

    row_ad = f"  {'Ad returned?':<{COL_NAME}}"
    for r in results:
        if r.ad_result:
            row_ad += f"  {'YES':>16}"
        else:
            stopped_stage = next((s for s in r.stages if s.stopped), None)
            if stopped_stage:
                reason = stopped_stage.status.split("(")[0].strip()
                row_ad += f"  {f'NO ({reason})':>16}"
            else:
                row_ad += f"  {'NO':>16}"
    print(row_ad)

    print()
    print("  * = pipeline stopped at this stage")
    print()


# ──────────────────────────────────────────────────────────────────────
# Main
# ──────────────────────────────────────────────────────────────────────


def main() -> None:
    print()
    print("=" * 72)
    print("  InMobi Agent Ad SDK -- Pipeline Latency Test")
    print("  (with multi-layer extraction: cache / regex / LLM)")
    print("=" * 72)

    print("\nChecking prerequisites...")
    ollama_ok = check_ollama()
    ssp_ok = check_ssp()

    if not ollama_ok or not ssp_ok:
        print("\nPrerequisite check failed. Fix the issues above and retry.")
        sys.exit(1)

    warm_up_ollama()

    reset_cache()

    results: list[TestResult] = []
    cache_times: dict[str, float] = {}

    for label, text in TEST_CASES:
        result = run_test(label, text)

        e2e_ms, e2e_ad = run_e2e(text)
        result.e2e_ms = e2e_ms

        cache_ms = run_cache_test(text)
        cache_times[label] = cache_ms

        print_result(result)
        results.append(result)

    print_summary(results, cache_times)


if __name__ == "__main__":
    main()
