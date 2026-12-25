"""Offline deterministic MockPreIllustrationProvider.

Normalizes ANY MCP: story output into exact N (default 8) vertical 0.65:1
2-panel split-comic prompts (UPPER PANEL + LOWER PANEL), starring Ben (小包)
and Mommy Bao (包媽媽) in childish, colourful 2D cartoon style.
"""

from __future__ import annotations

import copy
import re
from typing import Any, Dict, List

from ..image_search import enrich_storyboard_with_element_images
from ..schema import (
    COMIC_NEGATIVE_PROMPT,
    TIME_OF_DAY_ORDER,
    compose_two_panel_comic_prompt,
    infer_time_of_day,
    make_base_storyboard,
    validate_comic_prompts,
)
from .base import PreIllustrationProvider, PreIllustrationRequest


def _split_brief_into_two_beats(brief: str, fallback_text: str, is_choice: bool = False) -> tuple[Dict[str, str], Dict[str, str]]:
    """Derive distinct, complementary upper (setup) & lower (reaction) comic panels."""
    clean_brief = (brief or fallback_text or "Cheerful Hong Kong storybook scene").strip()
    parts = [p.strip(" ,.;") for p in re.split(r"[;.]\s+", clean_brief) if p.strip(" ,.;")]

    if len(parts) >= 2:
        upper_action = parts[0] + "."
        lower_action = "; ".join(parts[1:]) + "."
    else:
        upper_action = f"Establishing view of the setting: {clean_brief}."
        if is_choice:
            lower_action = (
                "Ben looks excitedly left and right holding Mommy Bao's hand, thinking happily about which path to pick next."
            )
        else:
            lower_action = (
                "Ben smiles brightly looking at Mommy Bao, who nods warmly and points toward the joyful cultural detail."
            )

    upper = {
        "camera_shot": "wide cheerful establishing shot",
        "action": upper_action,
        "mood": "bright, inviting, and playful",
    }
    lower = {
        "camera_shot": "medium close-up expressive shot" if not is_choice else "playful split-path reaction shot",
        "action": lower_action,
        "mood": "curious and excited" if is_choice else "warm, happy, and wonder-filled",
    }
    return upper, lower


def _make_story_isle_epilogue_page(theme: str, langs: List[str], prev_time_of_day: str = "sunset") -> Dict[str, Any]:
    """Closing Page 8 linking the finished story back to Story Isle's growing tree."""
    epilogue_tod = "evening_night" if prev_time_of_day in ("sunset", "evening_night") else prev_time_of_day
    if epilogue_tod == "evening_night":
        upper_panel = {
            "camera_shot": "cozy starry twilight-evening wide shot",
            "action": (
                f"Under a deep indigo-purple starry evening sky with warm glowing lanterns, "
                f"Ben and Mommy Bao walk hand-in-hand at natural human scale along a gentle lantern-lit path "
                f"heading home happily carrying cheerful drawings from {theme}."
            ),
            "mood": "cozy, peaceful, and proud",
        }
        lower_panel = {
            "camera_shot": "magical starry-night storybook panorama",
            "action": (
                "Under the same deep indigo starry night sky with warm lanterns strung overhead on cords, "
                "Story Isle glows amidst gentle turquoise waves with a brand-new vibrant blossoming tree on the green meadow, "
                "and BOTH Ben and Mommy Bao stand side-by-side at natural human scale on the grassy foreground smiling happily."
            ),
            "mood": "magical, hopeful, and radiant",
        }
    else:
        upper_panel = {
            "camera_shot": "warm afternoon wide shot",
            "action": (
                f"Under warm sunny late-afternoon light, Ben and Mommy Bao walk hand-in-hand at natural human scale "
                f"heading home happily carrying cheerful drawings and memories from {theme}."
            ),
            "mood": "cozy, proud, and joyful",
        }
        lower_panel = {
            "camera_shot": "magical storybook panorama",
            "action": (
                "Under the same warm golden-tinted sky, Story Isle sits in sparkling turquoise waves "
                "where a brand-new vibrant blossoming tree sprouts on the green meadow, "
                "with BOTH Ben and Mommy Bao standing side-by-side at natural human scale in the grassy foreground."
            ),
            "mood": "magical, hopeful, and radiant",
        }

    return {
        "source_scene_id": "story_isle_epilogue",
        "branch_id": None,
        "speaker": "narrator",
        "time_of_day": epilogue_tod,
        "upper_panel": upper_panel,
        "lower_panel": lower_panel,
        "overlay_text": {
            lang: (
                "新故事長成大樹！" if lang == "zh-TW"
                else "新故事长成大树！" if lang == "zh-CN"
                else "A new tree grows!" if lang == "en"
                else "Nasce uma nova árvore!"
            )
            for lang in langs
        },
        "narration_snippet": {
            lang: (
                "童畫島又長出一棵新故事樹！" if lang == "zh-TW"
                else "童画岛又长出一棵新故事树！" if lang == "zh-CN"
                else "A bright new tree blooms on Story Isle!" if lang == "en"
                else "Uma nova árvore floresce na ilha!"
            )
            for lang in langs
        },
    }


