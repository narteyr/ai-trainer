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


def test_structural_repair_drops_empty_content_slide():
    # An empty content slide (no title, no bullets) is unusable -> repair should drop it
    # rather than ship placeholder filler.
    deck = TrainingDeck(
        title="t",
        slides=[SlideSpec(slide_id="s1", layout="content", title="", bullets=[])],
    )
    repaired = model_service.repair_deck(deck, [])
    assert repaired.slides == []


def test_structural_repair_keeps_good_slide_and_derives_title():
    deck = TrainingDeck(
        title="t",
        slides=[SlideSpec(slide_id="s1", layout="content", title="", bullets=["A key point"])],
    )
    repaired = model_service.repair_deck(deck, [])
    assert len(repaired.slides) == 1
    assert repaired.slides[0].title
    result = model_service.validate_deck(repaired, SourceAnalysis())
    assert result.valid


def test_structural_repair_drops_placeholder_quiz():
    deck = TrainingDeck(
        title="t",
        slides=[
            SlideSpec(
                slide_id="q1",
                layout="quiz",
                title="",
                quiz=None,
            )
        ],
    )
    repaired = model_service.repair_deck(deck, [])
    assert repaired.slides == []


def test_token_usage_accumulates_on_job():
    from app.schemas.job import JobRequest
    from app.services import job_service

    req = JobRequest(document_id="doc_test")
    record = job_service.create_job(req)
    jid = record["job_id"]
    job_service.add_token_usage(jid, prompt_tokens=1000, completion_tokens=200, model="gpt-4o-mini")
    job_service.add_token_usage(jid, prompt_tokens=500, completion_tokens=100, model="gpt-4o-mini")
    updated = job_service.get_job(jid)
    assert updated is not None
    tu = updated["token_usage"]
    assert tu["prompt_tokens"] == 1500
    assert tu["completion_tokens"] == 300
    assert tu["total_tokens"] == 1800
    assert tu["api_calls"] == 2
    assert tu["by_model"]["gpt-4o-mini"]["api_calls"] == 2
