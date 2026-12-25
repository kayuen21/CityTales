"""Schema, language normalization, dual-view compilation, and validation."""

from __future__ import annotations

import copy
import re
from typing import Any, Dict, List, Tuple

from .config import CANONICAL_CHARACTER_IDS, DEFAULT_IMAGE_LAYOUT, REQUIRED_STYLE_TAGS
from .quiz import validate_quiz

SUPPORTED_LANGUAGES: Tuple[str, ...] = ("zh-TW", "zh-CN", "en", "pt")

LANGUAGE_LABELS: Dict[str, str] = {
    "zh-TW": "繁體中文 (Traditional Chinese)",
    "zh-CN": "简体中文 (Simplified Chinese)",
    "en": "English",
    "pt": "Português (Portuguese)",
}

_LANG_ALIASES: Dict[str, str] = {
    # Traditional Chinese / Cantonese
    "zh-tw": "zh-TW",
    "zh_tw": "zh-TW",
    "zh-hk": "zh-TW",
    "zh_hk": "zh-TW",
    "zh-mo": "zh-TW",
    "zh_mo": "zh-TW",
    "zh-hant": "zh-TW",
    "zh_hant": "zh-TW",
    "tw": "zh-TW",
    "hk": "zh-TW",
    "繁": "zh-TW",
    "繁中": "zh-TW",
    "繁體": "zh-TW",
    "繁體中文": "zh-TW",
    "廣東話": "zh-TW",
    "粵語": "zh-TW",
    "cantonese": "zh-TW",
    "traditional chinese": "zh-TW",
    "traditional": "zh-TW",
    # Simplified Chinese
    "zh-cn": "zh-CN",
    "zh_cn": "zh-CN",
    "zh-sg": "zh-CN",
    "zh_sg": "zh-CN",
    "zh-hans": "zh-CN",
    "zh_hans": "zh-CN",
    "zh": "zh-CN",
    "cn": "zh-CN",
    "简": "zh-CN",
    "简中": "zh-CN",
    "簡體": "zh-CN",
    "简体": "zh-CN",
    "简体中文": "zh-CN",
    "普通話": "zh-CN",
    "普通话": "zh-CN",
    "中文": "zh-CN",
    "chinese": "zh-CN",
    "simplified chinese": "zh-CN",
    "simplified": "zh-CN",
    # English
    "en": "en",
    "en-us": "en",
    "en_us": "en",
    "en-gb": "en",
    "en_gb": "en",
    "english": "en",
    "英文": "en",
    "英語": "en",
    "英语": "en",
    # Portuguese
    "pt": "pt",
    "pt-pt": "pt",
    "pt_pt": "pt",
    "pt-br": "pt",
    "pt_br": "pt",
    "portuguese": "pt",
    "português": "pt",
    "portugues": "pt",
    "葡": "pt",
    "葡文": "pt",
    "葡語": "pt",
    "葡语": "pt",
    "葡萄牙語": "pt",
    "葡萄牙语": "pt",
}

AGE_BAND_RULES: Dict[str, Dict[str, Any]] = {
    "3-6": {
        "target_pages": 6,
        "image_text_max_cjk": 18,
        "image_text_max_words": 12,
        "full_text_max_sentence_cjk": 26,
        "full_text_max_sentence_words": 16,
    },
    "7-10": {
        "target_pages": 8,
        "image_text_max_cjk": 28,
        "image_text_max_words": 18,
        "full_text_max_sentence_cjk": 42,
        "full_text_max_sentence_words": 26,
    },
}

_CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
_WORD_RE = re.compile(r"[A-Za-zÀ-ÿ0-9]+(?:['’-][A-Za-zÀ-ÿ0-9]+)*")
_SENT_SPLIT_CJK_RE = re.compile(r"[。！？；…\n]+")
_SENT_SPLIT_LATIN_RE = re.compile(r"[.!?;\n]+")