def _page_to_raw_entry(page: Dict[str, Any], langs: List[str]) -> Dict[str, Any]:
    brief = str(page.get("illustration_brief") or "").strip()
    full_map = page.get("full_text") or {}
    img_map = page.get("image_text") or {}
    fallback_en = str(full_map.get("en") or brief or "Ben and Mommy Bao explore together.")
    is_choice = bool(page.get("choice"))
    upper, lower = _split_brief_into_two_beats(brief, fallback_en, is_choice=is_choice)
    return {
        "source_scene_id": page.get("scene_id") or f"p_{page.get('page_no', '')}",
        "branch_id": page.get("branch_id"),
        "speaker": page.get("speaker") or "narrator",
        "upper_panel": upper,
        "lower_panel": lower,
        "overlay_text": {lang: str(img_map.get(lang) or "") for lang in langs},
        "narration_snippet": {lang: str(full_map.get(lang) or "") for lang in langs},
    }


def _normalize_to_exact_pages(story: Dict[str, Any], target_n: int) -> List[Dict[str, Any]]:
    """Convert any length input story into EXACTLY `target_n` (default 8) comic spreads."""
    langs = list(story.get("target_languages") or ["zh-TW", "en"])
    src_pages = list(story.get("pages") or [])
    theme = str(story.get("theme") or "Hong Kong heritage")

    if not src_pages:
        entries = [_make_story_isle_epilogue_page(theme, langs) for _ in range(target_n)]
        return entries

    entries = [_page_to_raw_entry(p, langs) for p in src_pages]

    # Case 1: Fewer than target_n (e.g., 7-page 3-6 story -> add magical Story Isle Page 8!)
    while len(entries) < target_n:
        if len(entries) == target_n - 1:
            entries.append(_make_story_isle_epilogue_page(theme, langs))
        else:
            # Duplicate & zoom-split the richest middle beat into a discovery spread
            mid_idx = min(len(entries) - 1, 1)
            base = copy.deepcopy(entries[mid_idx])
            base["source_scene_id"] = f"{base['source_scene_id']}_detail"
            base["upper_panel"] = {
                "camera_shot": "medium joyful reaction shot",
                "action": f"Ben points excitedly with sparkling eyes toward a colourful detail of {theme} beside smiling Mommy Bao.",
                "mood": "amazed and lively",
            }
            base["lower_panel"] = {
                "camera_shot": "warm close-up storytelling shot",
                "action": "Mommy Bao bends gently next to Ben to explain the cheerful heritage detail while both smile warmly.",
                "mood": "loving and curious",
            }
            entries.insert(mid_idx + 1, base)

    # Case 2: More than target_n (e.g., 9-page 7-10 story -> fold trailing spreads cleanly into Page 8)
    while len(entries) > target_n:
        last = entries.pop()
        prev = entries[-1]
        prev["lower_panel"] = {
            "camera_shot": last["lower_panel"]["camera_shot"],
            "action": last["upper_panel"]["action"] + " " + last["lower_panel"]["action"],
            "mood": last["lower_panel"]["mood"],
        }
        prev["source_scene_id"] = f"{prev['source_scene_id']}+{last['source_scene_id']}"
        for lang in langs:
            if last["narration_snippet"].get(lang):
                joined = f"{prev['narration_snippet'].get(lang, '')} {last['narration_snippet'][lang]}".strip()
                prev["narration_snippet"][lang] = joined

    return entries


