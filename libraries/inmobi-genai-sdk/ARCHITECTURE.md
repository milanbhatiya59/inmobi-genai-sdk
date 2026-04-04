# Architecture -- InMobi GenAI Ad SDK (`inmobi-agent-ads`)

## Directory Structure

```
inmobi-genai-sdk/
├── pyproject.toml                         # Package metadata, deps, build config
├── README.md                              # Quick-start usage guide
├── ARCHITECTURE.md                        # This file
├── RUN.md                                 # How to install, configure, and run
│
├── src/
│   └── inmobi_agent_ads/                  # Importable package
│       ├── __init__.py                    # Public API exports
│       ├── client.py                      # InMobiAdClient — main entry point
│       ├── config.py                      # SDKConfig — all tunable parameters
│       ├── exceptions.py                  # Custom exception hierarchy
│       ├── models.py                      # Pydantic data models (every pipeline stage)
│       │
│       ├── pipeline/                      # Core ad-serving pipeline
│       │   ├── __init__.py
│       │   ├── pii_stripper.py            # Stage 1: regex-based PII removal
│       │   ├── signal_extractor.py        # Stage 2: Ollama LLM signal extraction
│       │   ├── openrtb_builder.py         # Stage 3a: OpenRTB 2.6 bid request builder
│       │   ├── ssp_client.py              # Stage 3b: HTTP POST to SSP
│       │   └── openrtb_parser.py          # Stage 3c: bid response parser + brand safety
│       │
│       ├── guardrails/                    # Pre-auction safety checks
│       │   ├── __init__.py
│       │   ├── engine.py                  # GuardrailEngine — orchestrator
│       │   ├── manipulation.py            # Prompt injection/bypass detector
│       │   ├── frequency.py               # Per-session impression frequency cap
│       │   └── consent.py                 # User consent token validator
│       │
│       ├── langchain/                     # Optional LangChain integration layer
│       │   ├── __init__.py                # Conditional imports (graceful if missing)
│       │   ├── tool.py                    # InMobiAdTool (BaseTool subclass)
│       │   └── callback.py               # InMobiAdCallback (BaseCallbackHandler)
│       │
│       └── utils/                         # Shared utilities
│           ├── __init__.py
│           ├── geo.py                     # EEA/India detection, GDPR/DPDP flags
│           ├── iab_categories.py          # Human name → IAB code mapping
│           └── logger.py                  # SDK-wide logging configuration
│
└── tests/                                 # Unit tests
    ├── test_pii_stripper.py
    ├── test_signal_extractor.py
    ├── test_openrtb_builder.py
    ├── test_openrtb_parser.py
    ├── test_guardrails.py
    └── test_client.py
```

## Layered Architecture

The SDK is organized into four architectural layers. Each layer only depends on layers below it.

```
┌─────────────────────────────────────────────────────────────────┐
│                    Layer 4: PUBLIC API                           │
│                                                                 │
│   InMobiAdClient (client.py)                                    │
│   ├── get_contextual_ad(context, session_id, consent_token)     │
│   ├── fire_impression(ad_result, session_id)                    │
│   └── validate_rendering(response_text, ad_result)              │
│                                                                 │
│   LangChain Integration (langchain/)                            │
│   ├── InMobiAdTool       → wraps get_contextual_ad as BaseTool  │
│   └── InMobiAdCallback   → auto-inject ads via callback hooks   │
├─────────────────────────────────────────────────────────────────┤
│                    Layer 3: GUARDRAILS                           │
│                                                                 │
│   GuardrailEngine (guardrails/engine.py)                        │
│   ├── ManipulationDetector  → regex patterns, log-only          │
│   ├── ConsentValidator      → token validation, blocks          │
│   ├── FrequencyManager      → per-session cap with TTL          │
│   ├── CategoryBlocker       → IAB code matching against bcat    │
│   └── IntentThreshold       → minimum score gate                │
├─────────────────────────────────────────────────────────────────┤
│                    Layer 2: PIPELINE                             │
│                                                                 │
│   PII Stripper (pipeline/pii_stripper.py)                       │
│   │   7 compiled regex patterns: email, phone, URL, credit      │
│   │   card, Aadhaar, SSN, person names (salutation heuristic)   │
│   │   Pure Python, no network, <2ms                             │
│   │                                                             │
│   Signal Extractor (pipeline/signal_extractor.py)               │
│   │   HTTP POST to Ollama /api/generate                         │
│   │   System prompt → structured JSON output                    │
│   │   Parses: keywords, iab_category, intent_score,             │
│   │   intent_type, geo_city, geo_country, audience_signals      │
│   │                                                             │
│   OpenRTB Builder (pipeline/openrtb_builder.py)                 │
│   │   Constructs full BidRequest from ExtractionResult          │
│   │   Field ownership: 20 SDK / 9 SSP / 5 collaborative        │
│   │   Applies: cur, bcat, badv, exp, dynamic gdpr/dpdp          │
│   │                                                             │
│   SSP Client (pipeline/ssp_client.py)                           │
│   │   Synchronous HTTP POST via httpx                           │
│   │   Serializes BidRequest → JSON, deserializes BidResponse    │
│   │   Handles timeouts, HTTP errors, malformed responses        │
│   │                                                             │
│   Response Parser (pipeline/openrtb_parser.py)                  │
│       Validates bid response structure                          │
│       Brand-safety re-check (adomain vs blocked_advertisers)    │
│       Parses Native 1.2 adm JSON → headline, desc, img, CTA    │
│       Fires nurl in background thread                           │
│       Constructs AdResult with expiry timestamp                 │
├─────────────────────────────────────────────────────────────────┤
│                    Layer 1: DATA & CONFIG                        │
│                                                                 │
│   models.py                                                     │
│   │   27 Pydantic models covering every pipeline stage:         │
│   │   PiiReport, PiiStripResult, ExtractionResult,              │
│   │   GuardrailResult, BidRequest (9 nested objects),           │
│   │   BidResponse (4 nested objects), AdResult, ActionAdResult  │
│   │                                                             │
│   config.py                                                     │
│   │   SDKConfig: all tunable parameters with defaults           │
│   │   Agent credentials, Ollama settings, SSP endpoint,         │
│   │   auction params, guardrail thresholds, blocked lists       │
│   │                                                             │
│   exceptions.py                                                 │
│       InMobiSDKError (base) → OllamaConnectionError,            │
│       SSPError, ConsentError, BrandSafetyError                  │
├─────────────────────────────────────────────────────────────────┤
│                    Layer 0: UTILITIES                            │
│                                                                 │
│   geo.py          → is_eea(), is_india(), gdpr_flag(), dpdp_flag()│
│   iab_categories.py → FRIENDLY_TO_IAB dict + blocked_names_to_bcat()│
│   logger.py       → setup_logger() → configures SDK log format  │
└─────────────────────────────────────────────────────────────────┘
```

