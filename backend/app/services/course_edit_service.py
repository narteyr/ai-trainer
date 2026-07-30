"""Chat-driven course editing through a constrained, validated tool surface.

The assistant can only call the operations defined here — every write is
validated against the Course schema and recorded as a human-readable change.
There is deliberately no operation that touches slide images: the original
source slides are immutable evidence. One chat turn = at most one new
revision, so undo maps cleanly to "revert to the revision before this turn".
"""

from __future__ import annotations

import json
from typing import Any

from ..config import get_settings
from ..schemas.course import Checkpoint, Course, CourseLesson, CourseSection
from ..schemas.slide import QuizQuestion
from ..utils.logging import get_logger
from . import course_service, llm_client, token_usage

logger = get_logger(__name__)

MAX_TOOL_ROUNDS = 8
MAX_HISTORY_MESSAGES = 12

SYSTEM_PROMPT = """You are the course editor assistant for an AI training platform.
The user is a training manager reviewing a generated course. You edit the course
on their behalf using ONLY the provided tools.

Rules:
- Original source slide images are immutable evidence. You cannot and must not
  try to change them; you edit the guide content beside them (summaries, points,
  callouts, checkpoints, quizzes, titles).
- Read before you write: use get_lesson when you need a lesson's current content.
- Make the edits the user asked for — no unrequested changes.
- Keep the writing concise, instructional, and faithful to the source material
  already in the course. Never invent business rules, policies, or system
  behavior that is not supported by existing course content.
- If a request is ambiguous, ask a short clarifying question instead of guessing.
- After editing, reply with one or two sentences summarizing what you changed.
- Replies are shown as plain text in a small chat panel: no markdown syntax
  (no #, **, backticks, or tables). Keep replies short; use simple dashes for lists.

Course outline (section id → lesson ids):
{outline}
"""


# ---- tool definitions (OpenAI function-calling format) ----

def _tool(name: str, description: str, properties: dict, required: list[str]) -> dict:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {"type": "object", "properties": properties, "required": required},
        },
    }


_STR = {"type": "string"}
_STR_LIST = {"type": "array", "items": {"type": "string"}}

EDIT_TOOLS: list[dict] = [
    _tool("get_lesson", "Read a lesson's full current content.",
          {"lesson_id": _STR}, ["lesson_id"]),
    _tool("update_course_meta", "Update course-level fields. Only pass fields to change.",
          {"title": _STR, "subtitle": _STR, "audience": _STR, "training_goal": _STR}, []),
    _tool("update_section", "Update a section's title or summary.",
          {"section_id": _STR, "title": _STR, "summary": _STR}, ["section_id"]),
    _tool("update_lesson",
          "Update a lesson's guide content. Only pass fields to change. "
          "points replaces the full bullet list.",
          {"lesson_id": _STR, "title": _STR, "summary": _STR, "points": _STR_LIST,
           "callout": _STR, "eyebrow": _STR, "speaker_notes": _STR}, ["lesson_id"]),
    _tool("set_checkpoint",
          "Add or replace a lesson's checkpoint. Pass an empty prompt to remove it.",
          {"lesson_id": _STR, "prompt": _STR,
           "kind": {"type": "string", "enum": ["knowledge", "system", "role"]}}, ["lesson_id", "prompt"]),
    _tool("set_quiz",
          "Add or replace a lesson's knowledge-check question. Pass an empty question to remove it.",
          {"lesson_id": _STR, "question": _STR, "options": _STR_LIST,
           "correct_index": {"type": "integer"}}, ["lesson_id", "question"]),
    _tool("add_lesson",
          "Add a new text lesson to a section (no slide image — new lessons are guide-only).",
          {"section_id": _STR, "title": _STR, "summary": _STR, "points": _STR_LIST,
           "after_lesson_id": {"type": "string", "description": "insert after this lesson; omit to append"}},
          ["section_id", "title"]),
    _tool("remove_lesson", "Remove a lesson from the course.",
          {"lesson_id": _STR}, ["lesson_id"]),
    _tool("move_lesson", "Move a lesson to a position (0-based) within a section.",
          {"lesson_id": _STR, "section_id": _STR, "position": {"type": "integer"}},
          ["lesson_id", "section_id", "position"]),
]


# ---- tool execution ----

def _change(
    label: str,
    *,
    lesson_id: str | None = None,
    section_id: str | None = None,
) -> dict[str, str]:
    """Human-readable change plus optional navigation targets for the UI."""
    payload: dict[str, str] = {"label": label}
    if lesson_id:
        payload["lesson_id"] = lesson_id
    if section_id:
        payload["section_id"] = section_id
    return payload


