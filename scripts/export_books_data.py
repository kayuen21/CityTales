"""Export dual-age-band (`3-6` & `7-10`) CityTales books data bundle (`js/books_data.js`).

Produces a classic global script (`window.CityTalesBooks`) that works on both
`file://` and `http://` with zero build step and zero API keys.
Reuses all 160 existing 0.65:1 comic PNGs (`*_seedream5`) across both age bands,
paired with distinct `3-6` (`*_voice/`) and `7-10` (`*_voice_7_10/`) MP3 tracks,
richer `7-10` prose + verified 「文化小百科 / Did You Know?」 cards, and
age-tiered quizzes (3×3-option for `3-6`, 4×4-option for `7-10`).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mcp_story.age_7_10_content import AGE_7_10_BOOKS  # noqa: E402
from mcp_story.providers import MockStoryProvider, StoryRequest  # noqa: E402
from mcp_story.quiz import build_offline_quiz  # noqa: E402

STORY_MAP = [
    ("cheungchau", "長洲太平清醮"),
    ("taio", "大澳棚屋"),
    ("opera", "粵劇"),
    ("tram", "叮叮電車"),
]

LANGS = ["zh-TW", "zh-CN", "en", "pt"]


def _build_3_6_pages(key: str, story: Dict[str, Any], sb_path: Path) -> List[Dict[str, Any]]:
    sb = json.loads(sb_path.read_text(encoding="utf-8"))
    src_by_scene = {p["scene_id"]: p for p in story.get("pages") or []}
    pages: List[Dict[str, Any]] = []

    for p in sb.get("pages") or []:
        pno = int(p["page_no"])
        src = src_by_scene.get(p.get("source_scene_id")) or {}
        num = f"{pno:02d}"
        pages.append(
            {
                "page_no": pno,
                "scene_id": p.get("source_scene_id") or f"p_{num}",
                "branch_id": p.get("branch_id"),
                "speaker": "narrator",
                "full_text": p.get("narration_snippet") or src.get("full_text") or {},
                "image_text": p.get("overlay_text") or src.get("image_text") or {},
                "cultural_fact": None,
                "choice": src.get("choice"),
                "images": {lang: f"./generated/{key}_seedream5/{lang}/page_{num}.png" for lang in LANGS},
                "audio": {
                    "yue": f"./generated/{key}_voice/yue/page_{num}.mp3",
                    "zh-CN": f"./generated/{key}_voice/zh-CN/page_{num}.mp3",
                    "en": f"./generated/{key}_voice/en/page_{num}.mp3",
                    "pt": f"./generated/{key}_voice/pt/page_{num}.mp3",
                },
            }
        )
    return pages


def _build_7_10_pages(key: str, pages_3_6: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    curated = {int(p["page_no"]): p for p in AGE_7_10_BOOKS[key]}
    pages: List[Dict[str, Any]] = []
    for base in pages_3_6:
        pno = int(base["page_no"])
        num = f"{pno:02d}"
        c = curated[pno]
        pages.append(
            {
                "page_no": pno,
                "scene_id": base["scene_id"],
                "branch_id": base["branch_id"],
                "speaker": "narrator",
                "full_text": c["full_text"],
                "image_text": base["image_text"],
                "cultural_fact": c["cultural_fact"],
                "choice": base["choice"],
                "images": dict(base["images"]),
                "audio": {
                    "yue": f"./generated/{key}_voice_7_10/yue/page_{num}.mp3",
                    "zh-CN": f"./generated/{key}_voice_7_10/zh-CN/page_{num}.mp3",
                    "en": f"./generated/{key}_voice_7_10/en/page_{num}.mp3",
                    "pt": f"./generated/{key}_voice_7_10/pt/page_{num}.mp3",
                },
            }
        )
    return pages


def main() -> None:
    provider = MockStoryProvider()
    books: Dict[str, Any] = {}

    for key, theme in STORY_MAP:
        sb_path = ROOT / "mcp_pre_illustration" / f"sample_8pages_{key}.json"
        story_36 = provider.generate_story(
            StoryRequest(
                theme=theme,
                target_languages=LANGS,
                age_band="3-6",
                include_branch=True,
                use_web_search=True,
                search_provider="mock",
            )
        )
        pages_36 = _build_3_6_pages(key, story_36, sb_path)
        quiz_36 = build_offline_quiz(story_36, age_band="3-6")

        pages_710 = _build_7_10_pages(key, pages_36)
        quiz_710 = build_offline_quiz(story_36, age_band="7-10")

        books[key] = {
            "id": key,
            "story_id": story_36["story_id"],
            "theme": theme,
            "title": story_36["title"],
            "outline": story_36["outline"],
            "target_languages": LANGS,
            "age_bands": ["3-6", "7-10"],
            "has_illustrations": True,
            "has_audio": True,
            "pages": pages_36,
            "quiz": quiz_36,
            "variants": {
                "3-6": {"pages": pages_36, "quiz": quiz_36},
                "7-10": {"pages": pages_710, "quiz": quiz_710},
            },
            "cultural_sources": (story_36.get("cultural_sources") or {}).get("sources", []),
        }

    out_path = ROOT / "js" / "books_data.js"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(books, ensure_ascii=False, indent=2)
    out_path.write_text(
        "/* Auto-generated by scripts/export_books_data.py from MCP: story + MCP: pre-illustration */\n"
        "(function () {\n"
        "  'use strict';\n"
        f"  window.CityTalesBooks = {payload};\n"
        "})();\n",
        encoding="utf-8",
    )
    print(f"Exported {len(books)} dual-band books to {out_path} ({out_path.stat().st_size} bytes)")
    for k, b in books.items():
        v36 = b["variants"]["3-6"]
        v710 = b["variants"]["7-10"]
        print(
            f"  - {k}: 3-6({len(v36['pages'])}p, q={len(v36['quiz']['questions'])}) | "
            f"7-10({len(v710['pages'])}p, q={len(v710['quiz']['questions'])})"
        )


if __name__ == "__main__":
    main()
