"""End-to-end workflow test (mock model mode)."""

from __future__ import annotations

from pathlib import Path

from app.schemas.job import JobRequest
from app.services import document_service, job_service
from app.graph.workflow import run_job


def test_full_workflow_produces_pptx(sample_pdf_bytes):
    meta = document_service.store_uploaded_document(
        "wf.pdf", "application/pdf", sample_pdf_bytes
    )
    request = JobRequest(
        document_id=meta.document_id,
        audience="Key users",
        training_goal="Teach GTP contract configuration",
        outputs=["pptx", "speaker_notes", "quiz"],
    )
    record = job_service.create_job(request)
    run_job(record["job_id"], request)

    final = job_service.get_job(record["job_id"])
    assert final["status"] == "completed", final.get("error")
    assert final["has_output"]
    assert Path(final["output_path"]).exists()
    assert final["preview"]["deck"]["slides"]
