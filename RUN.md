# Running the Full Stack

All commands use **`uv`** for Python dependency management. Make sure `uv` is
installed (`pip install uv` or `brew install uv`).

---

## Prerequisites

| Dependency | Purpose |
|---|---|
| Python 3.10+ | SDK, mock SSP, agent backend |
| Node.js 18+ | React frontend |
| Ollama | Local signal extraction (llama3.2:3b) |
| `uv` | Python package manager |

Start Ollama (if not already running):

```bash
ollama serve
ollama pull llama3.2:3b
```

---

## 1. InMobi GenAI SDK (Python)

```bash
cd libraries/inmobi-genai-sdk
uv venv
uv pip install -e ".[langchain]"
```

Run tests:

```bash
uv run pytest
```

---

## 2. InMobi Ad Tracker (JS/TS library)

This is the frontend ad-verification and beacon-tracking library used by the
React frontend. It must be installed before the frontend.

```bash
cd libraries/inmobi-ad-tracker-js
npm install
```

The frontend references it as a local `file:` dependency, so no build step is
required -- Vite resolves the TypeScript source directly.

Run type-check (optional):

```bash
npm run typecheck
```

---

## 3. Mock SSP (port 8000)

```bash
cd libraries/mock-ssp
uv venv
uv pip install -e .
uv run uvicorn main:app --port 8000 --reload
```

Verify:

```bash
curl http://localhost:8000/health
```

Check beacon events:

```bash
curl http://localhost:8000/beacon/events
```

---

## 4. Agent Backend (port 8080)

Create a `.env` file in `agents/test-agent/` with your Gemini key:

```
GEMINI_API_KEY=your-key-here
```

Then:

```bash
cd agents/test-agent
uv venv
uv pip install -r requirements.txt
uv pip install -e "../../libraries/inmobi-genai-sdk[langchain]"
uv run uvicorn server:app --port 8080 --reload
```

Verify:

```bash
curl http://localhost:8080/health
```

---

## 5. React Frontend (port 5173)

```bash
cd agents/test-agent/frontend
npm install
npm run dev
```

Open http://localhost:5173 in your browser.

The Vite dev server proxies `/chat` and `/health` to the agent backend on
port 8080.

---

## Quick Start (all in separate terminals)

```bash
# Terminal 1 – Mock SSP
cd libraries/mock-ssp && uv venv && uv pip install -e . && uv run uvicorn main:app --port 8000 --reload

# Terminal 2 – Agent Backend
cd agents/test-agent && uv venv && uv pip install -r requirements.txt && uv pip install -e "../../libraries/inmobi-genai-sdk[langchain]" && uv run uvicorn server:app --port 8080 --reload

# Terminal 3 – Ad Tracker lib + Frontend
cd libraries/inmobi-ad-tracker-js && npm install && cd ../../agents/test-agent/frontend && npm install && npm run dev

# Terminal 4 – Ollama (if not already running)
ollama serve
```

---

## CLI Agent (no frontend)

To run the agent in interactive CLI mode (instead of the HTTP backend):

```bash
cd agents/test-agent
uv run python agent.py
```

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `zsh: command not found: uvicorn` | Use `uv run uvicorn ...` instead of bare `uvicorn` |
| `ModuleNotFoundError: inmobi_agent_ads` | Run `uv pip install -e "../../libraries/inmobi-genai-sdk[langchain]"` from the agent dir |
| `Failed to spawn: uvicorn` | Run `uv pip install uvicorn` in the project's venv first |
| SSP returns no fill | Normal — ~20% no-fill rate is simulated. Try again. |
| Ollama timeout | Ensure `ollama serve` is running and `llama3.2:3b` is pulled |
