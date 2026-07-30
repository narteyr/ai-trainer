"""PPTX parsing: extract slide text, notes, and all embedded images."""

from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.util import Emu

from ..schemas.document import DocumentImage, ParsedDocument, ParsedPage
from ..utils import ids
from ..utils.logging import get_logger
from ..utils.text import clean_lines
from . import office_converter, storage_service

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Shape traversal helpers
# ---------------------------------------------------------------------------

def _shape_text(shape) -> list[str]:
    out: list[str] = []
    if shape.has_text_frame:
        for para in shape.text_frame.paragraphs:
            txt = "".join(run.text for run in para.runs).strip()
            if txt:
                out.append(txt)
    return out


def _extract_images_from_shape(
    shape,
    document_id: str,
    page_number: int,
    images: list[DocumentImage],
    image_ids: list[str],
) -> None:
    """Recursively extract images from any shape type, including groups."""
    shape_type = getattr(shape, "shape_type", None)

    # Grouped shapes: recurse into each member
    if shape_type == MSO_SHAPE_TYPE.GROUP:
        for child in shape.shapes:
            _extract_images_from_shape(child, document_id, page_number, images, image_ids)
        return

    # Classic embedded picture (PICTURE placeholder or inline image)
    if shape_type == MSO_SHAPE_TYPE.PICTURE or shape.shape_type == 13:
        try:
            image = shape.image
            img_id = ids.image_id()
            ext = image.ext or "png"
            out_path = storage_service.image_path(document_id, img_id, ext)
            out_path.write_bytes(image.blob)
            w = int(Emu(shape.width).inches * 96) if shape.width else 0
            h = int(Emu(shape.height).inches * 96) if shape.height else 0
            images.append(DocumentImage(
                image_id=img_id,
                page_number=page_number,
                path=str(out_path),
                width=w,
                height=h,
                kind="embedded",
            ))
            image_ids.append(img_id)
            return
        except Exception as exc:
            logger.warning("Failed to extract PICTURE on slide %d: %s", page_number, exc)

    # Shapes with image fill (background image fills, decorative shapes)
    try:
        fill = shape.fill
        if fill and fill.type is not None:
            if hasattr(fill, "_fill") and hasattr(fill._fill, "blipFill"):
                blip_fill = fill._fill.blipFill
                if blip_fill is not None:
                    rId = blip_fill.blip.rId if hasattr(blip_fill, "blip") else None
                    if rId and hasattr(shape.part, "related_parts"):
                        part = shape.part.related_parts.get(rId)
                        if part is not None:
                            img_id = ids.image_id()
                            ext = part.partname.split(".")[-1] or "png"
                            out_path = storage_service.image_path(document_id, img_id, ext)
                            out_path.write_bytes(part.blob)
                            images.append(DocumentImage(
                                image_id=img_id,
                                page_number=page_number,
                                path=str(out_path),
                                kind="fill",
                            ))
                            image_ids.append(img_id)
    except Exception:  # noqa: BLE001
        pass  # fill image extraction is best-effort


def _extract_table_text(shape) -> list[str]:
    """Extract text from table cells preserving row structure."""
    lines: list[str] = []
    if not shape.has_table:
        return lines
    for row in shape.table.rows:
        cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
        if cells:
            lines.append(" | ".join(cells))
    return lines


# ---------------------------------------------------------------------------
# LibreOffice slide rendering (optional — enables full visual capture)
# ---------------------------------------------------------------------------

def _try_libreoffice_render(pptx_path: Path, output_dir: Path) -> list[Path]:
    """Render every slide to a PNG via LibreOffice → PDF → PyMuPDF.

    Direct `--convert-to png` only exports the first slide in most LibreOffice
    builds, so we convert to PDF and rasterize each page instead. Returns []
    when LibreOffice is unavailable or conversion fails.
    """
    pdf_path = office_converter.convert_pptx_to_pdf(pptx_path, output_dir)
    if pdf_path is None:
        return []
    try:
        import fitz  # PyMuPDF, already required by the PDF parser

        renders: list[Path] = []
        with fitz.open(pdf_path) as doc:
            for i, page in enumerate(doc):
                pix = page.get_pixmap(dpi=144)
                out = output_dir / f"{pptx_path.stem}_slide_{i + 1:03d}.png"
                pix.save(str(out))
                renders.append(out)
        pdf_path.unlink(missing_ok=True)
        return renders
    except Exception as exc:  # noqa: BLE001
        logger.warning("LibreOffice render rasterization failed: %s", exc)
        return []


