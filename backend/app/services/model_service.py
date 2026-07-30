"""Model service: LiteLLM routing + Instructor structured outputs, mock fallback."""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any, TypeVar

from pydantic import BaseModel

from ..config import get_settings
from ..schemas.annotation import Annotation
from ..schemas.course import CoursePlan, Module
from ..schemas.document import DocumentImage, ParsedDocument, ParsedPage
from ..schemas.fact import Fact, SourceAnalysis
from ..schemas.llm_outputs import (
    AnnotationPlanOutput,
    ImageSelectionOutput,
    PageAnalysisOutput,
    QuizGenerationOutput,
    RepairOutput,
    SlideGenerationOutput,
    SynthesisOutput,
    TrainingPlanOutput,
    ValidationOutput,
)
from ..schemas.slide import QuizQuestion, SlideSpec, TrainingDeck
from ..schemas.validation import ValidationIssue, ValidationResult
from ..utils import ids
from ..utils.logging import get_logger
from ..utils.text import is_boilerplate, is_meaningful_topic
from .llm_client import ModelAuthError, RateLimitError, complete_structured
from . import token_usage as _token_usage

logger = get_logger(__name__)
settings = get_settings()

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"

T = TypeVar("T", bound=BaseModel)

MAX_VISION_PAGES = 40
VISION_CALL_DELAY = 2.0


def _load_prompt(name: str) -> str:
    path = PROMPTS_DIR / name
    if path.exists():
        return path.read_text(encoding="utf-8")
    return ""


def _structured(
    prompt_file: str,
    context: str,
    response_model: type[T],
    *,
    temperature: float | None = None,
    model: str | None = None,
    image_paths: list[str] | None = None,
) -> T:
    system = _load_prompt(prompt_file) or "You are a helpful assistant."
    return complete_structured(
        response_model,
        system,
        context,
        temperature=temperature,
        model=model,
        image_paths=image_paths,
    )


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

def _page_blurbs(parsed: ParsedDocument, limit: int = 40) -> str:
    lines: list[str] = []
    for page in parsed.pages[:limit]:
        # Prefer structured markdown from OCR; fall back to plain text lines
        if page.markdown:
            body = page.markdown[:1200]
        else:
            body = " ".join(page.text[:20])
        notes = " ".join(page.speaker_notes[:3])
        chunk = f"[Page {page.page_number}] {page.title}\n{body}"
        if notes:
            chunk += f"\nNotes: {notes}"
        lines.append(chunk)
    return "\n\n".join(lines)


def _facts_as_list(facts: list[Fact]) -> list[dict]:
    """Flat list of learning points. The LLM decides how to use them — no pre-grouping."""
    return [
        {"kind": f.kind, "statement": f.statement, "detail": f.detail, "source_pages": f.source_pages}
        for f in facts
    ]


def _synthesize(facts: list[Fact], page_titles: list[str]) -> tuple[str, list[str]]:
    """Document-level synthesis: turn page-local facts into a coherent overview + themes.

    This is what stops the planner from simply echoing the first few page titles: it gives
    a real 'what is this document about' before the curriculum is designed.
    """
    if not facts:
        return "", []
    context = json.dumps(
        {
            "page_titles": page_titles[:40],
            "learning_points": _facts_as_list(facts),
        },
        ensure_ascii=False,
    )
    try:
        out = _structured("synthesis.md", context, SynthesisOutput, temperature=0.3)
    except ModelAuthError:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.warning("synthesis failed (%s); falling back to page titles.", exc)
        return "", []
    summary = (out.summary or "").strip()
    themes = [t.strip() for t in out.themes if t.strip()]
    return summary, themes


# --------------------------------------------------------------------------- #
# Public API used by graph nodes
# --------------------------------------------------------------------------- #

def analyze_sources(parsed: ParsedDocument) -> SourceAnalysis:
    if settings.use_mock_model:
        return _mock_analyze(parsed)
    try:
        return _vision_analyze(parsed)
    except ModelAuthError:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.warning("analyze_sources LLM failed (%s); using mock.", exc)
        return _mock_analyze(parsed)


