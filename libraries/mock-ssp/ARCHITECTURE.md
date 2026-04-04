# Architecture -- Mock SSP (Supply-Side Platform)

## Purpose

This is a lightweight simulation of the InMobi SSP/Ad Exchange. It exists so developers can run and test the `inmobi-agent-ads` SDK locally without connecting to the production exchange. It implements enough of the OpenRTB 2.6 protocol to exercise every code path in the SDK.

## Directory Structure

```
mock-ssp/
├── pyproject.toml          # Project metadata and dependencies
├── README.md               # Quick-start guide
├── ARCHITECTURE.md         # This file
├── RUN.md                  # How to install, configure, and run
│
├── main.py                 # FastAPI application and route handlers
├── auction.py              # SSP enrichment + second-price auction logic
└── creative_bank.py        # Pool of 10 sample native ad creatives
```

## Component Design

### `main.py` -- FastAPI Application

The entry point. Defines 5 routes:

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/openrtb/bid` | Accept OpenRTB 2.6 bid request, run auction, return response |
| GET | `/health` | Health check (`{"status": "ok"}`) |
| GET | `/win` | Win notice stub (logs bid ID and price) |
| GET | `/imp` | Impression tracker stub (logs impression nonce) |
| GET | `/clk` | Click tracker stub (logs click and redirect URL) |

The bid endpoint does three things:
1. Parse the incoming JSON body
2. Simulate SSP processing latency (random 30-100ms `asyncio.sleep`)
3. Delegate to `run_auction()` and return the response

The tracker endpoints (`/win`, `/imp`, `/clk`) are stubs that log the incoming parameters but don't persist anything. In production, these would feed into InMobi's analytics pipeline.

### `auction.py` -- Auction Simulator

Simulates the SSP auction cycle described in Section 4.4.3 of the project specification:

```
run_auction(bid_request: dict) → dict
│
├── 1. Generate auction ID
│
├── 2. Random no-fill check (~20% chance)
│      If triggered → return empty seatbid + nbr=0
│
├── 3. Extract targeting signals from request
│      site.cat (IAB categories)
│      badv (blocked advertisers)
│      imp[0].bidfloor (minimum bid)
│
├── 4. Find matching creative from the bank
│      Primary: match by IAB category prefix
│      Fallback: generic creative (IAB24)
│      Exclusion: skip if adomain in badv list
│      If no match → return no-fill
│
├── 5. Simulate second-price auction
│      Price = random within creative's price range, above floor
│      Winning DSP seat = random from [dv360, ttd, inmobi, xandr]
│      Bidder count = random 1-5
│
├── 6. SSP enrichment
│      Extend the supply chain (schain) with SSP node
│
├── 7. Build Native 1.2 adm JSON
│      5 assets: title, image, description, brand, CTA
│      Link with click tracker URL
│      Event tracker with impression pixel URL
│
└── 8. Return complete OpenRTB 2.6 bid response
       seatbid[].bid[] with adm, nurl, price, adomain, cat
       ext with resp_time_ms, auction_type, bidders_count
```

### `creative_bank.py` -- Sample Creatives

Contains 10 pre-defined `Creative` dataclass instances covering different IAB categories:

| IAB Code | Brand | Category |
|----------|-------|----------|
| IAB20 | Taj Hotels | Travel |
| IAB20 | MakeMyTrip | Travel |
| IAB17 | Marriott Bonvoy | Sports/Travel |
| IAB8 | Zomato | Food & Drink |
| IAB19 | Apple | Technology |
| IAB13 | HDFC Bank | Finance |
| IAB22 | Amazon | Shopping |
| IAB2 | Hyundai | Automotive |
| IAB5 | Coursera | Education |
| IAB24 | Flipkart | Generic (fallback) |

Each creative defines:
- Title, description, brand name, CTA text
- Image URL and click-through URL
- Advertiser domain (used for `badv` matching)
- Price range (min/max bid in USD)

The `find_creative()` function matches by IAB prefix first, falls back to the generic creative, and respects the `badv` blocklist.

## Request/Response Flow

```
SDK                                     Mock SSP
 │                                        │
 │  POST /openrtb/bid                     │
 │  ┌────────────────────────────┐        │
 │  │ {                          │        │
 │  │   "id": "req-abc123",     │        │
 │  │   "imp": [{"bidfloor":3}],│───────>│
 │  │   "site": {"cat":["IAB20"]},       │
 │  │   "badv": ["competitor.com"],       │
 │  │   "ext": {"intent_score":85}│       │
 │  │ }                          │        │
 │  └────────────────────────────┘        │
 │                                        │ asyncio.sleep(30-100ms)
 │                                        │ run_auction()
 │                                        │   find_creative(IAB20, badv)
 │                                        │   → Taj Hotels creative
 │                                        │   price = random(3.50, 6.00)
 │                                        │   build_native_adm()
 │                                        │
 │  ┌────────────────────────────┐        │
 │  │ {                          │        │
 │  │   "id": "auction-xyz789", │<───────│
 │  │   "seatbid": [{           │        │
 │  │     "seat": "dsp-seat-dv360",      │
 │  │     "bid": [{             │        │
 │  │       "price": 4.75,      │        │
 │  │       "adm": "{native1.2}",│       │
 │  │       "nurl": ".../win",  │        │
 │  │       "adomain":["taj.com"]│       │
 │  │     }]                    │        │
 │  │   }],                     │        │
 │  │   "cur": "USD"            │        │
 │  │ }                          │        │
 │  └────────────────────────────┘        │
 │                                        │
 │  GET /win?id=auction-xyz789&price=4.75 │
 │  ─────────────────────────────────────>│  (nurl fired by SDK)
 │                                        │
 │  GET /imp?id=auction-xyz789&nonce=abc  │
 │  ─────────────────────────────────────>│  (impression pixel from adm)
 │                                        │
```

## No-Fill Scenarios

The mock SSP returns no-fill (`seatbid: []`) in three cases:

1. **Random no-fill (20%):** Simulates real-world fill rate variability
2. **No creative match:** None of the 10 creatives match the requested IAB category, and all fallbacks are blocked by `badv`
3. **Floor too high:** If `bidfloor` exceeds the creative's max price range (rare with current price ranges)

Each no-fill includes a `nbr` (no-bid reason) code and `ext.no_fill_reason` string.

## What This Mock Does NOT Simulate

- Real DSP bidding (prices are randomized, not from actual bidders)
- Header bidding or waterfall mediation
- Budget pacing or campaign scheduling
- Frequency capping (that's the SDK's responsibility)
- Real impression/click tracking and billing
- Device fingerprinting or IP-based geo enrichment
- GDPR/DPDP consent enforcement at the exchange level
