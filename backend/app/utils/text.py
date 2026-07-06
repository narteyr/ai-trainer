"""Text cleaning helpers: strip slide boilerplate (footers, page numbers, dates).

These run before fact extraction / slide generation so that copyright footers,
confidentiality notices, taglines and page numbers don't get treated as content.
"""

from __future__ import annotations

import re

# Phrases that are almost always boilerplate on enterprise slides.
_BOILERPLATE_SUBSTRINGS = (
    "all rights reserved",
    "lenovo internal",
    "lenovo confidential",
    "confidential",
    "internal use only",
    "smarter technology for all",
    "do not distribute",
    "proprietary",
)

_BOILERPLATE_PATTERNS = (
    re.compile(r"^\s*$"),
    re.compile(r"^\s*page\s*\d+\s*$", re.I),
    re.compile(r"^\s*\d+\s*$"),                     # bare page number
    re.compile(r"^\s*\d+\s*/\s*\d+\s*$"),           # 3 / 40
    re.compile(r"^\s*slide\s*\d+\s*$", re.I),
    re.compile(r"^\s*[©®™]"),
    re.compile(r"^\s*\(c\)\s", re.I),
    re.compile(r"^\s*v?\d+\.\d+(\.\d+)?\s*$", re.I), # version like v1.0 / 1.0.2
    re.compile(r"^\s*\d{4}[/\-.]\d{1,2}[/\-.]\d{1,2}\s*$"),  # a date on its own line
    re.compile(r"^[\W_]+$"),                         # only punctuation/symbols
)


def is_boilerplate(line: str) -> bool:
    s = line.strip()
    if len(s) < 3:
        return True
    low = s.lower()
    if any(sub in low for sub in _BOILERPLATE_SUBSTRINGS):
        return True
    if any(p.search(s) for p in _BOILERPLATE_PATTERNS):
        return True
    # mostly non-alphabetic (e.g. "20260313 v1.0")
    alpha = sum(c.isalpha() for c in s)
    if alpha < max(3, int(len(s) * 0.4)):
        return True
    return False


def clean_lines(lines: list[str]) -> list[str]:
    """Strip boilerplate and de-duplicate while preserving order."""
    seen: set[str] = set()
    out: list[str] = []
    for raw in lines:
        s = raw.strip()
        if is_boilerplate(s):
            continue
        key = s.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(s)
    return out


def is_meaningful_topic(topic: str) -> bool:
    """A topic worth naming a module after (not a number, not boilerplate)."""
    s = topic.strip()
    return len(s) >= 4 and not is_boilerplate(s) and sum(c.isalpha() for c in s) >= 4
