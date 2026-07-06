"""Structured facts / business rules extracted from sources."""

from __future__ import annotations

from pydantic import BaseModel, Field


class Fact(BaseModel):
    fact_id: str = ""
    kind: str = "concept"  # concept | process_step | business_rule | role | system_change
    statement: str
    detail: str = ""
    source_pages: list[int] = Field(default_factory=list)


class SourceAnalysis(BaseModel):
    summary: str = ""
    topics: list[str] = Field(default_factory=list)
    facts: list[Fact] = Field(default_factory=list)