class MockPreIllustrationProvider(PreIllustrationProvider):
    """Deterministic offline 8-page 2-panel comic prompt generator."""

    name = "mock"

    def generate_prompts(self, req: PreIllustrationRequest) -> Dict[str, Any]:
        target_n = max(1, int(req.page_count or 8))
        storyboard = make_base_storyboard(
            story=req.story,
            page_count=target_n,
            provider_name=self.name,
            source_mode="offline_comic_splitter",
        )

        raw_entries = _normalize_to_exact_pages(req.story, target_n)
        pages: List[Dict[str, Any]] = []
        trunk_prev_tod: str | None = None
        branch_prev_tod: Dict[str, str | None] = {}
        branch_exit_tod: str | None = None

        for idx, entry in enumerate(raw_entries, start=1):
            bid = entry.get("branch_id")
            if bid:
                prev_tod = branch_prev_tod.get(str(bid), trunk_prev_tod)
            else:
                prev_tod = trunk_prev_tod
                if branch_exit_tod in TIME_OF_DAY_ORDER:
                    if prev_tod not in TIME_OF_DAY_ORDER or TIME_OF_DAY_ORDER[branch_exit_tod] > TIME_OF_DAY_ORDER[prev_tod]:
                        prev_tod = branch_exit_tod
                    branch_exit_tod = None

            if entry.get("source_scene_id") == "story_isle_epilogue":
                # Keep Page 8 strictly monotonic (evening_night after sunset/evening_night)
                tod = "evening_night" if prev_tod in ("sunset", "evening_night", None) else prev_tod
                if tod == "evening_night" and entry.get("time_of_day") != "evening_night":
                    epi = _make_story_isle_epilogue_page(
                        str(req.story.get("theme") or "Hong Kong heritage"),
                        list(req.story.get("target_languages") or ["zh-TW", "en"]),
                        prev_time_of_day=prev_tod or "sunset",
                    )
                    entry["upper_panel"] = epi["upper_panel"]
                    entry["lower_panel"] = epi["lower_panel"]
            else:
                cue_text = " ".join(
                    [
                        str(entry["upper_panel"].get("action") or ""),
                        str(entry["lower_panel"].get("action") or ""),
                        str((entry.get("narration_snippet") or {}).get("zh-TW") or ""),
                        str((entry.get("narration_snippet") or {}).get("en") or ""),
                    ]
                )
                tod = infer_time_of_day(cue_text, page_index=idx - 1, total_pages=target_n, prev_time=prev_tod)

            if bid:
                branch_prev_tod[str(bid)] = tod
                if branch_exit_tod not in TIME_OF_DAY_ORDER or TIME_OF_DAY_ORDER[tod] > TIME_OF_DAY_ORDER[branch_exit_tod]:
                    branch_exit_tod = tod
            else:
                trunk_prev_tod = tod

            prompt = compose_two_panel_comic_prompt(
                upper_panel=entry["upper_panel"],
                lower_panel=entry["lower_panel"],
                include_mom=True,
                time_of_day=tod,
            )
            pages.append(
                {
                    "page_no": idx,
                    "source_scene_id": entry["source_scene_id"],
                    "branch_id": entry["branch_id"],
                    "speaker": entry["speaker"],
                    "time_of_day": tod,
                    "upper_panel": entry["upper_panel"],
                    "lower_panel": entry["lower_panel"],
                    "overlay_text": entry["overlay_text"],
                    "overlay_render_style": "speech_bubble" if entry["speaker"] in ("char_ben", "char_mom") else "caption_card",
                    "narration_snippet": entry["narration_snippet"],
                    "image_prompt": prompt,
                    "negative_prompt": COMIC_NEGATIVE_PROMPT,
                }
            )

        storyboard["pages"] = pages
        if req.image_search != "none":
            enrich_storyboard_with_element_images(
                storyboard,
                provider=req.image_search,
                default_mode="mock",
                download_dir=req.reference_download_dir,
            )
        storyboard["validation"] = validate_comic_prompts(
            storyboard,
            expected_pages=target_n,
            strict_safety=req.strict_safety,
        )
        return storyboard

    def revise_page_prompt(
        self,
        storyboard: Dict[str, Any],
        page_no: int,
        instruction: str,
    ) -> Dict[str, Any]:
        updated = copy.deepcopy(storyboard)
        pages = list(updated.get("pages") or [])
        target = next((p for p in pages if int(p.get("page_no", -1)) == int(page_no)), None)
        if target is None:
            raise ValueError(f"Comic page {page_no} not found (1..{len(pages)}).")

        low = (instruction or "").strip().lower()
        note = (instruction or "").strip()

        if any(k in low for k in ("safe", "安全", "climb", "ground", "fence")):
            target["upper_panel"]["action"] = (
                "Ben and Mommy Bao stand happily behind a safe pastel viewing fence smiling up at the colourful festival scene."
            )
            target["lower_panel"]["action"] = (
                "Mommy Bao holds Ben's hand warmly as they admire the joyful celebration safely from the ground together."
            )
        elif any(k in low for k in ("upper", "top", "上格", "上面")):
            target["upper_panel"]["action"] = f"{target['upper_panel']['action']} ({note})".strip()
        elif any(k in low for k in ("lower", "bottom", "下格", "下面")):
            target["lower_panel"]["action"] = f"{target['lower_panel']['action']} ({note})".strip()
        else:
            target["lower_panel"]["action"] = f"{target['lower_panel']['action']} ({note})".strip()

        target["revision_note"] = note
        target["image_prompt"] = compose_two_panel_comic_prompt(
            upper_panel=target["upper_panel"],
            lower_panel=target["lower_panel"],
            include_mom=True,
            time_of_day=target.get("time_of_day"),
        )
        target["negative_prompt"] = COMIC_NEGATIVE_PROMPT
        updated["pages"] = pages
        updated["validation"] = validate_comic_prompts(updated)
        return updated
