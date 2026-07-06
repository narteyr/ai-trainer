"""Render a TrainingDeck into a professional PPTX using python-pptx."""

from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Emu, Inches, Pt

from ..schemas.slide import SlideSpec, TrainingDeck
from ..utils.logging import get_logger

logger = get_logger(__name__)

# ── Slide dimensions (16:9 widescreen) ────────────────────────────────────────
SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)

# ── Design tokens ──────────────────────────────────────────────────────────────
C_NAVY      = RGBColor(0x0F, 0x23, 0x4E)   # deep navy — titles, dark bg
C_BLUE      = RGBColor(0x15, 0x5E, 0xBF)   # primary accent
C_BLUE_LT   = RGBColor(0x36, 0x90, 0xF0)   # lighter accent / hover
C_WHITE     = RGBColor(0xFF, 0xFF, 0xFF)
C_OFFWHITE  = RGBColor(0xF4, 0xF7, 0xFF)   # slide background tint
C_DARK      = RGBColor(0x1C, 0x1C, 0x2E)   # body text
C_MUTED     = RGBColor(0x5C, 0x6B, 0x8A)   # secondary/footer text
C_ACCENT2   = RGBColor(0xF5, 0x9E, 0x0B)   # warm amber — section dividers

# Geometry helpers
def _px(inches: float) -> Emu:
    return Emu(int(inches * 914400))