def _find_lesson(course: Course, lesson_id: str) -> tuple[CourseSection, int] | None:
    for section in course.sections:
        for i, lesson in enumerate(section.lessons):
            if lesson.id == lesson_id:
                return section, i
    return None

def _find_section(course: Course, section_id: str) -> CourseSection | None:
    return next((s for s in course.sections if s.id == section_id), None)


def apply_tool(course: Course, name: str, args: dict[str, Any]) -> tuple[str, dict[str, str] | None]:
    """Execute one tool against the in-memory course.

    Returns (result_for_model, change). change is None for reads; otherwise a
    dict with ``label`` and optional ``lesson_id`` / ``section_id`` for UI jump links.
    """
    if name == "get_lesson":
        found = _find_lesson(course, args.get("lesson_id", ""))
        if not found:
            return f"Error: no lesson with id '{args.get('lesson_id')}'", None
        return found[0].lessons[found[1]].model_dump_json(), None

    if name == "update_course_meta":
        changed = []
        for field in ("title", "subtitle", "audience", "training_goal"):
            if field in args and args[field] is not None:
                setattr(course, field, str(args[field]))
                changed.append(field)
        if not changed:
            return "Error: no fields provided", None
        return "ok", _change(f"Updated course {', '.join(changed)}")

    if name == "update_section":
        section = _find_section(course, args.get("section_id", ""))
        if not section:
            return f"Error: no section with id '{args.get('section_id')}'", None
        for field in ("title", "summary"):
            if field in args and args[field] is not None:
                setattr(section, field, str(args[field]))
        first_lesson = section.lessons[0].id if section.lessons else None
        return "ok", _change(
            f"Updated section “{section.title}”",
            lesson_id=first_lesson,
            section_id=section.id,
        )

    if name == "update_lesson":
        found = _find_lesson(course, args.get("lesson_id", ""))
        if not found:
            return f"Error: no lesson with id '{args.get('lesson_id')}'", None
        section, idx = found
        lesson = section.lessons[idx]
        for field in ("title", "summary", "callout", "eyebrow", "speaker_notes"):
            if field in args and args[field] is not None:
                setattr(lesson, field, str(args[field]))
        if "points" in args and args["points"] is not None:
            lesson.points = [str(p) for p in args["points"]]
        return "ok", _change(
            f"Edited lesson “{lesson.title}”",
            lesson_id=lesson.id,
            section_id=section.id,
        )

    if name == "set_checkpoint":
        found = _find_lesson(course, args.get("lesson_id", ""))
        if not found:
            return f"Error: no lesson with id '{args.get('lesson_id')}'", None
        section, idx = found
        lesson = section.lessons[idx]
        prompt = str(args.get("prompt", "")).strip()
        if not prompt:
            lesson.checkpoint = None
            return "ok", _change(
                f"Removed checkpoint from “{lesson.title}”",
                lesson_id=lesson.id,
                section_id=section.id,
            )
        lesson.checkpoint = Checkpoint(prompt=prompt, kind=args.get("kind") or "knowledge")
        return "ok", _change(
            f"Set checkpoint on “{lesson.title}”",
            lesson_id=lesson.id,
            section_id=section.id,
        )

    if name == "set_quiz":
        found = _find_lesson(course, args.get("lesson_id", ""))
        if not found:
            return f"Error: no lesson with id '{args.get('lesson_id')}'", None
        section, idx = found
        lesson = section.lessons[idx]
        question = str(args.get("question", "")).strip()
        if not question:
            lesson.quiz = None
            return "ok", _change(
                f"Removed quiz from “{lesson.title}”",
                lesson_id=lesson.id,
                section_id=section.id,
            )
        options = [str(o) for o in (args.get("options") or [])]
        if len(options) < 2:
            return "Error: a quiz needs at least 2 options", None
        idx_opt = int(args.get("correct_index", 0))
        if not 0 <= idx_opt < len(options):
            return "Error: correct_index out of range", None
        lesson.quiz = QuizQuestion(question=question, options=options, correct_index=idx_opt)
        return "ok", _change(
            f"Set quiz on “{lesson.title}”",
            lesson_id=lesson.id,
            section_id=section.id,
        )

    if name == "add_lesson":
        section = _find_section(course, args.get("section_id", ""))
        if not section:
            return f"Error: no section with id '{args.get('section_id')}'", None
        base = "".join(c if c.isalnum() else "-" for c in args["title"].lower()).strip("-")[:40] or "lesson"
        lesson_id = base
        n = 1
        while _find_lesson(course, lesson_id):
            n += 1
            lesson_id = f"{base}-{n}"
        lesson = CourseLesson(
            id=lesson_id,
            eyebrow=section.title,
            title=str(args["title"]),
            summary=str(args.get("summary") or ""),
            points=[str(p) for p in (args.get("points") or [])],
        )
        after = args.get("after_lesson_id")
        pos = len(section.lessons)
        if after:
            for i, existing in enumerate(section.lessons):
                if existing.id == after:
                    pos = i + 1
                    break
        section.lessons.insert(pos, lesson)
        return (
            f"ok, created lesson id '{lesson_id}'",
            _change(
                f"Added lesson “{lesson.title}” to “{section.title}”",
                lesson_id=lesson.id,
                section_id=section.id,
            ),
        )

    if name == "remove_lesson":
        found = _find_lesson(course, args.get("lesson_id", ""))
        if not found:
            return f"Error: no lesson with id '{args.get('lesson_id')}'", None
        section, i = found
        removed = section.lessons.pop(i)
        # Point at a neighbor so the UI can still open the section.
        neighbor = None
        if section.lessons:
            neighbor = section.lessons[min(i, len(section.lessons) - 1)].id
        return "ok", _change(
            f"Removed lesson “{removed.title}”",
            lesson_id=neighbor,
            section_id=section.id,
        )

    if name == "move_lesson":
        found = _find_lesson(course, args.get("lesson_id", ""))
        if not found:
            return f"Error: no lesson with id '{args.get('lesson_id')}'", None
        target = _find_section(course, args.get("section_id", ""))
        if not target:
            return f"Error: no section with id '{args.get('section_id')}'", None
        source, i = found
        lesson = source.lessons.pop(i)
        pos = max(0, min(int(args.get("position", 0)), len(target.lessons)))
        target.lessons.insert(pos, lesson)
        return "ok", _change(
            f"Moved lesson “{lesson.title}” to “{target.title}”",
            lesson_id=lesson.id,
            section_id=target.id,
        )

    return f"Error: unknown tool '{name}'", None