def _vision_analyze(parsed: ParsedDocument) -> SourceAnalysis:
    """Per-page analysis: send each slide's screenshot + extracted text to the model.

    This is what lets the system understand screenshot-heavy decks (read on-screen
    fields, buttons, validation messages) rather than only the sparse extracted text.
    """
    img_by_id = {im.image_id: im.path for im in parsed.images}
    facts: list[Fact] = []
    topics: list[str] = []
    seen: set[str] = set()

    pages = parsed.pages[:MAX_VISION_PAGES]
    for idx, page in enumerate(pages):
        if idx > 0:
            time.sleep(VISION_CALL_DELAY)  # gentle throttle to avoid 429 bursts
        if page.title and is_meaningful_topic(page.title):
            topics.append(page.title)
        img_path = next((img_by_id[i] for i in page.image_ids if i in img_by_id), None)
        # Use rich markdown from OCR when available — it preserves tables, headings,
        # and the full page content. Fall back to truncated plain text lines otherwise.
        if page.markdown:
            page_text = page.markdown[:2000]
            content_note = "structured markdown (may include tables, headings, and image refs)"
        else:
            page_text = "\n".join(page.text)
            content_note = "extracted text"
        # Speaker notes are author-provided context (often the "why" behind a slide).
        # Feed them to the model and treat them as authoritative supplementary context.
        notes_block = ""
        if page.speaker_notes:
            notes_block = (
                "\nAuthor speaker notes (context provided by the training owner — treat as "
                "authoritative and use it to extract deeper, more accurate facts):\n"
                + "\n".join(page.speaker_notes[:20])
                + "\n"
            )
        user = (
            f"Source page {page.page_number}.\n"
            f"Detected title: {page.title}\n"
            f"Page content ({content_note}):\n{page_text}\n"
            f"{notes_block}\n"
            "Extract the facts visible on this page (including anything shown in the "
            "screenshot: field labels, values, buttons, validation messages, steps, "
            "table data, process flows) as well as anything the speaker notes add. "
            f"Set source_pages to [{page.page_number}] for every fact."
        )
        try:
            # Skip sending the page image when OCR markdown is available — Mistral OCR
            # already extracted all visible content (text, tables, structure). Sending
            # the screenshot on top of that wastes ~30-40K tokens per page and adds no
            # signal the markdown doesn't already contain.
            use_vision = settings.vision_enabled and img_path and not page.markdown
            imgs = [img_path] if use_vision else None
            out = _structured(
                "source_analysis.md",
                user,
                PageAnalysisOutput,
                model=settings.vision_model,
                image_paths=imgs,
            )
        except ModelAuthError:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.warning("Vision analysis failed on page %d (%s)", page.page_number, exc)
            continue

        page_new_facts = 0
        page_kinds: set[str] = set()
        for f in out.facts:
            statement = (f.statement or "").strip()
            if not statement:
                continue
            key = statement.lower()[:120]
            if key in seen:
                continue
            seen.add(key)
            kind = f.kind or "concept"
            facts.append(
                Fact(
                    fact_id=ids.fact_id(),
                    kind=kind,
                    statement=statement[:240],
                    detail=f.detail or "",
                    source_pages=f.source_pages or [page.page_number],
                )
            )
            page_new_facts += 1
            page_kinds.add(kind)

        _token_usage.push_event({
            "stage": "analyze",
            "page": page.page_number,
            "total": len(pages),
            "title": page.title or f"Page {page.page_number}",
            "facts": page_new_facts,
            "kinds": sorted(page_kinds),
            "total_so_far": len(facts),
        })

    topics = list(dict.fromkeys(topics))
    if len(parsed.pages) > MAX_VISION_PAGES:
        logger.info("Vision analysis capped at %d of %d pages.", MAX_VISION_PAGES, len(parsed.pages))

    # Document-level synthesis: coherent overview + themes instead of raw page titles.
    synth_summary, themes = _synthesize(facts, topics)
    if themes:
        topics = themes
    summary = synth_summary or (
        (f"Analyzed {len(pages)} of {parsed.page_count} pages. Key topics: " + ", ".join(topics[:8]))
        if topics
        else f"Analyzed {len(pages)} of {parsed.page_count} pages."
    )
    return SourceAnalysis(summary=summary, topics=topics[:15], facts=facts)


