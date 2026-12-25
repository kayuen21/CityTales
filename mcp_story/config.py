"""Locked canonical cast & illustration style for CityTales MCP: story.

Single source of truth guaranteeing every generated story features:
  • 小包 (Ben) — protagonist
  • 包媽媽 (Mommy Bao / Mamã Bao) — Ben's mom
  • Locked image style: childish, colourful, cartoon

Includes ready-to-use image generation prompts (character sheet + per-page
prompts) to help downstream reference-conditioned image models maintain ≥80%
character consistency across every spread.
"""

from __future__ import annotations

import copy
from typing import Any, Dict, List

DEFAULT_IMAGE_LAYOUT: Dict[str, Any] = {
    "aspect_ratio": "0.65:1",
    "width_to_height": 0.65,
    "target_width": 832,
    "target_height": 1280,
    "api_fallback_ratio": "2:3",  # closest standard preset (0.667:1); crop slightly to 832x1280
    "panel_layout": "two_panel_vertical_comic",
    "panels": ["upper", "lower"],
    "text_overlay_strategy": "programmatic_safe_zone_overlay",
    "safe_zone": {
        "position": "bottom",
        "height_ratio": 0.22,
        "style": "rounded_storybook_caption_or_vector_bubble",
    },
}

DEFAULT_IMAGE_STYLE: Dict[str, Any] = {
    "id": "citytales_cartoon_v1",
    "tags": ["childish", "colourful", "cartoon"],
    "style_prompt": (
        "Childish, colourful 2D cartoon picture-book illustration, playful rounded "
        "hand-drawn ink outlines, vibrant candy-bright cheerful colours (sunshine yellow, "
        "sky blue, coral pink, mint green), warm joyful lighting, cute expressive cartoon "
        "proportions, clean storybook background, NO text, NO letters, NO speech bubbles, "
        "NO empty speech bubbles, NO watermarks inside the image."
    ),
    "negative_prompt": (
        "photorealistic, 3D CGI render, dark gloomy lighting, realistic adult proportions, "
        "anime shading, text, letters, captions, speech bubbles, empty speech bubble, "
        "blank speech bubble, watermark, logo, extra limbs, distorted faces, "
        "duplicate character, two boys, two Bens, two mothers, two moms, twins, clones, "
        "multiple poses of the same character, disembodied hand, floating hand, severed hand, "
        "hand without body, detached arm, cropped arm entering frame, floating objects, "
        "levitating objects, floating utensils, floating strainer, floating cup, floating food, "
        "mid-air props, thought bubbles, detached floating icons"
    ),
}

DEFAULT_CHARACTERS: List[Dict[str, Any]] = [
    {
        "id": "char_ben",
        "name": {
            "zh-TW": "小包",
            "zh-CN": "小包",
            "en": "Ben",
            "pt": "Ben",
        },
        "role": "protagonist",
        "visual_traits": (
            "Adorable 5-year-old Hong Kong cartoon boy named Ben (小包), round chubby rosy cheeks, "
            "big sparkling dark-brown eyes, cheerful wide smile, neat short dark-brown hair with one "
            "playful little tuft on top; wearing a bright sunshine-yellow hooded vest with a tiny "
            "smiling white steamed-bun pin on the chest over a sky-blue and white striped T-shirt, "
            "coral-orange shorts, small mint-teal backpack, and bright red sneakers."
        ),
        "short_anchor": (
            "Ben (5yo HK cartoon boy, short dark-brown hair with little top tuft, rosy cheeks, "
            "sunshine-yellow hooded vest with tiny white bun pin, sky-blue striped tee, "
            "coral-orange shorts, mint-teal backpack, red sneakers)"
        ),
    },
    {
        "id": "char_mom",
        "name": {
            "zh-TW": "包媽媽",
            "zh-CN": "包妈妈",
            "en": "Mommy Bao",
            "pt": "Mamã Bao",
        },
        "role": "mom",
        "visual_traits": (
            "Warm, loving Hong Kong cartoon mother in her early 30s named Mommy Bao (包媽媽), "
            "kind smiling eyes, gentle rosy cheeks, shoulder-length dark-brown hair tied in a soft "
            "low ponytail with a bright coral-red ribbon scrunchie; wearing a cheerful mint-green "
            "knitted cardigan over a cream rounded-collar blouse, warm mustard-yellow knee-length "
            "skirt, woven straw tote bag, and comfortable chestnut-brown flat shoes."
        ),
        "short_anchor": (
            "Mommy Bao (warm 30s HK cartoon mom, low dark-brown ponytail with coral-red ribbon scrunchie, "
            "mint-green cardigan over cream blouse, mustard-yellow skirt, woven straw tote, brown flats)"
        ),
    },
]

