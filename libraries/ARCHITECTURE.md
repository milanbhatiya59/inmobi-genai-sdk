# System Architecture -- InMobi Agent Ad SDK

## Overview

This project consists of three independent components that work together to demonstrate a complete ad monetization pipeline for GenAI agents:

```
┌─────────────────────────────────────────────────────────────────────────┐
│                     DEVELOPER'S MACHINE                                 │
│                                                                         │
│  ┌──────────────────────┐    in-process     ┌────────────────────────┐  │
│  │   sdk-test-agent/    │ ──── call ──────> │   inmobi-genai-sdk/    │  │
│  │                      │                   │                        │  │
│  │  Gemini LLM (cloud)  │ <── AdResult ──── │  PII Stripper          │  │
│  │  LangChain Agent     │                   │  Ollama Extractor ──┐  │  │
│  │  InMobiAdTool        │                   │  Guardrail Engine   │  │  │
│  │  REPL Interface      │                   │  OpenRTB Builder    │  │  │
│  └──────────────────────┘                   │  Response Parser    │  │  │
│                                             └──────────┬─────────┘  │  │
│                                                        │            │  │
│  ┌─────────────────────┐                               │            │  │
│  │  Ollama (local LLM) │ <── signal extraction ────────┘            │  │
│  │  llama3.2:3b        │                                            │  │
│  └─────────────────────┘                                            │  │
│                                                                      │  │
│  ═══════════ DATA BOUNDARY ═══ only OpenRTB signals cross ═══════   │  │
└──────────────────────────────────────────────────────┬──────────────────┘
                                                       │
                                          OpenRTB 2.6  │  HTTP POST / Response
                                          bid request  │
                                                       ▼
                                          ┌────────────────────────┐
                                          │      mock-ssp/         │
                                          │                        │
                                          │  FastAPI server :8000  │
                                          │  SSP Enrichment        │
                                          │  Mock Auction Engine   │
                                          │  Creative Bank (10)    │
                                          │  Tracker Stubs         │
                                          └────────────────────────┘
```

## Component Responsibilities

### 1. `inmobi-genai-sdk/` -- The Core Library

**What it is:** A pip-installable Python library (`inmobi-agent-ads`) that any GenAI agent developer can integrate. It is completely independent of LangChain at its core -- LangChain is an optional integration layer.

**What it does:** Converts raw conversation text into a monetization event through a 4-stage pipeline:

```
Stage 1: PII Strip       (local, <2ms)    → removes emails, phones, names, etc.
Stage 2: Signal Extract   (local Ollama)   → keywords, IAB category, intent score
Stage 3: OpenRTB Auction  (network to SSP) → builds bid request, POSTs, parses response
Stage 4: AdResult         (local)          → structured ad object returned to agent
```

Between stages 2 and 3, a guardrail engine runs 5 checks:
- Prompt manipulation detection (log-only, does not block)
- Consent token validation (blocks if invalid)
- Session frequency cap (blocks if exceeded)
- Blocked category check (blocks if topic in bcat)
- Intent threshold (blocks if score too low)

**Key architectural property:** No raw user conversation text ever leaves the developer's machine. The only outbound network call sends abstracted OpenRTB signals (keywords, IAB codes, coarse geo, intent score).

### 2. `mock-ssp/` -- The Mock Exchange

**What it is:** A standalone FastAPI server that simulates the InMobi SSP/Ad Exchange for local development and testing.

**What it does:**
- Accepts OpenRTB 2.6 bid requests on `POST /openrtb/bid`
- Performs SSP enrichment (stamps auction IDs, extends supply chain, resolves publisher)
- Matches the request's IAB category against a bank of 10 sample creatives
- Runs a simulated second-price auction with randomized pricing
- Returns an OpenRTB 2.6 bid response with native creative assets
- Simulates ~20% no-fill rate and 30-100ms processing latency
- Provides stub endpoints for win notices, impressions, and clicks

### 3. `sdk-test-agent/` -- The Demo Application

**What it is:** A minimal LangChain agent ("TravelBuddy") powered by Google Gemini that demonstrates SDK integration.

