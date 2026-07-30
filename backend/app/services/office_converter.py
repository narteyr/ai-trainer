"""LibreOffice-backed Office→PDF conversion.

Shared by the PPTX parser (slide rendering) and the document uploader (normalizing
PPTX uploads to PDF so the reliable PyMuPDF page-render path handles everything).
All functions degrade gracefully when LibreOffice is not installed on the host.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from ..utils.logging import get_logger

logger = get_logger(__name__)

_SOFFICE_CANDIDATES = (
    "soffice",
    "/Applications/LibreOffice.app/Contents/MacOS/soffice",
    "/usr/bin/soffice",
    "C:\\Program Files\\LibreOffice\\program\\soffice.exe",
)

# LibreOffice conversion can be slow for large decks; cap it generously.
_CONVERT_TIMEOUT = 180


def find_soffice() -> str | None:
    """Locate the LibreOffice `soffice` binary, or return None if unavailable."""
    for candidate in _SOFFICE_CANDIDATES:
        found = shutil.which(candidate) or (candidate if Path(candidate).exists() else None)
        if found:
            return found
    return None


def convert_pptx_to_pdf(pptx_path: Path, out_dir: Path) -> Path | None:
    """Convert a PPTX to PDF via headless LibreOffice.

    Returns the path to the generated PDF, or None when LibreOffice is unavailable
    or the conversion fails. Never raises — callers fall back to the PPTX path.
    """
    soffice = find_soffice()
    if not soffice:
        logger.debug("LibreOffice not available; skipping PPTX→PDF conversion for %s", pptx_path.name)
        return None
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        result = subprocess.run(
            [soffice, "--headless", "--convert-to", "pdf",
             "--outdir", str(out_dir), str(pptx_path)],
            capture_output=True,
            timeout=_CONVERT_TIMEOUT,
        )
        if result.returncode != 0:
            logger.warning("LibreOffice PDF conversion failed: %s", result.stderr[-300:])
            return None
        pdf_path = out_dir / f"{pptx_path.stem}.pdf"
        if not pdf_path.exists():
            logger.warning("LibreOffice reported success but no PDF at %s", pdf_path)
            return None
        return pdf_path
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        logger.warning("LibreOffice conversion unavailable: %s", exc)
        return None
