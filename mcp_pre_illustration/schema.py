"""Schema, 2-panel comic prompt composer, and Stage-2 pre-illustration safety gate."""

from __future__ import annotations

import copy
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

_CITYTALES_ROOT = str(Path(__file__).resolve().parent.parent)
if _CITYTALES_ROOT not in sys.path:
    sys.path.insert(0, _CITYTALES_ROOT)

from mcp_story.config import (  # noqa: E402
    DEFAULT_CHARACTERS,
    DEFAULT_IMAGE_LAYOUT,
    DEFAULT_IMAGE_STYLE,
    REQUIRED_STYLE_TAGS,
    build_character_sheet_prompt,
)

COMIC_PANEL_LAYOUT: Dict[str, Any] = {
    "aspect_ratio": DEFAULT_IMAGE_LAYOUT["aspect_ratio"],
    "width_to_height": DEFAULT_IMAGE_LAYOUT["width_to_height"],
    "target_width": DEFAULT_IMAGE_LAYOUT["target_width"],
    "target_height": DEFAULT_IMAGE_LAYOUT["target_height"],
    "api_fallback_ratio": DEFAULT_IMAGE_LAYOUT["api_fallback_ratio"],
    "split_type": "vertical_two_panel_comic",
    "upper_panel_ratio": 0.48,
    "gutter_ratio": 0.04,
    "lower_panel_ratio": 0.48,
    "lower_safe_zone_ratio": 0.20,
    "gutter_style": "clean crisp white horizontal comic gutter with rounded panel borders",
    "text_overlay_strategy": "programmatic_safe_zone_overlay",
}

COMIC_NEGATIVE_PROMPT = (
    DEFAULT_IMAGE_STYLE["negative_prompt"]
    + ", panel numbers, comic captions, sound effect words, single unsplit panel, messy overlapping borders"
    + ", turnaround sheet layout, repeated character in same panel"
    + ", giant oversized character, inconsistent character height, mismatched scale with buildings or bridge"
    + ", floating over water, body clipped through bridge or railing"
    + ", morning or midday sky in an evening or sunset scene, mismatched time of day between upper and lower panels"
    + ", shop signboards, restaurant signs, neon signs, menu boards, wall posters, plaques, calligraphy, hanzi, kanji, gibberish Chinese characters, written signage, logos, brand names"
    + ", disembodied hand, floating hand, severed forearm, hand without body, detached arm entering frame, floating objects, levitating utensils, floating tea strainer, floating cup, floating food, mid-air props, unheld pouring utensil, thought bubbles, detached floating icons"
)

TIME_OF_DAY_ORDER: Dict[str, int] = {
    "morning": 0,
    "daytime": 1,
    "afternoon": 2,
    "sunset": 3,
    "evening_night": 4,
}

TIME_OF_DAY_LIGHTING: Dict[str, str] = {
    "morning": (
        "bright clear morning sky, fresh soft pastel morning sunlight, crisp cheerful shadows; "
        "BOTH upper and lower panels share the exact same bright morning lighting"
    ),
    "daytime": (
        "bright cheerful sunny daytime sky with soft fluffy clouds, even warm daylight; "
        "BOTH upper and lower panels share the exact same daytime lighting"
    ),
    "afternoon": (
        "warm sunny late-afternoon golden-tinted daylight, gentle soft shadows; "
        "BOTH upper and lower panels share the exact same warm afternoon lighting"
    ),
    "sunset": (
        "warm orange-gold sunset sky with glowing peach-pink clouds and long golden highlights "
        "(NO blue midday sky and NO pitch-black midnight sky); "
        "BOTH upper and lower panels share the exact same golden-orange sunset lighting"
    ),
    "evening_night": (
        "deep indigo-purple twilight starry night sky lit warmly by glowing golden lanterns and house windows "
        "(NO bright sunrise, NO bright orange sunset, NO daytime blue sky); "
        "BOTH upper and lower panels share the exact same starry evening lighting"
    ),
}

