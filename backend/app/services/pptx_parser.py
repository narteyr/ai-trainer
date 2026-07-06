"""PPTX parsing via python-pptx: extract slide text, notes and embedded images."""

from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.util import Emu

from ..schemas.document import DocumentImage, ParsedDocument, ParsedPage
from ..utils import ids
from ..utils.logging import get_logger
from . import storage_service

logger = get_logger(__name__)


def _shape_text(shape) -> list[str]:
    out: list[str] = []
    if shape.has_text_frame:
        for para in shape.text_frame.paragraphs:
            txt = "".join(run.text for run in para.runs).strip()
            if txt:
                out.append(txt)
    return out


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

    pages: list[ParsedPage] = []
    images: list[DocumentImage] = []

    for idx in range(start - 1, end):
        slide = slides[idx]
        page_number = idx + 1
        title = ""
        body: list[str] = []
        image_ids: list[str] = []

        for shape in slide.shapes:
            # title
            if shape == slide.shapes.title and shape.has_text_frame:
                title = shape.text_frame.text.strip()
                continue
            # text
            for line in _shape_text(shape):
                body.append(line)
            # embedded picture
            if shape.shape_type == 13:  # PICTURE
                try:
                    image = shape.image
                    img_id = ids.image_id()
                    ext = image.ext or "png"
                    out_path = storage_service.image_path(document_id, img_id, ext)
                    out_path.write_bytes(image.blob)
                    images.append(
                        DocumentImage(
                            image_id=img_id,
                            page_number=page_number,
                            path=str(out_path),
                            width=int(Emu(shape.width).inches * 96) if shape.width else 0,
                            height=int(Emu(shape.height).inches * 96) if shape.height else 0,
                            kind="embedded",
                        )
                    )
                    image_ids.append(img_id)
                except Exception as exc:  # noqa: BLE001
                    logger.warning("Failed to extract image on slide %d: %s", page_number, exc)

        notes: list[str] = []
        if slide.has_notes_slide:
            notes_text = slide.notes_slide.notes_text_frame.text or ""
            notes = [n.strip() for n in notes_text.splitlines() if n.strip()]

        pages.append(
            ParsedPage(
                page_number=page_number,
                title=title,
                text=body,
                speaker_notes=notes,
                image_ids=image_ids,
            )
        )

    logger.info("Parsed PPTX %s: %d slides (range %d-%d)", document_id, len(pages), start, end)
    return ParsedDocument(
        document_id=document_id,
        doc_type="pptx",
        page_count=total,
        pages=pages,
        images=images,
    )
