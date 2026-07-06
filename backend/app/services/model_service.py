"""Model service: provider-agnostic LLM calls with a deterministic mock fallback.

Real mode supports any OpenAI-compatible Chat Completions endpoint (OpenAI, Azure
OpenAI, local gateways). Mock mode (no API key) produces structured, deterministic
output derived from the parsed source so the full pipeline runs without external calls.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from ..config import get_settings
from ..schemas.annotation import Annotation
from ..schemas.course import CoursePlan, Module
from ..schemas.document import ParsedDocument, ParsedPage
from ..schemas.fact import Fact, SourceAnalysis
from ..schemas.slide import QuizQuestion, SlideSpec, TrainingDeck
from ..schemas.validation import ValidationIssue, ValidationResult
from ..utils import ids
from ..utils.logging import get_logger

logger = get_logger(__name__)
settings = get_settings()

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"


def _load_prompt(name: str) -> str:
    path = PROMPTS_DIR / name
    if path.exists():
        return path.read_text(encoding="utf-8")
    return ""


# --------------------------------------------------------------------------- #
# Low-level chat call
# --------------------------------------------------------------------------- #

@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=8), reraise=True)
def _chat(system: str, user: str) -> str:
    """Call an OpenAI-compatible chat completions endpoint and return raw text."""
    provider = settings.model_provider
    headers = {"Content-Type": "application/json"}
    payload = {
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": 0.2,
    }

    if provider == "azure":
        url = f"{settings.model_base_url}/chat/completions?api-version={settings.model_api_version}"
        headers["api-key"] = settings.model_api_key
    else:
        url = f"{settings.model_base_url.rstrip('/')}/chat/completions"
        headers["Authorization"] = f"Bearer {settings.model_api_key}"
        payload["model"] = settings.model_name

    with httpx.Client(timeout=120) as client:
        resp = client.post(url, headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()
    return data["choices"][0]["message"]["content"]


def _extract_json(text: str) -> dict | list:
    """Best-effort JSON extraction from a model response."""
    text = text.strip()
    # strip code fences
    text = re.sub(r"^```(?:json)?", "", text).strip()
    text = re.sub(r"```$", "", text).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"(\{.*\}|\[.*\])", text, re.DOTALL)
        if match:
            return json.loads(match.group(1))
        raise


def _complete_json(prompt_file: str, context: str) -> dict | list:
    system = _load_prompt(prompt_file) or "You are a helpful assistant. Respond with JSON only."
    raw = _chat(system, context)
    return _extract_json(raw)


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

def _page_blurbs(parsed: ParsedDocument, limit: int = 40) -> str:
    lines: list[str] = []
    for page in parsed.pages[:limit]:
        body = " ".join(page.text[:8])
        notes = " ".join(page.speaker_notes[:3])
        chunk = f"[Page {page.page_number}] {page.title}\n{body}"
        if notes:
            chunk += f"\nNotes: {notes}"
        lines.append(chunk)
    return "\n\n".join(lines)


# --------------------------------------------------------------------------- #
# Public API used by graph nodes
# --------------------------------------------------------------------------- #

def analyze_sources(parsed: ParsedDocument) -> SourceAnalysis:
    if settings.use_mock_model:
        return _mock_analyze(parsed)
    try:
        context = (
            "Analyze the following source pages and extract structured knowledge.\n\n"
            + _page_blurbs(parsed)
        )
        data = _complete_json("source_analysis.md", context)
        return SourceAnalysis(
            summary=data.get("summary", ""),
            topics=data.get("topics", []),
            facts=[Fact(fact_id=ids.fact_id(), **f) for f in data.get("facts", [])],
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("analyze_sources LLM failed (%s); using mock.", exc)
        return _mock_analyze(parsed)


def plan_training(analysis: SourceAnalysis, audience: str, goal: str) -> CoursePlan:
    if settings.use_mock_model:
        return _mock_plan(analysis, audience, goal)
    try:
        context = json.dumps(
            {
                "audience": audience,
                "training_goal": goal,
                "summary": analysis.summary,
                "topics": analysis.topics,
                "facts": [f.model_dump() for f in analysis.facts],
            },
            ensure_ascii=False,
        )
        data = _complete_json("training_plan.md", context)
        modules = [Module(module_id=ids.module_id(), **m) for m in data.get("modules", [])]
        return CoursePlan(
            title=data.get("title", "Training Course"),
            audience=audience,
            training_goal=goal,
            modules=modules,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("plan_training LLM failed (%s); using mock.", exc)
        return _mock_plan(analysis, audience, goal)


def generate_slides(
    plan: CoursePlan,
    analysis: SourceAnalysis,
    parsed: ParsedDocument,
    outputs: list[str],
) -> TrainingDeck:
    if settings.use_mock_model:
        return _mock_slides(plan, analysis, parsed, outputs)
    try:
        context = json.dumps(
            {
                "course_plan": plan.model_dump(),
                "facts": [f.model_dump() for f in analysis.facts],
                "outputs": outputs,
                "available_pages": [p.page_number for p in parsed.pages],
            },
            ensure_ascii=False,
        )
        data = _complete_json("slide_generation.md", context)
        slides = _slides_from_data(data, parsed)
        deck = TrainingDeck(title=plan.title, audience=plan.audience, slides=slides)
        return _attach_images(deck, parsed)
    except Exception as exc:  # noqa: BLE001
        logger.warning("generate_slides LLM failed (%s); using mock.", exc)
        return _mock_slides(plan, analysis, parsed, outputs)


def plan_annotations(slide: SlideSpec, page: ParsedPage | None) -> list[Annotation]:
    if settings.use_mock_model or page is None:
        return _mock_annotations(slide)
    try:
        context = json.dumps(
            {"slide": slide.model_dump(), "page_text": page.text[:10]},
            ensure_ascii=False,
        )
        data = _complete_json("annotation_planning.md", context)
        items = data.get("annotations", data) if isinstance(data, dict) else data
        return [Annotation(**a) for a in items][:4]
    except Exception as exc:  # noqa: BLE001
        logger.warning("plan_annotations LLM failed (%s); using mock.", exc)
        return _mock_annotations(slide)


def validate_deck(deck: TrainingDeck, analysis: SourceAnalysis) -> ValidationResult:
    # Deterministic structural checks always run.
    result = _structural_validation(deck)
    if settings.use_mock_model:
        return result
    try:
        context = json.dumps(
            {
                "slides": [s.model_dump() for s in deck.slides],
                "facts": [f.model_dump() for f in analysis.facts],
            },
            ensure_ascii=False,
        )
        data = _complete_json("validation.md", context)
        issues = [ValidationIssue(**i) for i in data.get("issues", [])]
        all_issues = result.issues + issues
        return ValidationResult(
            valid=not any(i.severity == "error" for i in all_issues),
            issues=all_issues,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("validate_deck LLM failed (%s); using structural only.", exc)
        return result


def repair_deck(deck: TrainingDeck, issues: list[ValidationIssue]) -> TrainingDeck:
    # Deterministic repair for structural problems (works in both modes).
    repaired = _structural_repair(deck)
    if settings.use_mock_model:
        return repaired
    try:
        context = json.dumps(
            {
                "slides": [s.model_dump() for s in repaired.slides],
                "issues": [i.model_dump() for i in issues],
            },
            ensure_ascii=False,
        )
        data = _complete_json("repair.md", context)
        if isinstance(data, dict) and data.get("slides"):
            slides = [SlideSpec(**s) for s in data["slides"]]
            return TrainingDeck(title=repaired.title, audience=repaired.audience, slides=slides)
        return repaired
    except Exception as exc:  # noqa: BLE001
        logger.warning("repair_deck LLM failed (%s); using structural repair.", exc)
        return repaired


# --------------------------------------------------------------------------- #
# Shared structural validation / repair (provider independent)
# --------------------------------------------------------------------------- #

def _structural_validation(deck: TrainingDeck) -> ValidationResult:
    issues: list[ValidationIssue] = []
    if not deck.slides:
        issues.append(ValidationIssue(severity="error", message="Deck has no slides."))
    for slide in deck.slides:
        if not slide.title.strip():
            issues.append(
                ValidationIssue(
                    severity="error",
                    slide_id=slide.slide_id,
                    message="Slide is missing a title.",
                    suggestion="Add a concise title.",
                )
            )
        if slide.layout == "content" and not slide.bullets:
            issues.append(
                ValidationIssue(
                    severity="error",
                    slide_id=slide.slide_id,
                    message="Content slide has no bullet points.",
                    suggestion="Add at least one bullet.",
                )
            )
        if slide.layout == "quiz" and (slide.quiz is None or not slide.quiz.options):
            issues.append(
                ValidationIssue(
                    severity="error",
                    slide_id=slide.slide_id,
                    message="Quiz slide is missing question/options.",
                )
            )
        if len(slide.bullets) > 8:
            issues.append(
                ValidationIssue(
                    severity="warning",
                    slide_id=slide.slide_id,
                    message="Slide has too many bullets (>8).",
                    suggestion="Split into multiple slides.",
                )
            )
    return ValidationResult(valid=not any(i.severity == "error" for i in issues), issues=issues)


def _structural_repair(deck: TrainingDeck) -> TrainingDeck:
    for i, slide in enumerate(deck.slides, start=1):
        if not slide.title.strip():
            slide.title = f"Slide {i}"
        if slide.layout == "content" and not slide.bullets:
            slide.bullets = ["Key point derived from the source material."]
        if slide.layout == "quiz" and (slide.quiz is None or not slide.quiz.options):
            slide.quiz = QuizQuestion(
                question=slide.title or "Knowledge check",
                options=["Option A", "Option B", "Option C", "Option D"],
                correct_index=0,
            )
        if len(slide.bullets) > 8:
            slide.bullets = slide.bullets[:8]
    return deck


# --------------------------------------------------------------------------- #
# Real-mode data -> schema helpers
# --------------------------------------------------------------------------- #

def _slides_from_data(data: dict, parsed: ParsedDocument) -> list[SlideSpec]:
    raw_slides = data.get("slides", []) if isinstance(data, dict) else data
    slides: list[SlideSpec] = []
    for s in raw_slides:
        quiz = None
        if s.get("quiz"):
            quiz = QuizQuestion(**s["quiz"])
        slides.append(
            SlideSpec(
                slide_id=ids.slide_id(),
                layout=s.get("layout", "content"),
                title=s.get("title", ""),
                bullets=s.get("bullets", []),
                speaker_notes=s.get("speaker_notes", ""),
                source_pages=s.get("source_pages", []),
                quiz=quiz,
            )
        )
    return slides


def _attach_images(deck: TrainingDeck, parsed: ParsedDocument) -> TrainingDeck:
    """Attach a screenshot image to slides that reference source pages with images."""
    page_to_image: dict[int, str] = {}
    for page in parsed.pages:
        if page.image_ids:
            page_to_image[page.page_number] = page.image_ids[0]
    for slide in deck.slides:
        if slide.image_id:
            continue
        for pg in slide.source_pages:
            if pg in page_to_image:
                slide.image_id = page_to_image[pg]
                if slide.layout == "content":
                    slide.layout = "screenshot"
                break
    return deck


# --------------------------------------------------------------------------- #
# Mock generators (deterministic, source-derived)
# --------------------------------------------------------------------------- #

def _mock_analyze(parsed: ParsedDocument) -> SourceAnalysis:
    facts: list[Fact] = []
    topics: list[str] = []
    for page in parsed.pages:
        if page.title:
            topics.append(page.title)
        for line in page.text[:4]:
            if len(line) < 12:
                continue
            kind = "concept"
            low = line.lower()
            if any(k in low for k in ("must", "should", "required", "validate", "rule")):
                kind = "business_rule"
            elif any(k in low for k in ("step", "select", "click", "enter", "configure")):
                kind = "process_step"
            facts.append(
                Fact(
                    fact_id=ids.fact_id(),
                    kind=kind,
                    statement=line[:200],
                    source_pages=[page.page_number],
                )
            )
    summary = (
        f"Source contains {parsed.page_count} pages covering: "
        + ", ".join(dict.fromkeys(topics[:6]))
    ) if topics else f"Source contains {parsed.page_count} pages."
    return SourceAnalysis(summary=summary, topics=list(dict.fromkeys(topics))[:12], facts=facts[:60])


def _mock_plan(analysis: SourceAnalysis, audience: str, goal: str) -> CoursePlan:
    topics = analysis.topics or ["Overview"]
    modules: list[Module] = []
    # group topics into modules of up to 3 topics
    for i in range(0, max(1, len(topics)), 3):
        group = topics[i : i + 3] or ["Overview"]
        related_pages = sorted(
            {
                p
                for f in analysis.facts
                if any(t in f.statement for t in group)
                for p in f.source_pages
            }
        )
        modules.append(
            Module(
                module_id=ids.module_id(),
                title=group[0],
                learning_objectives=[f"Understand {t}" for t in group],
                topics=group,
                estimated_minutes=10,
                source_pages=related_pages,
            )
        )
    return CoursePlan(
        title=f"Training: {goal[:60]}" if goal else "Training Course",
        audience=audience,
        training_goal=goal,
        modules=modules[:8],
    )


def _mock_slides(
    plan: CoursePlan,
    analysis: SourceAnalysis,
    parsed: ParsedDocument,
    outputs: list[str],
) -> TrainingDeck:
    slides: list[SlideSpec] = []

    # Title slide
    slides.append(
        SlideSpec(
            slide_id=ids.slide_id(),
            layout="title",
            title=plan.title,
            bullets=[f"Audience: {plan.audience}", plan.training_goal][:2],
        )
    )

    facts_by_page: dict[int, list[Fact]] = {}
    for f in analysis.facts:
        for pg in f.source_pages:
            facts_by_page.setdefault(pg, []).append(f)

    for module in plan.modules:
        # section slide
        slides.append(
            SlideSpec(
                slide_id=ids.slide_id(),
                layout="section",
                title=module.title,
                bullets=module.learning_objectives[:4],
                source_pages=module.source_pages,
            )
        )
        # content slide from facts
        module_facts = [
            f for f in analysis.facts if any(t in f.statement for t in module.topics)
        ][:6]
        if module_facts:
            slides.append(
                SlideSpec(
                    slide_id=ids.slide_id(),
                    layout="content",
                    title=f"{module.title}: Key Points",
                    bullets=[f.statement for f in module_facts][:6],
                    speaker_notes="Explain each point with an example."
                    if "speaker_notes" in outputs
                    else "",
                    source_pages=sorted({p for f in module_facts for p in f.source_pages}),
                )
            )

    # one screenshot slide if any image exists
    for page in parsed.pages:
        if page.image_ids:
            slides.append(
                SlideSpec(
                    slide_id=ids.slide_id(),
                    layout="screenshot",
                    title=page.title or f"Reference: Page {page.page_number}",
                    bullets=page.text[:3],
                    image_id=page.image_ids[0],
                    source_pages=[page.page_number],
                )
            )
            break

    # quiz slide
    if "quiz" in outputs:
        rule = next((f for f in analysis.facts if f.kind == "business_rule"), None)
        if rule:
            slides.append(
                SlideSpec(
                    slide_id=ids.slide_id(),
                    layout="quiz",
                    title="Knowledge Check",
                    quiz=QuizQuestion(
                        question=f"Which statement is correct? (See page {rule.source_pages[0] if rule.source_pages else '-'})",
                        options=[
                            rule.statement[:120],
                            "None of the source rules apply.",
                            "The field is always optional.",
                            "The rule only applies to admins.",
                        ],
                        correct_index=0,
                        source_pages=rule.source_pages,
                    ),
                    source_pages=rule.source_pages,
                )
            )

    deck = TrainingDeck(title=plan.title, audience=plan.audience, slides=slides)
    return _attach_images(deck, parsed)


def _mock_annotations(slide: SlideSpec) -> list[Annotation]:
    annotations: list[Annotation] = []
    for i, bullet in enumerate(slide.bullets[:3], start=1):
        annotations.append(
            Annotation(
                type="numbered_callout",
                label=str(i),
                text=bullet[:60],
                target_region=[0.12, 0.15 + 0.18 * (i - 1), 0.30, 0.10],
            )
        )
    if not annotations:
        annotations.append(
            Annotation(type="numbered_callout", label="1", text="Key area",
                       target_region=[0.15, 0.20, 0.30, 0.10])
        )
    return annotations