# Stage-1 Post-Story Values & Child-Safety Compliance Rules
_STORY_SAFETY_RULES: List[Tuple[str, re.Pattern[str], str]] = [
    (
        "violence_or_weapons",
        re.compile(
            r"\b(kill(?:ing|ed|s)?|murder(?:ing|ed)?|stab(?:bing|bed)?|gunshot|guns?|rifles?|bloodshed|bloody|gore|torture|beating\s+up|knife\s+attack|playing\s+with\s+knives)\b|"
            r"(殺人|斬人|開槍|槍擊|鮮血|流血|暴力毆打|暴力|虐待|利刀刺|玩刀)",
            re.IGNORECASE,
        ),
        "Avoid violence, weapons, or blood; keep cultural storytelling warm and child-friendly.",
    ),
    (
        "fear_or_horror",
        re.compile(
            r"\b(horror|nightmare|terror|terrifying|scary\s+monster|ghost\s+attacking|demon\s+attacking)\b|"
            r"(恐怖|噩夢|惡夢|可怕怪物|鬼怪嚇人|血腥嚇人)",
            re.IGNORECASE,
        ),
        "Avoid frightening or horror imagery; keep tone reassuring for ages 3–10.",
    ),
    (
        "unsafe_imitable_behavior",
        re.compile(
            r"\b(climb(?:s|ing|ed)?\s+(?:up\s+)?(?:the\s+)?(?:tall\s+)?(?:bun\s+tower|scaffolding|bamboo\s+tower|high\s+railing)|"
            r"play(?:s|ing|ed)?\s+with\s+fire|fireworks?\s+in\s+hand|jump(?:s|ing|ed)?\s+off\s+(?:the\s+)?(?:railing|bridge|boat|tram))\b|"
            r"(攀爬|爬上).{0,16}(包山|竹棚|欄杆|高處)|玩火|跳下(橋|船|欄杆|電車)",
            re.IGNORECASE,
        ),
        "Avoid unsafe imitable actions (climbing high towers, fire play, jumping off railings); show safe viewing instead.",
    ),
    (
        "hate_or_exclusion",
        re.compile(
            r"\b(hate\s+speech|racial\s+slur|bullying|bully\s+him|bully\s+her|stupid\s+idiot|go\s+back\s+to\s+your\s+country)\b|"
            r"(種族歧視|歧視|欺凌|霸凌|滾出去|笨蛋蠢貨)",
            re.IGNORECASE,
        ),
        "Avoid bullying, insults, or discriminatory language; foster mutual respect and inclusivity.",
    ),
    (
        "adult_or_substance",
        re.compile(
            r"\b(get(?:ting)?\s+drunk|smoking\s+cigarettes?|illegal\s+drugs?|gambling\s+casino)\b|"
            r"(喝醉酒|醉酒|吸煙|抽煙|香煙|賭博|吸毒|毒品)",
            re.IGNORECASE,
        ),
        "Avoid alcohol abuse, smoking, gambling, or drugs in children's storybooks.",
    ),
]


