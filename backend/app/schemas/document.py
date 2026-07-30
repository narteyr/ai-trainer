"""Document and parsed-source schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class DocumentImage(BaseModel):
    image_id: str
    page_number: int
    path: str
    width: int = 0
    height: int = 0
    kind: str = "page_render"  # page_render | embedded | screenshot


class ParsedPage(BaseModel):
    """A normalized representation of a single page (PDF) or slide (PPTX)."""

    page_number: int
    title: str = ""
    text: list[str] = Field(default_factory=list)
    markdown: str = ""  # Rich structured content from OCR (headings, tables, lists)
    speaker_notes: list[str] = Field(default_factory=list)
    image_ids: list[str] = Field(default_factory=list)


class DocumentMeta(BaseModel):
    document_id: str
    filename: str
    content_type: str = ""
    doc_type: str = "unknown"  # pdf | pptx
    content_hash: str = ""
    page_count: int = 0
    status: str = "uploaded"  # uploaded | parsed | error
    stored_path: str = ""
    # Speaker notes captured from a PPTX before it was normalized to PDF, keyed by
    # 1-based slide/page number. Merged back into parsed pages so author-provided
    # context survives the PPTX→PDF conversion. Empty for native PDF uploads.
    speaker_notes_by_page: dict[int, list[str]] = Field(default_factory=dict)


class ParsedDocument(BaseModel):
    document_id: str
    doc_type: str
    page_count: int
    pages: list[ParsedPage] = Field(default_factory=list)
    images: list[DocumentImage] = Field(default_factory=list)
