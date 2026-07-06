"""Test structural validation and repair."""

from __future__ import annotations

from app.schemas.fact import SourceAnalysis
from app.schemas.slide import SlideSpec, TrainingDeck
from app.services import model_service


def test_structural_validation_flags_missing_title():
    deck = TrainingDeck(
        title="t",
        slides=[SlideSpec(slide_id="s1", layout="content", title="", bullets=[])],
    )
    result = model_service.validate_deck(deck, SourceAnalysis())
    assert not result.valid
    assert result.has_errors


def test_structural_repair_fixes_issues():
    deck = TrainingDeck(
        title="t",
        slides=[SlideSpec(slide_id="s1", layout="content", title="", bullets=[])],
    )
    repaired = model_service.repair_deck(deck, [])
    assert repaired.slides[0].title
    assert repaired.slides[0].bullets
    result = model_service.validate_deck(repaired, SourceAnalysis())
    assert result.valid