_TOD_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    (
        "evening_night",
        re.compile(
            r"(twilight|starry|night\s*sky|evening|lantern-lit|glowing\s+house\s+windows|midnight|nighttime|天色慢慢變紫|夜晚|夜景|星空|燈火通明|燈光倒影|暖黃燈)",
            re.IGNORECASE,
        ),
    ),
    (
        "sunset",
        re.compile(
            r"(sunset|golden\s+hour|dusk|setting\s+sun|夕陽|日落|黃昏|夕阳)",
            re.IGNORECASE,
        ),
    ),
    (
        "afternoon",
        re.compile(
            r"(afternoon|late\s+day|下午|午後|午后)",
            re.IGNORECASE,
        ),
    ),
    (
        "morning",
        re.compile(
            r"(morning|good\s+morning|早安|清晨|早上|早晨)",
            re.IGNORECASE,
        ),
    ),
]


def infer_time_of_day(
    text: str,
    page_index: int = 0,
    total_pages: int = 8,
    prev_time: str | None = None,
) -> str:
    """Infer chronological time-of-day label and enforce monotonic non-decreasing order."""
    detected: str | None = None
    haystack = text or ""
    for tod, pat in _TOD_PATTERNS:
        if pat.search(haystack):
            detected = tod
            break

    if detected is None:
        if total_pages <= 1:
            detected = "daytime"
        elif page_index <= 1:
            detected = "morning"
        elif page_index <= max(2, total_pages - 5):
            detected = "daytime"
        elif page_index <= max(4, total_pages - 3):
            detected = "afternoon"
        elif page_index == total_pages - 2:
            detected = "sunset"
        else:
            detected = "evening_night"

    if prev_time in TIME_OF_DAY_ORDER:
        if TIME_OF_DAY_ORDER[detected] < TIME_OF_DAY_ORDER[prev_time]:
            detected = prev_time
    return detected

# Child-safety Stage-2 pre-illustration compliance checks (before spending image-gen credits)
_SAFETY_RULES: List[Tuple[str, re.Pattern[str], str]] = [
    (
        "unsafe_climbing",
        re.compile(r"(climb\w*|攀爬|爬上).{0,24}(tower|scaffolding|bun\s*tower|包山|竹棚|high)", re.IGNORECASE),
        "Young children should not be depicted climbing tall bun towers or scaffolding; depict safe viewing or stamping instead.",
    ),
    (
        "fire_hazard",
        re.compile(r"\b(playing with fire|burning|flames?|fireworks? in hand)\b|玩火|著火", re.IGNORECASE),
        "Avoid depicting unsafe fire/flames near young children.",
    ),
    (
        "sharp_weapon",
        re.compile(r"\b(knife|knives|sword|blood|weapon|gun)\b|刀|流血|武器|槍", re.IGNORECASE),
        "Avoid weapons, sharp objects, or blood in early-childhood illustrations.",
    ),
    (
        "scary_content",
        re.compile(r"\b(scary monster|nightmare|terror|horror|ghost attacking)\b|恐怖|可怕怪物", re.IGNORECASE),
        "Keep imagery cheerful, warm, and reassuring for ages 3–10.",
    ),
]