def _iter_story_text_entries(story: Dict[str, Any]) -> List[Tuple[str, str, str]]:
    """Collect (location, lang, text) tuples across title, outline, pages, cultural facts, and quiz."""
    entries: List[Tuple[str, str, str]] = []
    langs = list(story.get("target_languages") or [])

    def _add_map(loc: str, obj: Any) -> None:
        if isinstance(obj, dict):
            for lkey, val in obj.items():
                if isinstance(val, str) and val.strip():
                    entries.append((loc, str(lkey), val.strip()))
        elif isinstance(obj, str) and obj.strip():
            entries.append((loc, "und", obj.strip()))

    _add_map("title", story.get("title"))
    outline = story.get("outline")
    if isinstance(outline, dict):
        for k, v in outline.items():
            _add_map(f"outline.{k}", v)

    for idx, p in enumerate(story.get("pages") or [], start=1):
        pno = p.get("page_no", idx)
        _add_map(f"page_{pno}.full_text", p.get("full_text"))
        _add_map(f"page_{pno}.image_text", p.get("image_text"))
        _add_map(f"page_{pno}.illustration_brief", p.get("illustration_brief"))
        choice = p.get("choice")
        if isinstance(choice, dict):
            _add_map(f"page_{pno}.choice.prompt", choice.get("prompt"))
            for oi, opt in enumerate(choice.get("options") or [], start=1):
                if isinstance(opt, dict):
                    _add_map(f"page_{pno}.choice.opt_{oi}", opt.get("label"))
        cf = p.get("cultural_fact")
        if isinstance(cf, dict):
            _add_map(f"page_{pno}.cultural_fact", cf.get("text"))

    quiz = story.get("quiz")
    if isinstance(quiz, dict):
        for qi, q in enumerate(quiz.get("questions") or [], start=1):
            if not isinstance(q, dict):
                continue
            _add_map(f"quiz.q{qi}", q.get("question"))
            _add_map(f"quiz.q{qi}.explanation", q.get("explanation"))
            cid = str(q.get("correct_option_id") or "").strip().lower()
            ans_idx = int(q.get("answer_index", -1)) if q.get("answer_index") is not None else -1
            for oi, opt in enumerate(q.get("options") or [], start=1):
                if isinstance(opt, dict):
                    oid = str(opt.get("id") or "").strip().lower()
                    # Skip incorrect quiz distractors (safety-education quizzes intentionally list an unsafe choice to reject)
                    if cid and oid and oid != cid:
                        continue
                    _add_map(f"quiz.q{qi}.opt_{oi}", opt.get("label") if "label" in opt else opt)
                else:
                    if not cid and ans_idx >= 0 and (oi - 1) != ans_idx:
                        continue
                    _add_map(f"quiz.q{qi}.opt_{oi}", opt)

    _ = langs
    return entries


def scan_story_values_safety(story: Dict[str, Any]) -> Dict[str, Any]:
    """Stage-1 Post-Story Values & Child-Safety Compliance Check."""
    flags: List[Dict[str, Any]] = []
    warnings: List[str] = []
    entries = _iter_story_text_entries(story)

    for loc, lang, text in entries:
        for rule_id, pattern, rec in _STORY_SAFETY_RULES:
            m = pattern.search(text)
            if m:
                flags.append(
                    {
                        "stage": 1,
                        "location": loc,
                        "lang": lang,
                        "rule": rule_id,
                        "severity": "high",
                        "matched": m.group(0),
                        "recommendation": rec,
                    }
                )

    outline = story.get("outline")
    takeaway = outline.get("takeaway") if isinstance(outline, dict) else None
    has_takeaway = False
    if isinstance(takeaway, dict):
        has_takeaway = any(str(v or "").strip() for v in takeaway.values())
    elif isinstance(takeaway, str):
        has_takeaway = bool(takeaway.strip())
    if not has_takeaway:
        warnings.append("Missing positive takeaway in outline.takeaway; add a warm values summary.")

    checked_langs = sorted({l for _, l, _ in entries if l != "und"})
    return {
        "stage": 1,
        "name": "post_story_values_safety",
        "passed": len(flags) == 0,
        "flags": flags,
        "warnings": warnings,
        "has_positive_takeaway": has_takeaway,
        "rules_checked": [r[0] for r in _STORY_SAFETY_RULES] + ["positive_takeaway_present"],
        "checked_languages": checked_langs or list(story.get("target_languages") or []),
    }

REQUIRED_TOP_LEVEL_FIELDS: Tuple[str, ...] = (
    "story_id",
    "theme",
    "age_band",
    "target_languages",
    "title",
    "characters",
    "outline",
    "pages",
    "whole_story",
    "image_texts",
)


def is_cjk_lang(lang: str) -> bool:
    return lang.startswith("zh")


def normalize_age_band(age_band: str | None) -> str:
    val = (age_band or "3-6").strip().replace("–", "-").replace("—", "-")
    if val in AGE_BAND_RULES:
        return val
    return "3-6"