def synthesize_analysis(
    topic: str,
    notes: str = "",
    audience: str = "",
    goal: str = "",
) -> SourceAnalysis:
    """Build a SourceAnalysis from a topic + optional notes, with no source document.

    Powers topic-only generation: the planner and slide generator consume the same
    SourceAnalysis shape they'd get from a parsed document, so no downstream node
    needs to know whether a document existed.
    """
    if settings.use_mock_model:
        return _mock_synthesize(topic, notes)
    try:
        payload = {
            "topic": topic,
            "notes": notes,
            "audience": audience,
            "training_goal": goal,
        }
        context = json.dumps(payload, ensure_ascii=False)
        out = _structured("topic_synthesis.md", context, PageAnalysisOutput, temperature=0.4)
        facts: list[Fact] = []
        seen: set[str] = set()
        for f in out.facts:
            statement = (f.statement or "").strip()
            if not statement:
                continue
            key = statement.lower()[:120]
            if key in seen:
                continue
            seen.add(key)
            facts.append(
                Fact(
                    fact_id=ids.fact_id(),
                    kind=f.kind or "concept",
                    statement=statement[:240],
                    detail=f.detail or "",
                    source_pages=[],
                )
            )
        topics = [t.strip() for t in out.topics if t.strip()] or [topic.strip()]
        summary = (out.summary or "").strip() or topic.strip()
        if not facts:
            return _mock_synthesize(topic, notes)
        return SourceAnalysis(summary=summary, topics=topics[:15], facts=facts)
    except ModelAuthError:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.warning("synthesize_analysis LLM failed (%s); using mock.", exc)
        return _mock_synthesize(topic, notes)


def _mock_synthesize(topic: str, notes: str) -> SourceAnalysis:
    """Deterministic topic-only analysis: derive facts from notes lines (or the topic)."""
    topic = topic.strip()
    lines = [ln.strip("-*• \t") for ln in notes.splitlines()]
    lines = [ln for ln in lines if len(ln) >= 12 and not is_boilerplate(ln)]
    facts: list[Fact] = []
    seen: set[str] = set()
    for line in lines:
        key = line.lower()[:120]
        if key in seen:
            continue
        seen.add(key)
        facts.append(
            Fact(fact_id=ids.fact_id(), kind=_classify(line), statement=line[:220], source_pages=[])
        )
    if not facts and topic:
        facts.append(
            Fact(fact_id=ids.fact_id(), kind="concept", statement=topic[:220], source_pages=[])
        )
    topics = [topic] if topic else ["Overview"]
    summary = f"Topic-based training on: {topic}" if topic else "Topic-based training."
    return SourceAnalysis(summary=summary, topics=topics, facts=facts[:80])


def plan_training(
    analysis: SourceAnalysis,
    audience: str,
    goal: str,
    instructions: str = "",
) -> CoursePlan:
    if settings.use_mock_model:
        return _mock_plan(analysis, audience, goal)
    try:
        payload: dict[str, Any] = {
            "audience": audience,
            "training_goal": goal,
            "content_overview": analysis.summary,
            "themes": analysis.topics,
            "learning_points": _facts_as_list(analysis.facts),
        }
        if instructions.strip():
            payload["custom_instructions"] = instructions.strip()
        context = json.dumps(payload, ensure_ascii=False)
        out = _structured("training_plan.md", context, TrainingPlanOutput, temperature=0.3)
        modules = [
            Module(module_id=ids.module_id(), **m.model_dump()) for m in out.modules
        ]
        for m in modules:
            m.learning_objectives = _polish_objectives(m.learning_objectives)
            if not m.source_pages:
                m.source_pages = _backfill_module_pages(m, analysis)
        return CoursePlan(
            title=out.title or "Training Course",
            audience=audience,
            training_goal=goal,
            modules=modules,
        )
    except ModelAuthError:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.warning("plan_training LLM failed (%s); using mock.", exc)
        return _mock_plan(analysis, audience, goal)


