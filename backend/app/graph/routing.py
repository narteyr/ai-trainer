"""Conditional routing for the workflow graph."""

from __future__ import annotations

from .state import TrainingState


def route_after_validation(state: TrainingState) -> str:
    """Decide whether to repair or proceed to rendering.

    - If validation passed -> render
    - If there are errors and we still have repair budget -> repair
    - Otherwise (out of budget) -> render anyway (best effort for the POC)
    """
    validation = state.get("validation") or {}
    valid = validation.get("valid", True)
    attempts = state.get("repair_attempts", 0)
    max_attempts = state.get("max_repair_attempts", 2)

    if valid:
        return "render"
    if attempts >= max_attempts:
        return "render"
    return "repair"
