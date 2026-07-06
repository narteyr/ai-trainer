"""Shared test fixtures: build a tiny in-memory PDF to exercise the pipeline.

Tests must be deterministic regardless of the developer's .env, so we force MOCK
model mode here (env vars take precedence over .env) before the app is imported.
"""

from __future__ import annotations

import os

os.environ["MODEL_API_STYLE"] = "mock"
os.environ["MODEL_API_KEY"] = ""

import fitz
import pytest


@pytest.fixture
def sample_pdf_bytes() -> bytes:
    doc = fitz.open()
    pages = [
        ("GTP Business Overview", "GTP model overview. Direct vs indirect fulfillment."),
        ("Validation Rule", "The End Client ID must be entered. It must match the End Customer."),
        ("Creating a Contract", "Step 1: Select Transaction Indicator = GTP. Step 2: Enter End Client ID."),
    ]
    for title, body in pages:
        page = doc.new_page()
        page.insert_text((72, 72), title, fontsize=18)
        page.insert_text((72, 110), body, fontsize=12)
    data = doc.tobytes()
    doc.close()
    return data
