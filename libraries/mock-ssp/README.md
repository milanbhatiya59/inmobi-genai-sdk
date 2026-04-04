# Mock SSP Server

A lightweight FastAPI server that simulates the InMobi SSP / Ad Exchange for testing the SDK.

## Running

```bash
cd mock-ssp
pip install fastapi uvicorn
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

## Endpoints

- `POST /openrtb/bid` — accepts OpenRTB 2.6 bid request, returns bid response
- `GET /health` — health check
- `GET /win` — win notice stub
- `GET /imp` — impression tracker stub
- `GET /clk` — click tracker stub

## Behavior

- Matches creatives by IAB category from the bid request
- ~20% chance of no-fill to test None handling
- Simulates 30-100ms processing latency
- Respects `badv` blocklist