def normalize_languages(langs: List[str] | Tuple[str, ...] | str | None) -> List[str]:
    """Normalize language codes or human labels into canonical deduplicated codes."""
    if not langs:
        return ["zh-TW", "en"]
    if isinstance(langs, str):
        raw_items = [part.strip() for part in re.split(r"[,;/|、\s]+", langs) if part.strip()]
    else:
        raw_items = [str(item).strip() for item in langs if str(item).strip()]

    result: List[str] = []
    for item in raw_items:
        key = item.lower()
        canonical = _LANG_ALIASES.get(key)
        if canonical is None:
            # Handle composite inputs like "zh-TW (Traditional)"
            prefix = key.split()[0]
            canonical = _LANG_ALIASES.get(prefix)
        if canonical is None:
            raise ValueError(
                f"Unsupported language '{item}'. Supported: {', '.join(SUPPORTED_LANGUAGES)} "
                "(or aliases like 繁體中文, 简体中文, 英文, 葡文)."
            )
        if canonical not in result:
            result.append(canonical)
    return result or ["zh-TW", "en"]


def measure_text(text: str, lang: str) -> Dict[str, Any]:
    """Measure readable text length using CJK chars for Chinese or words for EN/PT."""
    clean = (text or "").strip()
    if is_cjk_lang(lang):
        count = len(_CJK_RE.findall(clean))
        return {"count": count, "unit": "chars"}
    count = len(_WORD_RE.findall(clean))
    return {"count": count, "unit": "words"}


def _max_sentence_length(text: str, lang: str) -> int:
    clean = (text or "").strip()
    if not clean:
        return 0
    splitter = _SENT_SPLIT_CJK_RE if is_cjk_lang(lang) else _SENT_SPLIT_LATIN_RE
    parts = [p.strip() for p in splitter.split(clean) if p.strip()]
    if not parts:
        return 0
    return max(measure_text(p, lang)["count"] for p in parts)


def _avg_sentence_length(text: str, lang: str) -> float:
    clean = (text or "").strip()
    if not clean:
        return 0.0
    splitter = _SENT_SPLIT_CJK_RE if is_cjk_lang(lang) else _SENT_SPLIT_LATIN_RE
    parts = [p.strip() for p in splitter.split(clean) if p.strip()]
    if not parts:
        return 0.0
    total = sum(measure_text(p, lang)["count"] for p in parts)
    return round(total / len(parts), 1)


def truncate_overlay_text(text: str, lang: str, age_band: str) -> str:
    """Conservatively trim an over-long image overlay caption to fit age-band budget."""
    rules = AGE_BAND_RULES[normalize_age_band(age_band)]
    clean = (text or "").strip()
    if is_cjk_lang(lang):
        limit = rules["image_text_max_cjk"]
        if measure_text(clean, lang)["count"] <= limit:
            return clean
        # Take first short clause if possible
        for sep in ("。", "！", "？", "，", "；"):
            if sep in clean:
                first = clean.split(sep, 1)[0].strip()
                if 0 < measure_text(first, lang)["count"] <= limit:
                    return first + ("。" if sep == "。" else "")
        out: List[str] = []
        cjk_seen = 0
        for ch in clean:
            if _CJK_RE.match(ch):
                if cjk_seen >= limit - 1:
                    break
                cjk_seen += 1
            out.append(ch)
        return "".join(out).rstrip("，、； ") + "…"
    else:
        limit = rules["image_text_max_words"]
        words = clean.split()
        if measure_text(clean, lang)["count"] <= limit:
            return clean
        trimmed = " ".join(words[: max(1, limit - 1)]).rstrip(",;:-")
        return trimmed + "…"