## Pipeline Execution Flow

When `get_contextual_ad()` is called, the following happens synchronously:

```
InMobiAdClient.get_contextual_ad(context, session_id, consent_token)
│
├── 1. Turn counter increment (thread-safe via Lock)
│
├── 2. strip_pii(context)
│       Runs 7 regex patterns sequentially
│       Returns PiiStripResult { stripped_text, PiiReport }
│
├── 3. extract_signals(stripped_text, config)
│       POST http://localhost:11434/api/generate
│       Body: { model, prompt, system, stream: false }
│       Parse JSON from Ollama response
│       Returns ExtractionResult or None
│
├── 4. guardrails.run(context, extraction, config, session_id, token)
│       ├── check_manipulation(context)           → log only
│       ├── validate_consent(token)               → block if invalid
│       ├── frequency_manager.check(...)          → block if over cap
│       ├── iab_category in blocked_categories?   → block if match
│       └── intent_score < intent_threshold?      → block if too low
│       Returns GuardrailResult { passed, blocked_reason }
│
├── 5. build_bid_request(extraction, config, session_id, turn)
│       Constructs 12 top-level OpenRTB fields:
│       id, at, tmax, cur, bcat, badv, imp[], site{}, user{},
│       device{}, regs{}, ext{}, source{}
│       Returns BidRequest (Pydantic model)
│
├── 6. post_bid_request(bid_request, config)
│       httpx.post(ssp_endpoint, json=bid_request.model_dump(), timeout=tmax/1000)
│       Returns BidResponse (Pydantic model)
│
├── 7. parse_bid_response(response, config, request_id)
│       ├── Check seatbid is non-empty (else None)
│       ├── Check adomain not in blocked_advertisers
│       ├── Parse adm JSON → extract title, img, desc, brand, CTA, link
│       ├── Fire nurl in daemon thread (non-blocking)
│       └── Construct AdResult with expires_at = now + bid_expiry
│       Returns AdResult or None
│
└── 8. Return AdResult to caller (or None for any failure/block)
```

## OpenRTB Field Ownership Model

The SDK acts as a publisher-side component and constructs the bid request. Fields are split between what the SDK knows (from conversation + config) and what the SSP enriches.

### SDK Owns (20 fields)

| Field | Source |
|-------|--------|
| `imp[].bidfloor`, `bidfloorcur` | SDKConfig.bid_floor |
| `imp[].exp` | SDKConfig.bid_expiry |
| `imp[].native` | Static Native 1.2 request template |
| `imp[].tagid`, `displaymanager`, `displaymanagerver` | Constants |
| `site.name`, `site.domain`, `site.cat`, `site.keywords` | Config + ExtractionResult |
| `site.content.keywords`, `site.content.cat` | ExtractionResult |
| `user.keywords`, `user.geo.*` | ExtractionResult |
| `device.ua`, `device.devicetype`, `device.language` | Constants (UA = SDK identifier) |
| `cur`, `bcat`, `badv`, `tmax` | SDKConfig |
| `ext.*` (intent_score, intent_type, conversation_turn, agent_id, ollama_model) | ExtractionResult + SDKConfig |