def compose_two_panel_comic_prompt(
    upper_panel: Dict[str, Any],
    lower_panel: Dict[str, Any],
    include_mom: bool = True,
    time_of_day: str | None = None,
) -> str:
    """Compose a complete 0.65:1 2-panel vertical comic prompt locked to Ben & Mommy Bao."""
    ben_anchor = DEFAULT_CHARACTERS[0]["short_anchor"]
    mom_anchor = DEFAULT_CHARACTERS[1]["short_anchor"]

    u_shot = str(upper_panel.get("camera_shot") or "wide cheerful establishing shot").strip()
    u_act = str(upper_panel.get("action") or "").strip()
    u_mood = str(upper_panel.get("mood") or "warm and joyful").strip()

    l_shot = str(lower_panel.get("camera_shot") or "medium close-up expressive shot").strip()
    l_act = str(lower_panel.get("action") or "").strip()
    l_mood = str(lower_panel.get("mood") or "happy and curious").strip()

    norm_tod = time_of_day if time_of_day in TIME_OF_DAY_LIGHTING else "daytime"
    lighting_rule = TIME_OF_DAY_LIGHTING[norm_tod]

    cast_line = (
        f"Consistent characters: {ben_anchor} AND {mom_anchor}."
        if include_mom
        else f"Consistent character: {ben_anchor}."
    )

    return (
        f"Vertical portrait {COMIC_PANEL_LAYOUT['aspect_ratio']} aspect ratio "
        f"({COMIC_PANEL_LAYOUT['target_width']}x{COMIC_PANEL_LAYOUT['target_height']}), "
        "2-panel vertical split comic page divided horizontally into an UPPER PANEL (top 48%) "
        "and a LOWER PANEL (bottom 48%) separated by a clean crisp white horizontal comic gutter (4%) "
        "with rounded panel borders. "
        "Childish, colourful 2D cartoon picture-book illustration, playful rounded hand-drawn ink outlines, "
        "vibrant candy-bright cheerful colours (sunshine yellow, sky blue, coral pink, mint green), "
        "cute expressive cartoon proportions, "
        "NO text, NO letters, NO numbers, NO speech bubbles, NO empty speech bubbles, NO panel numbers, NO watermarks anywhere inside the image, "
        "NO shop signboards, NO restaurant signs, NO wall menus, NO posters, NO plaques, NO banners with writing, NO logos, NO faux-Chinese gibberish or random symbols — "
        "keep every storefront awning, signboard, wall, menu frame, cup, and banner 100% blank or picture-icon only. "
        f"{cast_line} "
        "CAST COUNT PER PANEL: Show ONLY ONE solo boy (Ben) and ONE solo mother (Mommy Bao) per panel "
        "(never duplicate Ben or Mommy Bao, no lookalikes). If a supporting shopkeeper, tea master, or artisan holds or pours any item, "
        "draw that person's FULL visible upper body (head, shoulders, torso, and attached arms) — NEVER crop out their body. "
        "CHARACTER SCALE & GROUNDING: Keep natural, realistic cartoon human scale relative to bridges, railings, buildings, boats, and vehicles. "
        "Mommy Bao is a normal adult (~1.6x Ben's height; 5-year-old Ben's head reaches Mommy Bao's chest/waist). "
        "In wide and medium shots, BOTH Ben and Mommy Bao stand side-by-side on the SAME solid ground plane "
        "(walkway, bridge deck, pavement, floor, or seated inside a boat/tram) — NEVER giant, NEVER floating over water, "
        "NEVER clipped through bridge planks or railings. "
        "PHYSICAL GROUNDING & ATTACHED ANATOMY: ZERO floating or levitating objects, utensils, tea strainers, teapots, cups, food, or props in mid-air — "
        "every object MUST rest solidly on a table, counter, tray, or floor, hang from a visible string/hook, or be held directly by a clearly visible person's attached hand. "
        "ZERO disembodied hands, floating hands, severed forearms, or arms poking in from the frame edge without a visible body — "
        "every hand and arm MUST connect naturally to a visible character's shoulders, torso, and head inside the panel. "
        "NO thought bubbles or detached floating icons. "
        f"TIME OF DAY & LIGHTING ({norm_tod}): {lighting_rule}. "
        f"UPPER PANEL (top half — solo pair: 1 Ben + 1 Mommy Bao only): {u_shot} — {u_act} (mood: {u_mood}). "
        f"LOWER PANEL (bottom half — solo pair: at most 1 Ben + 1 Mommy Bao): {l_shot} — {l_act} (mood: {l_mood}); "
        "keep the bottom 20% of the lower panel uncluttered (soft ground, water, or pastel margin) "
        "for programmatic multilingual text overlay. "
        "Keep Ben and Mommy Bao matching the master character reference sheet in faces, hairstyles, outfits, bun pin, coral ribbon scrunchie, and colours across both panels."
    )


