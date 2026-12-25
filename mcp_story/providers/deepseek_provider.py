"""DeepSeek API provider (OpenAI-compatible JSON mode) for MCP: story.

Ready to activate later by setting:
  DEEPSEEK_API_KEY=sk-...
  STORY_PROVIDER=deepseek

Optionally override:
  DEEPSEEK_BASE_URL=https://api.deepseek.com/v1/chat/completions
  DEEPSEEK_MODEL=deepseek-chat
"""

from __future__ import annotations

import json
import os
import re
import time
from typing import Any, Dict, List

from ..config import (
    DEFAULT_IMAGE_LAYOUT,
    DEFAULT_IMAGE_STYLE,
    build_page_overlay_spec,
    build_visual_bible,
    compose_page_image_prompt,
    get_canonical_characters,
)
from ..quiz import build_offline_quiz, validate_quiz
from ..schema import (
    AGE_BAND_RULES,
    compile_story_views,
    normalize_age_band,
    normalize_languages,
    truncate_overlay_text,
    validate_story,
)
from .base import StoryProvider, StoryRequest
from ..web_search import search_cultural_facts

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


class DeepSeekStoryProvider(StoryProvider):
    """Calls DeepSeek Chat Completions with structured JSON output."""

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
                "DEEPSEEK_API_KEY is not set. Set DEEPSEEK_API_KEY and STORY_PROVIDER=deepseek "
                "to use the DeepSeek API, or pass provider='mock' to run offline without an API key."
            )

    def build_messages(self, req: StoryRequest) -> List[Dict[str, str]]:
        langs = normalize_languages(req.target_languages)
        age_band = normalize_age_band(req.age_band)
        rules = AGE_BAND_RULES[age_band]

        system_prompt = (
            "You are a Hong Kong children's picture-book writer for the CityTales AI Agent. "
            "Write warm, culturally accurate, easy-to-understand stories suitable for young children. "
            "Always return STRICT COMPACT valid JSON only (minimal whitespace, no pretty-printing, no markdown fences). "
            "NEVER use unescaped straight double quotes (\") inside JSON string values; "
            "use 「...」 (zh-TW), “...” (zh-CN), '...' (en), and «...» (pt) for dialogue. "
            "You MUST produce TWO distinct text versions for EVERY target language:\n"
            "  1) `full_text` per page (the complete read-aloud / TTS narrative, assembled into `whole_story`).\n"
            "  2) `image_text` per page (a SHORT, punchy overlay caption placed on top of the illustration, "
            "strictly shorter than `full_text` and strictly within the age-band length limit).\n"
            "Locked Cast & Visual Style rules (MANDATORY — never invent different protagonists):\n"
            "  - Protagonist: 小包 (zh-TW/zh-CN) / Ben (en/pt), id='char_ben'.\n"
            "  - Companion/Mother: 包媽媽 (zh-TW) / 包妈妈 (zh-CN) / Mommy Bao (en) / Mamã Bao (pt), id='char_mom'.\n"
            "  - Every story MUST star 小包 (Ben) exploring with his mom 包媽媽 (Mommy Bao).\n"
            "  - Every `illustration_brief` must describe cheerful scenes suited for a childish, colourful, cartoon picture book "
            "framed as a vertical 0.65:1 portrait (832x1280) with clean uncluttered space in the bottom 22% for text overlay, "
            "with NO text and NO drawn speech bubbles inside the image.\n"
            "Accuracy, Safety & Quality rules:\n"
            "  - Ground ALL cultural, historical, and festival details strictly in `verified_cultural_facts` when provided. "
            "Do not invent dates, names, or rituals.\n"
            "  - CULTURAL TERMINOLOGY ACCURACY: ALWAYS use the authentic heritage nouns in `verified_terminology.preferred_terms` "
            "and `verified_cultural_facts` — NEVER simplify or substitute generic words from `verified_terminology.avoid_terms` "
            "(for example, for 長洲太平清醮 ALWAYS write 平安包 / Ping On bun, NEVER 麵包 / bread, even for ages 3–6).\n"
            "  - Keep every character action child-safe for the target age band (e.g., never let young children climb "
            "tall bamboo bun towers or attempt risky unsupervised acts; show safe viewing or craft participation instead).\n"
            "  - For language 'pt', use European/Macau Portuguese (pt-PT) phrasing.\n"
            "  - Assign UNIQUE sequential `page_no` integers (1, 2, 3, ...) across every entry in `pages`, including branches.\n"
            "  - Keep sentences simple, positive, and age-appropriate. Avoid stereotypes.\n"
            "  - NATURAL HUMAN STORYTELLING (NO AI CLICHÉS OR EMPTY METAPHORS): Write concrete, natural children's sentences "
            "describing real sights, sounds, actions, and everyday parent-child talk. NEVER use hollow similes or AI cliché phrases "
            "such as 「像小星星一樣」「像彩虹一樣」「像一幅會動的畫」「好像會跳舞一樣」「像站在水上的小鄰居」「眼睛亮晶晶」"
            "「空氣裡充滿了期待」「心裡暖暖的」「最喜歡的回憶」「文化寶藏」. Do NOT repeat identical text between pages 7 and 8. "
            "Prefer 「揮動水袖」 over 「甩著水袖」 for clean Cantonese TTS.\n"
            "  - When `age_band` is '7-10', include a concise verified `cultural_fact` object on every page "
            "({text:{lang: '1-2 sentence fact strictly in that language'}, source:{lang: 'short localized source name'}}). "
            "NEVER put English text inside zh-TW/zh-CN or Chinese text inside en/pt."
        )

        branch_instruction = (
            "MANDATORY 8-PAGE BRANCHING BLUEPRINT (follow EXACTLY, no exceptions):\n"
            "  - Pages 1, 2, 3 (branch_id: null): Trunk setup & discovery introducing the main topic.\n"
            "  - Page 4 (branch_id: null, WITH choice object): Interactive choice offering TWO options with "
            "target_branch_id 'A' and 'B'.\n"
            "    STRICT NON-REDUNDANCY RULE: Neither Option A nor Option B may repeat ANY activity, craft, food, "
            "or sight already shown on Pages 1–3! Both options MUST be TWO DIFFERENT BRAND-NEW things not yet "
            "shown earlier in the story (e.g., if Pages 1–3 already showed 拉茶, do NOT offer 先看拉茶 — instead "
            "offer two new companions like 先試菠蘿油 vs 先試西多士).\n"
            "  - Page 5 (branch_id: 'A'): Branch A scene exploring Option A ONLY.\n"
            "  - Page 6 (branch_id: 'B'): Branch B scene exploring Option B ONLY.\n"
            "  - Pages 7 and 8 (branch_id: null): Shared warm ending & takeaway reached by BOTH branches. "
            "NEVER put branch_id on Pages 7 or 8."
            if req.include_branch
            else "Do not include branching choices."
        )
        effective_target_pages = 8 if req.include_branch else rules["target_pages"]

        facts_payload: List[Dict[str, str]] = []
        terminology_payload: Dict[str, Any] = {"preferred_terms": [], "avoid_terms": []}
        if isinstance(req.cultural_sources, dict):
            if isinstance(req.cultural_sources.get("terminology"), dict):
                terminology_payload = dict(req.cultural_sources["terminology"])
            for s in (req.cultural_sources.get("sources") or [])[:5]:
                if s.get("snippet"):
                    facts_payload.append(
                        {
                            "title": s.get("title", ""),
                            "fact": s.get("snippet", ""),
                            "url": s.get("url", ""),
                        }
                    )

        user_prompt = json.dumps(
            {
                "task": "Outline and write a multilingual interactive city culture picture book.",
                "theme": req.theme,
                "target_languages": langs,
                "age_band": age_band,
                "tone": req.tone,
                "target_pages": effective_target_pages,
                "branching": branch_instruction,
                "locked_characters": get_canonical_characters(langs),
                "locked_image_style": DEFAULT_IMAGE_STYLE,
                "locked_image_layout": DEFAULT_IMAGE_LAYOUT,
                "verified_cultural_facts": facts_payload,
                "verified_terminology": terminology_payload,
                "length_constraints": {
                    "cjk_image_text_max_chars": rules["image_text_max_cjk"],
                    "latin_image_text_max_words": rules["image_text_max_words"],
                    "cjk_max_sentence_chars": rules["full_text_max_sentence_cjk"],
                    "latin_max_sentence_words": rules["full_text_max_sentence_words"],
                },
                "required_json_shape": {
                    "story_id": "string-slug",
                    "theme": req.theme,
                    "age_band": age_band,
                    "target_languages": langs,
                    "include_branch": req.include_branch,
                    "title": {lang: "string" for lang in langs},
                    "outline": {
                        "hook": {lang: "string" for lang in langs},
                        "setting": {lang: "string" for lang in langs},
                        "journey": {lang: "string" for lang in langs},
                        "choice_moment": {lang: "string" for lang in langs},
                        "takeaway": {lang: "string" for lang in langs},
                    },
                    "pages": [
                        {
                            "page_no": 1,
                            "scene_id": "s_01",
                            "speaker": "narrator|char_id",
                            "branch_id": "optional 'A' or 'B'",
                            "illustration_brief": "clear visual description with no text inside image",
                            "full_text": {lang: "complete easy-to-understand page narrative" for lang in langs},
                            "image_text": {lang: "SHORT overlay caption" for lang in langs},
                            "cultural_fact": (
                                {
                                    "text": {lang: "1-2 sentence verified fact strictly in this language" for lang in langs},
                                    "source": {lang: "localized source name" for lang in langs},
                                }
                                if age_band == "7-10"
                                else None
                            ),
                            "choice": "optional {prompt, options:[{id, label, target_branch_id}]}",
                        }
                    ],
                },
            },
            ensure_ascii=False,
            indent=2,
        )

        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

    def build_payload(self, req: StoryRequest) -> Dict[str, Any]:
        return {
            "model": self.model,
            "messages": self.build_messages(req),
            "temperature": 0.7,
            "max_tokens": 8192,
            "response_format": {"type": "json_object"},
        }

    def parse_response_content(self, content: str, req: StoryRequest) -> Dict[str, Any]:
        """Parse DeepSeek JSON string, enforce overlay budgets, compile dual views, validate."""
        langs = normalize_languages(req.target_languages)
        age_band = normalize_age_band(req.age_band)
        data = _parse_json_lenient(content)
        data["provider"] = self.name
        data["source_mode"] = f"deepseek:{self.model}"
        data["theme"] = req.theme
        data["age_band"] = age_band
        data["target_languages"] = langs
        data["include_branch"] = req.include_branch

        # Always lock canonical Ben & Mommy Bao cast + childish, colourful, cartoon visual bible
        data["characters"] = get_canonical_characters(langs)
        data["visual_bible"] = build_visual_bible(langs)

        # Normalize sequential unique page numbers, image prompts & defensive overlay truncation
        for idx, p in enumerate(data.get("pages") or [], start=1):
            p["page_no"] = idx
            if not p.get("scene_id"):
                p["scene_id"] = f"s_{idx:02d}"
            p["image_prompt"] = compose_page_image_prompt(
                str(p.get("illustration_brief") or ""),
                speaker=str(p.get("speaker") or "narrator"),
                include_mom=True,
            )
            p["overlay_layout"] = build_page_overlay_spec(str(p.get("speaker") or "narrator"))
            img_map = p.get("image_text") or {}
            for lang in langs:
                if lang in img_map and img_map[lang]:
                    img_map[lang] = truncate_overlay_text(img_map[lang], lang, age_band)
            p["image_text"] = img_map

        if req.cultural_sources is not None:
            data["cultural_sources"] = req.cultural_sources

        compiled = compile_story_views(data)
        if not isinstance(compiled.get("quiz"), dict) or not (compiled["quiz"].get("questions")):
            compiled["quiz"] = build_offline_quiz(
                compiled,
                num_questions=(4 if age_band == "7-10" else 3),
                age_band=age_band,
            )
        compiled["validation"] = validate_story(compiled)
        return compiled

    def generate_quiz(
        self,
        story: Dict[str, Any],
        num_questions: int | None = None,
        age_band: str | None = None,
    ) -> Dict[str, Any]:
        self._require_key()
        langs = list(story.get("target_languages") or ["zh-TW", "en"])
        band = normalize_age_band(age_band or story.get("age_band"))
        default_n = 4 if band == "7-10" else 3
        count = max(1, min(5, int(num_questions if num_questions is not None else default_n)))
        option_ids = "'a'|'b'|'c'|'d'" if band == "7-10" else "'a'|'b'|'c'"
        payload = {
            "model": self.model,
            "temperature": 0.4,
            "max_tokens": 4096,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "system",
                    "content": (
                        f"Create EXACTLY {count} cheerful, culturally accurate multiple-choice quiz questions "
                        f"tailored for ages {band} based strictly on the provided story and cultural facts. "
                        "Return STRICT JSON with keys `badge` ({id, title:{lang}}) and `questions` "
                        f"([{{id, question:{{lang}}, options:[{{id:{option_ids}, label:{{lang}}}}], correct_option_id, explanation:{{lang}}}}]). "
                        "NEVER use unescaped straight double quotes (\") inside JSON string values; "
                        "use 「...」 (zh-TW), “...” (zh-CN), '...' (en), and «...» (pt) for dialogue. "
                        "Use European Portuguese (pt-PT) for 'pt'."
                    ),
                },
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "theme": story.get("theme"),
                            "age_band": band,
                            "target_languages": langs,
                            "whole_story": story.get("whole_story"),
                            "cultural_sources": (story.get("cultural_sources") or {}).get("sources", [])[:3],
                        },
                        ensure_ascii=False,
                    ),
                },
            ],
        }
        try:
            parsed = self._call_json(payload)
        except json.JSONDecodeError:
            return build_offline_quiz(story, num_questions=count, age_band=band)
        errs, _ = validate_quiz(parsed, langs)
        if errs:
            return build_offline_quiz(story, num_questions=count, age_band=band)
        parsed["theme"] = story.get("theme")
        parsed["age_band"] = band
        return parsed

    def _call_api(self, payload: Dict[str, Any]) -> str:
        self._require_key()
        try:
            import httpx
        except ImportError as exc:
            raise RuntimeError("httpx is required for DeepSeekStoryProvider. Run: pip install httpx") from exc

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
                    body = resp.json()
                    choice = body["choices"][0]
                    content = choice["message"]["content"]
                    if choice.get("finish_reason") == "length":
                        # Let callers detect/retry if truncated JSON fails parsing
                        try:
                            _parse_json_lenient(content)
                        except json.JSONDecodeError as exc:
                            raise ValueError(
                                f"DeepSeek response truncated at max_tokens ({payload.get('max_tokens')}); retry with shorter output."
                            ) from exc
                    return content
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

    def generate_story(self, req: StoryRequest) -> Dict[str, Any]:
        # Ground with live web search automatically unless caller disabled or pre-supplied sources
        sources = req.cultural_sources
        if sources is None:
            if req.use_web_search:
                try:
                    sources = search_cultural_facts(
                        theme=req.theme,
                        provider=req.search_provider,
                        default_mode="live",
                    )
                except Exception as exc:
                    sources = {
                        "theme": req.theme,
                        "provider": "live_web",
                        "search_used": False,
                        "queries": [],
                        "sources": [],
                        "warnings": [f"Web search error: {exc}"],
                    }
            else:
                sources = search_cultural_facts(theme=req.theme, provider="none")

        grounded_req = StoryRequest(
            theme=req.theme,
            target_languages=req.target_languages,
            age_band=req.age_band,
            include_branch=req.include_branch,
            tone=req.tone,
            use_web_search=req.use_web_search,
            search_provider=req.search_provider,
            cultural_sources=sources,
        )
        payload = self.build_payload(grounded_req)
        last_err: Exception | None = None
        story_out: Dict[str, Any] | None = None
        for attempt in range(self.max_retries + 1):
            raw_content = self._call_api(payload)
            try:
                story_out = self.parse_response_content(raw_content, grounded_req)
                break
            except json.JSONDecodeError as exc:
                last_err = exc
                if attempt < self.max_retries:
                    payload = dict(payload, temperature=0.35)
                    continue
        if story_out is None:
            assert last_err is not None
            raise last_err

        # Structural branch integrity & post-branch ending repair (1 retry if missing A/B or shared ending)
        if grounded_req.include_branch:
            b_issue = self._check_branch_structure(story_out)
            if b_issue:
                repair_messages = self.build_messages(grounded_req) + [
                    {
                        "role": "user",
                        "content": (
                            f"PREVIOUS DRAFT FAILED BRANCH VALIDATION: {b_issue}. "
                            "Regenerate the FULL 8-page story following the EXACT layout: "
                            "Pages 1-3 (branch_id=null), Page 4 (branch_id=null WITH choice A & B, "
                            "both BRAND-NEW and NOT repeating Pages 1-3), Page 5 (branch_id='A'), "
                            "Page 6 (branch_id='B'), Pages 7-8 (branch_id=null shared ending)."
                        ),
                    }
                ]
                repair_payload = dict(payload, messages=repair_messages, temperature=0.4)
                try:
                    raw_rep = self._call_api(repair_payload)
                    repaired = self.parse_response_content(raw_rep, grounded_req)
                    if not self._check_branch_structure(repaired):
                        return repaired
                except Exception:
                    pass
        return story_out

    @staticmethod
    def _check_branch_structure(story: Dict[str, Any]) -> str:
        pages = list(story.get("pages") or [])
        c_idx = next((i for i, p in enumerate(pages) if isinstance(p.get("choice"), dict)), -1)
        if c_idx < 0:
            return "Missing interactive choice page"
        opts = (pages[c_idx]["choice"].get("options") or [])
        after = pages[c_idx + 1 :]
        after_bids = {str(p.get("branch_id") or "") for p in after if p.get("branch_id")}
        for opt in opts:
            t_bid = str(opt.get("target_branch_id") or "").strip() if isinstance(opt, dict) else ""
            if t_bid and t_bid not in after_bids:
                return f"Choice option references missing branch '{t_bid}'"
        last_b_idx = max(
            (i for i, p in enumerate(pages) if p.get("branch_id")),
            default=-1,
        )
        if last_b_idx >= 0 and not any(not p.get("branch_id") for p in pages[last_b_idx + 1 :]):
            return "Missing shared ending page (branch_id=null) after branches"
        return ""

    def revise_page(self, story: Dict[str, Any], page_no: int, instruction: str) -> Dict[str, Any]:
        self._require_key()
        langs = list(story.get("target_languages") or ["zh-TW", "en"])
        age_band = normalize_age_band(story.get("age_band"))
        rules = AGE_BAND_RULES[age_band]

        messages = [
            {
                "role": "system",
                "content": (
                    "Revise ONLY the specified page of the children's story JSON according to the instruction. "
                    "Return STRICT valid JSON with keys `full_text` and `image_text` for every target language. "
                    "`image_text` must stay SHORT and strictly shorter than `full_text`."
                ),
            },
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "target_languages": langs,
                        "age_band": age_band,
                        "cjk_image_text_max_chars": rules["image_text_max_cjk"],
                        "latin_image_text_max_words": rules["image_text_max_words"],
                        "page_no": page_no,
                        "instruction": instruction,
                        "current_page": next(
                            (p for p in story.get("pages", []) if int(p.get("page_no", -1)) == int(page_no)),
                            None,
                        ),
                    },
                    ensure_ascii=False,
                ),
            },
        ]
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.6,
            "max_tokens": 2048,
            "response_format": {"type": "json_object"},
        }
        patch = self._call_json(payload)

        updated = json.loads(json.dumps(story))
        for p in updated.get("pages") or []:
            if int(p.get("page_no", -1)) == int(page_no):
                p["full_text"] = patch.get("full_text", p.get("full_text"))
                new_img = patch.get("image_text", p.get("image_text")) or {}
                for lang in langs:
                    if lang in new_img:
                        new_img[lang] = truncate_overlay_text(new_img[lang], lang, age_band)
                p["image_text"] = new_img
                p["revision_note"] = instruction.strip()
                break

        compiled = compile_story_views(updated)
        compiled["validation"] = validate_story(compiled)
        return compiled

    def adapt_pages_to_age_band(
        self,
        base_pages: List[Dict[str, Any]],
        theme: str,
        target_languages: List[str],
        target_age_band: str = "7-10",
        cultural_sources: List[Dict[str, Any]] | None = None,
        terminology: Dict[str, Any] | None = None,
    ) -> List[Dict[str, Any]]:
        """Rewrite ONLY `full_text` & `cultural_fact` for `7-10` from the EXACT `3-6` blueprint.

        Deterministically preserves `page_no`, `scene_id`, `branch_id`, `image_text`, and `choice`
        so BOTH age bands share the exact same choice page, Branch A/B options, and artwork alignment.
        """
        self._require_key()
        import copy

        langs = normalize_languages(target_languages)
        age_band = normalize_age_band(target_age_band)
        terminology_payload: Dict[str, Any] = (
            dict(terminology)
            if isinstance(terminology, dict)
            else {"preferred_terms": [], "avoid_terms": []}
        )
        blueprint = [
            {
                "page_no": int(p.get("page_no") or (i + 1)),
                "branch_id": p.get("branch_id"),
                "is_choice_page": isinstance(p.get("choice"), dict),
                "choice_prompt": (p.get("choice") or {}).get("prompt") if isinstance(p.get("choice"), dict) else None,
                "choice_options": (
                    [
                        {"target_branch_id": o.get("target_branch_id"), "label": o.get("label")}
                        for o in ((p.get("choice") or {}).get("options") or [])
                    ]
                    if isinstance(p.get("choice"), dict)
                    else None
                ),
                "base_full_text": {l: str((p.get("full_text") or {}).get(l) or "") for l in langs},
            }
            for i, p in enumerate(base_pages)
        ]
        facts_payload = [
            {"title": s.get("title", ""), "fact": s.get("snippet", "")}
            for s in (cultural_sources or [])[:6]
            if isinstance(s, dict) and s.get("snippet")
        ]

        messages = [
            {
                "role": "system",
                "content": (
                    "You are a Hong Kong children's picture-book editor adapting a locked 8-page 3–6 story "
                    f"to the richer {age_band} lower-primary reading level. "
                    "Return STRICT COMPACT valid JSON only (no markdown fences). "
                    "NEVER use unescaped straight double quotes (\") inside JSON strings; use 「...」(zh-TW), “...”(zh-CN), '...' (en), «...» (pt). "
                    "CRITICAL RULES:\n"
                    f"  - Output EXACTLY {len(blueprint)} pages matching every `page_no` in order.\n"
                    "  - Keep the EXACT same storyline beat, visual scene, choice page, and Branch A / Branch B actions on every page.\n"
                    "  - On `is_choice_page=true`, end the narration naturally asking the EXACT same A-or-B question shown in `choice_options`.\n"
                    "  - Make `full_text` richer and more informative (2–3 natural sentences per page) suitable for ages 7–10.\n"
                    "  - Include a concise `cultural_fact` object on every page ({text:{lang: '...'}, source:{lang: '...'}}) "
                    "STRICTLY in each matching language (NEVER put English inside zh-TW/zh-CN or Chinese inside en/pt).\n"
                    "  - CULTURAL TERMINOLOGY ACCURACY: ALWAYS use authentic heritage terms from `verified_cultural_facts` "
                    "(e.g. 平安包 / Ping On bun — NEVER substitute 麵包 / bread).\n"
                    "  - NATURAL HUMAN STORYTELLING (NO AI CLICHÉS OR EMPTY METAPHORS): Use concrete sights, sounds, actions, "
                    "and natural parent-child dialogue. NEVER use hollow similes or clichés like 「像小星星一樣」「像彩虹一樣」"
                    "「像一幅會動的畫」「好像會跳舞一樣」「眼睛亮晶晶」「空氣裡充滿了期待」「心裡暖暖的」「最喜歡的回憶」「文化寶藏」. "
                    "Prefer 「揮動水袖」 over 「甩著水袖」.\n"
                    "  - Keep every action 100% child-safe, warm, and positive."
                ),
            },
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "theme": theme,
                        "target_age_band": age_band,
                        "target_languages": langs,
                        "verified_cultural_facts": facts_payload,
                        "verified_terminology": terminology_payload,
                        "locked_blueprint": blueprint,
                        "required_json_shape": {
                            "pages": [
                                {
                                    "page_no": 1,
                                    "full_text": {l: "string" for l in langs},
                                    "cultural_fact": {
                                        "text": {l: "1-2 sentence fact strictly in that language" for l in langs},
                                        "source": {l: "short localized source name" for l in langs},
                                    },
                                }
                            ]
                        },
                    },
                    ensure_ascii=False,
                ),
            },
        ]
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.5,
            "max_tokens": 8192,
            "response_format": {"type": "json_object"},
        }
        parsed = self._call_json(payload)
        by_no = {
            int(p.get("page_no", -1)): p
            for p in (parsed.get("pages") or [])
            if isinstance(p, dict)
        }
        if len(by_no) < len(base_pages):
            # Retry once at lower temperature if page count fell short
            payload["temperature"] = 0.3
            parsed = self._call_json(payload)
            by_no = {
                int(p.get("page_no", -1)): p
                for p in (parsed.get("pages") or [])
                if isinstance(p, dict)
            }

        out_pages: List[Dict[str, Any]] = []
        for idx, base in enumerate(base_pages, start=1):
            pno = int(base.get("page_no") or idx)
            rewritten = by_no.get(pno) or {}
            new_full = copy.deepcopy(base.get("full_text") or {})
            rw_full = rewritten.get("full_text")
            if isinstance(rw_full, dict):
                for l in langs:
                    val = str(rw_full.get(l) or "").strip()
                    if val:
                        new_full[l] = val
            new_page = {
                "page_no": pno,
                "scene_id": str(base.get("scene_id") or f"p_{pno:02d}"),
                "branch_id": None if isinstance(base.get("choice"), dict) else base.get("branch_id"),
                "speaker": "narrator",
                "full_text": new_full,
                "image_text": copy.deepcopy(base.get("image_text") or {}),
                "choice": copy.deepcopy(base.get("choice")),
                "model_cultural_fact": rewritten.get("cultural_fact"),
            }
            out_pages.append(new_page)
        return out_pages
