"""Course / training plan schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class Module(BaseModel):
    module_id: str = ""
    title: str
    learning_objectives: list[str] = Field(default_factory=list)
    topics: list[str] = Field(default_factory=list)
    estimated_minutes: int = 10
    source_pages: list[int] = Field(default_factory=list)


class CoursePlan(BaseModel):
    title: str = "Training Course"
    audience: str = ""
    training_goal: str = ""
    modules: list[Module] = Field(default_factory=list)
