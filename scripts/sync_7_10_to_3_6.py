"""Sync all 4 built-in stories' `7-10` variant to their exact `3-6` 8-page blueprint.

• Fixes `taio 3-6` p6.branch_id = 'A' so p5..p6 are Branch A, p7..p8 are Branch B.
• For all 4 books (cheungchau, taio, opera, tram):
    - Uses DeepSeek `adapt_pages_to_age_band()` on `variants['3-6']['pages']` so `7-10`
      shares the EXACT same Page 4 choice, identical Branch A/B options, and identical
      `branch_id` map while keeping richer primary-school prose & localized cultural facts.
    - Generates a fresh 7-10 quiz (4x4) aligned to the adapted 7-10 prose.
    - Re-synthesizes ONLY `generated/{key}_voice_7_10/` MP3s (max_workers=2).
    - Keeps ALL 32 Seedream 5.5 images, ALL 3-6 MP3s, and `character_sheet.jpg` untouched.
    - Refreshes 3-stage compliance (including EPUB3 XML checks for both 3-6 and 7-10).
    - Writes `js/books_data.js` atomically.
"""

from __future__ import annotations

import copy
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mcp_story.providers.deepseek_provider import DeepSeekStoryProvider  # noqa: E402
from mcp_story.schema import scan_story_values_safety  # noqa: E402
from mcp_voice.server import tool_synthesize_story_narration  # noqa: E402
from orchestrator.exporter import build_epub3_bytes, run_stage3_export_compliance  # noqa: E402
from orchestrator.pipeline import (  # noqa: E402
    DEFAULT_LANGUAGES,
    _build_cultural_fact,
    _voice_langs_for,
    load_local_env,
)