_WEAK_OBJECTIVE_PREFIXES = {
    "understand": "Explain",
    "learn": "Apply",
    "know": "Identify",
    "be aware of": "Identify",
    "review": "Explain",
}


def _polish_objectives(objectives: list[str]) -> list[str]:
    """Rewrite weak, non-measurable objectives ("Understand X") into verb-first ones."""
    out: list[str] = []
    for obj in objectives:
        text = obj.strip()
        low = text.lower()
        for weak, strong in _WEAK_OBJECTIVE_PREFIXES.items():
            if low.startswith(weak + " "):
                text = f"{strong} {text[len(weak) + 1:]}"
                break
        if text:
            out.append(text)
    return out


def _backfill_module_pages(module: Module, analysis: SourceAnalysis) -> list[int]:
    """Map a module to source pages via its topics when the planner left them empty."""
    needles = [t.lower() for t in (module.topics + module.learning_objectives) if t]
    pages: set[int] = set()
    for fact in analysis.facts:
        haystack = f"{fact.statement} {fact.detail}".lower()
        if any(n in haystack for n in needles):
            pages.update(fact.source_pages)
    return sorted(pages)[:10]


def generate_slides(
    plan: CoursePlan,
    analysis: SourceAnalysis,
    parsed: ParsedDocument,
    outputs: list[str],
    module_contexts: list[dict] | None = None,
    instructions: str = "",
) -> TrainingDeck:
    if settings.use_mock_model:
        return _mock_slides(plan, analysis, parsed, outputs)
    testable = [f for f in analysis.facts if f.kind == "business_rule"] or analysis.facts
    custom = instructions.strip()
    try:
        if module_contexts:
            payload: dict[str, Any] = {
                "course_plan": plan.model_dump(),
                "module_contexts": module_contexts,
                "outputs": outputs,
            }
        else:
            # Legacy path: thin page list (used when retrieve_context was skipped)
            embedded_page_nums = {
                img.page_number for img in parsed.images if img.kind == "embedded"
            }
            pages_with_visuals = [
                {"page": p.page_number, "title": p.title or f"Page {p.page_number}"}
                for p in parsed.pages
                if p.page_number in embedded_page_nums
            ]
            payload = {
                "course_plan": plan.model_dump(),
                "learning_points": _facts_as_list(analysis.facts),
                "outputs": outputs,
                "pages_with_embedded_visuals": pages_with_visuals,
                "available_pages": [p.page_number for p in parsed.pages],
            }
        if custom:
            payload["custom_instructions"] = custom
        context = json.dumps(payload, ensure_ascii=False)
        out = _structured("slide_generation.md", context, SlideGenerationOutput, temperature=0.3)
        slides = _slides_from_output(out, parsed)
        deck = TrainingDeck(title=plan.title, audience=plan.audience, slides=slides)
        deck = _attach_images(deck, parsed)
        deck = _resolve_missing_images(deck, parsed)
        # Generate knowledge checks from the most testable learning points.
        deck.slides.extend(generate_quiz_slides(testable, plan, outputs))
        _fill_speaker_notes(deck, outputs)
        return deck
    except ModelAuthError:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.warning("generate_slides LLM failed (%s); using mock.", exc)
        return _mock_slides(plan, analysis, parsed, outputs)


def _valid_quiz(quiz: QuizQuestion | None) -> bool:
    """A quiz is usable only if it has a real question and >=2 non-placeholder options."""
    if quiz is None:
        return False
    if not quiz.question.strip() or quiz.question.strip().lower().startswith("slide "):
        return False
    opts = [o for o in quiz.options if o and o.strip()]
    if len(opts) < 2:
        return False
    if any(re.fullmatch(r"option [a-h]", o.strip(), re.I) for o in opts):
        return False
    return 0 <= quiz.correct_index < len(opts)


MAX_QUIZ_QUESTIONS = 5


