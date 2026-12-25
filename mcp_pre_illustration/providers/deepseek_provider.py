"""DeepSeek JSON-mode provider for MCP: pre-illustration.

Plans EXACTLY 8 two-panel vertical comic pages (upper + lower panels) from an
MCP: story JSON, then deterministically composes each locked 0.65:1 prompt in
Python so childish/colourful/cartoon style and Ben/Mommy Bao anchors are 100%
guaranteed.
"""

from __future__ import annotations

import copy
import json
import os
import re
import time
from typing import Any, Dict, List

from ..image_search import enrich_storyboard_with_element_images
from ..schema import (
    COMIC_NEGATIVE_PROMPT,
    COMIC_PANEL_LAYOUT,
    TIME_OF_DAY_ORDER,
    compose_two_panel_comic_prompt,
    infer_time_of_day,
    make_base_storyboard,
    validate_comic_prompts,
)
from .base import PreIllustrationProvider, PreIllustrationRequest

DEFAULT_BASE_URL = "https://api.deepseek.com/v1/chat/completions"
DEFAULT_MODEL = "deepseek-chat"

_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)
_TRAILING_COMMA_RE = re.compile(r",\s*([}\]])")


def _parse_json_lenient(content: str) -> Dict[str, Any]:
    """Parse JSON robustly after stripping markdown fences, stray prose, and trailing commas."""
    text = (content or "").strip()
    if text.startswith("```"):
        text = _FENCE_RE.sub("", text).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        text = text[start : end + 1]
    text = _TRAILING_COMMA_RE.sub(r"\1", text)
    return json.loads(text)


