"""Pillow exact 0.65:1 (832x1280) canvas fitter & crisp multilingual overlay engine.

Renders two distinct children's storybook styles into the lower safe zone:
  • caption_card   — warm cream rounded banner with soft gold border (narrator)
  • speech_bubble  — crisp white cartoon bubble with pointer & speaker badge (Ben / Mommy Bao)
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Tuple

from PIL import Image, ImageDraw, ImageFont

FONT_DIR = Path(r"C:\Windows\Fonts")

FONT_CANDIDATES: Dict[str, List[str]] = {
    "zh-TW": ["NotoSansTC-VF.ttf", "NotoSansHK-VF.ttf", "YuGothB.ttc", "msjhbd.ttc", "arialbd.ttf"],
    "zh-CN": ["NotoSansSC-VF.ttf", "NotoSansTC-VF.ttf", "msyhbd.ttc", "simhei.ttf", "arialbd.ttf"],
    "en": ["NotoSansTC-VF.ttf", "arialbd.ttf", "calibrib.ttf", "SegoeIcons.ttf"],
    "pt": ["NotoSansTC-VF.ttf", "arialbd.ttf", "calibrib.ttf"],
}

SPEAKER_BADGES: Dict[str, Dict[str, Any]] = {
    "char_ben": {
        "labels": {"zh-TW": "小包", "zh-CN": "小包", "en": "Ben", "pt": "Ben"},
        "bg": (255, 209, 102, 255),
        "fg": (56, 30, 14, 255),
    },
    "char_mom": {
        "labels": {"zh-TW": "包媽媽", "zh-CN": "包妈妈", "en": "Mommy Bao", "pt": "Mamã Bao"},
        "bg": (110, 212, 165, 255),
        "fg": (20, 48, 34, 255),
    },
}

_NO_LINE_START = set("，。！？；：、）】》」』”’.,!?;:)]}")


def fit_to_target_canvas(
    img: Image.Image,
    target_w: int = 832,
    target_h: int = 1280,
) -> Image.Image:
    """Center-crop and LANCZOS-resize any image to exact target_w x target_h (0.65:1)."""
    rgb = img.convert("RGB")
    src_w, src_h = rgb.size
    target_ratio = target_w / target_h
    src_ratio = src_w / src_h

    if abs(src_ratio - target_ratio) > 0.001:
        if src_ratio > target_ratio:
            new_w = int(round(src_h * target_ratio))
            left = (src_w - new_w) // 2
            rgb = rgb.crop((left, 0, left + new_w, src_h))
        else:
            new_h = int(round(src_w / target_ratio))
            top = (src_h - new_h) // 2
            rgb = rgb.crop((0, top, src_w, top + new_h))

    if rgb.size != (target_w, target_h):
        rgb = rgb.resize((target_w, target_h), Image.Resampling.LANCZOS)
    return rgb


def load_font(lang: str, size: int, weight: int = 700) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load Noto Sans CJK variable font (bold weight) with safe fallbacks."""
    candidates = FONT_CANDIDATES.get(lang, FONT_CANDIDATES["zh-TW"])
    for name in candidates:
        path = FONT_DIR / name
        if path.exists():
            try:
                font = ImageFont.truetype(str(path), size=size)
                if hasattr(font, "set_variation_by_axes"):
                    try:
                        font.set_variation_by_axes([weight])
                    except Exception:
                        pass
                return font
            except Exception:
                continue
    return ImageFont.load_default()


def _text_width(draw: ImageDraw.ImageDraw, text: str, font: Any) -> float:
    bbox = draw.textbbox((0, 0), text, font=font)
    return float(bbox[2] - bbox[0])


def _line_height(draw: ImageDraw.ImageDraw, font: Any) -> float:
    bbox = draw.textbbox((0, 0), "國Agp", font=font)
    return float(max(18, bbox[3] - bbox[1]))


def wrap_text_to_width(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: Any,
    max_width: float,
    is_cjk: bool,
) -> List[str]:
    clean = (text or "").strip()
    if not clean:
        return []
    if _text_width(draw, clean, font) <= max_width:
        return [clean]

    lines: List[str] = []
    if is_cjk:
        cur = ""
        for ch in clean:
            trial = cur + ch
            if _text_width(draw, trial, font) <= max_width or (not cur):
                cur = trial
            elif ch in _NO_LINE_START:
                cur = trial
            else:
                lines.append(cur)
                cur = ch
        if cur:
            lines.append(cur)
    else:
        words = clean.split()
        cur = ""
        for w in words:
            trial = f"{cur} {w}".strip()
            if _text_width(draw, trial, font) <= max_width or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
    return lines


def _fit_wrapped_lines(
    draw: ImageDraw.ImageDraw,
    text: str,
    lang: str,
    max_width: float,
    max_lines: int = 2,
    sizes: Tuple[int, ...] = (34, 30, 27, 24, 21),
) -> Tuple[Any, List[str], float]:
    is_cjk = lang.startswith("zh")
    for sz in sizes:
        font = load_font(lang, sz, weight=700)
        lines = wrap_text_to_width(draw, text, font, max_width, is_cjk)
        if len(lines) <= max_lines:
            return font, lines, _line_height(draw, font)
    font = load_font(lang, sizes[-1], weight=700)
    return font, wrap_text_to_width(draw, text, font, max_width, is_cjk), _line_height(draw, font)