CANONICAL_CHARACTER_IDS = ("char_ben", "char_mom")
REQUIRED_STYLE_TAGS = ("childish", "colourful", "cartoon")


def get_canonical_characters(langs: List[str]) -> List[Dict[str, Any]]:
    """Return canonical Ben & Mommy Bao definitions filtered to requested languages."""
    out: List[Dict[str, Any]] = []
    for ch in DEFAULT_CHARACTERS:
        out.append(
            {
                "id": ch["id"],
                "name": {lang: ch["name"].get(lang, ch["name"]["zh-TW"]) for lang in langs},
                "role": ch["role"],
                "visual_traits": ch["visual_traits"],
                "short_anchor": ch["short_anchor"],
            }
        )
    return out


def build_character_sheet_prompt() -> str:
    """Master reference-sheet prompt showing Ben and Mommy Bao side by side."""
    ben = DEFAULT_CHARACTERS[0]["visual_traits"]
    mom = DEFAULT_CHARACTERS[1]["visual_traits"]
    return (
        "Character design turnaround reference sheet on a clean plain white background, "
        f"{DEFAULT_IMAGE_STYLE['style_prompt']} "
        "Show both characters standing side by side at accurate height ratio (Mommy Bao is about twice as tall as Ben), "
        "including front view, three-quarter view, happy smiling expression, and curious excited expression. "
        f"CHARACTER 1 — {ben} "
        f"CHARACTER 2 — {mom} "
        "Keep outfits, hair, colours, bun pin, coral ribbon scrunchie, and proportions 100% consistent across all poses."
    )


def build_page_overlay_spec(speaker: str = "narrator") -> Dict[str, Any]:
    """Layout spec telling the renderer how to draw crisp vector text over the safe zone."""
    is_dialogue = speaker in CANONICAL_CHARACTER_IDS
    return {
        "position": DEFAULT_IMAGE_LAYOUT["safe_zone"]["position"],
        "safe_zone_height_ratio": DEFAULT_IMAGE_LAYOUT["safe_zone"]["height_ratio"],
        "render_style": "speech_bubble" if is_dialogue else "caption_card",
        "speaker": speaker or "narrator",
    }


def build_visual_bible(langs: List[str]) -> Dict[str, Any]:
    """Complete visual consistency bible attached to every generated story."""
    return {
        "image_style": copy.deepcopy(DEFAULT_IMAGE_STYLE),
        "image_layout": copy.deepcopy(DEFAULT_IMAGE_LAYOUT),
        "character_sheet_prompt": build_character_sheet_prompt(),
        "characters": get_canonical_characters(langs),
    }


def compose_page_image_prompt(
    illustration_brief: str,
    speaker: str = "narrator",
    include_mom: bool = True,
) -> str:
    """Compose a self-contained 0.65:1 childish, colourful cartoon prompt with bottom safe zone."""
    ben_anchor = DEFAULT_CHARACTERS[0]["short_anchor"]
    mom_anchor = DEFAULT_CHARACTERS[1]["short_anchor"]
    brief = (illustration_brief or "").strip()
    ratio = DEFAULT_IMAGE_LAYOUT["aspect_ratio"]
    w = DEFAULT_IMAGE_LAYOUT["target_width"]
    h = DEFAULT_IMAGE_LAYOUT["target_height"]
    safe_pct = int(round(DEFAULT_IMAGE_LAYOUT["safe_zone"]["height_ratio"] * 100))

    cast_line = (
        f"Consistent characters: {ben_anchor} AND {mom_anchor}."
        if (include_mom or speaker == "char_mom")
        else f"Consistent character: {ben_anchor}."
    )
    return (
        f"Vertical portrait {ratio} aspect ratio ({w}x{h}). "
        f"{DEFAULT_IMAGE_STYLE['style_prompt']} "
        f"{cast_line} "
        "Single-pair cast: show ONLY ONE 5-year-old boy (Ben) alongside ONLY ONE mother (Mommy Bao) — "
        "2 people total in the scene, with no extra lookalikes. "
        f"Scene: {brief} "
        f"Composition: frame Ben and Mommy Bao clearly in the middle and upper-middle area, "
        f"leaving a clean, uncluttered bottom {safe_pct}% text-safe zone (soft ground, water, or pastel margin) "
        f"for programmatic multilingual overlay—do NOT draw any speech bubble or text box. "
        "Keep Ben and Mommy Bao matching the character reference sheet in faces, hairstyles, outfits, and colours."
    )
