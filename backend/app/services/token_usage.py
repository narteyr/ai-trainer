"""Per-job cost tracking: LLM tokens and Mistral OCR pages.

Each background workflow sets job_id + stage context before any API calls;
_record_usage / record_ocr_usage flush counts + cost to the job record.
"""

from __future__ import annotations

from contextvars import ContextVar

from ..utils.logging import get_logger

logger = get_logger(__name__)

_current_job_id: ContextVar[str | None] = ContextVar("token_usage_job_id", default=None)
_current_stage: ContextVar[str | None] = ContextVar("token_usage_stage", default=None)


# --------------------------------------------------------------------------- #
# Context setters (called by workflow.py and each graph node)
# --------------------------------------------------------------------------- #

def set_job_context(job_id: str | None) -> None:
    _current_job_id.set(job_id)


def get_job_context() -> str | None:
    return _current_job_id.get()


def set_stage_context(stage: str | None) -> None:
    """Call at the start of each pipeline node to tag subsequent API costs."""
    _current_stage.set(stage)


def get_stage_context() -> str | None:
    return _current_stage.get()


# --------------------------------------------------------------------------- #
# LLM token recording (called from llm_client._record_usage)
# --------------------------------------------------------------------------- #

def record_usage(
    *,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    model: str | None = None,
    input_price_per_1m: float | None = None,
    output_price_per_1m: float | None = None,
) -> None:
    """Accumulate LLM token usage for the active job (no-op if no job context)."""
    job_id = _current_job_id.get()
    if not job_id:
        return
    stage = _current_stage.get()
    from . import job_service  # lazy — avoids circular import

    job_service.add_token_usage(
        job_id,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        model=model,
        input_price_per_1m=input_price_per_1m,
        output_price_per_1m=output_price_per_1m,
        stage=stage,
    )
    logger.info(
        "Job %s [%s] LLM +%d in / +%d out (model=%s)",
        job_id, stage or "?", prompt_tokens, completion_tokens, model or "?",
    )


# --------------------------------------------------------------------------- #
# OCR page recording (called from mistral_ocr_service.process_document)
# --------------------------------------------------------------------------- #

def push_event(event: dict) -> None:
    """Push a page-level processing event to the active job (no-op if no job context)."""
    job_id = _current_job_id.get()
    if not job_id:
        return
    from . import job_service  # lazy
    job_service.push_page_event(job_id, event)


def record_ocr_usage(*, pages: int, doc_size_bytes: int = 0) -> None:
    """Record Mistral OCR page consumption for the active job."""
    job_id = _current_job_id.get()
    if not job_id:
        return
    stage = _current_stage.get() or "ingest"
    from . import job_service  # lazy

    job_service.add_ocr_usage(job_id, pages=pages, doc_size_bytes=doc_size_bytes, stage=stage)
    logger.info("Job %s [%s] OCR %d pages processed", job_id, stage, pages)
