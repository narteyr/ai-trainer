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
uvicorn app.main:app --reload --port 8000
```

The backend runs in **mock model mode** out of the box (no API key required), so you can
test the full pipeline immediately. To use a real model, set the variables in `backend/.env`:

```
MODEL_PROVIDER=openai            # openai-compatible chat completions
MODEL_API_KEY=sk-...
MODEL_BASE_URL=https://api.openai.com/v1
MODEL_NAME=gpt-4o-mini
```

Azure OpenAI example:

```
MODEL_PROVIDER=azure
MODEL_API_KEY=<azure-key>
MODEL_BASE_URL=https://<resource>.openai.azure.com/openai/deployments/<deployment>
MODEL_API_VERSION=2024-08-01-preview
MODEL_NAME=<deployment>
```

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