class DeepSeekPreIllustrationProvider(PreIllustrationProvider):
    name = "deepseek"

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float = 120.0,
        max_retries: int = 2,
    ) -> None:
        self.api_key = (api_key if api_key is not None else os.getenv("DEEPSEEK_API_KEY", "")).strip()
        self.base_url = (base_url or os.getenv("DEEPSEEK_BASE_URL", DEFAULT_BASE_URL)).strip()
        self.model = (model or os.getenv("DEEPSEEK_MODEL", DEFAULT_MODEL)).strip()
        self.timeout = timeout
        self.max_retries = max(0, int(max_retries))

    def _require_key(self) -> None:
        if not self.api_key:
            raise RuntimeError(
                "DEEPSEEK_API_KEY is not set. Set DEEPSEEK_API_KEY and PRE_ILLUSTRATION_PROVIDER=deepseek, "
                "or pass provider='mock' to generate all 8 comic prompts offline."
            )

    def build_messages(self, req: PreIllustrationRequest) -> List[Dict[str, str]]:
        target_n = max(1, int(req.page_count or 8))
        system_prompt = (
            "You are a children's picture-book storyboard director for CityTales. "
            f"Convert the provided story JSON into EXACTLY {target_n} vertical 0.65:1 (832x1280) "
            "2-PANEL SPLIT COMIC PAGES (each page has an UPPER PANEL and a LOWER PANEL). "
            "Return STRICT COMPACT valid JSON only (minimal whitespace, no pretty-printing, no markdown fences).\n"
            "NEVER use unescaped straight double quotes (\") inside JSON string values.\n"
            "Rules:\n"
            f"  - Produce EXACTLY {target_n} pages numbered 1..{target_n}.\n"
            "  - Every page stars Ben (小包, 5yo boy) and Mommy Bao (包媽媽, his loving mother).\n"
            "  - Each panel shows AT MOST ONE Ben and ONE Mommy Bao (never duplicate Ben or Mommy Bao, no twins). "
            "If a supporting shopkeeper, tea master, chef, or artisan holds or pours an object, explicitly describe "
            "that person's FULL upper body (head, shoulders, torso, and attached arms) standing visibly behind the counter or table.\n"
            "  - CHARACTER SCALE & GROUNDING: Keep natural human scale relative to bridges, railings, buildings, boats, and vehicles "
            "(Mommy Bao ~1.6x Ben's height). Ground BOTH characters on the same solid surface (never giant, never floating over water, never clipped through planks).\n"
            "  - PHYSICAL GROUNDING & FULL-BODY ANATOMY: NEVER write 'close-up of a hand', 'a hand holds/pours...', or cropped-arm shots. "
            "Every hand or arm in a panel MUST connect visibly to a full character's shoulders, torso, and head inside the frame (use medium waist-up or full-body shots). "
            "ZERO floating or levitating objects: every cup, teapot, tea strainer, utensil, plate, food item, bag, or prop MUST rest solidly on a visible table/counter/tray/ground, "
            "hang from a visible ceiling string/hook, or be held directly by a clearly visible character's attached hand. NO thought bubbles or detached floating food icons.\n"
            "  - TIME-OF-DAY CONTINUITY: Assign `time_of_day` in monotonic non-decreasing order "
            "('morning' -> 'daytime' -> 'afternoon' -> 'sunset' -> 'evening_night'); NEVER put morning/daytime/sunset after evening_night. "
            "Both panels on the same page MUST share the same time-of-day sky and lighting.\n"
            "  - UPPER PANEL = setup/establishing beat; LOWER PANEL = reaction/action/interaction beat.\n"
            "  - Childish, colourful 2D cartoon mood; ALL actions must be child-safe (NO climbing high towers or hazards).\n"
            "  - STRICT ZERO-TEXT VISUALS: NEVER describe shop signboards, restaurant signs, neon signs, menu boards, "
            "wall posters, plaques, nameplates, banners with writing, or any visible words/letters/Chinese characters/numbers "
            "in upper_panel or lower_panel. Depict shops and buildings with blank colourful awnings, clean tile facades, "
            "decorative lanterns, or simple picture icons only.\n"
            "  - BRANCH PRESERVATION: When source_story_pages contain branch_id 'A' and branch_id 'B' pages, "
            "you MUST preserve BOTH at least one 'A' spread AND at least one 'B' spread, plus shared ending "
            "spread(s) with branch_id=null at the end. NEVER overwrite 'B' with 'A', drop 'B', or put branch_id on the ending.\n"
            "  - NO text, NO letters, NO speech bubbles, NO panel numbers inside panel descriptions."
        )

        compact_pages = [
            {
                "scene_id": p.get("scene_id"),
                "branch_id": p.get("branch_id"),
                "speaker": p.get("speaker"),
                "illustration_brief": p.get("illustration_brief"),
                "full_text_en": (p.get("full_text") or {}).get("en", ""),
                "full_text_zh": (p.get("full_text") or {}).get("zh-TW", ""),
                "image_text": p.get("image_text") or {},
            }
            for p in (req.story.get("pages") or [])
        ]

        user_prompt = json.dumps(
            {
                "theme": req.story.get("theme"),
                "age_band": req.story.get("age_band", "3-6"),
                "target_page_count": target_n,
                "comic_layout": COMIC_PANEL_LAYOUT,
                "source_story_pages": compact_pages,
                "required_json_shape": {
                    "pages": [
                        {
                            "page_no": 1,
                            "source_scene_id": "string",
                            "branch_id": "optional 'A'|'B'|null",
                            "speaker": "narrator|char_ben|char_mom",
                            "time_of_day": "morning|daytime|afternoon|sunset|evening_night",
                            "upper_panel": {"camera_shot": "string", "action": "English visual description", "mood": "string"},
                            "lower_panel": {"camera_shot": "string", "action": "English visual description", "mood": "string"},
                        }
                    ]
                },
            },
            ensure_ascii=False,
            indent=2,
        )

        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

    def build_payload(self, req: PreIllustrationRequest) -> Dict[str, Any]:
        return {
            "model": self.model,
            "messages": self.build_messages(req),
            "temperature": 0.6,
            "max_tokens": 8192,
            "response_format": {"type": "json_object"},
        }

    def parse_response_content(self, content: str, req: PreIllustrationRequest) -> Dict[str, Any]:
        target_n = max(1, int(req.page_count or 8))
        raw = _parse_json_lenient(content)
        storyboard = make_base_storyboard(
            story=req.story,
            page_count=target_n,
            provider_name=self.name,
            source_mode=f"deepseek:{self.model}",
        )
        langs = storyboard["target_languages"]
        src_pages = list(req.story.get("pages") or [])
        src_by_scene = {p.get("scene_id"): p for p in src_pages if p.get("scene_id")}

        pages: List[Dict[str, Any]] = []
        trunk_prev_tod: str | None = None
        branch_prev_tod: Dict[str, str | None] = {}
        branch_exit_tod: str | None = None

        for idx, p in enumerate(raw.get("pages") or [], start=1):
            scene_id = p.get("source_scene_id") or f"p_{idx:02d}"
            src = src_by_scene.get(scene_id) or (src_pages[idx - 1] if idx - 1 < len(src_pages) else {})
            speaker = p.get("speaker") or src.get("speaker") or "narrator"
            bid = p.get("branch_id", src.get("branch_id"))
            upper = p.get("upper_panel") or {"camera_shot": "wide cheerful shot", "action": "Ben and Mommy Bao arrive happily.", "mood": "bright"}
            lower = p.get("lower_panel") or {"camera_shot": "medium close-up", "action": "Ben smiles warmly beside Mommy Bao.", "mood": "joyful"}

            if bid:
                prev_tod = branch_prev_tod.get(str(bid), trunk_prev_tod)
            else:
                prev_tod = trunk_prev_tod
                if branch_exit_tod in TIME_OF_DAY_ORDER:
                    if prev_tod not in TIME_OF_DAY_ORDER or TIME_OF_DAY_ORDER[branch_exit_tod] > TIME_OF_DAY_ORDER[prev_tod]:
                        prev_tod = branch_exit_tod
                    branch_exit_tod = None

            model_tod = str(p.get("time_of_day") or "").strip()
            if model_tod in TIME_OF_DAY_ORDER:
                tod = model_tod
                if prev_tod in TIME_OF_DAY_ORDER and TIME_OF_DAY_ORDER[tod] < TIME_OF_DAY_ORDER[prev_tod]:
                    tod = prev_tod
            else:
                cue_text = " ".join([str(upper.get("action") or ""), str(lower.get("action") or ""), str((src.get("full_text") or {}).get("zh-TW") or "")])
                tod = infer_time_of_day(cue_text, page_index=idx - 1, total_pages=target_n, prev_time=prev_tod)

            if bid:
                branch_prev_tod[str(bid)] = tod
                if branch_exit_tod not in TIME_OF_DAY_ORDER or TIME_OF_DAY_ORDER[tod] > TIME_OF_DAY_ORDER[branch_exit_tod]:
                    branch_exit_tod = tod
            else:
                trunk_prev_tod = tod

            pages.append(
                {
                    "page_no": idx,
                    "source_scene_id": scene_id,
                    "branch_id": bid,
                    "speaker": speaker,
                    "time_of_day": tod,
                    "upper_panel": upper,
                    "lower_panel": lower,
                    "overlay_text": {lang: str((src.get("image_text") or {}).get(lang) or "") for lang in langs},
                    "overlay_render_style": "speech_bubble" if speaker in ("char_ben", "char_mom") else "caption_card",
                    "narration_snippet": {lang: str((src.get("full_text") or {}).get(lang) or "") for lang in langs},
                    "image_prompt": compose_two_panel_comic_prompt(upper, lower, include_mom=True, time_of_day=tod),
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

    def _call_api(self, payload: Dict[str, Any]) -> str:
        self._require_key()
        import httpx

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        last_err: Exception | None = None
        with httpx.Client(timeout=self.timeout) as client:
            for attempt in range(self.max_retries + 1):
                try:
                    resp = client.post(self.base_url, headers=headers, json=payload)
                    if resp.status_code in (429, 500, 502, 503, 504) and attempt < self.max_retries:
                        time.sleep(1.5 * (attempt + 1))
                        continue
                    resp.raise_for_status()
                    return resp.json()["choices"][0]["message"]["content"]
                except httpx.TimeoutException as exc:
                    last_err = exc
                    if attempt < self.max_retries:
                        time.sleep(1.5 * (attempt + 1))
                        continue
                    raise
        raise RuntimeError(f"DeepSeek API request failed: {last_err}")

    def _call_json(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        last_err: Exception | None = None
        cur_payload = dict(payload)
        for attempt in range(self.max_retries + 1):
            raw = self._call_api(cur_payload)
            try:
                return _parse_json_lenient(raw)
            except json.JSONDecodeError as exc:
                last_err = exc
                if attempt < self.max_retries:
                    cur_payload["temperature"] = 0.35
                    continue
        assert last_err is not None
        raise last_err

    def generate_prompts(self, req: PreIllustrationRequest) -> Dict[str, Any]:
        payload = self.build_payload(req)
        last_err: Exception | None = None
        for attempt in range(self.max_retries + 1):
            raw = self._call_api(payload)
            try:
                return self.parse_response_content(raw, req)
            except json.JSONDecodeError as exc:
                last_err = exc
                if attempt < self.max_retries:
                    payload = dict(payload, temperature=0.35)
                    continue
        assert last_err is not None
        raise last_err

    def revise_page_prompt(
        self,
        storyboard: Dict[str, Any],
        page_no: int,
        instruction: str,
    ) -> Dict[str, Any]:
        self._require_key()
        pages = list(storyboard.get("pages") or [])
        target = next((p for p in pages if int(p.get("page_no", -1)) == int(page_no)), None)
        if target is None:
            raise ValueError(f"Comic page {page_no} not found (1..{len(pages)}).")

        payload = {
            "model": self.model,
            "temperature": 0.5,
            "max_tokens": 2048,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Revise ONLY `upper_panel` and `lower_panel` for this 2-panel children's comic page. "
                        "Keep actions child-safe, NO text/bubbles. "
                        "Keep all hands attached to visible full characters' bodies and all objects physically grounded (no floating items, no disembodied hands, no thought bubbles). "
                        "Return strict JSON with keys `upper_panel` and `lower_panel`."
                    ),
                },
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "page_no": page_no,
                            "instruction": instruction,
                            "current_upper": target.get("upper_panel"),
                            "current_lower": target.get("lower_panel"),
                        },
                        ensure_ascii=False,
                    ),
                },
            ],
        }
        patch = self._call_json(payload)
        updated = copy.deepcopy(storyboard)
        for p in updated.get("pages") or []:
            if int(p.get("page_no", -1)) == int(page_no):
                p["upper_panel"] = patch.get("upper_panel", p["upper_panel"])
                p["lower_panel"] = patch.get("lower_panel", p["lower_panel"])
                p["image_prompt"] = compose_two_panel_comic_prompt(
                    p["upper_panel"],
                    p["lower_panel"],
                    include_mom=True,
                    time_of_day=p.get("time_of_day"),
                )
                p["negative_prompt"] = COMIC_NEGATIVE_PROMPT
                p["revision_note"] = instruction.strip()
                break
        updated["validation"] = validate_comic_prompts(updated)
        return updated