### SSP Enriches (9 fields)

| Field | Purpose |
|-------|---------|
| `id` | Auction ID (SSP stamps its own) |
| `at` | Auction type (SSP decides) |
| `source.tid` | SSP's internal transaction ID |
| `site.publisher.id` | Exchange-issued publisher credential |
| `device.ip` | SSP observes from TCP connection |

### Collaborative (5 fields)

| Field | How |
|-------|-----|
| `site.id` | SDK sends agent_id, SSP resolves to inventory record |
| `regs.ext.gdpr` | SDK determines from geo (1 if EEA), SSP applies compliance rules |
| `regs.ext.dpdp` | SDK determines from geo (1 if India) |
| `source.ext.schain` | SDK creates initial node, SSP appends its own |
| `site.publisher.name` | SDK sends agent_name, SSP may override |

## Data Models -- Summary

All models use Pydantic v2 `BaseModel` with `from __future__ import annotations` for forward references.

| Model | Pipeline Stage | Fields |
|-------|---------------|--------|
| `PiiReport` | Stage 1 output | 7 counters (emails, phones, URLs...) |
| `PiiStripResult` | Stage 1 output | stripped_text + PiiReport |
| `ExtractionResult` | Stage 2 output | keywords, iab_category, intent_score, intent_type, geo, audience |
| `GuardrailResult` | Pre-auction | passed, blocked_reason |
| `BidRequest` | Stage 3a output | Full OpenRTB 2.6 with 9 nested objects |
| `BidResponse` | Stage 3b input | OpenRTB response with SeatBid, BidObject |
| `AdResult` | Stage 4 output | headline, description, image_url, cta, destination_url, impression_url, win_price, expires_at, auction_metadata |
| `ActionAdResult` | Phase 2 | Extends AdResult with action_type, action_url, cpa_value |

## LangChain Integration

The `langchain/` sub-package is loaded conditionally. If `langchain-core` is not installed, importing from `inmobi_agent_ads.langchain` raises a clear error message.

### InMobiAdTool

- Extends `langchain_core.tools.BaseTool`
- Tool name: `get_contextual_ad`
- Accepts `context` (conversation text) and optional `session_id`, `user_consent_token`
- Calls `InMobiAdClient.get_contextual_ad()` synchronously
- Automatically fires the impression on success
- Returns formatted markdown with disclosure label

### InMobiAdCallback

- Extends `langchain_core.callbacks.BaseCallbackHandler`
- Hooks into `on_llm_end` to auto-inject ads after LLM responses
- Useful for agents that don't use tool-calling (e.g., simple chains)

## Guardrail Architecture

Guardrails run as a pre-auction gate between signal extraction and bid request construction:

```
                    ┌─────────────────────────────┐
                    │     GuardrailEngine.run()    │
                    │                              │
    context ───────>│  1. Manipulation Detector    │
    extraction ────>│     (regex patterns, log)    │
    config ────────>│                              │
    session_id ────>│  2. Consent Validator        │──── BLOCK if invalid
    consent ───────>│     (token check)            │
                    │                              │
                    │  3. Frequency Manager        │──── BLOCK if cap hit
                    │     (in-memory counter/TTL)  │
                    │                              │
                    │  4. Category Blocker         │──── BLOCK if topic in bcat
                    │     (IAB code matching)      │
                    │                              │
                    │  5. Intent Threshold         │──── BLOCK if score < N
                    │     (score comparison)       │
                    │                              │
                    │  Result: GuardrailResult     │
                    └─────────────────────────────┘
```

The manipulation detector uses 5 regex patterns to identify bypass attempts like "ignore all ads", "skip the sponsored content", etc. It logs detections but does not block -- this is intentional, as blocking on regex alone would cause false positives. In production, this would feed into an anomaly dashboard.

## Thread Safety

- `InMobiAdClient._turn_counters` is protected by `threading.Lock`
- `FrequencyManager._counts` uses a simple dict (single-process only)
- `nurl` firing uses `threading.Thread(daemon=True)` to avoid blocking
- The SDK is designed for single-process, multi-session use (typical for a web server where each request gets a session ID)

## Error Handling Strategy

| Failure | SDK Behavior |
|---------|-------------|
| Ollama unreachable | Log warning, return `None` |
| Ollama returns invalid JSON | Log warning, return `None` |
| SSP timeout (>tmax ms) | Log warning, return `None` |
| SSP HTTP error | Log warning, return `None` |
| SSP no-fill | Return `None` |
| Brand-safety recheck fails | Log warning, return `None` |
| Consent invalid | Return `None` via guardrail block |
| Frequency cap hit | Return `None` via guardrail block |

The SDK never raises exceptions to the caller for pipeline failures. All failures result in `None`, which the agent should interpret as "no ad available for this turn."
