"""Offline CLI tester for CityTales MCP: story."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from mcp_story.providers import StoryRequest, get_provider
    from mcp_story.schema import AGE_BAND_RULES, LANGUAGE_LABELS, is_cjk_lang, measure_text, normalize_languages
    from mcp_story.web_search import search_cultural_facts
else:
    from .providers import StoryRequest, get_provider
    from .schema import AGE_BAND_RULES, LANGUAGE_LABELS, is_cjk_lang, measure_text, normalize_languages
    from .web_search import search_cultural_facts


def _ensure_utf8() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def print_search_report(report: dict) -> None:
    print("=" * 72)
    print(f"CityTales MCP: story — Web Search / Fact Grounding")
    print(f"Theme: {report.get('theme')}  |  Provider: {report.get('provider')}  |  Sources: {len(report.get('sources') or [])}")
    print("=" * 72)
    for i, s in enumerate(report.get("sources") or [], start=1):
        print(f"\n[{i}] {s.get('title')}  ({s.get('source')})")
        if s.get("snippet"):
            print(f"    {s['snippet']}")
        if s.get("url"):
            print(f"    URL: {s['url']}")
    for warn in report.get("warnings") or []:
        print(f"\n[WARN] {warn}")
    print("=" * 72)


def print_story_report(story: dict, show_all_prompts: bool = False) -> None:
    langs = story["target_languages"]
    age_band = story["age_band"]
    rules = AGE_BAND_RULES[age_band]
    val = story.get("validation", {})

    print("=" * 72)
    print(f"CityTales MCP: story  |  Story ID: {story['story_id']}")
    print(f"Theme: {story['theme']}  |  Age Band: {age_band}  |  Provider: {story['provider']}")
    print(f"Source Mode: {story.get('source_mode', 'unknown')}  |  Languages: {', '.join(langs)}")
    print("=" * 72)

    print("\n[Characters]")
    for ch in story["characters"]:
        names = " / ".join(f"{lang}:{ch['name'].get(lang, '')}" for lang in langs)
        print(f"  - {ch['role']}: {names}")

    print("\n[Outline]")
    for key, val_map in story["outline"].items():
        first_lang = langs[0]
        print(f"  • {key}: {val_map.get(first_lang, '')}")

    print("\n" + "-" * 72)
    print("VERSION 1 — WHOLE STORY (Complete narrative for reading aloud & TTS)")
    print("-" * 72)
    for lang in langs:
        label = LANGUAGE_LABELS.get(lang, lang)
        length = measure_text(story["whole_story"][lang], lang)
        print(f"\n### [{lang}] {label}  ({length['count']} {length['unit']})")
        print(story["whole_story"][lang])

    print("\n" + "-" * 72)
    print("VERSION 2 — IMAGE OVERLAY TEXT (Short captions for placing on images)")
    print("-" * 72)
    for lang in langs:
        budget = rules["image_text_max_cjk"] if is_cjk_lang(lang) else rules["image_text_max_words"]
        unit = "chars" if is_cjk_lang(lang) else "words"
        print(f"\n### [{lang}] Overlay budget: <= {budget} {unit}")
        for item in story["image_texts"][lang]:
            m = measure_text(item["text"], lang)
            branch_tag = f" [Branch {item['branch_id']}]" if item.get("branch_id") else ""
            print(f"  P{item['page_no']:02d}{branch_tag} ({m['count']:2d}/{budget} {unit}): {item['text']}")

    print("\n" + "-" * 72)
    print("VISUAL BIBLE — LOCKED CAST & IMAGE STYLE PROMPTS")
    print("-" * 72)
    vb = story.get("visual_bible") or {}
    style = vb.get("image_style") or {}
    layout = vb.get("image_layout") or {}
    safe_zone = layout.get("safe_zone") or {}
    print(f"Style Tags: {', '.join(style.get('tags') or [])}")
    if layout:
        safe_pct = int(round((safe_zone.get("height_ratio") or 0) * 100))
        print(
            f"Aspect Ratio: {layout.get('aspect_ratio')} "
            f"({layout.get('target_width')}x{layout.get('target_height')}, "
            f"API fallback {layout.get('api_fallback_ratio')})"
        )
        print(
            f"Text Overlay Strategy: {layout.get('text_overlay_strategy')} "
            f"({safe_zone.get('position')} {safe_pct}% safe zone)"
        )
    print(f"Style Prompt: {style.get('style_prompt', '')}")
    print(f"Negative Prompt: {style.get('negative_prompt', '')}")
    print(f"\nCharacter Sheet Prompt:\n  {vb.get('character_sheet_prompt', '')}")
    print("\nLocked Characters:")
    for ch in vb.get("characters") or []:
        names = " / ".join(f"{lang}:{ch['name'].get(lang, '')}" for lang in langs)
        print(f"  - [{ch['id']}] ({ch['role']}) {names}")
        print(f"    Visual Prompt: {ch.get('visual_traits', '')}")
    pages = story.get("pages") or []
    if pages:
        targets = pages if show_all_prompts else pages[:1]
        label = "All Page Image Prompts" if show_all_prompts else "Sample Page Image Prompt (P01 — use --show-all-prompts for all)"
        print(f"\n{label}:")
        for p in targets:
            print(f"  P{p['page_no']:02d}: {p.get('image_prompt', '')}")

    print("\n" + "-" * 72)
    print("CULTURAL SOURCES (Web Search Fact Grounding)")
    print("-" * 72)
    cs = story.get("cultural_sources") or {}
    sources = cs.get("sources") or []
    print(f"Provider: {cs.get('provider', 'none')}  |  Sources: {len(sources)}")
    for i, s in enumerate(sources, start=1):
        print(f"  [{i}] {s.get('title', '')} ({s.get('source', '')})")
        if s.get("url"):
            print(f"      {s['url']}")

    print("\n" + "-" * 72)
    status = "PASS" if val.get("passed") else "FAIL"
    fg = val.get("stats", {}).get("fact_grounding", {})
    vc = val.get("stats", {}).get("visual_consistency", {})
    print(
        f"Validation: {status}  |  Overlay checks: {val.get('stats', {}).get('overlay_checks_passed', 'n/a')}  |  "
        f"Grounded: {fg.get('grounded', False)} ({fg.get('verified_sources_count', 0)} verified)  |  "
        f"Cast locked: {vc.get('canonical_cast_locked', False)}  |  "
        f"Prompts: {vc.get('pages_with_image_prompt', 'n/a')}"
    )
    for err in val.get("errors", []):
        print(f"  [ERROR] {err}")
    for warn in val.get("warnings", []):
        print(f"  [WARN]  {warn}")
    print("=" * 72)


def main() -> None:
    _ensure_utf8()
    parser = argparse.ArgumentParser(description="Test CityTales MCP: story offline without an API key.")
    parser.add_argument("--theme", required=True, help="City culture theme, e.g. '長洲太平清醮'")
    parser.add_argument(
        "--languages",
        nargs="+",
        default=["zh-TW", "en"],
        help="Target languages, e.g. zh-TW zh-CN en pt (or aliases like 繁體中文 英文 葡文)",
    )
    parser.add_argument("--age-band", choices=["3-6", "7-10"], default="3-6")
    parser.add_argument("--no-branch", action="store_true", help="Disable interactive branching choice")
    parser.add_argument("--provider", choices=["auto", "mock", "deepseek"], default="auto")
    parser.add_argument("--search-provider", choices=["auto", "live", "mock", "none"], default="auto")
    parser.add_argument("--no-web-search", action="store_true", help="Skip web search fact grounding")
    parser.add_argument("--search-only", action="store_true", help="Run only cultural fact search and exit")
    parser.add_argument("--show-all-prompts", action="store_true", help="Print composed image_prompt for every page")
    parser.add_argument("--json-out", help="Optional path to save full structured JSON output")
    args = parser.parse_args()

    if args.search_only:
        report = search_cultural_facts(
            theme=args.theme,
            provider=args.search_provider,
            default_mode="live",
        )
        print_search_report(report)
        if args.json_out:
            out_path = Path(args.json_out)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"\nSaved JSON to: {out_path}")
        return

    langs = normalize_languages(args.languages)
    provider = get_provider(args.provider)
    story = provider.generate_story(
        StoryRequest(
            theme=args.theme,
            target_languages=langs,
            age_band=args.age_band,
            include_branch=not args.no_branch,
            use_web_search=not args.no_web_search,
            search_provider=args.search_provider,
        )
    )

    print_story_report(story, show_all_prompts=args.show_all_prompts)

    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(story, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nSaved JSON to: {out_path}")


if __name__ == "__main__":
    main()
