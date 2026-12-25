"""CLI runner for CityTales MCP: illustration (OpenRouter Seedream 5.5 + text overlays)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_CITYTALES_ROOT = str(Path(__file__).resolve().parent.parent)
if _CITYTALES_ROOT not in sys.path:
    sys.path.insert(0, _CITYTALES_ROOT)

from mcp_illustration.server import tool_generate_book_illustrations  # noqa: E402


def _ensure_utf8() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def main() -> None:
    _ensure_utf8()
    parser = argparse.ArgumentParser(description="Generate 0.65:1 comic illustrations and overlay multilingual story text.")
    parser.add_argument("--storyboard-json", required=True, help="Path to MCP: pre-illustration 8-page JSON")
    parser.add_argument("--reference-sheet", default=None, help="Path to master Ben & Mommy Bao character reference sheet")
    parser.add_argument("--output-dir", required=True, help="Output folder for raw/ and <lang>/ PNGs + manifest.json")
    parser.add_argument("--languages", nargs="+", default=None, help="Languages to overlay (default: storyboard target_languages)")
    parser.add_argument("--provider", choices=["auto", "mock", "openrouter"], default="auto")
    parser.add_argument("--model", default="bytedance-seed/seedream-5-5")
    parser.add_argument("--pages", nargs="+", type=int, default=None, help="Optional subset of page numbers, e.g. --pages 1")
    parser.add_argument("--skip-existing", action="store_true", help="Reuse existing raw/page_XX.png without re-calling the API")
    parser.add_argument("--no-element-refs", action="store_true", help="Disable attaching cultural element reference photos (@Image2+)")
    args = parser.parse_args()

    sb = json.loads(Path(args.storyboard_json).read_text(encoding="utf-8"))
    manifest = tool_generate_book_illustrations(
        storyboard_json=sb,
        reference_sheet_path=args.reference_sheet,
        output_dir=args.output_dir,
        languages=args.languages,
        provider=args.provider,
        model=args.model,
        pages_subset=args.pages,
        skip_existing=args.skip_existing,
        use_element_references=not args.no_element_refs,
    )

    print("=" * 72)
    print(f"CityTales MCP: illustration  |  Story ID: {manifest['story_id']}")
    print(f"Provider: {manifest['provider']}  |  Model: {manifest['model']}")
    print(f"Canvas: {manifest['target_dimensions']} ({manifest['aspect_ratio']})  |  Pages: {manifest['pages_generated']}")
    print(f"Languages: {', '.join(manifest['languages'])}  |  Manifest: {manifest['manifest_path']}")
    print("=" * 72)
    for p in manifest["pages"]:
        gen = p["generation"]
        state = "REUSED" if gen.get("skipped_existing") else f"OK (attempts={gen.get('attempts', 1)})"
        refs_note = f" | refs={', '.join(p['element_references_used'])}" if p.get("element_references_used") else ""
        print(f"  P{p['page_no']:02d} [{state}]{refs_note} -> {p['raw_image_path']}")
        for lang, ov in p["overlays"].items():
            print(f"       [{lang}] ({ov['render_style']}) {ov['output_path']} :: {ov['text']}")
    print("=" * 72)


if __name__ == "__main__":
    main()
