"""Mock SSP / Ad Exchange server.

A lightweight FastAPI app that simulates the InMobi SSP for demo and
testing purposes.  Accepts OpenRTB 2.6 bid requests, performs mock
enrichment + auction, and returns bid responses.

Run with:
    uvicorn main:app --host 0.0.0.0 --port 8000 --reload
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import logging
import random
from datetime import datetime, timezone

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from auction import run_auction

BEACON_SECRET = "inmobi-beacon-secret-key"
beacon_events: list[dict] = []

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(name)s %(levelname)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("mock_ssp")

app = FastAPI(
    title="InMobi Mock SSP",
    description="Mock Supply-Side Platform for InMobi Agent Ad SDK testing",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def compute_beacon_hmac(auction_id: str, ad_id: str, event: str) -> str:
    msg = f"{auction_id}:{ad_id}:{event}"
    return hmac.new(
        BEACON_SECRET.encode(), msg.encode(), hashlib.sha256
    ).hexdigest()


@app.post("/openrtb/bid")
async def bid_endpoint(request: Request) -> JSONResponse:
    """Accept an OpenRTB 2.6 bid request and return a bid response."""
    try:
        bid_request = await request.json()
    except Exception:
        return JSONResponse(
            status_code=400,
            content={"error": "Invalid JSON body"},
        )

    agent_id = bid_request.get("ext", {}).get("agent_id", "unknown")
    intent_score = bid_request.get("ext", {}).get("intent_score", 0)
    site_cat = bid_request.get("site", {}).get("cat", [])

    logger.info(
        "Bid request from agent=%s intent=%d cat=%s",
        agent_id,
        intent_score,
        site_cat,
    )

    # Simulate SSP processing latency (30-100ms)
    delay = random.uniform(0.03, 0.10)
    await asyncio.sleep(delay)

    response = run_auction(bid_request)

    has_fill = bool(response.get("seatbid"))
    if has_fill:
        price = response["seatbid"][0]["bid"][0]["price"]
        logger.info("Auction result: FILL (price=%.2f)", price)
    else:
        reason = response.get("ext", {}).get("no_fill_reason", "unknown")
        logger.info("Auction result: NO FILL (%s)", reason)

    return JSONResponse(content=response)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "service": "mock-ssp"}


# Win notice / impression / click tracker stubs
@app.get("/win")
async def win_notice(id: str = "", price: str = "") -> dict:
    logger.info("Win notice: id=%s price=%s", id, price)
    return {"status": "recorded"}


@app.get("/imp")
async def impression(id: str = "", nonce: str = "") -> dict:
    logger.info("Impression: id=%s nonce=%s", id, nonce)
    return {"status": "recorded"}


@app.get("/clk")
async def click(id: str = "", redir: str = "") -> dict:
    logger.info("Click: id=%s redir=%s", id, redir)
    return {"status": "recorded", "redirect": redir}


# ------------------------------------------------------------------
# Beacon service
# ------------------------------------------------------------------

@app.api_route("/beacon", methods=["GET", "POST"])
async def beacon(
    auction_id: str = "",
    ad_id: str = "",
    event: str = "impression",
    hash: str = "",
) -> Response:
    expected = compute_beacon_hmac(auction_id, ad_id, event)
    if not hmac.compare_digest(expected, hash):
        logger.warning(
            "Beacon HMAC mismatch: auction_id=%s ad_id=%s event=%s",
            auction_id, ad_id, event,
        )
        return Response(status_code=403, content="invalid hash")

    record = {
        "auction_id": auction_id,
        "ad_id": ad_id,
        "event": event,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    beacon_events.append(record)
    logger.info("Beacon recorded: %s", record)
    return Response(status_code=204)


@app.get("/beacon/events")
async def beacon_event_list(
    auction_id: str | None = None,
    ad_id: str | None = None,
    event: str | None = None,
) -> list[dict]:
    results = beacon_events
    if auction_id:
        results = [e for e in results if e["auction_id"] == auction_id]
    if ad_id:
        results = [e for e in results if e["ad_id"] == ad_id]
    if event:
        results = [e for e in results if e["event"] == event]
    return results