def _deterministic_quiz_slides(rules: list[Fact]) -> list[SlideSpec]:
    """Fallback knowledge-checks built from business-rule facts (no LLM)."""
    slides: list[SlideSpec] = []
    distractors = [
        "This field is optional and may be left blank.",
        "The opposite value is required instead.",
        "The rule only applies to system administrators.",
    ]
    for rule in rules[:MAX_QUIZ_QUESTIONS]:
        correct = rule.statement.strip()
        if len(correct) < 12:
            continue
        slides.append(
            SlideSpec(
                slide_id=ids.slide_id(),
                layout="quiz",
                title="Knowledge Check",
                quiz=QuizQuestion(
                    question="Which of the following is correct according to the source?",
                    options=[correct[:160], *distractors],
                    correct_index=0,
                    source_pages=rule.source_pages,
                ),
                source_pages=rule.source_pages,
            )
        )
    return slides


def generate_quiz_slides(rules: list[Fact], plan: CoursePlan, outputs: list[str]) -> list[SlideSpec]:
    """Author knowledge-check slides from business-rule facts in a dedicated, reliable step."""
    if "quiz" not in outputs or not rules:
        return []
    if settings.use_mock_model:
        return _deterministic_quiz_slides(rules)
    try:
        context = json.dumps(
            {
                "audience": plan.audience,
                "training_goal": plan.training_goal,
                "learning_points": _facts_as_list(rules[:12]),
            },
            ensure_ascii=False,
        )
        out = _structured("quiz_generation.md", context, QuizGenerationOutput, temperature=0.4)
        slides: list[SlideSpec] = []
        for q in out.questions:
            opts = [o.strip() for o in q.options if o and o.strip()]
            quiz = QuizQuestion(
                question=(q.question or "").strip(),
                options=opts[:6],
                correct_index=min(q.correct_index, max(len(opts[:6]) - 1, 0)),
                source_pages=q.source_pages or [],
            )
            if _valid_quiz(quiz):
                slides.append(
                    SlideSpec(
                        slide_id=ids.slide_id(),
                        layout="quiz",
                        title="Knowledge Check",
                        quiz=quiz,
                        source_pages=quiz.source_pages,
                    )
                )
            if len(slides) >= MAX_QUIZ_QUESTIONS:
                break
        return slides or _deterministic_quiz_slides(rules)
    except ModelAuthError:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.warning("quiz generation failed (%s); using deterministic quizzes.", exc)
        return _deterministic_quiz_slides(rules)


def plan_annotations(
    slide: SlideSpec,
    page: ParsedPage | None,
    image_path: str | None = None,
) -> list[Annotation]:
    if settings.use_mock_model:
        return _mock_annotations(slide)
    try:
        if page:
            page_text = page.markdown[:1500] if page.markdown else "\n".join(page.text)
        else:
            page_text = ""
        user = (
            f"Slide title: {slide.title}\n"
            f"Slide bullets: {slide.bullets}\n"
            f"Source page text:\n{page_text}\n\n"
            "Look at the screenshot and place numbered callouts on the most important "
            "regions (fields, buttons, values). Use normalized [x, y, width, height]."
        )
        imgs = (
            [image_path]
            if settings.vision_enabled and image_path and Path(image_path).exists()
            else None
        )
        out = _structured(
            "annotation_planning.md",
            user,
            AnnotationPlanOutput,
            model=settings.vision_model,
            image_paths=imgs,
        )
        return [Annotation(**a.model_dump()) for a in out.annotations][:4]
    except ModelAuthError:
        raise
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
        out = _structured("validation.md", context, ValidationOutput, temperature=0.0)
        issues = list(out.issues)
        for issue in issues:
            if issue.severity == "error":
                issue.severity = "warning"
        all_issues = result.issues + issues
        return ValidationResult(
            valid=not any(i.severity == "error" for i in all_issues),
            issues=all_issues,
        )
    except ModelAuthError:
        raise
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
        out = _structured("repair.md", context, RepairOutput)
        if out.slides:
            original_by_id = {s.slide_id: s for s in repaired.slides}
            slides: list[SlideSpec] = []
            for s in out.slides:
                slide = SlideSpec(**s.model_dump())
                prior = original_by_id.get(slide.slide_id)
                if prior is not None:
                    # The repair pass must not strip a slide's quiz or image.
                    if not _valid_quiz(slide.quiz) and _valid_quiz(prior.quiz):
                        slide.quiz = prior.quiz
                        slide.layout = "quiz"
                    if not slide.image_id and prior.image_id:
                        slide.image_id = prior.image_id
                    if not slide.annotations and prior.annotations:
                        slide.annotations = prior.annotations
                slides.append(slide)
            merged = TrainingDeck(title=repaired.title, audience=repaired.audience, slides=slides)
            return _structural_repair(merged)
        return repaired
    except ModelAuthError:
        raise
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
    kept: list[SlideSpec] = []
    for slide in deck.slides:
        # Drop unusable quiz slides outright rather than shipping placeholder questions.
        if slide.layout == "quiz" and not _valid_quiz(slide.quiz):
            continue
        # Drop empty content slides instead of inventing filler bullets.
        if slide.layout == "content" and not slide.bullets:
            continue
        if not slide.title.strip():
            if slide.layout == "quiz":
                slide.title = "Knowledge Check"
            elif slide.bullets:
                slide.title = slide.bullets[0][:60]
            else:
                slide.title = "Overview"
        if len(slide.bullets) > 8:
            slide.bullets = slide.bullets[:8]
        kept.append(slide)
    deck.slides = kept
    return deck


