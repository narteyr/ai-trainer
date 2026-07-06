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
    record = {
        "job_id": job_id,
        "document_id": request.document_id,
        "status": JobStatus.queued.value,
        "progress": _PROGRESS[JobStatus.queued],
        "current_step": _STEP_LABEL[JobStatus.queued],
        "error": None,
        "request": request.model_dump(),
        "preview": None,
        "has_output": False,
        "output_filename": None,
        "output_path": None,
    }
    with _lock:
        write_json(_path(job_id), record)
    logger.info("Created job %s for document %s", job_id, request.document_id)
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


def set_output(job_id: str, output_path: str, filename: str) -> None:
    record = get_job(job_id)
    if not record:
        return
    record["has_output"] = True
    record["output_path"] = output_path
    record["output_filename"] = filename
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
