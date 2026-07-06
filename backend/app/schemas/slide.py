"""Slide specification schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field

from .annotation import Annotation


class QuizQuestion(BaseModel):
    question: str
    options: list[str] = Field(default_factory=list)
    correct_index: int = 0
    source_pages: list[int] = Field(default_factory=list)


class SlideSpec(BaseModel):
    slide_id: str = ""
    layout: str = "content"  # title | content | screenshot | quiz | section
    title: str = ""
    bullets: list[str] = Field(default_factory=list)
    speaker_notes: str = ""
    image_id: str | None = None
    annotations: list[Annotation] = Field(default_factory=list)
    quiz: QuizQuestion | None = None
    source_pages: list[int] = Field(default_factory=list)


class TrainingDeck(BaseModel):
    title: str = "Training Deck"
    audience: str = ""
    slides: list[SlideSpec] = Field(default_factory=list)