# --------------------------------------------------------------------------- #
# Real-mode data -> schema helpers
# --------------------------------------------------------------------------- #

ALLOWED_LAYOUTS = {"title", "section", "content", "visual", "screenshot", "quiz"}


def _clamp_layout(layout: str, has_image: bool) -> str:
    """Map any model-invented layout onto the supported set."""
    layout = (layout or "").strip().lower()
    if layout in ALLOWED_LAYOUTS:
        return layout
    return "visual" if has_image else "content"


def _slides_from_output(out: SlideGenerationOutput, parsed: ParsedDocument) -> list[SlideSpec]:
    valid_image_ids = {img.image_id for img in parsed.images}
    slides: list[SlideSpec] = []
    for s in out.slides:
        if (s.layout or "").strip().lower() == "quiz":
            continue
        image_id = s.image_id if (s.image_id and s.image_id in valid_image_ids) else None
        if s.image_id and not image_id:
            logger.warning("LLM returned unknown image_id=%r — ignoring", s.image_id)
        slides.append(
            SlideSpec(
                slide_id=ids.slide_id(),
                layout=_clamp_layout(s.layout, bool(image_id)),
                image_id=image_id,
                title=s.title or "",
                bullets=s.bullets or [],
                speaker_notes=s.speaker_notes or "",
                source_pages=s.source_pages or [],
            )
        )
    return slides


def _slides_from_data(data: dict, parsed: ParsedDocument) -> list[SlideSpec]:
    """Legacy dict path (mock/tests)."""
    raw_slides = data.get("slides", []) if isinstance(data, dict) else data
    slides: list[SlideSpec] = []
    for s in raw_slides:
        # Quizzes are generated in a dedicated step; drop any quiz shells the model emits.
        if (s.get("layout") or "").strip().lower() == "quiz":
            continue
        has_image = bool(s.get("image_id"))
        slides.append(
            SlideSpec(
                slide_id=ids.slide_id(),
                layout=_clamp_layout(s.get("layout", "content"), has_image),
                title=s.get("title", ""),
                bullets=s.get("bullets", []),
                speaker_notes=s.get("speaker_notes", ""),
                source_pages=s.get("source_pages", []),
            )
        )
    return slides


def _image_description_for_repair(img: DocumentImage, page: ParsedPage | None) -> str:
    if page is None:
        return f"Page {img.page_number}"
    prefix = page.title or f"Page {img.page_number}"
    if page.markdown:
        body = page.markdown.strip()[:200]
    elif page.text:
        body = " ".join(page.text[:3])[:200]
    else:
        return prefix
    return f"{prefix}: {body}" if body else prefix


def _llm_select_image(slide: SlideSpec, catalog: list[dict]) -> str | None:
    context = json.dumps(
        {
            "slide_title": slide.title,
            "slide_bullets": slide.bullets,
            "slide_layout": slide.layout,
            "image_catalog": catalog,
        },
        ensure_ascii=False,
    )
    try:
        out = _structured("image_selection.md", context, ImageSelectionOutput, temperature=0.0)
        return out.image_id or None
    except Exception as exc:  # noqa: BLE001
        logger.warning("image repair LLM failed for slide %r: %s", slide.slide_id, exc)
        return None


