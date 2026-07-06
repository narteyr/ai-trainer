# AI Training Platform (POC)

Turn enterprise source documents (PDF / PowerPoint) into structured, editable training
materials using a **Python FastAPI backend** orchestrated by **LangGraph**, with a
separate **React (Vite + TypeScript)** frontend.

The frontend only handles user experience (upload, configure, monitor, preview, download).
All document processing, AI calls, validation and PPTX generation happen in the backend.

```
frontend/  = user experience
backend/   = FastAPI + LangGraph + AI + document processing + PPT generation
```

## Architecture

```
Upload document
      ↓
FastAPI stores the original file
      ↓
Frontend starts a generation job
      ↓
FastAPI invokes the LangGraph workflow
      ↓
LangGraph: ingest → analyze → plan → generate → annotate → validate → (repair) → render
      ↓
Python renderer creates an editable PPTX
      ↓
Frontend polls job status and downloads the result
```

### LangGraph workflow

```
START → ingest_document → analyze_sources → plan_training → generate_content
      → plan_annotations → validate_content
            ├── valid   → render_pptx → END
            └── invalid → repair_content → validate_content → ...
```

## Quick start

### 1. Backend

```bash
cd backend
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# macOS / Linux
# source .venv/bin/activate

pip install -r requirements.txt
copy .env.example .env   # then edit if you have a model API key
# IMPORTANT: only watch the app/ folder, not .venv (avoids an endless reload loop,
# especially on OneDrive-synced paths). Use --reload-dir app:
uvicorn app.main:app --reload --reload-dir app --port 8000

# Or, if you don't need hot-reload, just run without it:
# uvicorn app.main:app --port 8000
```

The backend runs in **mock model mode** out of the box (no API key required), so you can
test the full pipeline immediately.

### Provider-agnostic model layer

The backend is **not tied to any vendor**. It talks to any **OpenAI-compatible
`/chat/completions` endpoint**, so each team/department points it at whatever model they
are approved to use — OpenAI, Azure OpenAI, an internal LLM gateway, or a self-hosted
model (vLLM, Ollama, LiteLLM, Groq, OpenRouter, …) — purely via `backend/.env`, with no
code changes. See `backend/.env.example` for ready-to-copy blocks.

```
# OpenAI
MODEL_API_STYLE=openai
MODEL_API_KEY=...
MODEL_BASE_URL=https://api.openai.com/v1
MODEL_NAME=gpt-4o-mini

# Azure OpenAI
MODEL_API_STYLE=azure
MODEL_API_KEY=<azure-key>
MODEL_BASE_URL=https://<resource>.openai.azure.com/openai/deployments/<deployment>
MODEL_NAME=<deployment>
MODEL_API_VERSION=2024-08-01-preview

# Internal gateway / self-hosted
MODEL_API_STYLE=openai
MODEL_API_KEY=...
MODEL_BASE_URL=https://llm-gateway.internal/v1
MODEL_NAME=<your-model>
MODEL_AUTH_HEADER=Authorization      # or x-api-key, etc.
MODEL_EXTRA_HEADERS={"X-Team":"contract-center"}
```

Set `MODEL_SUPPORTS_VISION=false` for text-only endpoints. When vision **is** enabled,
source analysis runs **per page with vision** — each slide's rendered screenshot is sent
to the model so it can read on-screen fields, buttons and validation messages (not just
the sparse extracted text), and annotation callouts are placed by the vision model. Page
count sent to the model is capped (`MAX_VISION_PAGES`) for cost control; use the
page-range selector to focus a run.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173

## API endpoints

| Method | Path                          | Purpose                          |
| ------ | ----------------------------- | -------------------------------- |
| POST   | `/api/documents/upload`       | Upload a PDF/PPTX                 |
| POST   | `/api/jobs`                   | Start a generation job           |
| GET    | `/api/jobs/{job_id}`          | Poll job status / progress       |
| GET    | `/api/jobs/{job_id}/preview`  | Preview generated training spec  |
| GET    | `/api/jobs/{job_id}/output`   | Download generated PPTX          |

## Status: POC scope

Built (P0): upload, PDF/PPTX parsing, source analysis, training plan, slide generation,
annotation planning, validation + repair loop, editable PPTX rendering, job status/preview/download.

Not built yet: auth, vector DB, persistent knowledge base, video generation, translation,
multi-user review, cloud deployment.
