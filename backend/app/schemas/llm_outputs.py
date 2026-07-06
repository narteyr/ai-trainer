"""Pydantic response models for Instructor structured LLM outputs."""

from __future__ import annotations

from pydantic import BaseModel, Field

from .slide import QuizQuestion


class FactItem(BaseModel):
    kind: str = "concept"
    statement: str
    detail: str = ""
    source_pages: list[int] = Field(default_factory=list)


class PageAnalysisOutput(BaseModel):
    summary: str = ""
    topics: list[str] = Field(default_factory=list)
    facts: list[FactItem] = Field(default_factory=list)


class SynthesisOutput(BaseModel):
    summary: str = ""
    themes: list[str] = Field(default_factory=list)


class ModulePlanItem(BaseModel):
    title: str
    learning_objectives: list[str] = Field(default_factory=list)
    topics: list[str] = Field(default_factory=list)
    estimated_minutes: int = 10
    source_pages: list[int] = Field(default_factory=list)


class TrainingPlanOutput(BaseModel):
    title: str = "Training Course"
    modules: list[ModulePlanItem] = Field(default_factory=list)


class ImageSelectionOutput(BaseModel):
    image_id: str | None = None


class SlideGenItem(BaseModel):
    layout: str = "content"
    title: str = ""
    bullets: list[str] = Field(default_factory=list)
    speaker_notes: str = ""
    source_pages: list[int] = Field(default_factory=list)
    image_id: str | None = None


class SlideGenerationOutput(BaseModel):
    slides: list[SlideGenItem] = Field(default_factory=list)


class QuizQuestionItem(BaseModel):
    question: str
    options: list[str] = Field(default_factory=list)
    correct_index: int = 0
    source_pages: list[int] = Field(default_factory=list)


class QuizGenerationOutput(BaseModel):
    questions: list[QuizQuestionItem] = Field(default_factory=list)


class AnnotationItem(BaseModel):
    type: str = "numbered_callout"
    label: str
    text: str
    target_region: list[float] = Field(default_factory=list)


class AnnotationPlanOutput(BaseModel):
    annotations: list[AnnotationItem] = Field(default_factory=list)


from .validation import ValidationIssue


class ValidationOutput(BaseModel):
    issues: list[ValidationIssue] = Field(default_factory=list)


class RepairSlideItem(BaseModel):
    slide_id: str = ""
    layout: str = "content"
    title: str = ""
    bullets: list[str] = Field(default_factory=list)
    speaker_notes: str = ""
    image_id: str | None = None
    source_pages: list[int] = Field(default_factory=list)
    quiz: QuizQuestion | None = None


class RepairOutput(BaseModel):
    slides: list[RepairSlideItem] = Field(default_factory=list)