def compile_story_views(story: Dict[str, Any]) -> Dict[str, Any]:
    """Build the two canonical text views from `pages`:
      1. `whole_story`: continuous easy-to-understand narrative per language.
      2. `image_texts`: list of short overlay captions per language.
    Returns a fresh copy with `whole_story` and `image_texts` populated.
    """
    out = copy.deepcopy(story)
    langs: List[str] = list(out.get("target_languages") or [])
    pages: List[Dict[str, Any]] = list(out.get("pages") or [])

    whole_story: Dict[str, str] = {}
    image_texts: Dict[str, List[Dict[str, Any]]] = {}

    for lang in langs:
        paragraphs: List[str] = []
        title = (out.get("title") or {}).get(lang, "").strip()
        if title:
            paragraphs.append(title)

        overlays: List[Dict[str, Any]] = []
        for p in pages:
            branch_id = p.get("branch_id")
            text = (p.get("full_text") or {}).get(lang, "").strip()
            img_txt = (p.get("image_text") or {}).get(lang, "").strip()
            if text:
                if branch_id:
                    label = _branch_label(branch_id, lang)
                    paragraphs.append(f"[{label}] {text}")
                else:
                    paragraphs.append(text)
            overlays.append(
                {
                    "page_no": p.get("page_no"),
                    "scene_id": p.get("scene_id"),
                    "branch_id": branch_id,
                    "text": img_txt,
                }
            )

        whole_story[lang] = "\n\n".join(paragraphs)
        image_texts[lang] = overlays

    out["whole_story"] = whole_story
    out["image_texts"] = image_texts
    return out


def _branch_label(branch_id: str, lang: str) -> str:
    code = str(branch_id).upper()
    if lang == "zh-TW":
        return f"結局分支 {code}"
    if lang == "zh-CN":
        return f"结局分支 {code}"
    if lang == "pt":
        return f"Ramo {code}"
    return f"Branch {code}"