def _log(msg: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass

    load_local_env()
    books_js = ROOT / "js" / "books_data.js"
    text = books_js.read_text(encoding="utf-8")
    marker = "window.CityTalesBooks ="
    idx = text.find(marker)
    header = text[: idx + len(marker)]
    body = text[idx + len(marker) :].lstrip()
    end_idx = body.rfind("})();")
    json_str = body[:end_idx].rstrip()
    if json_str.endswith(";"):
        json_str = json_str[:-1].rstrip()
    books: Dict[str, Any] = json.loads(json_str)

    ds = DeepSeekStoryProvider()
    langs = list(DEFAULT_LANGUAGES)
    voice_langs = _voice_langs_for(langs)

    # Fix taio 3-6 p6 stray None between Branch A (p5) and Branch B (p7-p8)
    for p in books["taio"]["variants"]["3-6"]["pages"]:
        if int(p["page_no"]) == 6 and p.get("branch_id") is None:
            p["branch_id"] = "A"

    t_all = time.time()
    for key in ("cheungchau", "taio", "opera", "tram"):
        t0 = time.time()
        b = books[key]
        theme = b["theme"]
        pages_36: List[Dict[str, Any]] = b["variants"]["3-6"]["pages"]
        sources = list(b.get("cultural_sources") or [])

        _log(f"=== [{key}] Adapting 7-10 text & facts from locked 3-6 blueprint ({theme}) ===")
        adapted = ds.adapt_pages_to_age_band(
            base_pages=pages_36,
            theme=theme,
            target_languages=langs,
            target_age_band="7-10",
            cultural_sources=sources,
        )

        # Build 7-10 frontend pages keeping IDENTICAL choice, branch_id, image_text, and images
        pages_710: List[Dict[str, Any]] = []
        voice_story_pages: List[Dict[str, Any]] = []
        for base_p, ad_p in zip(pages_36, adapted):
            pno = int(base_p["page_no"])
            num = f"{pno:02d}"
            full_clean = {l: str(ad_p["full_text"].get(l) or base_p["full_text"].get(l) or "") for l in langs}
            img_clean = copy.deepcopy(base_p["image_text"])
            fact = _build_cultural_fact(pno, sources, theme, model_fact=ad_p.get("model_cultural_fact"))

            pages_710.append(
                {
                    "page_no": pno,
                    "scene_id": base_p["scene_id"],
                    "branch_id": base_p.get("branch_id"),
                    "speaker": "narrator",
                    "full_text": full_clean,
                    "image_text": img_clean,
                    "cultural_fact": fact,
                    "choice": copy.deepcopy(base_p.get("choice")),
                    "images": copy.deepcopy(base_p["images"]),
                    "audio": {
                        "yue": f"./generated/{key}_voice_7_10/yue/page_{num}.mp3",
                        "zh-CN": f"./generated/{key}_voice_7_10/zh-CN/page_{num}.mp3",
                        "en": f"./generated/{key}_voice_7_10/en/page_{num}.mp3",
                        "pt": f"./generated/{key}_voice_7_10/pt/page_{num}.mp3",
                    },
                }
            )
            vf = dict(full_clean)
            vf["yue"] = full_clean.get("zh-TW", "")
            vi = dict(img_clean)
            vi["yue"] = img_clean.get("zh-TW", "")
            voice_story_pages.append(
                {
                    "page_no": pno,
                    "scene_id": base_p["scene_id"],
                    "branch_id": base_p.get("branch_id"),
                    "speaker": "narrator",
                    "full_text": vf,
                    "image_text": vi,
                }
            )

        pseudo_710 = {
            "story_id": f"{b.get('story_id') or key}-7-10",
            "theme": theme,
            "age_band": "7-10",
            "target_languages": langs,
            "title": b["title"],
            "outline": b.get("outline") or {},
            "pages": pages_710,
            "cultural_sources": {"sources": sources},
        }
        s1_710 = scan_story_values_safety(pseudo_710)
        assert s1_710["passed"], f"[{key}] 7-10 Stage-1 safety failed: {s1_710['flags']}"

        _log(f"  [{key}] Generating fresh 7-10 quiz (4x4)...")
        quiz_710 = ds.generate_quiz(pseudo_710, age_band="7-10")

        # Re-synthesize ONLY 7-10 narration MP3s (max_workers=2)
        _log(f"  [{key}] Re-synthesizing 32 MP3s into generated/{key}_voice_7_10/ (max_workers=2)...")
        voice_710_dir = ROOT / "generated" / f"{key}_voice_7_10"
        tool_synthesize_story_narration(
            story_json={
                "story_id": pseudo_710["story_id"],
                "theme": theme,
                "age_band": "7-10",
                "target_languages": voice_langs,
                "pages": voice_story_pages,
            },
            output_dir=str(voice_710_dir),
            languages=voice_langs,
            text_source="full_text",
            provider="openrouter",
            max_workers=2,
            progress_cb=lambda done, total, pno, vl: (
                _log(f"    [{key}][voice 7-10] {done}/{total} (p{pno} {vl})") if done % 8 == 0 or done == total else None
            ),
        )

        # Verify exact parity between 3-6 and 7-10
        assert [p.get("branch_id") for p in pages_36] == [p.get("branch_id") for p in pages_710], f"{key}: branch_id mismatch!"
        c36 = [(p["page_no"], p.get("choice")) for p in pages_36 if isinstance(p.get("choice"), dict)]
        c710 = [(p["page_no"], p.get("choice")) for p in pages_710 if isinstance(p.get("choice"), dict)]
        assert c36 == c710 and len(c36) == 1, f"{key}: choice mismatch! {c36} vs {c710}"

        b["variants"]["7-10"] = {"pages": pages_710, "quiz": quiz_710}
        b["pages"] = pages_36

        # Refresh 3-Stage compliance including EPUB3 XML checks for both 3-6 and 7-10
        epub_map = {
            f"citytales_{key}_zh-TW_3-6.epub": build_epub3_bytes(b, lang="zh-TW", age_band="3-6", static_dir=ROOT),
            f"citytales_{key}_zh-TW_7-10.epub": build_epub3_bytes(b, lang="zh-TW", age_band="7-10", static_dir=ROOT),
        }
        b["compliance"] = run_stage3_export_compliance(
            b, lang="zh-TW", age_band="3-6", static_dir=ROOT, epub_bytes_map=epub_map
        )
        assert b["compliance"]["overall_passed"], f"[{key}] Stage-3 compliance failed: {b['compliance']}"
        _log(
            f"=== [{key}] SYNCED in {time.time()-t0:.1f}s | choice=p{c36[0][0]} | "
            f"branches={[p.get('branch_id') for p in pages_710]} | overall=True ==="
        )

    out = f"{header} {json.dumps(books, ensure_ascii=False, indent=2)};\n}})();\n"
    tmp = books_js.with_suffix(".js.tmp")
    tmp.write_text(out, encoding="utf-8")
    os.replace(tmp, books_js)
    _log(f"ALL 4 BOOKS SYNCED & WRITTEN to {books_js} ({books_js.stat().st_size} bytes) in {time.time()-t_all:.1f}s")


if __name__ == "__main__":
    main()
