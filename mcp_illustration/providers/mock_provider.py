"""Offline MockIllustrationProvider generating clean 2-panel 832x1280 PNG placeholders."""

from __future__ import annotations

import io
from typing import Any, Dict, Tuple

from PIL import Image, ImageDraw

from ..overlay import load_font
from .base import IllustrationProvider, IllustrationRequest


class MockIllustrationProvider(IllustrationProvider):
    """Zero-cost offline placeholder renderer for unit & MCP stdio tests."""

    name = "mock"

    def generate_image(self, req: IllustrationRequest) -> Tuple[bytes, Dict[str, Any]]:
        w, h = 832, 1280
        img = Image.new("RGB", (w, h), (255, 255, 255))
        draw = ImageDraw.Draw(img)

        # Upper panel (top 48%)
        draw.rounded_rectangle([28, 28, w - 28, 616], radius=24, fill=(186, 232, 250), outline=(72, 44, 28), width=4)
        # Lower panel (bottom 48%)
        draw.rounded_rectangle([28, 656, w - 28, h - 28], radius=24, fill=(255, 238, 200), outline=(72, 44, 28), width=4)

        font = load_font("en", 32, weight=700)
        draw.text((64, 290), f"MOCK PAGE {req.page_no:02d} — UPPER", fill=(48, 72, 92), font=font)
        draw.text((64, 830), f"MOCK PAGE {req.page_no:02d} — LOWER", fill=(92, 62, 34), font=font)

        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue(), {
            "provider": self.name,
            "model": "mock-2panel-placeholder",
            "aspect_ratio": "0.65:1",
            "reference_used": bool(req.reference_image_path),
        }