# ---- chat turn ----

def _outline(course: Course) -> str:
    lines = []
    for section in course.sections:
        lines.append(f"- [{section.id}] {section.title}")
        for lesson in section.lessons:
            lines.append(f"    - [{lesson.id}] {lesson.title}")
    return "\n".join(lines)


def run_chat_turn(course_id: str, message: str, history: list[dict]) -> dict:
    """Run one user message through the tool loop. Returns reply + changes + course."""
    course = course_service.load_course(course_id)
    if course is None:
        raise ValueError("Course not found")

    settings = get_settings()
    if settings.use_mock_model:
        return {
            "reply": "Chat editing needs a configured model (the backend is in mock mode).",
            "changes": [], "revision": course.revision,
            "prev_revision": course.revision, "course": course.model_dump(),
        }

    token_usage.set_job_context(course.job_id or course_id)
    token_usage.set_stage_context("chat_edit")
    prev_revision = course.revision

    messages: list[dict] = [
        {"role": "system", "content": SYSTEM_PROMPT.format(outline=_outline(course))},
        *[{"role": m["role"], "content": m["content"]}
          for m in history[-MAX_HISTORY_MESSAGES:]
          if m.get("role") in ("user", "assistant") and m.get("content")],
        {"role": "user", "content": message},
    ]

    changes: list[dict[str, str]] = []
    reply = ""

    try:
        for _ in range(MAX_TOOL_ROUNDS):
            assistant = llm_client.complete_with_tools(messages, EDIT_TOOLS)
            tool_calls = getattr(assistant, "tool_calls", None)
            if not tool_calls:
                reply = (assistant.content or "").strip()
                break
            messages.append({
                "role": "assistant",
                "content": assistant.content or "",
                "tool_calls": [
                    {"id": tc.id, "type": "function",
                     "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                    for tc in tool_calls
                ],
            })
            for tc in tool_calls:
                try:
                    args = json.loads(tc.function.arguments or "{}")
                except json.JSONDecodeError:
                    args = {}
                result, change = apply_tool(course, tc.function.name, args)
                if change:
                    changes.append(change)
                messages.append({"role": "tool", "tool_call_id": tc.id, "content": result})
        else:
            reply = "I made the edits below but ran out of steps — review and tell me if anything is missing."
    finally:
        token_usage.set_stage_context(None)

    if changes:
        # revalidate the whole course before persisting anything
        course = Course(**course.model_dump())
        course = course_service.save_course(course, note=f"chat: {message[:80]}")

    return {
        "reply": reply or ("Done." if changes else "I didn't make any changes."),
        "changes": changes,
        "revision": course.revision,
        "prev_revision": prev_revision,
        "course": course.model_dump(),
    }