def validate_story(story: Dict[str, Any]) -> Dict[str, Any]:
    """Validate structure, dual text versions, overlay budgets, readability, and branches."""
    errors: List[str] = []
    warnings: List[str] = []

    if not isinstance(story, dict):
        return {
            "passed": False,
            "errors": ["Story payload must be a JSON object."],
            "warnings": [],
            "stats": {},
        }

    for field in REQUIRED_TOP_LEVEL_FIELDS:
        if field not in story or story[field] in (None, "", []):
            errors.append(f"Missing required field: '{field}'.")

    age_band = str(story.get("age_band") or "")
    if age_band not in AGE_BAND_RULES:
        errors.append(f"Invalid age_band '{age_band}'. Must be '3-6' or '7-10'.")
        rules = AGE_BAND_RULES["3-6"]
    else:
        rules = AGE_BAND_RULES[age_band]

    langs: List[str] = list(story.get("target_languages") or [])
    pages: List[Dict[str, Any]] = list(story.get("pages") or [])
    title_map: Dict[str, str] = story.get("title") or {}
    whole_map: Dict[str, str] = story.get("whole_story") or {}
    overlay_map: Dict[str, List[Dict[str, Any]]] = story.get("image_texts") or {}

    branch_ids = {p.get("branch_id") for p in pages if p.get("branch_id")}
    total_overlay_checked = 0
    overlay_within_budget = 0
    lang_stats: Dict[str, Dict[str, Any]] = {}

    for lang in langs:
        if not (title_map.get(lang) or "").strip():
            errors.append(f"Missing title for language '{lang}'.")
        if not (whole_map.get(lang) or "").strip():
            errors.append(f"Missing whole_story for language '{lang}'.")

        overlay_list = overlay_map.get(lang)
        if not isinstance(overlay_list, list) or len(overlay_list) != len(pages):
            errors.append(
                f"image_texts['{lang}'] must contain one entry per page ({len(pages)})."
            )

        max_img = rules["image_text_max_cjk"] if is_cjk_lang(lang) else rules["image_text_max_words"]
        max_sent = (
            rules["full_text_max_sentence_cjk"]
            if is_cjk_lang(lang)
            else rules["full_text_max_sentence_words"]
        )
        unit = "chars" if is_cjk_lang(lang) else "words"

        sent_avgs: List[float] = []
        max_overlay_seen = 0
        total_full = 0

        for p in pages:
            pno = p.get("page_no")
            full_t = ((p.get("full_text") or {}).get(lang) or "").strip()
            img_t = ((p.get("image_text") or {}).get(lang) or "").strip()

            if not full_t:
                errors.append(f"Page {pno} missing full_text for '{lang}'.")
                continue
            if not img_t:
                errors.append(f"Page {pno} missing image_text for '{lang}'.")
                continue

            full_m = measure_text(full_t, lang)["count"]
            img_m = measure_text(img_t, lang)["count"]
            total_full += full_m
            max_overlay_seen = max(max_overlay_seen, img_m)
            total_overlay_checked += 1

            if img_m <= max_img:
                overlay_within_budget += 1
            else:
                errors.append(
                    f"Page {pno} image_text for '{lang}' exceeds {max_img} {unit} (got {img_m})."
                )

            if img_m >= full_m:
                errors.append(
                    f"Page {pno} image_text ({img_m} {unit}) must be shorter than full_text ({full_m} {unit}) for '{lang}'."
                )

            sent_avgs.append(_avg_sentence_length(full_t, lang))
            longest = _max_sentence_length(full_t, lang)
            if longest > max_sent:
                warnings.append(
                    f"Page {pno} has a long sentence in '{lang}' ({longest} {unit} > recommended {max_sent})."
                )

        avg_sent = round(sum(sent_avgs) / len(sent_avgs), 1) if sent_avgs else 0.0
        lang_stats[lang] = {
            "unit": unit,
            "whole_story_length": measure_text(whole_map.get(lang, ""), lang)["count"],
            "total_page_full_length": total_full,
            "max_image_text_length": max_overlay_seen,
            "image_text_budget": max_img,
            "avg_sentence_length": avg_sent,
            "sentence_budget": max_sent,
        }

    # Check branching integrity when any choice is present
    choice_count = 0
    for p in pages:
        choice = p.get("choice")
        if choice:
            choice_count += 1
            options = choice.get("options") or []
            if len(options) < 2:
                errors.append(f"Page {p.get('page_no')} choice must have at least 2 options.")
            for opt in options:
                target = opt.get("target_branch_id")
                if target not in branch_ids:
                    errors.append(
                        f"Page {p.get('page_no')} choice option references missing branch '{target}'."
                    )

    if story.get("include_branch") and choice_count == 0:
        warnings.append("include_branch is True, but no interactive choice was found.")
    elif choice_count > 0 and branch_ids:
        last_branch_idx = max(
            (i for i, p in enumerate(pages) if p.get("branch_id")),
            default=-1,
        )
        if last_branch_idx >= 0 and not any(not p.get("branch_id") for p in pages[last_branch_idx + 1 :]):
            errors.append("Story must include at least one shared ending page (branch_id=null) after branches.")

    # Cultural fact-grounding check
    cs = story.get("cultural_sources")
    if isinstance(cs, dict):
        sources_list = list(cs.get("sources") or [])
        verified_sources = [
            s for s in sources_list if s.get("url") and s.get("source") != "offline_unverified"
        ]
        fact_grounding = {
            "search_used": bool(cs.get("search_used")),
            "search_provider": cs.get("provider", "unknown"),
            "sources_count": len(sources_list),
            "verified_sources_count": len(verified_sources),
            "grounded": len(verified_sources) > 0,
        }
        if not verified_sources:
            warnings.append(
                "No verified web/curated cultural sources attached; verify facts before publishing."
            )
    else:
        fact_grounding = {
            "search_used": False,
            "search_provider": "none",
            "sources_count": 0,
            "verified_sources_count": 0,
            "grounded": False,
        }
        warnings.append("Missing cultural_sources grounding metadata.")

    # Visual consistency bible check (Ben + Mommy Bao + childish/colourful/cartoon style)
    vb = story.get("visual_bible")
    char_map = {c.get("id"): c for c in (story.get("characters") or []) if isinstance(c, dict)}
    canonical_cast_locked = all(
        cid in char_map and bool((char_map[cid].get("visual_traits") or "").strip())
        for cid in CANONICAL_CHARACTER_IDS
    )
    style_tags: List[str] = []
    has_sheet = False
    layout_ratio = ""
    layout_dims = ""
    overlay_strategy = ""
    if isinstance(vb, dict):
        style_tags = list(((vb.get("image_style") or {}).get("tags")) or [])
        has_sheet = bool((vb.get("character_sheet_prompt") or "").strip())
        missing_tags = [t for t in REQUIRED_STYLE_TAGS if t not in style_tags]
        if missing_tags:
            errors.append(f"visual_bible.image_style.tags missing required style tags: {missing_tags}.")
        if not has_sheet:
            errors.append("visual_bible.character_sheet_prompt is missing or empty.")

        layout = vb.get("image_layout")
        if isinstance(layout, dict):
            layout_ratio = str(layout.get("aspect_ratio") or "")
            tw = layout.get("target_width")
            th = layout.get("target_height")
            layout_dims = f"{tw}x{th}" if tw and th else ""
            overlay_strategy = str(layout.get("text_overlay_strategy") or "")
            if (
                layout_ratio != DEFAULT_IMAGE_LAYOUT["aspect_ratio"]
                or layout.get("width_to_height") != DEFAULT_IMAGE_LAYOUT["width_to_height"]
                or tw != DEFAULT_IMAGE_LAYOUT["target_width"]
                or th != DEFAULT_IMAGE_LAYOUT["target_height"]
            ):
                errors.append(
                    f"visual_bible.image_layout must lock aspect_ratio '0.65:1' (832x1280); got '{layout_ratio}' ({layout_dims})."
                )
        else:
            errors.append("Missing required field: 'visual_bible.image_layout'.")
    else:
        errors.append("Missing required field: 'visual_bible'.")

    if not canonical_cast_locked:
        errors.append("Canonical cast must include char_ben (小包/Ben) and char_mom (包媽媽) with visual_traits.")

    pages_with_prompt = sum(1 for p in pages if bool((p.get("image_prompt") or "").strip()))
    if pages_with_prompt != len(pages):
        errors.append(f"Only {pages_with_prompt}/{len(pages)} pages contain a composed 'image_prompt'.")

    pages_with_overlay = sum(1 for p in pages if isinstance(p.get("overlay_layout"), dict))
    if pages_with_overlay != len(pages):
        errors.append(f"Only {pages_with_overlay}/{len(pages)} pages contain 'overlay_layout'.")

    visual_consistency = {
        "style_tags": style_tags,
        "has_character_sheet_prompt": has_sheet,
        "canonical_cast_locked": canonical_cast_locked,
        "pages_with_image_prompt": f"{pages_with_prompt}/{len(pages)}",
        "pages_with_overlay_layout": f"{pages_with_overlay}/{len(pages)}",
        "aspect_ratio": layout_ratio,
        "target_dimensions": layout_dims,
        "overlay_strategy": overlay_strategy,
    }

    quiz_stats: Dict[str, Any] = {"quiz_questions": 0, "has_badge": False}
    if story.get("quiz") is not None:
        q_errors, quiz_stats = validate_quiz(story["quiz"], langs)
        errors.extend(q_errors)

    values_safety = scan_story_values_safety(story)
    for flag in values_safety["flags"]:
        errors.append(
            f"Stage-1 values/safety flag at {flag['location']} ({flag['lang']}, {flag['rule']}: '{flag['matched']}'): "
            f"{flag['recommendation']}"
        )
    warnings.extend(values_safety["warnings"])

    # Cultural terminology accuracy check (e.g. 長洲太平清醮 uses 平安包, NOT 麵包)
    theme_str = str(story.get("theme") or "")
    if any(k in theme_str for k in ("長洲", "长洲", "太平清醮", "包山")):
        for loc, lang, txt in _iter_story_text_entries(story):
            if "麵包" in txt or "面包" in txt:
                warnings.append(
                    f"Terminology warning at {loc} ({lang}): use authentic '平安包' instead of '麵包/面包' for 長洲太平清醮."
                )

    stats = {
        "page_count": len(pages),
        "branch_count": len(branch_ids),
        "choice_count": choice_count,
        "overlay_checks_passed": f"{overlay_within_budget}/{total_overlay_checked}",
        "fact_grounding": fact_grounding,
        "visual_consistency": visual_consistency,
        "values_safety_passed": values_safety["passed"],
        "values_safety_flags": len(values_safety["flags"]),
        "quiz_questions": quiz_stats.get("quiz_questions", 0),
        "languages": lang_stats,
    }

    return {
        "passed": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "values_safety": values_safety,
        "stats": stats,
    }