def _rect(slide, x, y, w, h, color: RGBColor, *, alpha: int | None = None):
    """Add a filled rectangle with no border."""
    shape = slide.shapes.add_shape(1, _px(x), _px(y), _px(w), _px(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    shape.line.fill.background()
    return shape


# ── Public entry point ─────────────────────────────────────────────────────────
def render_deck(deck: TrainingDeck, out_path: Path, image_lookup: dict[str, str]) -> Path:
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H
    blank = prs.slide_layouts[6]

    for spec in deck.slides:
        slide = prs.slides.add_slide(blank)
        _render_bg(slide)                       # subtle off-white background
        if spec.layout == "title":
            _render_title(slide, spec, deck)
        elif spec.layout == "section":
            _render_section(slide, spec)
        elif spec.layout in ("visual", "screenshot"):
            _render_visual(slide, spec, image_lookup)
        elif spec.layout == "quiz":
            _render_quiz(slide, spec)
        else:
            _render_content(slide, spec)
        _add_notes(slide, spec)
        _add_footer(slide, spec)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(out_path)
    logger.info("Rendered PPTX -> %s (%d slides)", out_path.name, len(deck.slides))
    return out_path


# ── Background ─────────────────────────────────────────────────────────────────
def _render_bg(slide) -> None:
    """Subtle off-white background — makes white elements pop cleanly."""
    bg = slide.shapes.add_shape(1, 0, 0, SLIDE_W, SLIDE_H)
    bg.fill.solid()
    bg.fill.fore_color.rgb = C_OFFWHITE
    bg.line.fill.background()


# ── Typography helpers ─────────────────────────────────────────────────────────
def _textbox(slide, x, y, w, h) :
    box = slide.shapes.add_textbox(_px(x), _px(y), _px(w), _px(h))
    box.text_frame.word_wrap = True
    return box


def _set_run(para, text: str, size: int, bold=False, color: RGBColor = C_DARK, italic=False):
    run = para.add_run()
    run.text = text
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    return run


def _heading(slide, text: str, x=0.55, y=0.35, w=12.3, size=30, color=C_NAVY):
    box = _textbox(slide, x, y, w, 1.0)
    para = box.text_frame.paragraphs[0]
    _set_run(para, text or "Slide", size, bold=True, color=color)


def _accent_bar(slide, x=0.55, y=1.3, w=1.8, h=0.055, color=C_BLUE):
    """Thin colored rule under the heading."""
    _rect(slide, x, y, w, h, color)


def _bullets(slide, items: list[str], x=0.7, y=1.65, w=11.8, size=20, color=C_DARK, line_height_pt=8):
    if not items:
        return
    box = _textbox(slide, x, y, w, SLIDE_H.inches - y - 0.55)
    tf = box.text_frame
    tf.word_wrap = True
    for i, text in enumerate(items):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        _set_run(para, f"•  {text}", size, color=color)
        para.space_after = Pt(line_height_pt)


# ── Title slide ────────────────────────────────────────────────────────────────
def _render_title(slide, spec: SlideSpec, deck: TrainingDeck) -> None:
    # Full navy background
    bg = slide.shapes.add_shape(1, 0, 0, SLIDE_W, SLIDE_H)
    bg.fill.solid()
    bg.fill.fore_color.rgb = C_NAVY
    bg.line.fill.background()

    # Amber accent stripe at 35% height
    _rect(slide, 0, 2.55, SLIDE_W.inches, 0.08, C_ACCENT2)

    # Title
    box = _textbox(slide, 0.9, 2.75, 11.5, 2.2)
    tf = box.text_frame
    tf.word_wrap = True
    para = tf.paragraphs[0]
    _set_run(para, spec.title or deck.title, 42, bold=True, color=C_WHITE)

    # Subtitle / bullets
    for b in (spec.bullets or [])[:2]:
        p = tf.add_paragraph()
        _set_run(p, b, 20, color=C_BLUE_LT)
        p.space_before = Pt(10)


# ── Section slide ──────────────────────────────────────────────────────────────
def _render_section(slide, spec: SlideSpec) -> None:
    # Left panel: navy bar
    _rect(slide, 0, 0, 4.6, SLIDE_H.inches, C_NAVY)
    # Amber line accent
    _rect(slide, 4.6, 0, 0.06, SLIDE_H.inches, C_ACCENT2)

    # Module label on navy side
    box = _textbox(slide, 0.4, 2.8, 3.8, 2.5)
    tf = box.text_frame
    tf.word_wrap = True
    para = tf.paragraphs[0]
    _set_run(para, spec.title, 30, bold=True, color=C_WHITE)

    # Objectives on right panel
    if spec.bullets:
        label = _textbox(slide, 5.2, 1.0, 7.7, 0.5)
        pl = label.text_frame.paragraphs[0]
        _set_run(pl, "IN THIS SECTION", 11, bold=True, color=C_BLUE)

        obj_box = _textbox(slide, 5.2, 1.6, 7.7, 5.5)
        tf2 = obj_box.text_frame
        tf2.word_wrap = True
        for i, obj in enumerate(spec.bullets[:5]):
            p = tf2.paragraphs[0] if i == 0 else tf2.add_paragraph()
            _set_run(p, f"{i+1}.  {obj}", 18, color=C_DARK)
            p.space_after = Pt(12)


# ── Content slide ──────────────────────────────────────────────────────────────
def _render_content(slide, spec: SlideSpec) -> None:
    # White card area
    _rect(slide, 0.4, 0.25, 12.5, 7.0, C_WHITE)
    # Left accent stripe
    _rect(slide, 0.4, 0.25, 0.07, 7.0, C_BLUE)

    _heading(slide, spec.title, x=0.7, y=0.42, w=12.0, size=28)
    _accent_bar(slide, x=0.7, y=1.25, w=2.0)
    _bullets(slide, spec.bullets or [], x=0.9, y=1.55, w=11.6, size=20, line_height_pt=10)


# ── Visual slide (content + supporting image) ──────────────────────────────────
def _render_visual(slide, spec: SlideSpec, image_lookup: dict[str, str]) -> None:
    img_path = image_lookup.get(spec.image_id or "")
    has_image = bool(img_path and Path(img_path).exists())

    if has_image:
        # Layout: title bar | left 45% bullets | right 55% image
        _rect(slide, 0.0, 0.0, 13.333, 1.35, C_NAVY)
        _heading(slide, spec.title, x=0.55, y=0.28, w=12.3, size=26, color=C_WHITE)

        # Image — right side, nearly full height
        try:
            slide.shapes.add_picture(img_path, _px(6.0), _px(1.45), width=_px(7.1), height=_px(5.8))
        except Exception as exc:
            logger.warning("Could not place image %s: %s", img_path, exc)
            has_image = False

        if has_image:
            # Left: short bullet points
            _bullets(slide, spec.bullets or [], x=0.5, y=1.55, w=5.3, size=18, line_height_pt=12)
            return

    # Fallback: no image → render as content
    _render_content(slide, spec)


# ── Quiz slide ─────────────────────────────────────────────────────────────────
def _render_quiz(slide, spec: SlideSpec) -> None:
    quiz = spec.quiz
    if not quiz:
        _render_content(slide, spec)
        return

    # Navy header band
    _rect(slide, 0.0, 0.0, 13.333, 1.5, C_NAVY)
    label_box = _textbox(slide, 0.6, 0.15, 4.0, 0.5)
    _set_run(label_box.text_frame.paragraphs[0], "KNOWLEDGE CHECK", 11, bold=True, color=C_ACCENT2)
    q_title = _textbox(slide, 0.6, 0.55, 12.0, 0.8)
    _set_run(q_title.text_frame.paragraphs[0], quiz.question, 22, bold=True, color=C_WHITE)

    # Options as card-style rows
    letters = "ABCD"
    option_colors = [C_OFFWHITE, C_OFFWHITE, C_OFFWHITE, C_OFFWHITE]
    y_start = 1.75
    gap = 1.22
    for i, opt in enumerate(quiz.options[:4]):
        y = y_start + i * gap
        _rect(slide, 0.55, y, 12.2, 1.08, option_colors[i])
        # Letter badge
        badge = slide.shapes.add_shape(1, _px(0.55), _px(y), _px(0.72), _px(1.08))
        badge.fill.solid()
        badge.fill.fore_color.rgb = C_BLUE
        badge.line.fill.background()
        lb = _textbox(slide, 0.56, y + 0.28, 0.7, 0.55)
        lp = lb.text_frame.paragraphs[0]
        lp.alignment = PP_ALIGN.CENTER
        _set_run(lp, letters[i], 20, bold=True, color=C_WHITE)
        # Option text
        ob = _textbox(slide, 1.4, y + 0.18, 11.0, 0.75)
        _set_run(ob.text_frame.paragraphs[0], opt, 18, color=C_DARK)


# ── Notes & footer ─────────────────────────────────────────────────────────────
def _add_notes(slide, spec: SlideSpec) -> None:
    parts = []
    if spec.speaker_notes:
        parts.append(spec.speaker_notes)
    if spec.layout == "quiz" and spec.quiz:
        letters = "ABCD"
        idx = spec.quiz.correct_index
        if 0 <= idx < len(spec.quiz.options):
            parts.append(f"ANSWER: {letters[idx]}. {spec.quiz.options[idx]}")
    if parts:
        slide.notes_slide.notes_text_frame.text = "\n\n".join(parts)


def _add_footer(slide, spec: SlideSpec) -> None:
    if not spec.source_pages:
        return
    box = _textbox(slide, 0.55, 7.12, 6.0, 0.32)
    para = box.text_frame.paragraphs[0]
    _set_run(para, "Source: p. " + ", ".join(str(s) for s in spec.source_pages),
             9, italic=True, color=C_MUTED)
