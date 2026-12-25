"""CLI tester for CityTales MCP: pre-illustration (8-page 2-panel comic prompts)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_CITYTALES_ROOT = str(Path(__file__).resolve().parent.parent)
if _CITYTALES_ROOT not in sys.path:
    sys.path.insert(0, _CITYTALES_ROOT)

from mcp_pre_illustration.providers import PreIllustrationRequest, get_provider  # noqa: E402
from mcp_story.providers import StoryRequest, get_provider as get_story_provider  # noqa: E402
from mcp_story.schema import normalize_languages  # noqa: E402


def _ensure_utf8() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def print_storyboard(sb: dict) -> None:
    layout = sb["comic_layout"]
    val = sb.get("validation", {})
    langs = sb.get("target_languages", ["zh-TW"])
    first_lang = langs[0]

    print("=" * 76)
    print(f"CityTales MCP: pre-illustration  |  Story ID: {sb['story_id']}")
    print(f"Theme: {sb['theme']}  |  Age Band: {sb['age_band']}  |  Provider: {sb['provider']}")
    print(
        f"Pages: {sb['page_count']}  |  Ratio: {layout['aspect_ratio']} "
        f"({layout['target_width']}x{layout['target_height']}, API fallback {layout['api_fallback_ratio']})"
    )
    print(
        f"Split: {layout['split_type']} "
        f"(upper {int(layout['upper_panel_ratio']*100)}% / gutter {int(layout['gutter_ratio']*100)}% / "
        f"lower {int(layout['lower_panel_ratio']*100)}% + bottom {int(layout['lower_safe_zone_ratio']*100)}% safe zone)"
    )
    print("=" * 76)

    print("\n[Master Character Reference Sheet Prompt]")
    print(f"  {sb['character_sheet_prompt']}")

    elem_refs = sb.get("element_references") or []
    if elem_refs:
        meta = sb.get("element_image_search") or {}
        print(f"\n[Special Cultural Element Reference Images]  (provider: {meta.get('provider', 'n/a')})")
        for elem in elem_refs:
            sel = elem.get("selected_image") or {}
            pnos = ", ".join(f"P{n:02d}" for n in (elem.get("page_numbers") or [])) or "all"
            print(f"  - {elem.get('name')}  [{pnos}]")
            if sel.get("image_url"):
                print(f"      URL:   {sel['image_url']}")
            if elem.get("local_path"):
                print(f"      LOCAL: {elem['local_path']}")

    print("\n" + "-" * 76)
    print(f"ALL {len(sb['pages'])} TWO-PANEL COMIC IMAGE PROMPTS")
    print("-" * 76)
    for p in sb["pages"]:
        b_tag = f" [Branch {p['branch_id']}]" if p.get("branch_id") else ""
        overlay = (p.get("overlay_text") or {}).get(first_lang, "")
        print(f"\n### PAGE {p['page_no']:02d}{b_tag}  (scene: {p['source_scene_id']} | overlay: {p['overlay_render_style']})")
        if overlay:
            print(f"  Overlay [{first_lang}]: {overlay}")
        print(f"  UPPER: ({p['upper_panel'].get('camera_shot')}) {p['upper_panel'].get('action')}")
        print(f"  LOWER: ({p['lower_panel'].get('camera_shot')}) {p['lower_panel'].get('action')}")
        print(f"  IMAGE PROMPT:\n    {p['image_prompt']}")

    print("\n" + "-" * 76)
    status = "PASS" if val.get("passed") else "FAIL"
    print(
        f"Validation: {status}  |  Prompts complete: {val.get('stats', {}).get('prompts_complete', 'n/a')}  |  "
        f"Safety flags: {len(val.get('safety_flags') or [])}"
    )
    for err in val.get("errors") or []:
        print(f"  [ERROR] {err}")
    for warn in val.get("warnings") or []:
        print(f"  [WARN]  {warn}")
    print("=" * 76)


def main() -> None:
    _ensure_utf8()
    parser = argparse.ArgumentParser(description="Generate 8 vertical 0.65:1 2-panel comic prompts from MCP: story.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--story-json", help="Path to an existing MCP: story JSON file")
    group.add_argument("--theme", help="Run MCP: story + MCP: pre-illustration directly from a theme")
    parser.add_argument("--languages", nargs="+", default=["zh-TW", "en"])
    parser.add_argument("--age-band", choices=["3-6", "7-10"], default="3-6")
    parser.add_argument("--page-count", type=int, default=8)
    parser.add_argument("--provider", choices=["auto", "mock", "deepseek"], default="auto")
    parser.add_argument("--story-provider", choices=["auto", "mock", "deepseek"], default="mock")
    parser.add_argument("--strict-safety", action="store_true")
    parser.add_argument("--image-search", choices=["auto", "live", "mock", "none"], default="auto")
    parser.add_argument("--download-refs", default=None, help="Optional folder to download verified element reference photos")
    parser.add_argument("--json-out", help="Optional output path to save the 8-page storyboard JSON")
    args = parser.parse_args()

    if args.story_json:
        story = json.loads(Path(args.story_json).read_text(encoding="utf-8"))
    else:
        langs = normalize_languages(args.languages)
        story = get_story_provider(args.story_provider).generate_story(
            StoryRequest(theme=args.theme, target_languages=langs, age_band=args.age_band)
        )

    sb = get_provider(args.provider).generate_prompts(
        PreIllustrationRequest(
            story=story,
            page_count=args.page_count,
            strict_safety=args.strict_safety,
            image_search=args.image_search,
            reference_download_dir=args.download_refs,
        )
    )
    print_storyboard(sb)

    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(sb, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nSaved storyboard JSON to: {out_path}")


if __name__ == "__main__":
    main()
