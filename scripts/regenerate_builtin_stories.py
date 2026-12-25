"""Full live regeneration of all 4 built-in CityTales stories with 3-Stage Compliance.

Regenerates:
  • cheungchau  — 長洲太平清醮
  • taio        — 大澳棚屋
  • opera       — 粵劇
  • tram        — 叮叮電車

For each story:
  1. Stage 1 (DeepSeek + live web search): dual-age (`3-6` & `7-10`) stories & quizzes
     in parallel, plus Stage-1 values/safety compliance check & auto-remediation.
  2. Stage 2 (DeepSeek + Wikimedia refs): 8-page vertical 0.65:1 2-panel comic storyboard,
     Stage-2 child-safety check & auto-remediation, saved to `mcp_pre_illustration/sample_8pages_{key}.json`.
  3. Stages 3 & 4 IN PARALLEL (OpenRouter concurrency <= 4):
       • Seedream 5.5 (`max_workers=2`) -> `generated/{key}_seedream5/` (raw + 4 langs)
         (NEVER overwrites `generated/cheungchau_seedream5/character_sheet.jpg`!)
       • Qwen3-TTS (`max_workers=2` total: `1` for `3-6` + `1` for `7-10`) ->
         `generated/{key}_voice/` & `generated/{key}_voice_7_10/`
  4. Stage 3 Final Pre-Export Compliance (text values, Stage 2, assets, quizzes, EPUB3 XML).
  5. Writes per-book checkpoint JSON so runs are safely resumable, then atomically writes `js/books_data.js`.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from orchestrator.exporter import build_epub3_bytes, run_stage3_export_compliance  # noqa: E402
from orchestrator.pipeline import (  # noqa: E402
    DEFAULT_CHARACTER_SHEET,
    DEFAULT_LANGUAGES,
    _align_story_pages_to_storyboard,
    _assemble_frontend_pages,
    _fill_localized,
    _voice_langs_for,
    get_provider_capabilities,
    load_local_env,
)

BUILTIN_BOOKS = [
    ("cheungchau", "長洲太平清醮"),
    ("taio", "大澳棚屋"),
    ("opera", "粵劇"),
    ("tram", "叮叮電車"),
]

CHECKPOINT_DIR = Path(
    r"<USER_HOME>\.gemini\antigravity\brain\bc7f34df-c2fe-46db-be08-5cc599945a57\scratch"
)


def _log(msg: str) -> None:
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


def _checkpoint_path(key: str) -> Path:
    return CHECKPOINT_DIR / f"builtin_regen_{key}.json"


def _write_json_atomic(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _ensure_stage1_safe(story: Dict[str, Any], label: str) -> Dict[str, Any]:
    from mcp_story.schema import scan_story_values_safety
    from mcp_story.server import tool_revise_story_section

    rep = scan_story_values_safety(story)
    if rep["passed"]:
        return rep
    flagged_pages = sorted(
        {
            int(m.group(1))
            for f in rep["flags"]
            if (m := re.match(r"page_(\d+)\.", str(f.get("location") or "")))
        }
    )
    for pno in flagged_pages:
        _log(f"  [Stage-1 auto-remediate] {label} page {pno}...")
        updated = tool_revise_story_section(
            story_json=story,
            page_no=pno,
            instruction=(
                "Rewrite this page to be 100% child-safe, warm, respectful, and positive "
                "(no violence, weapons, fear, unsafe climbing/fire, bullying, or adult substances)."
            ),
            provider="deepseek",
        )
        story.update(updated)
    return scan_story_values_safety(story)


def _generate_one_book(key: str, theme: str, skip_existing: bool) -> Dict[str, Any]:
    ckpt = _checkpoint_path(key)
    if skip_existing and ckpt.exists():
        data = json.loads(ckpt.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("id") == key:
            _log(f"=== [{key}] Loaded existing checkpoint ({ckpt.name}) ===")
            return data

    t0 = time.time()
    langs = list(DEFAULT_LANGUAGES)
    voice_langs = _voice_langs_for(langs)
    refs_dir = ROOT / "generated" / f"{key}_refs"
    art_dir = ROOT / "generated" / f"{key}_seedream5"
    voice_dir = ROOT / "generated" / f"{key}_voice"
    voice_710_dir = ROOT / "generated" / f"{key}_voice_7_10"
    sb_out_path = ROOT / "mcp_pre_illustration" / f"sample_8pages_{key}.json"

    assert DEFAULT_CHARACTER_SHEET.exists(), f"Missing canonical character sheet: {DEFAULT_CHARACTER_SHEET}"
    sheet_mtime_before = DEFAULT_CHARACTER_SHEET.stat().st_mtime_ns
    sheet_size_before = DEFAULT_CHARACTER_SHEET.stat().st_size

    _log(f"=== [{key}] START full live regeneration: {theme} ===")

    # -------- Stage 1: Dual-age stories & quizzes in parallel -------- #
    from mcp_story.server import tool_generate_story_outline, tool_generate_story_quiz

    def _gen_band(band: str):
        st = tool_generate_story_outline(
            theme=theme,
            target_languages=langs,
            age_band=band,
            include_branch=True,
            provider="deepseek",
            use_web_search=True,
            search_provider="live",
        )
        qz = tool_generate_story_quiz(story_json=st, age_band=band, provider="deepseek")
        return st, qz

    _log(f"  [{key}] Stage 1: Generating 3-6 & 7-10 stories + quizzes (DeepSeek + web search)...")
    with ThreadPoolExecutor(max_workers=2) as pool:
        f36 = pool.submit(_gen_band, "3-6")
        f710 = pool.submit(_gen_band, "7-10")
        story_36, quiz_36 = f36.result()
        story_710, quiz_710 = f710.result()

    s1_36 = _ensure_stage1_safe(story_36, f"{key}/3-6")
    s1_710 = _ensure_stage1_safe(story_710, f"{key}/7-10")
    _log(
        f"  [{key}] Stage 1 DONE in {time.time()-t0:.1f}s | "
        f"3-6={len(story_36.get('pages') or [])}p safe={s1_36['passed']} | "
        f"7-10={len(story_710.get('pages') or [])}p safe={s1_710['passed']}"
    )

    # -------- Stage 2: 8-page comic storyboard + Wikimedia refs -------- #
    from mcp_pre_illustration.server import (
        tool_generate_comic_prompts,
        tool_revise_comic_page_prompt,
    )

    _log(f"  [{key}] Stage 2: Planning 8 two-panel comic spreads + Wikimedia refs...")
    t2 = time.time()
    storyboard = tool_generate_comic_prompts(
        story_json=story_36,
        page_count=8,
        provider="deepseek",
        strict_safety=False,
        image_search="live",
        reference_download_dir=str(refs_dir),
    )
    sb_flags = list((storyboard.get("validation") or {}).get("safety_flags") or [])
    if sb_flags:
        for pno in sorted({int(f["page_no"]) for f in sb_flags if str(f.get("page_no", "")).isdigit()}):
            _log(f"  [Stage-2 auto-remediate] {key} storyboard page {pno}...")
            storyboard = tool_revise_comic_page_prompt(
                storyboard_json=storyboard,
                page_no=pno,
                instruction=(
                    "Keep the scene 100% child-safe behind railings alongside Mommy Bao; "
                    "no climbing high towers/scaffolding, no fire/flames, no sharp items, cheerful warm mood."
                ),
                provider="deepseek",
            )
    stage2_report = (storyboard.get("validation") or {}).get("stage2_compliance") or {
        "stage": 2,
        "name": "pre_illustration_safety",
        "passed": len((storyboard.get("validation") or {}).get("safety_flags") or []) == 0,
        "flags": list((storyboard.get("validation") or {}).get("safety_flags") or []),
    }
    _write_json_atomic(sb_out_path, storyboard)
    _log(
        f"  [{key}] Stage 2 DONE in {time.time()-t2:.1f}s | "
        f"pages={len(storyboard.get('pages') or [])} | safe={stage2_report.get('passed')}"
    )

    # -------- Prepare aligned texts for BOTH age bands -------- #
    aligned_36 = {
        "story_id": story_36.get("story_id"),
        "theme": theme,
        "age_band": "3-6",
        "target_languages": voice_langs,
        "pages": _align_story_pages_to_storyboard(storyboard, story_36, langs, prefer_story_text=False),
    }
    aligned_710 = {
        "story_id": story_710.get("story_id"),
        "theme": theme,
        "age_band": "7-10",
        "target_languages": voice_langs,
        "pages": _align_story_pages_to_storyboard(storyboard, story_710, langs, prefer_story_text=True),
    }
    for container in (aligned_36, aligned_710):
        for p in container["pages"]:
            p["full_text"]["yue"] = p["full_text"].get("zh-TW", "")
            p["image_text"]["yue"] = p["image_text"].get("zh-TW", "")

    # -------- Stages 3 & 4 IN PARALLEL (Seedream 5.5 || Qwen3-TTS) -------- #
    from mcp_illustration.server import tool_generate_book_illustrations
    from mcp_voice.server import tool_synthesize_story_narration

    _log(f"  [{key}] Stages 3 & 4: Generating 8 Seedream 5.5 spreads (×4 langs) || 64 Qwen3-TTS MP3s (3-6 + 7-10)...")
    t34 = time.time()

    def _run_art():
        res = tool_generate_book_illustrations(
            storyboard_json=storyboard,
            reference_sheet_path=str(DEFAULT_CHARACTER_SHEET),
            output_dir=str(art_dir),
            languages=langs,
            provider="openrouter",
            max_workers=2,
            progress_cb=lambda done, total, pno: _log(f"    [{key}][art] {done}/{total} (page {pno})"),
        )
        return res

    def _run_voices():
        with ThreadPoolExecutor(max_workers=2) as vpool:
            fv36 = vpool.submit(
                tool_synthesize_story_narration,
                aligned_36,
                str(voice_dir),
                voice_langs,
                "full_text",
                None,
                "openrouter",
                "qwen/qwen-audio-3.1-tts-flash",
                False,
                None,
                1,
                lambda done, total, pno, vl: (
                    _log(f"    [{key}][voice 3-6] {done}/{total} (p{pno} {vl})") if done % 8 == 0 or done == total else None
                ),
            )
            fv710 = vpool.submit(
                tool_synthesize_story_narration,
                aligned_710,
                str(voice_710_dir),
                voice_langs,
                "full_text",
                None,
                "openrouter",
                "qwen/qwen-audio-3.1-tts-flash",
                False,
                None,
                1,
                lambda done, total, pno, vl: (
                    _log(f"    [{key}][voice 7-10] {done}/{total} (p{pno} {vl})") if done % 8 == 0 or done == total else None
                ),
            )
            return fv36.result(), fv710.result()

    with ThreadPoolExecutor(max_workers=2) as pool:
        fart = pool.submit(_run_art)
        fvoi = pool.submit(_run_voices)
        fart.result()
        fvoi.result()

    assert DEFAULT_CHARACTER_SHEET.exists(), "character_sheet.jpg missing after illustration!"
    assert DEFAULT_CHARACTER_SHEET.stat().st_size == sheet_size_before, "character_sheet.jpg size changed!"
    assert DEFAULT_CHARACTER_SHEET.stat().st_mtime_ns == sheet_mtime_before, "character_sheet.jpg mtime changed!"
    _log(f"  [{key}] Stages 3 & 4 DONE in {time.time()-t34:.1f}s")

    # -------- Assemble book & Stage-3 Final Compliance (incl. EPUB3 XML) -------- #
    sources_36 = (story_36.get("cultural_sources") or {}).get("sources") or []
    sources_710 = (story_710.get("cultural_sources") or {}).get("sources") or sources_36
    title_map = _fill_localized(story_36.get("title"), theme)

    pages_36 = _assemble_frontend_pages(
        storyboard=storyboard,
        story=story_36,
        slug=key,
        langs=langs,
        voice_langs=voice_langs,
        art_dir=art_dir,
        voice_dir=voice_dir,
        attach_facts=False,
        sources=sources_36,
        age_band="3-6",
        aligned_pages=aligned_36["pages"],
    )
    pages_710 = _assemble_frontend_pages(
        storyboard=storyboard,
        story=story_710,
        slug=key,
        langs=langs,
        voice_langs=voice_langs,
        art_dir=art_dir,
        voice_dir=voice_710_dir,
        attach_facts=True,
        sources=sources_710,
        age_band="7-10",
        aligned_pages=aligned_710["pages"],
    )

    book: Dict[str, Any] = {
        "id": key,
        "story_id": story_36.get("story_id") or key,
        "theme": theme,
        "title": title_map,
        "outline": story_36.get("outline") or {},
        "target_languages": langs,
        "age_bands": ["3-6", "7-10"],
        "has_illustrations": True,
        "has_audio": True,
        "pages": pages_36,
        "quiz": quiz_36,
        "variants": {
            "3-6": {"pages": pages_36, "quiz": quiz_36},
            "7-10": {"pages": pages_710, "quiz": quiz_710},
        },
        "cultural_sources": sources_36,
        "compliance": {
            "stages": {
                "stage_1_post_story": {
                    "stage": 1,
                    "name": "post_story_values_safety",
                    "passed": bool(s1_36["passed"] and s1_710["passed"]),
                    "flags": list(s1_36["flags"]) + list(s1_710["flags"]),
                    "warnings": sorted(set(s1_36["warnings"] + s1_710["warnings"])),
                    "has_positive_takeaway": bool(s1_36["has_positive_takeaway"] or s1_710["has_positive_takeaway"]),
                    "rules_checked": s1_36["rules_checked"],
                    "checked_languages": sorted(set(s1_36["checked_languages"] + s1_710["checked_languages"])),
                },
                "stage_2_pre_illustration": stage2_report,
            }
        },
    }

    epub_map = {
        f"citytales_{key}_zh-TW_3-6.epub": build_epub3_bytes(book, lang="zh-TW", age_band="3-6", static_dir=ROOT),
        f"citytales_{key}_zh-TW_7-10.epub": build_epub3_bytes(book, lang="zh-TW", age_band="7-10", static_dir=ROOT),
    }
    book["compliance"] = run_stage3_export_compliance(
        book,
        lang="zh-TW",
        age_band="3-6",
        static_dir=ROOT,
        epub_bytes_map=epub_map,
    )

    _write_json_atomic(ckpt, book)
    _log(
        f"=== [{key}] COMPLETED in {time.time()-t0:.1f}s | "
        f"compliance_overall={book['compliance']['overall_passed']} | "
        f"checkpoint={ckpt.name} ==="
    )
    return book


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass

    parser = argparse.ArgumentParser()
    parser.add_argument("--books", default="cheungchau,taio,opera,tram")
    parser.add_argument("--skip-existing-checkpoints", action="store_true")
    args = parser.parse_args()

    load_local_env()
    caps = get_provider_capabilities()
    if not caps["live_ready"]:
        raise RuntimeError(f"Live API keys missing in .env: {caps}")

    selected_keys = [k.strip() for k in args.books.split(",") if k.strip()]
    book_lookup = dict(BUILTIN_BOOKS)
    for k in selected_keys:
        if k not in book_lookup:
            raise ValueError(f"Unknown built-in book key: {k}")

    books_out: Dict[str, Any] = {}
    t_all = time.time()
    for key in selected_keys:
        books_out[key] = _generate_one_book(key, book_lookup[key], skip_existing=args.skip_existing_checkpoints)

    # If regenerating all 4 (or all 4 checkpoints exist), write js/books_data.js atomically
    all_books: Dict[str, Any] = {}
    for key, _ in BUILTIN_BOOKS:
        if key in books_out:
            all_books[key] = books_out[key]
        elif _checkpoint_path(key).exists():
            all_books[key] = json.loads(_checkpoint_path(key).read_text(encoding="utf-8"))

    if len(all_books) == 4:
        out_path = ROOT / "js" / "books_data.js"
        payload = json.dumps(all_books, ensure_ascii=False, indent=2)
        tmp = out_path.with_suffix(".js.tmp")
        tmp.write_text(
            "/* Auto-generated by scripts/regenerate_builtin_stories.py (4-MCP Live + 3-Stage Compliance) */\n"
            "(function () {\n"
            "  'use strict';\n"
            f"  window.CityTalesBooks = {payload};\n"
            "})();\n",
            encoding="utf-8",
        )
        os.replace(tmp, out_path)
        _log(f"WROTE {out_path} ({out_path.stat().st_size} bytes)")
        for k, b in all_books.items():
            comp = b.get("compliance", {})
            _log(
                f"  SUMMARY [{k}]: overall={comp.get('overall_passed')} | "
                f"S1={comp.get('stages',{}).get('stage_1_post_story',{}).get('passed')} | "
                f"S2={comp.get('stages',{}).get('stage_2_pre_illustration',{}).get('passed')} | "
                f"S3={comp.get('stages',{}).get('stage_3_pre_export',{}).get('passed')}"
            )
    else:
        _log(f"Partial run finished ({len(all_books)}/4 checkpoints present). Did not overwrite js/books_data.js yet.")

    _log(f"ALL DONE in {time.time()-t_all:.1f}s")


if __name__ == "__main__":
    main()