def _resolve_missing_images(deck: TrainingDeck, parsed: ParsedDocument) -> TrainingDeck:
    """Tier-3 repair: semantic LLM re-selection for visual/screenshot slides still missing image_id.

    Runs after _attach_images (tier-2 page-matching). Only fires for slides that are
    truly stuck. If the LLM still fails or returns an invalid id, the slide is demoted
    to 'content' layout so no broken placeholder appears in the PPTX.
    """
    stuck = [s for s in deck.slides if s.layout in ("visual", "screenshot") and not s.image_id]
    if not stuck or settings.use_mock_model:
        return deck

    valid_ids = {img.image_id for img in parsed.images}
    pages_by_num = {p.page_number: p for p in parsed.pages}
    catalog = [
        {
            "image_id": img.image_id,
            "page": img.page_number,
            "kind": img.kind,
            "description": _image_description_for_repair(img, pages_by_num.get(img.page_number)),
        }
        for img in parsed.images
    ]

    for slide in stuck:
        selected = _llm_select_image(slide, catalog)
        if selected and selected in valid_ids:
            slide.image_id = selected
            logger.info("image repair: assigned %r to slide %r", selected, slide.slide_id)
        else:
            slide.layout = "content"
            if selected:
                logger.warning(
                    "image repair returned invalid id=%r — demoting slide %r to content",
                    selected, slide.slide_id,
                )

    return deck


def _attach_images(deck: TrainingDeck, parsed: ParsedDocument) -> TrainingDeck:
    """Attach images to slides marked 'visual' or 'screenshot' by the LLM.

    Preference order per source page:
    - 'visual' slides get embedded images first (chart/diagram extracted by OCR),
      then page renders as fallback.
    - 'screenshot' slides get page renders first (full-page view), then embedded.
    """
    img_by_id = {im.image_id: im for im in parsed.images}

    # Build per-page lookups: best embedded image and best page render
    embedded_by_page: dict[int, str] = {}
    render_by_page: dict[int, str] = {}
    for img in parsed.images:
        if img.kind == "embedded" and img.page_number not in embedded_by_page:
            embedded_by_page[img.page_number] = img.image_id
        elif img.kind == "page_render" and img.page_number not in render_by_page:
            render_by_page[img.page_number] = img.image_id

    for slide in deck.slides:
        if slide.image_id or slide.layout not in ("visual", "screenshot"):
            continue
        prefer_embedded = slide.layout == "visual"
        for pg in slide.source_pages:
            if prefer_embedded:
                img_id = embedded_by_page.get(pg) or render_by_page.get(pg)
            else:
                img_id = render_by_page.get(pg) or embedded_by_page.get(pg)
            if img_id:
                slide.image_id = img_id
                break
    return deck


def _fill_speaker_notes(deck: TrainingDeck, outputs: list[str]) -> None:
    """Ensure content/screenshot slides have instructor notes when notes were requested."""
    if "speaker_notes" not in outputs:
        return
    for slide in deck.slides:
        if slide.layout not in ("content", "screenshot") or slide.speaker_notes.strip():
            continue
        if slide.bullets:
            slide.speaker_notes = (
                f"Walk learners through: {slide.bullets[0]} "
                "Give a concrete example and check for understanding."
            )


# --------------------------------------------------------------------------- #
# Mock generators (deterministic, source-derived)
# --------------------------------------------------------------------------- #

def group_short(module_title: str) -> str:
    """Strip a leading 'Module N: ' prefix for use in content slide titles."""
    return re.sub(r"^Module\s*\d+:\s*", "", module_title).strip() or module_title


