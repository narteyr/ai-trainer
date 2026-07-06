"""Screenshot annotation schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class Annotation(BaseModel):
    """A callout placed on a screenshot. Coordinates are normalized (0..1)."""

    type: str = "numbered_callout"  # numbered_callout | box | arrow
    label: str = "1"
    text: str = ""
    # target_region = [x, y, w, h] in normalized image coordinates
    target_region: list[float] = Field(default_factory=lambda: [0.1, 0.1, 0.2, 0.1])


class AnnotatedImage(BaseModel):
    source_image_id: str
    annotated_path: str = ""
    annotations: list[Annotation] = Field(default_factory=list)
