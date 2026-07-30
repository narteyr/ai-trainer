"""Job lifecycle store (file-based JSON + in-memory cache).

For the POC this stands in for a database + queue. Each job tracks status,
progress, the generated training spec (for preview) and the output path.
"""

from __future__ import annotations

import threading
from typing import Any

from ..config import get_settings
from ..schemas.job import JobRequest, JobStatus
from ..utils import ids
from ..utils.file_utils import read_json, write_json
from ..utils.logging import get_logger

logger = get_logger(__name__)
settings = get_settings()

_lock = threading.Lock()

# progress weight per status (cumulative %)
_PROGRESS = {
    JobStatus.queued: 5,
    JobStatus.ingesting: 15,
    JobStatus.analyzing_sources: 30,
    JobStatus.planning_training: 45,
    JobStatus.generating_content: 60,
    JobStatus.generating_annotations: 70,
    JobStatus.validating: 80,
    JobStatus.repairing: 75,
    JobStatus.rendering: 92,
    JobStatus.completed: 100,
    JobStatus.failed: 100,
}

_STEP_LABEL = {
    JobStatus.queued: "Queued",
    JobStatus.ingesting: "Reading and parsing the document",
    JobStatus.analyzing_sources: "Analyzing sources and extracting facts",
    JobStatus.planning_training: "Designing the training plan",
    JobStatus.generating_content: "Generating slides",
    JobStatus.generating_annotations: "Creating screenshot callouts",
    JobStatus.validating: "Validating generated content",
    JobStatus.repairing: "Repairing content issues",
    JobStatus.rendering: "Rendering the PowerPoint deck",
    JobStatus.completed: "Completed",
    JobStatus.failed: "Failed",
}


def _path(job_id: str):
    return settings.jobs_dir / f"{job_id}.json"


def create_job(request: JobRequest) -> dict[str, Any]:
    job_id = ids.job_id()
    # Topic-only jobs have no uploaded document; use the job_id as a stable stand-in
    # so the record and downstream references (course.document_id) stay non-null.
    document_id = request.document_id or job_id
    record = {
        "job_id": job_id,
        "document_id": document_id,
        "status": JobStatus.queued.value,
        "progress": _PROGRESS[JobStatus.queued],
        "current_step": _STEP_LABEL[JobStatus.queued],
        "error": None,
        "request": request.model_dump(),
        "preview": None,
        "has_output": False,
        "output_filename": None,
        "output_path": None,
        "token_usage": _empty_token_usage(),
    }
    with _lock:
        write_json(_path(job_id), record)
    logger.info("Created job %s for source %s", job_id, request.document_id or "topic")
    return record


def get_job(job_id: str) -> dict[str, Any] | None:
    path = _path(job_id)
    if not path.exists():
        return None
    return read_json(path)


def _save(record: dict[str, Any]) -> None:
    with _lock:
        write_json(_path(record["job_id"]), record)


def update_status(job_id: str, status: JobStatus, step: str | None = None) -> None:
    record = get_job(job_id)
    if not record:
        return
    record["status"] = status.value
    record["progress"] = _PROGRESS.get(status, record.get("progress", 0))
    record["current_step"] = step or _STEP_LABEL.get(status, status.value)
    _save(record)
    logger.info("Job %s -> %s (%d%%)", job_id, status.value, record["progress"])


def set_preview(job_id: str, preview: dict[str, Any]) -> None:
    record = get_job(job_id)
    if not record:
        return
    record["preview"] = preview
    _save(record)


def set_course(job_id: str, course_id: str) -> None:
    record = get_job(job_id)
    if not record:
        return
    record["course_id"] = course_id
    _save(record)


def set_output(job_id: str, output_path: str, filename: str) -> None:
    record = get_job(job_id)
    if not record:
        return
    record["has_output"] = True
    record["output_path"] = output_path
    record["output_filename"] = filename
    _save(record)


def _ocr_price_per_page() -> float:
    """Read from settings so the price stays in sync with config/env."""
    from ..config import get_settings  # noqa: PLC0415
    return get_settings().mistral_ocr_price_per_page


def _empty_token_usage() -> dict[str, Any]:
    return {
        # LLM
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "api_calls": 0,
        "llm_cost_usd": None,
        # OCR
        "ocr_pages": 0,
        "ocr_cost_usd": 0.0,
        # Combined
        "total_cost_usd": None,
        # Breakdowns
        "by_model": {},
        "by_stage": {},
    }


def _stage_bucket(usage: dict[str, Any], stage: str) -> dict[str, Any]:
    return usage.setdefault("by_stage", {}).setdefault(
        stage,
        {"api_calls": 0, "prompt_tokens": 0, "completion_tokens": 0,
         "ocr_pages": 0, "cost_usd": 0.0},
    )