def render_text_overlay(
    image_path: str | Path,
    text: str,
    output_path: str | Path,
    lang: str = "zh-TW",
    render_style: str = "caption_card",
    speaker: str = "narrator",
    target_w: int = 832,
    target_h: int = 1280,
) -> Dict[str, Any]:
    """Composite crisp multilingual caption card or cartoon speech bubble on exact 0.65:1 PNG."""
    src = Image.open(image_path)
    base = fit_to_target_canvas(src, target_w=target_w, target_h=target_h).convert("RGBA")

    overlay = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    clean_text = (text or "").strip()
    if clean_text:
        margin_x = 50
        pad_x = 34
        pad_y = 22
        box_max_w = target_w - margin_x * 2
        text_max_w = box_max_w - pad_x * 2

        font, lines, lh = _fit_wrapped_lines(draw, clean_text, lang, text_max_w, max_lines=2)
        line_gap = max(8, int(lh * 0.24))
        max_line_w = max((_text_width(draw, ln, font) for ln in lines), default=0.0)
        content_h = len(lines) * lh + max(0, len(lines) - 1) * line_gap

        box_w = min(box_max_w, max(360, int(max_line_w + pad_x * 2)))
        box_h = int(content_h + pad_y * 2)
        bottom_margin = 44
        x0 = (target_w - box_w) // 2
        y1 = target_h - bottom_margin
        y0 = y1 - box_h
        x1 = x0 + box_w

        # Soft grounding drop shadow
        shadow_offset = 6
        draw.rounded_rectangle(
            [x0 + 2, y0 + shadow_offset, x1 + 2, y1 + shadow_offset],
            radius=32,
            fill=(38, 22, 14, 72),
        )

        if render_style == "speech_bubble" and speaker in SPEAKER_BADGES:
            badge_info = SPEAKER_BADGES[speaker]
            badge_label = badge_info["labels"].get(lang, badge_info["labels"]["zh-TW"])
            # Upward comic tail pointing toward speaking characters in lower panel
            tail_cx = int(x0 + box_w * (0.28 if speaker == "char_ben" else 0.70))
            tail_pts = [(tail_cx - 18, y0 + 2), (tail_cx + 18, y0 + 2), (tail_cx - 4 if speaker == "char_ben" else tail_cx + 4, y0 - 24)]
            draw.polygon(tail_pts, fill=(255, 255, 255, 248))
            draw.line([tail_pts[0], tail_pts[2], tail_pts[1]], fill=(59, 36, 22, 255), width=4)

            # Main crisp white cartoon bubble
            draw.rounded_rectangle(
                [x0, y0, x1, y1],
                radius=34,
                fill=(255, 255, 255, 248),
                outline=(59, 36, 22, 255),
                width=4,
            )
            # Cover inner tail border seam cleanly
            draw.polygon([(tail_cx - 15, y0 + 6), (tail_cx + 15, y0 + 6), (tail_cx - 3 if speaker == "char_ben" else tail_cx + 3, y0 - 17)], fill=(255, 255, 255, 255))

            # Colour-coded speaker pill badge on top edge opposite the tail
            b_font = load_font(lang, 20, weight=700)
            bw = int(_text_width(draw, badge_label, b_font) + 28)
            bh = 34
            bx0 = x0 + 26 if speaker == "char_ben" else x1 - bw - 26
            by0 = y0 - bh // 2 - 4
            draw.rounded_rectangle(
                [bx0, by0, bx0 + bw, by0 + bh],
                radius=17,
                fill=badge_info["bg"],
                outline=(59, 36, 22, 255),
                width=3,
            )
            tb = draw.textbbox((0, 0), badge_label, font=b_font)
            tx = bx0 + (bw - (tb[2] - tb[0])) / 2 - tb[0]
            ty = by0 + (bh - (tb[3] - tb[1])) / 2 - tb[1]
            draw.text((tx, ty), badge_label, font=b_font, fill=badge_info["fg"])
            text_color = (46, 26, 18, 255)
        else:
            # Warm cream rounded storybook caption card
            draw.rounded_rectangle(
                [x0, y0, x1, y1],
                radius=30,
                fill=(255, 250, 236, 242),
                outline=(232, 168, 56, 255),
                width=4,
            )
            text_color = (46, 26, 18, 255)

        # Draw centered crisp text lines
        cur_y = y0 + pad_y
        for ln in lines:
            tb = draw.textbbox((0, 0), ln, font=font)
            lw = tb[2] - tb[0]
            lx = (target_w - lw) / 2 - tb[0]
            ly = cur_y - tb[1]
            draw.text((lx, ly), ln, font=font, fill=text_color)
            cur_y += lh + line_gap

    out = Image.alpha_composite(base, overlay).convert("RGB")
    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out.save(out_path, format="PNG")

    return {
        "output_path": str(out_path),
        "width": out.width,
        "height": out.height,
        "aspect_ratio": f"{out.width / out.height:.3f}:1",
        "lang": lang,
        "render_style": render_style,
        "speaker": speaker,
        "text": clean_text,
    }
