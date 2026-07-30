"""MCP tool implementations.

Thin wrappers over the existing service layer (called in-process — no self-HTTP hop).
Generation tools start a job in a background thread and return its job_id immediately;
the agent polls get_job_status. This avoids MCP/proxy timeouts on multi-minute runs.
"""

from __future__ import annotations

import base64
import binascii
import threading
import time
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from ..graph.workflow import run_job
from ..schemas.job import JobRequest
from ..schemas.review import ReviewRole
from ..services import (
    course_edit_service,
    course_service,
    document_service,
    job_service,
    pptx_renderer,
    review_service,
    storage_service,
)
from ..utils.logging import get_logger

logger = get_logger(__name__)


def _start_job(request: JobRequest) -> dict:
    """Create a job record and run the pipeline in a daemon thread."""
    record = job_service.create_job(request)
    job_id = record["job_id"]
    threading.Thread(target=run_job, args=(job_id, request), daemon=True).start()
    return {"job_id": job_id, "status": record["status"]}


def register_tools(mcp: FastMCP) -> None:
    @mcp.tool()
    def create_course_from_document(
        filename: str,
        file_base64: str = "",
        path: str = "",
        audience: str = "General audience",
        training_goal: str = "Teach the key concepts from the source material",
        outputs: list[str] | None = None,
        instructions: str = "",
    ) -> dict:
        """Generate a training course from a PDF or PPTX.

        Provide the file either as base64 (file_base64) or a local path (path) readable
        by the server. PPTX is auto-converted to PDF. Returns a job_id to poll with
        get_job_status; when complete the job carries a course_id.
        """
        if file_base64:
            try:
                data = base64.b64decode(file_base64, validate=True)
            except (binascii.Error, ValueError) as exc:
                raise ValueError(f"file_base64 is not valid base64: {exc}") from exc
        elif path:
            p = Path(path)
            if not p.is_file():
                raise ValueError(f"No file at path: {path}")
            data = p.read_bytes()
        else:
            raise ValueError("Provide either file_base64 or path")

        meta = document_service.store_uploaded_document(
            filename=filename, content_type="", data=data
        )
        request = JobRequest(
            document_id=meta.document_id,
            audience=audience,
            training_goal=training_goal,
            outputs=outputs or ["pptx"],
            instructions=instructions,
        )
        return _start_job(request)

    @mcp.tool()
    def create_course_from_topic(
        topic: str,
        notes: str = "",
        audience: str = "General audience",
        training_goal: str = "Teach the key concepts of the topic",
        outputs: list[str] | None = None,
        instructions: str = "",
    ) -> dict:
        """Generate a training course from a topic (and optional notes) with no source file.

        Returns a job_id to poll with get_job_status; when complete the job carries a
        course_id.
        """
        if not topic.strip():
            raise ValueError("topic is required")
        request = JobRequest(
            topic=topic,
            notes=notes,
            audience=audience,
            training_goal=training_goal,
            outputs=outputs or ["pptx"],
            instructions=instructions,
        )
        return _start_job(request)

    @mcp.tool()
    def get_job_status(job_id: str) -> dict:
        """Poll a generation job. Key fields: status, progress, current_step, error, course_id."""
        record = job_service.get_job(job_id)
        if not record:
            raise ValueError(f"Unknown job_id: {job_id}")
        return {
            "job_id": record["job_id"],
            "status": record.get("status"),
            "progress": record.get("progress", 0),
            "current_step": record.get("current_step", ""),
            "error": record.get("error"),
            "course_id": record.get("course_id"),
            "has_output": record.get("has_output", False),
        }

    @mcp.tool()
    def wait_for_job(job_id: str, timeout_s: int = 600) -> dict:
        """Block until a job reaches completed/failed or timeout_s elapses, then return its status."""
        deadline = time.monotonic() + max(1, timeout_s)
        while True:
            record = job_service.get_job(job_id)
            if not record:
                raise ValueError(f"Unknown job_id: {job_id}")
            status = record.get("status")
            if status in ("completed", "failed") or time.monotonic() >= deadline:
                return {
                    "job_id": job_id,
                    "status": status,
                    "progress": record.get("progress", 0),
                    "error": record.get("error"),
                    "course_id": record.get("course_id"),
                    "timed_out": status not in ("completed", "failed"),
                }
            time.sleep(2)

    @mcp.tool()
    def list_courses() -> list[dict]:
        """List every generated course (newest first) for the library view."""
        return course_service.list_courses()

    @mcp.tool()
    def get_course(course_id: str) -> dict:
        """Fetch a full course (sections, lessons, quizzes) as JSON."""
        course = course_service.resolve_course(course_id)
        if course is None:
            raise ValueError(f"Course not found: {course_id}")
        return course.model_dump()

    @mcp.tool()
    def edit_course(course_id: str, message: str, history: list[dict] | None = None) -> dict:
        """Refine a course with one natural-language instruction (edits via validated tools).

        Example messages: "rewrite lesson 2 for new hires", "add a quiz to the security section".
        Produces a new course revision.
        """
        if course_service.resolve_course(course_id) is None:
            raise ValueError(f"Course not found: {course_id}")
        return course_edit_service.run_chat_turn(course_id, message, history or [])

    @mcp.tool()
    def start_review(course_id: str, owner_email: str = "", due_at: str | None = None) -> dict:
        """Open a review on a course. Returns the review summary."""
        if course_service.resolve_course(course_id) is None:
            raise ValueError(f"Course not found: {course_id}")
        review = review_service.start_review(course_id, owner_email, due_at)
        course = course_service.resolve_course(course_id)
        return review_service.build_summary(review, course).model_dump()

    @mcp.tool()
    def invite_reviewers(
        course_id: str,
        emails: list[str],
        role: str = "reviewer",
        section_ids: list[str] | None = None,
    ) -> dict:
        """Invite reviewers or approvers (role: "reviewer" | "approver"). Returns per-email invite links."""
        if not emails:
            raise ValueError("At least one email is required")
        if course_service.resolve_course(course_id) is None:
            raise ValueError(f"Course not found: {course_id}")
        review = review_service.add_invites(
            course_id, emails, ReviewRole(role), {}, section_ids or []
        )
        course = course_service.resolve_course(course_id)
        payload = review_service.build_summary(review, course).model_dump()
        invited = {e.strip().lower() for e in emails}
        payload["invite_links"] = {
            inv.email: review_service.review_link_path(inv.token)
            for inv in review.invites
            if inv.email in invited
        }
        return payload

    @mcp.tool()
    def publish_course(course_id: str) -> dict:
        """Publish an approved course. Raises with blockers if it is not yet publishable."""
        if course_service.resolve_course(course_id) is None:
            raise ValueError(f"Course not found: {course_id}")
        review_service.publish_course(course_id)  # raises ValueError on blockers
        review = review_service.get_or_create_review(course_id)
        course = course_service.resolve_course(course_id)
        return review_service.build_summary(review, course).model_dump()

    @mcp.tool()
    def export_pptx(course_id: str) -> dict:
        """Render the current course to an editable PPTX. Returns the server-side file path."""
        course = course_service.resolve_course(course_id)
        if course is None:
            raise ValueError(f"Course not found: {course_id}")
        deck = course_service.course_to_deck(course)
        image_lookup = course_service.export_image_lookup(course)
        filename = "training_deck.pptx"
        out_path = storage_service.output_pptx_path(course.job_id or course_id, filename)
        pptx_renderer.render_deck(deck, out_path, image_lookup)
        if course.job_id:
            job_service.set_output(course.job_id, str(out_path), filename)
        return {"course_id": course_id, "path": str(out_path), "filename": filename}
