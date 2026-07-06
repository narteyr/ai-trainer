"""Render numbered callouts / boxes onto screenshots using Pillow."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from ..schemas.annotation import Annotation
from ..utils.logging import get_logger

logger = get_logger(__name__)

ACCENT = (227, 24, 55)  # Lenovo-ish red
WHITE = (255, 255, 255)


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for name in ("arial.ttf", "DejaVuSans-Bold.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except Exception:  # noqa: BLE001
            continue
    return ImageFont.load_default()


def annotate_image(
    source_path: Path,
    annotations: list[Annotation],
    out_path: Path,
) -> Path:
    img = Image.open(source_path).convert("RGB")
    w, h = img.size
    draw = ImageDraw.Draw(img)
    badge_r = max(14, int(min(w, h) * 0.025))
    font = _load_font(int(badge_r * 1.2))

    for ann in annotations:
        try:
            x, y, bw, bh = ann.target_region
        except ValueError:
            x, y, bw, bh = 0.1, 0.1, 0.2, 0.1
        px, py = int(x * w), int(y * h)
        pbw, pbh = int(bw * w), int(bh * h)

        # highlight box
        draw.rectangle([px, py, px + pbw, py + pbh], outline=ACCENT, width=max(2, badge_r // 6))

        # numbered badge at top-left of the box
        bx, by = px, py
        draw.ellipse([bx - badge_r, by - badge_r, bx + badge_r, by + badge_r], fill=ACCENT)
        label = ann.label or "?"
        tb = draw.textbbox((0, 0), label, font=font)
        tw, th = tb[2] - tb[0], tb[3] - tb[1]
        draw.text((bx - tw / 2, by - th / 2 - tb[1]), label, fill=WHITE, font=font)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    logger.info("Annotated image -> %s (%d callouts)", out_path.name, len(annotations))
    return out_path
