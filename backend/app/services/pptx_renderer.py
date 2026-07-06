"""Render a TrainingDeck into an editable PPTX using python-pptx."""

from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

from ..schemas.slide import SlideSpec, TrainingDeck
from ..utils.logging import get_logger

logger = get_logger(__name__)

ACCENT = RGBColor(0xE3, 0x18, 0x37)
DARK = RGBColor(0x22, 0x22, 0x22)
GREY = RGBColor(0x55, 0x55, 0x55)

SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)


def render_deck(deck: TrainingDeck, out_path: Path, image_lookup: dict[str, str]) -> Path:
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H
    blank = prs.slide_layouts[6]

    for spec in deck.slides:
        slide = prs.slides.add_slide(blank)
        if spec.layout == "title":
            _render_title(slide, spec, deck)
        elif spec.layout == "section":
            _render_section(slide, spec)
        elif spec.layout == "screenshot":
            _render_screenshot(slide, spec, image_lookup)
        elif spec.layout == "quiz":
            _render_quiz(slide, spec)
        else:
            _render_content(slide, spec)
        _add_notes(slide, spec)
        _add_source_footer(slide, spec)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(out_path)
    logger.info("Rendered PPTX -> %s (%d slides)", out_path.name, len(deck.slides))
    return out_path


def _add_title_bar(slide, text: str) -> None:
    box = slide.shapes.add_textbox(Inches(0.6), Inches(0.4), Inches(12.1), Inches(1.0))
    tf = box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    run = p.add_run()
    run.text = text or "Slide"
    run.font.size = Pt(32)
    run.font.bold = True
    run.font.color.rgb = DARK
    # accent underline
    line = slide.shapes.add_shape(1, Inches(0.6), Inches(1.35), Inches(2.5), Pt(4))
    line.fill.solid()
    line.fill.fore_color.rgb = ACCENT
    line.line.fill.background()


def _add_bullets(slide, bullets: list[str], top: float = 1.8, width: float = 12.1) -> None:
    box = slide.shapes.add_textbox(Inches(0.7), Inches(top), Inches(width), Inches(5.0))
    tf = box.text_frame
    tf.word_wrap = True
    for i, b in enumerate(bullets):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        run = p.add_run()
        run.text = f"\u2022  {b}"
        run.font.size = Pt(20)
        run.font.color.rgb = DARK
        p.space_after = Pt(10)


def _render_title(slide, spec: SlideSpec, deck: TrainingDeck) -> None:
    bar = slide.shapes.add_shape(1, 0, Inches(2.6), SLIDE_W, Inches(0.12))
    bar.fill.solid()
    bar.fill.fore_color.rgb = ACCENT
    bar.line.fill.background()

    box = slide.shapes.add_textbox(Inches(0.8), Inches(2.9), Inches(11.7), Inches(2.0))
    tf = box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    r = p.add_run()
    r.text = spec.title or deck.title
    r.font.size = Pt(40)
    r.font.bold = True
    r.font.color.rgb = DARK
    for b in spec.bullets:
        sp = tf.add_paragraph()
        sr = sp.add_run()
        sr.text = b
        sr.font.size = Pt(18)
        sr.font.color.rgb = GREY


def _render_section(slide, spec: SlideSpec) -> None:
    bg = slide.shapes.add_shape(1, 0, 0, SLIDE_W, SLIDE_H)
    bg.fill.solid()
    bg.fill.fore_color.rgb = DARK
    bg.line.fill.background()

    box = slide.shapes.add_textbox(Inches(0.8), Inches(2.6), Inches(11.7), Inches(2.5))
    tf = box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    r = p.add_run()
    r.text = spec.title
    r.font.size = Pt(36)
    r.font.bold = True
    r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    for b in spec.bullets:
        sp = tf.add_paragraph()
        sr = sp.add_run()
        sr.text = f"\u2022  {b}"
        sr.font.size = Pt(18)
        sr.font.color.rgb = RGBColor(0xDD, 0xDD, 0xDD)


def _render_content(slide, spec: SlideSpec) -> None:
    _add_title_bar(slide, spec.title)
    _add_bullets(slide, spec.bullets or ["(no content)"])


def _render_screenshot(slide, spec: SlideSpec, image_lookup: dict[str, str]) -> None:
    _add_title_bar(slide, spec.title)
    img_path = image_lookup.get(spec.image_id or "")
    if img_path and Path(img_path).exists():
        try:
            slide.shapes.add_picture(
                img_path, Inches(6.7), Inches(1.8), width=Inches(6.0)
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not place image %s: %s", img_path, exc)
    _add_bullets(slide, spec.bullets or ["See the highlighted areas."], top=1.9, width=6.0)


def _render_quiz(slide, spec: SlideSpec) -> None:
    _add_title_bar(slide, spec.title or "Knowledge Check")
    quiz = spec.quiz
    if not quiz:
        _add_bullets(slide, ["(quiz missing)"])
        return
    box = slide.shapes.add_textbox(Inches(0.7), Inches(1.9), Inches(12.1), Inches(5.0))
    tf = box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    r = p.add_run()
    r.text = quiz.question
    r.font.size = Pt(22)
    r.font.bold = True
    r.font.color.rgb = DARK
    letters = "ABCDEFGH"
    for i, opt in enumerate(quiz.options):
        sp = tf.add_paragraph()
        sr = sp.add_run()
        sr.text = f"{letters[i]}.  {opt}"
        sr.font.size = Pt(18)
        sr.font.color.rgb = DARK
        sp.space_before = Pt(8)


def _add_notes(slide, spec: SlideSpec) -> None:
    notes_parts = []
    if spec.speaker_notes:
        notes_parts.append(spec.speaker_notes)
    if spec.layout == "quiz" and spec.quiz:
        letters = "ABCDEFGH"
        idx = spec.quiz.correct_index
        if 0 <= idx < len(spec.quiz.options):
            notes_parts.append(f"Correct answer: {letters[idx]}. {spec.quiz.options[idx]}")
    if notes_parts:
        slide.notes_slide.notes_text_frame.text = "\n\n".join(notes_parts)


def _add_source_footer(slide, spec: SlideSpec) -> None:
    if not spec.source_pages:
        return
    box = slide.shapes.add_textbox(Inches(0.6), Inches(7.0), Inches(6.0), Inches(0.4))
    p = box.text_frame.paragraphs[0]
    p.alignment = PP_ALIGN.LEFT
    r = p.add_run()
    r.text = "Source: pages " + ", ".join(str(s) for s in spec.source_pages)
    r.font.size = Pt(10)
    r.font.italic = True
    r.font.color.rgb = GREY