def scan_panel_safety(text: str, page_no: int | str) -> List[Dict[str, Any]]:
    flags: List[Dict[str, Any]] = []
    haystack = text or ""
    for rule_id, pattern, message in _SAFETY_RULES:
        m = pattern.search(haystack)
        if m:
            flags.append(
                {
                    "page_no": page_no,
                    "rule": rule_id,
                    "matched": m.group(0),
                    "recommendation": message,
                }
            )
    return flags


def validate_comic_prompts(
    storyboard: Dict[str, Any],
    expected_pages: int | None = None,
    strict_safety: bool = False,
) -> Dict[str, Any]:
    """Validate an 8-page 2-panel comic storyboard & run Stage-2 child-safety gate."""
    errors: List[str] = []
    warnings: List[str] = []
    safety_flags: List[Dict[str, Any]] = []

    if not isinstance(storyboard, dict):
        return {
            "passed": False,
            "errors": ["Storyboard payload must be a JSON object."],
            "warnings": [],
            "safety_flags": [],
            "stats": {},
        }

    pages: List[Dict[str, Any]] = list(storyboard.get("pages") or [])
    target_n = int(expected_pages if expected_pages is not None else storyboard.get("page_count", 8))

    if len(pages) != target_n:
        errors.append(f"Expected exactly {target_n} comic pages, got {len(pages)}.")

    layout = storyboard.get("comic_layout") or {}
    if layout.get("aspect_ratio") != "0.65:1" or layout.get("target_width") != 832 or layout.get("target_height") != 1280:
        errors.append("comic_layout must lock aspect_ratio '0.65:1' (832x1280).")
    if layout.get("split_type") != "vertical_two_panel_comic":
        errors.append("comic_layout.split_type must be 'vertical_two_panel_comic'.")

    sheet_ok = bool((storyboard.get("character_sheet_prompt") or "").strip())
    if not sheet_ok:
        errors.append("Missing character_sheet_prompt.")

    seen_page_nos = set()
    prompts_complete = 0
    for idx, p in enumerate(pages, start=1):
        pno = p.get("page_no")
        if pno in seen_page_nos:
            errors.append(f"Duplicate page_no: {pno}.")
        seen_page_nos.add(pno)
        if pno != idx:
            warnings.append(f"Page index {idx} has non-sequential page_no={pno}.")

        upper = p.get("upper_panel") or {}
        lower = p.get("lower_panel") or {}
        if not str(upper.get("action") or "").strip():
            errors.append(f"Page {pno} missing upper_panel.action.")
        if not str(lower.get("action") or "").strip():
            errors.append(f"Page {pno} missing lower_panel.action.")

        prompt = str(p.get("image_prompt") or "").strip()
        neg = str(p.get("negative_prompt") or "").strip()
        if not prompt or not neg:
            errors.append(f"Page {pno} missing image_prompt or negative_prompt.")
        else:
            lp = prompt.lower()
            required_tokens = ["0.65:1", "832x1280", "upper panel", "lower panel", "no text", "ben", "mommy bao", "1 ben + 1 mommy bao"]
            required_tokens.extend(REQUIRED_STYLE_TAGS)
            missing = [tok for tok in required_tokens if tok not in lp]
            if missing:
                errors.append(f"Page {pno} image_prompt missing required elements: {missing}.")
            else:
                prompts_complete += 1

        # Stage-2 Pre-Illustration Child Safety Scan
        scan_text = " ".join(
            [
                str(upper.get("action") or ""),
                str(lower.get("action") or ""),
                prompt,
            ]
        )
        p_flags = scan_panel_safety(scan_text, pno)
        safety_flags.extend(p_flags)

    for flag in safety_flags:
        msg = f"Stage-2 safety flag on P{flag['page_no']} ({flag['rule']}: '{flag['matched']}'): {flag['recommendation']}"
        if strict_safety:
            errors.append(msg)
        else:
            warnings.append(msg)

    # Chronological time-of-day monotonicity check along trunk + Branch A + Branch B
    time_progression_valid = True
    trunk_prev_tod: str | None = None
    branch_prev_tod: Dict[str, str | None] = {}
    branch_exit_max_rank = -1
    branch_exit_tod: str | None = None

    for p in pages:
        pno = p.get("page_no")
        tod = p.get("time_of_day")
        if not tod:
            continue
        if tod not in TIME_OF_DAY_ORDER:
            time_progression_valid = False
            errors.append(f"Page {pno} has unknown time_of_day '{tod}'. Allowed: {list(TIME_OF_DAY_ORDER.keys())}.")
            continue

        bid = p.get("branch_id")
        if bid:
            prev = branch_prev_tod.get(str(bid), trunk_prev_tod)
            if prev in TIME_OF_DAY_ORDER and TIME_OF_DAY_ORDER[tod] < TIME_OF_DAY_ORDER[prev]:
                time_progression_valid = False
                errors.append(
                    f"Time-of-day reversal on Branch {bid} Page {pno}: '{tod}' cannot follow '{prev}'."
                )
            branch_prev_tod[str(bid)] = tod
            if TIME_OF_DAY_ORDER[tod] > branch_exit_max_rank:
                branch_exit_max_rank = TIME_OF_DAY_ORDER[tod]
                branch_exit_tod = tod
        else:
            prev = trunk_prev_tod
            if branch_exit_tod in TIME_OF_DAY_ORDER:
                if prev not in TIME_OF_DAY_ORDER or TIME_OF_DAY_ORDER[branch_exit_tod] > TIME_OF_DAY_ORDER[prev]:
                    prev = branch_exit_tod
                branch_exit_tod = None
                branch_exit_max_rank = -1
            if prev in TIME_OF_DAY_ORDER and TIME_OF_DAY_ORDER[tod] < TIME_OF_DAY_ORDER[prev]:
                time_progression_valid = False
                errors.append(
                    f"Time-of-day reversal on Page {pno}: '{tod}' cannot follow '{prev}'."
                )
            trunk_prev_tod = tod

    elem_refs = list(storyboard.get("element_references") or [])
    pages_with_refs = sum(1 for p in pages if p.get("element_references"))

    stats = {
        "page_count": len(pages),
        "expected_pages": target_n,
        "prompts_complete": f"{prompts_complete}/{len(pages)}",
        "aspect_ratio": layout.get("aspect_ratio", ""),
        "target_dimensions": f"{layout.get('target_width', '')}x{layout.get('target_height', '')}",
        "split_type": layout.get("split_type", ""),
        "safety_flags_count": len(safety_flags),
        "time_progression_valid": time_progression_valid,
        "has_character_sheet_prompt": sheet_ok,
        "element_references_count": len(elem_refs),
        "pages_with_element_refs": pages_with_refs,
    }

    stage2_compliance = {
        "stage": 2,
        "name": "pre_illustration_safety",
        "passed": len(safety_flags) == 0,
        "flags": safety_flags,
        "rules_checked": [r[0] for r in _SAFETY_RULES],
    }

    return {
        "passed": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "safety_flags": safety_flags,
        "stage2_compliance": stage2_compliance,
        "stats": stats,
    }


def make_base_storyboard(story: Dict[str, Any], page_count: int, provider_name: str, source_mode: str) -> Dict[str, Any]:
    return {
        "story_id": story.get("story_id") or "citytales-story",
        "theme": story.get("theme") or "",
        "age_band": story.get("age_band") or "3-6",
        "target_languages": list(story.get("target_languages") or ["zh-TW", "en"]),
        "title": copy.deepcopy(story.get("title") or {}),
        "provider": provider_name,
        "source_mode": source_mode,
        "page_count": page_count,
        "comic_layout": copy.deepcopy(COMIC_PANEL_LAYOUT),
        "image_style": copy.deepcopy(DEFAULT_IMAGE_STYLE),
        "character_sheet_prompt": build_character_sheet_prompt(),
        "characters": copy.deepcopy(DEFAULT_CHARACTERS),
        "element_references": [],
        "pages": [],
    }