# ---------------------------------------------------------------------------
# Speaker notes extraction (used to preserve notes across PPTX→PDF conversion)
# ---------------------------------------------------------------------------

def extract_speaker_notes(pptx_path: Path) -> dict[int, list[str]]:
    """Map 1-based slide number -> cleaned speaker-note lines for a PPTX.

    Slide numbers align 1:1 with the PDF page numbers produced when the deck is
    converted to PDF, so the uploader can carry notes forward into the PDF path.
    """
    prs = Presentation(str(pptx_path))
    notes_by_page: dict[int, list[str]] = {}
    for idx, slide in enumerate(prs.slides):
        if not slide.has_notes_slide:
            continue
        notes_text = slide.notes_slide.notes_text_frame.text or ""
        lines = [n.strip() for n in notes_text.splitlines() if n.strip()]
        cleaned = clean_lines(lines)
        if cleaned:
            notes_by_page[idx + 1] = cleaned
    return notes_by_page


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def parse_pptx(
    document_id: str,
    pptx_path: Path,
    page_range: tuple[int, int] | None = None,
) -> ParsedDocument:
    prs = Presentation(str(pptx_path))
    slides = list(prs.slides)
    total = len(slides)

    start = 1
    end = total
    if page_range:
        start = max(1, page_range[0])
        end = min(total, page_range[1])

    # Attempt LibreOffice rendering for full visual captures (SmartArt, diagrams, etc.)
    render_dir = storage_service.image_dir(document_id)
    slide_renders = _try_libreoffice_render(pptx_path, render_dir)
    render_by_index: dict[int, Path] = {}
    if slide_renders:
        logger.info("LibreOffice rendered %d slide images for %s", len(slide_renders), document_id)
        for i, path in enumerate(slide_renders):
            render_by_index[i] = path  # 0-based
    else:
        logger.debug("LibreOffice not available; skipping full-slide renders for %s", document_id)

    pages: list[ParsedPage] = []
    images: list[DocumentImage] = []

    for idx in range(start - 1, end):
        slide = slides[idx]
        page_number = idx + 1
        title = ""
        body: list[str] = []
        image_ids: list[str] = []

        for shape in slide.shapes:
            # Title shape
            if shape == slide.shapes.title and shape.has_text_frame:
                title = shape.text_frame.text.strip()
                continue

            # Table — extract cell text
            if shape.has_table:
                body.extend(_extract_table_text(shape))
                continue

            # Regular text shapes
            body.extend(_shape_text(shape))

            # Image extraction (handles groups, fills, and embedded pictures)
            _extract_images_from_shape(shape, document_id, page_number, images, image_ids)

        # If LibreOffice rendered this slide, add its full-slide PNG as the first image
        # so the LLM gets a complete visual of the slide (captures SmartArt, diagrams, etc.)
        if idx in render_by_index:
            render_path = render_by_index[idx]
            render_id = ids.image_id()
            dest = storage_service.image_path(document_id, render_id, "png")
            dest.write_bytes(render_path.read_bytes())
            images.append(DocumentImage(
                image_id=render_id,
                page_number=page_number,
                path=str(dest),
                kind="slide_render",
            ))
            # Prepend so it's the primary visual reference
            image_ids = [render_id] + image_ids

        notes: list[str] = []
        if slide.has_notes_slide:
            notes_text = slide.notes_slide.notes_text_frame.text or ""
            notes = [n.strip() for n in notes_text.splitlines() if n.strip()]

        pages.append(
            ParsedPage(
                page_number=page_number,
                title=title,
                text=clean_lines(body),
                markdown="",
                speaker_notes=clean_lines(notes),
                image_ids=image_ids,
            )
        )

    logger.info(
        "Parsed PPTX %s: %d slides, %d images (range %d-%d)",
        document_id, len(pages), len(images), start, end,
    )
    return ParsedDocument(
        document_id=document_id,
        doc_type="pptx",
        page_count=total,
        pages=pages,
        images=images,
    )
