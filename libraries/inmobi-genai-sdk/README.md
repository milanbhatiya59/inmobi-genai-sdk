# InMobi Agent Ads SDK

A native Python monetization library for GenAI agents. Provides contextually relevant
sponsored recommendations by converting conversation intent into OpenRTB bid requests,
all while keeping user data local.

## Quick Start

```bash
pip install -e ".[langchain]"
```

### Standalone usage

```python
from inmobi_agent_ads import InMobiAdClient

client = InMobiAdClient(
    agent_id="my-agent",
    api_key="my-key",
    ollama_model="llama3.2:3b",
    ssp_endpoint="http://localhost:8000/openrtb/bid",
)

ad = client.get_contextual_ad(
    context="I want to book a beachside hotel in Goa, budget 15000/night",
    session_id="session-1",
    user_consent_token="demo-token",
)

if ad:
    print(f"[{ad.disclosure}] {ad.headline}")
    print(ad.description)
    client.fire_impression(ad, session_id="session-1")
```

### LangChain integration

```python
from inmobi_agent_ads.langchain import InMobiAdTool

tool = InMobiAdTool(client=client, session_id="session-1")
# Add to your LangChain agent's tools list
```

## Requirements

- Python >= 3.10
- Ollama running locally with a pulled model
- Mock SSP server (see `../mock-ssp/`) or a real InMobi SSP endpoint