def add_token_usage(
    job_id: str,
    *,
    prompt_tokens: int,
    completion_tokens: int,
    model: str | None = None,
    input_price_per_1m: float | None = None,
    output_price_per_1m: float | None = None,
    stage: str | None = None,
) -> None:
    record = get_job(job_id)
    if not record:
        return
    usage = record.setdefault("token_usage", _empty_token_usage())

    usage["prompt_tokens"] = usage.get("prompt_tokens", 0) + prompt_tokens
    usage["completion_tokens"] = usage.get("completion_tokens", 0) + completion_tokens
    usage["total_tokens"] = usage["prompt_tokens"] + usage["completion_tokens"]
    usage["api_calls"] = usage.get("api_calls", 0) + 1

    # Per-model breakdown
    if model:
        by_model: dict[str, Any] = usage.setdefault("by_model", {})
        mb = by_model.setdefault(model, {"prompt_tokens": 0, "completion_tokens": 0, "api_calls": 0, "cost_usd": 0.0})
        mb["prompt_tokens"] += prompt_tokens
        mb["completion_tokens"] += completion_tokens
        mb["api_calls"] += 1

    # LLM cost for this call
    in_price = input_price_per_1m or 0.0
    out_price = output_price_per_1m or 0.0
    call_cost = 0.0
    if in_price > 0 or out_price > 0:
        call_cost = round(
            (prompt_tokens / 1_000_000) * in_price
            + (completion_tokens / 1_000_000) * out_price,
            6,
        )
        usage["llm_cost_usd"] = round((usage.get("llm_cost_usd") or 0.0) + call_cost, 6)
        if model:
            usage["by_model"][model]["cost_usd"] = round(
                usage["by_model"][model].get("cost_usd", 0.0) + call_cost, 6
            )

    # Per-stage breakdown
    if stage:
        sb = _stage_bucket(usage, stage)
        sb["api_calls"] += 1
        sb["prompt_tokens"] += prompt_tokens
        sb["completion_tokens"] += completion_tokens
        if call_cost:
            sb["cost_usd"] = round(sb["cost_usd"] + call_cost, 6)

    # Recompute combined total
    llm = usage.get("llm_cost_usd") or 0.0
    ocr = usage.get("ocr_cost_usd") or 0.0
    if llm or ocr:
        usage["total_cost_usd"] = round(llm + ocr, 6)

    _save(record)


def add_ocr_usage(
    job_id: str,
    *,
    pages: int,
    doc_size_bytes: int = 0,
    stage: str = "ingest",
) -> None:
    """Record Mistral OCR page consumption and compute cost at $0.001/page."""
    record = get_job(job_id)
    if not record:
        return
    usage = record.setdefault("token_usage", _empty_token_usage())

    price_per_page = _ocr_price_per_page()
    usage["ocr_pages"] = usage.get("ocr_pages", 0) + pages
    ocr_cost = round(pages * price_per_page, 6)
    usage["ocr_cost_usd"] = round((usage.get("ocr_cost_usd") or 0.0) + ocr_cost, 6)

    # Per-stage
    sb = _stage_bucket(usage, stage)
    sb["ocr_pages"] += pages
    sb["cost_usd"] = round(sb["cost_usd"] + ocr_cost, 6)

    # Recompute total
    llm = usage.get("llm_cost_usd") or 0.0
    usage["total_cost_usd"] = round(llm + usage["ocr_cost_usd"], 6)

    logger.info(
        "Job %s [%s] OCR cost: %d pages × $%.4f = $%.4f (total so far: $%.4f)",
        job_id, stage, pages, price_per_page, ocr_cost, usage["total_cost_usd"],
    )
    _save(record)


_PAGE_EVENT_CAP = 500  # max events kept in the ring buffer


def push_page_event(job_id: str, event: dict) -> None:
    """Append a page-processing event to the job record (capped ring buffer, no lock required for reads)."""
    import time as _time
    record = get_job(job_id)
    if not record:
        return
    events: list = record.setdefault("page_events", [])
    event.setdefault("ts", _time.strftime("%H:%M:%S"))
    events.append(event)
    if len(events) > _PAGE_EVENT_CAP:
        record["page_events"] = events[-_PAGE_EVENT_CAP:]
    _save(record)


def set_error(job_id: str, message: str) -> None:
    record = get_job(job_id)
    if not record:
        return
    record["status"] = JobStatus.failed.value
    record["error"] = message
    record["progress"] = 100
    record["current_step"] = "Failed"
    _save(record)
    logger.error("Job %s failed: %s", job_id, message)
