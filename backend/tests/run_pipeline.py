"""End-to-end pipeline test with cost tracking and file logging.

Usage:
    python -m tests.run_pipeline <pdf> <doc_id> <job_id> [audience] [goal]

Example:
    python -m tests.run_pipeline "tests/data/GTP KUT.pdf" doc-001 job-001 \
        "Lenovo sales reps" "Train on GTP transaction workflow"
"""
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env")

# Clear settings cache so fresh .env values are read
from app.config import get_settings
get_settings.cache_clear()

# Boot file logging before any other imports touch the logger
settings = get_settings()
from app.utils.logging import configure_logging
log_file = settings.logs_dir / "pipeline.log"
configure_logging(log_file=log_file)

import logging
logger = logging.getLogger("pipeline_test")

from app.services import storage_service, job_service
from app.schemas.document import DocumentMeta
from app.schemas.job import JobRequest, JobStatus
from app.services.job_service import _empty_token_usage
from app.graph.workflow import run_job

# ── Inputs ────────────────────────────────────────────────────────────────────
PDF_PATH    = Path(sys.argv[1]) if len(sys.argv) > 1 else (
    Path(__file__).parent / "data" / "SexualHarassmentPreventionModelTraining.pdf"
)
DOCUMENT_ID = sys.argv[2] if len(sys.argv) > 2 else "test-pipeline-003"
JOB_ID      = sys.argv[3] if len(sys.argv) > 3 else "job-pipeline-003"
AUDIENCE    = sys.argv[4] if len(sys.argv) > 4 else "HR professionals and employees (compliance training)"
GOAL        = sys.argv[5] if len(sys.argv) > 5 else "Teach sexual harassment prevention, recognition, reporting procedures and legal obligations"

if not PDF_PATH.exists():
    logger.error("PDF not found: %s", PDF_PATH)
    sys.exit(1)

logger.info("=" * 60)
logger.info("PIPELINE TEST START")
logger.info("  PDF         : %s (%.1f KB)", PDF_PATH.name, PDF_PATH.stat().st_size / 1024)
logger.info("  Document ID : %s", DOCUMENT_ID)
logger.info("  Job ID      : %s", JOB_ID)
logger.info("  Audience    : %s", AUDIENCE)
logger.info("  Goal        : %s", GOAL)
logger.info("  LLM model   : %s", settings.model_name)
logger.info("  LLM pricing : $%.2f in / $%.2f out per 1M tokens",
            settings.model_input_price_per_1m, settings.model_output_price_per_1m)
logger.info("  OCR model   : %s @ $%.4f/page", settings.mistral_ocr_model, settings.mistral_ocr_price_per_page)
logger.info("  Log file    : %s", log_file)
logger.info("=" * 60)

# ── Register document ─────────────────────────────────────────────────────────
meta = DocumentMeta(
    document_id=DOCUMENT_ID,
    filename=PDF_PATH.name,
    content_type="application/pdf",
    doc_type="pdf",
    page_count=0,
    status="uploaded",
    stored_path=str(PDF_PATH),
)
storage_service.save_document_meta(meta)

request = JobRequest(
    document_id=DOCUMENT_ID,
    audience=AUDIENCE,
    training_goal=GOAL,
    outputs=["pptx", "speaker_notes", "quiz"],
)

# ── Create job record ─────────────────────────────────────────────────────────
record = {
    "job_id": JOB_ID,
    "document_id": DOCUMENT_ID,
    "status": JobStatus.queued.value,
    "progress": 5,
    "current_step": "Queued",
    "error": None,
    "request": request.model_dump(),
    "preview": None,
    "has_output": False,
    "output_filename": None,
    "output_path": None,
    "token_usage": _empty_token_usage(),
}
job_path = settings.jobs_dir / f"{JOB_ID}.json"
job_path.write_text(json.dumps(record, default=str), encoding="utf-8")

# ── Run pipeline ──────────────────────────────────────────────────────────────
run_job(JOB_ID, request)

# ── Print cost summary ────────────────────────────────────────────────────────
final = job_service.get_job(JOB_ID)
tu = final.get("token_usage") or {}

DIVIDER = "=" * 60

print()
print(DIVIDER)
print("PIPELINE RESULT")
print(DIVIDER)
print(f"  Status  : {final.get('status')}")
if final.get("error"):
    print(f"  Error   : {final['error']}")

print()
print(DIVIDER)
print("COST SUMMARY")
print(DIVIDER)
print(f"  {'Mistral OCR pages':<30}: {tu.get('ocr_pages', 0)}")
print(f"  {'Mistral OCR cost':<30}: ${tu.get('ocr_cost_usd', 0.0):.4f}")
print(f"  {'LLM prompt tokens':<30}: {tu.get('prompt_tokens', 0):,}")
print(f"  {'LLM completion tokens':<30}: {tu.get('completion_tokens', 0):,}")
print(f"  {'LLM total tokens':<30}: {tu.get('total_tokens', 0):,}")
print(f"  {'LLM cost':<30}: ${tu.get('llm_cost_usd') or 0.0:.4f}")
print(f"  {'─'*40}")
print(f"  {'TOTAL COST':<30}: ${tu.get('total_cost_usd') or 0.0:.4f}")
print(f"  {'LLM API calls':<30}: {tu.get('api_calls', 0)}")

print()
print("--- Cost by pipeline stage ---")
for stage, s in (tu.get("by_stage") or {}).items():
    tokens = s.get("prompt_tokens", 0) + s.get("completion_tokens", 0)
    print(f"  {stage:25s}: ${s['cost_usd']:.4f}  | {tokens:>8,} tokens"
          f" | {s.get('ocr_pages',0):>3} OCR pages | {s.get('api_calls',0):>2} LLM calls")

print()
print("--- Cost by model ---")
for model, m in (tu.get("by_model") or {}).items():
    tokens = m.get("prompt_tokens", 0) + m.get("completion_tokens", 0)
    print(f"  {model[:45]:45s}: ${m.get('cost_usd', 0):.4f}  | {tokens:>8,} tokens | {m.get('api_calls', 0):>2} calls")

print()
if final.get("has_output"):
    print(f"Output PPTX : {final.get('output_path')}")
else:
    print("Output PPTX : not generated")

print(f"Full log    : {log_file}")
print(DIVIDER)

logger.info("PIPELINE TEST END — status=%s total_cost=$%.4f",
            final.get("status"), tu.get("total_cost_usd") or 0.0)
