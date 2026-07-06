"""Filesystem storage for uploads, parsed docs, images and generated assets.

This is intentionally a thin local-disk implementation for the POC. In production
the same interface would be backed by object storage (S3/Azure Blob) + a database.
"""

from __future__ import annotations

from pathlib import Path

from ..config import get_settings
from ..schemas.document import DocumentMeta, ParsedDocument
from ..utils.file_utils import read_json, write_json

settings = get_settings()


# ---- uploads ----

def save_upload(document_id: str, filename: str, data: bytes) -> Path:
    dest_dir = settings.uploads_dir / document_id
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / filename
    dest.write_bytes(data)
    return dest


# ---- document metadata ----

def _meta_path(document_id: str) -> Path:
    return settings.processed_dir / document_id / "meta.json"


def save_document_meta(meta: DocumentMeta) -> None:
    write_json(_meta_path(meta.document_id), meta.model_dump())


def load_document_meta(document_id: str) -> DocumentMeta | None:
    path = _meta_path(document_id)
    if not path.exists():
        return None
    return DocumentMeta(**read_json(path))


# ---- parsed document ----

def _parsed_path(document_id: str) -> Path:
    return settings.processed_dir / document_id / "parsed.json"


def save_parsed_document(parsed: ParsedDocument) -> None:
    write_json(_parsed_path(parsed.document_id), parsed.model_dump())


def load_parsed_document(document_id: str) -> ParsedDocument | None:
    path = _parsed_path(document_id)
    if not path.exists():
        return None
    return ParsedDocument(**read_json(path))


# ---- images ----

def image_dir(document_id: str) -> Path:
    d = settings.processed_dir / document_id / "images"
    d.mkdir(parents=True, exist_ok=True)
    return d


def image_path(document_id: str, image_id: str, ext: str = "png") -> Path:
    return image_dir(document_id) / f"{image_id}.{ext}"


# ---- generated output ----

def generated_dir(job_id: str) -> Path:
    d = settings.generated_dir / job_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def output_pptx_path(job_id: str, name: str = "training_deck.pptx") -> Path:
    return generated_dir(job_id) / name
