"""Job creation, status, preview and output endpoints."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, HTTPException
from fastapi.responses import FileResponse

from ...graph.workflow import run_job
from ...schemas.job import JobCreatedResponse, JobRequest, JobStatus, JobStatusResponse
from ...services import job_service, storage_service

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@router.post("", response_model=JobCreatedResponse)
async def create_job(request: JobRequest, background: BackgroundTasks) -> JobCreatedResponse:
    if not request.is_topic_only:
        meta = storage_service.load_document_meta(request.document_id)
        if not meta:
            raise HTTPException(status_code=404, detail="Document not found")

    record = job_service.create_job(request)
    background.add_task(run_job, record["job_id"], request)
    return JobCreatedResponse(job_id=record["job_id"], status=JobStatus.queued)


@router.get("/{job_id}", response_model=JobStatusResponse)
async def get_job(job_id: str) -> JobStatusResponse:
    record = job_service.get_job(job_id)
    if not record:
        raise HTTPException(status_code=404, detail="Job not found")
    tu = record.get("token_usage") or {}
    return JobStatusResponse(
        job_id=record["job_id"],
        document_id=record["document_id"],
        status=JobStatus(record["status"]),
        progress=record.get("progress", 0),
        current_step=record.get("current_step", ""),
        error=record.get("error"),
        has_output=record.get("has_output", False),
        output_filename=record.get("output_filename"),
        course_id=record.get("course_id"),
        token_usage=tu or None,
        total_cost_usd=tu.get("total_cost_usd"),
        ocr_pages=tu.get("ocr_pages"),
        page_events=record.get("page_events", []),
    )


@router.get("/{job_id}/preview")
async def get_preview(job_id: str) -> dict:
    record = job_service.get_job(job_id)
    if not record:
        raise HTTPException(status_code=404, detail="Job not found")
    if not record.get("preview"):
        raise HTTPException(status_code=409, detail="Preview not ready yet")
    return record["preview"]


@router.get("/{job_id}/output")
async def get_output(job_id: str):
    record = job_service.get_job(job_id)
    if not record:
        raise HTTPException(status_code=404, detail="Job not found")
    output_path = record.get("output_path")
    if not output_path or not Path(output_path).exists():
        raise HTTPException(status_code=409, detail="Output not ready yet")
    return FileResponse(
        path=output_path,
        filename=record.get("output_filename") or "training_deck.pptx",
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
    )