**What it does:**
- Runs as an interactive REPL in the terminal
- Uses Gemini 2.0 Flash for conversation
- Registers `InMobiAdTool` as a LangChain tool
- When the user expresses purchase intent, Gemini calls the ad tool
- The tool runs the full SDK pipeline and returns a sponsored recommendation
- The agent includes the ad naturally in its response with a "Sponsored" disclosure

## Data Flow -- End to End

```
User types: "I want a beachside hotel in Goa, budget 15000/night"
    │
    ▼
[sdk-test-agent]  Gemini processes the message
    │              Gemini decides to call get_contextual_ad tool
    │
    ▼
[inmobi-genai-sdk]  InMobiAdTool._run() called with conversation context
    │
    ├─ Stage 1: PII Stripper
    │   Input:  raw conversation text
    │   Output: sanitized text + PiiReport (counts of removed items)
    │   Method: compiled regex patterns for email, phone, URL, Aadhaar, SSN, names
    │
    ├─ Stage 2: Signal Extractor
    │   Input:  sanitized text
    │   Output: ExtractionResult (keywords, IAB code, intent score, geo, audience)
    │   Method: HTTP POST to local Ollama → structured JSON response
    │
    ├─ Guardrails: consent → frequency → category → intent threshold
    │   Output: GuardrailResult (pass/block + reason)
    │   If blocked → return None immediately
    │
    ├─ Stage 3a: OpenRTB Builder
    │   Input:  ExtractionResult + SDKConfig
    │   Output: BidRequest (complete OpenRTB 2.6 JSON)
    │   SDK-owned: site.cat, site.keywords, user.geo, ext.intent_score, bcat, badv
    │   Omitted:  device.ip (SSP gets this from TCP)
    │   Dynamic:  regs.ext.gdpr (1 if EEA), regs.ext.dpdp (1 if India)
    │
    ├─ Stage 3b: SSP Client
    │   Input:  BidRequest
    │   Output: BidResponse (raw OpenRTB 2.6 JSON from SSP)
    │   Method: HTTP POST to ssp_endpoint with tmax timeout
    │
    ├─ Stage 3c: Response Parser
    │   Input:  BidResponse
    │   Output: AdResult or None
    │   Steps:  validate structure → brand-safety recheck → parse adm →
    │           fire nurl (background) → construct AdResult with expiry
    │
    └─ Stage 4: Return AdResult to LangChain tool
        │
        ▼
[sdk-test-agent]  Tool formats ad as markdown with disclosure
    │              Gemini incorporates it into the response
    ▼
User sees: travel advice + "**Sponsored** Taj Goa Resort — 20% off..."
```

## Network Boundary

Only two types of outbound network calls leave the developer's machine:

| Call | From | To | Data sent |
|------|------|----|-----------|
| Signal extraction | SDK | Local Ollama (localhost:11434) | PII-stripped conversation text |
| Bid request | SDK | SSP (localhost:8000 in demo) | OpenRTB JSON: keywords, IAB codes, coarse geo, intent score. NO raw text. |

Gemini API calls are made by the demo agent, not the SDK. The SDK itself never calls any cloud LLM.

## Threading and State

- `InMobiAdClient` is thread-safe -- session state (turn counters, frequency caps) protected by `threading.Lock`
- `FrequencyManager` uses an in-memory dict with 1-hour TTL, pruned on access
- The SSP client uses synchronous `httpx` (matching LangChain's sync tool model)
- Win notice (`nurl`) fires are done in background daemon threads to avoid blocking

## Dependency Graph

```
sdk-test-agent
    ├── langchain + langchain-google-genai      (agent framework + Gemini)
    ├── python-dotenv                            (env var loading)
    └── inmobi-agent-ads[langchain]              (this SDK)
            ├── pydantic >=2.0                   (data models)
            ├── httpx >=0.25                     (HTTP client)
            └── langchain-core >=0.3             (optional: Tool + Callback)

mock-ssp
    ├── fastapi >=0.100                          (web framework)
    └── uvicorn >=0.20                           (ASGI server)
```

The SDK has zero dependency on the mock-ssp or the demo agent. The demo agent depends on the SDK. The mock-ssp is fully standalone.