def _classify(line: str) -> str:
    low = line.lower()
    if any(k in low for k in ("must", "should", "required", "mandatory", "validate", "validation", "rule", "cannot", "not allowed")):
        return "business_rule"
    if any(k in low for k in ("step", "select", "click", "enter", "configure", "navigate", "choose", "create", "input")):
        return "process_step"
    if any(k in low for k in ("role", "responsible", "owner", "approver", "team")):
        return "role"
    if any(k in low for k in ("change", "new", "updated", "enhanced", "replaced", "introduce")):
        return "system_change"
    return "concept"


def _mock_analyze(parsed: ParsedDocument) -> SourceAnalysis:
    facts: list[Fact] = []
    topics: list[str] = []
    seen_statements: set[str] = set()

    for page in parsed.pages:
        if page.title and is_meaningful_topic(page.title):
            topics.append(page.title)
        # consider title + first few body lines + author speaker notes as candidate facts
        candidates = ([page.title] if page.title else []) + page.text[:6] + page.speaker_notes[:6]
        for line in candidates:
            line = line.strip()
            if len(line) < 12 or is_boilerplate(line):
                continue
            key = line.lower()[:120]
            if key in seen_statements:
                continue
            seen_statements.add(key)
            facts.append(
                Fact(
                    fact_id=ids.fact_id(),
                    kind=_classify(line),
                    statement=line[:220],
                    source_pages=[page.page_number],
                )
            )

    topics = list(dict.fromkeys(topics))
    summary = (
        f"Source contains {parsed.page_count} pages. Key topics: "
        + ", ".join(topics[:6])
    ) if topics else f"Source contains {parsed.page_count} pages of largely visual/screenshot content."
    return SourceAnalysis(summary=summary, topics=topics[:12], facts=facts[:80])


def _mock_plan(analysis: SourceAnalysis, audience: str, goal: str) -> CoursePlan:
    topics = [t for t in analysis.topics if is_meaningful_topic(t)] or ["Overview"]
    modules: list[Module] = []
    # group topics into modules of up to 3 topics
    for i in range(0, len(topics), 3):
        group = topics[i : i + 3]
        related_pages = sorted(
            {
                p
                for f in analysis.facts
                if any(t.lower() in f.statement.lower() for t in group)
                for p in f.source_pages
            }
        )[:8]
        objectives = [f"Understand {t}" for t in group if is_meaningful_topic(t)]
        modules.append(
            Module(
                module_id=ids.module_id(),
                title=f"Module {len(modules) + 1}: {group[0]}",
                learning_objectives=objectives or [f"Review the material in {group[0]}"],
                topics=group,
                estimated_minutes=10,
                source_pages=related_pages,
            )
        )
    return CoursePlan(
        title=(goal[:70] if goal else "Training Course"),
        audience=audience,
        training_goal=goal,
        modules=modules[:8] or [
            Module(module_id=ids.module_id(), title="Module 1: Overview",
                   learning_objectives=["Review the source material"], topics=["Overview"])
        ],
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
        # content slide from facts (deduped, on the module's pages)
        module_pages = set(module.source_pages)
        module_facts = [
            f
            for f in analysis.facts
            if (module_pages and module_pages.intersection(f.source_pages))
            or any(t.lower() in f.statement.lower() for t in module.topics)
        ]
        bullets: list[str] = []
        seen: set[str] = set()
        for f in module_facts:
            key = f.statement.lower()[:80]
            if key in seen:
                continue
            seen.add(key)
            bullets.append(f.statement)
            if len(bullets) >= 6:
                break
        if bullets:
            slides.append(
                SlideSpec(
                    slide_id=ids.slide_id(),
                    layout="content",
                    title=f"{group_short(module.title)}: Key Points",
                    bullets=bullets,
                    speaker_notes="Explain each point with an example from the source."
                    if "speaker_notes" in outputs
                    else "",
                    source_pages=sorted({p for f in module_facts for p in f.source_pages})[:8],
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

    # quiz slides (deterministic, from business-rule facts)
    if "quiz" in outputs:
        rules = [f for f in analysis.facts if f.kind == "business_rule"]
        slides.extend(_deterministic_quiz_slides(rules))

    deck = TrainingDeck(title=plan.title, audience=plan.audience, slides=slides)
    deck = _attach_images(deck, parsed)
    _fill_speaker_notes(deck, outputs)
    return deck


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
