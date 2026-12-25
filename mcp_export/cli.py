"""Standalone CLI for CityTales MCP: export."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcp_export.server import (
    SUPPORTED_AGE_BANDS,
    SUPPORTED_FORMATS,
    SUPPORTED_LANGS,
    tool_export_bundle,
    tool_export_epub3,
    tool_export_html5_flipbook,
    tool_validate_export_compliance,
)


def _ensure_utf8_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def main() -> int:
    _ensure_utf8_stdout()
    parser = argparse.ArgumentParser(
        description="Package CityTales storybooks into EPUB3 / HTML5 3D Flipbook bundles or run 3-stage compliance checks."
    )
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--story-id", help="Built-in or custom story ID (e.g. cheungchau, taio, opera, tram).")
    src.add_argument("--book-json", help="Path to a story book JSON file.")

    parser.add_argument("--format", choices=list(SUPPORTED_FORMATS), default="bundle", help="Export format (default: bundle).")
    parser.add_argument("--lang", choices=list(SUPPORTED_LANGS), default="zh-TW", help="Primary language (default: zh-TW).")
    parser.add_argument("--age-band", choices=list(SUPPORTED_AGE_BANDS), default="3-6", help="Default age band (default: 3-6).")
    parser.add_argument("--output-path", help="Exact destination file path.")
    parser.add_argument("--output-dir", help="Destination directory (filename chosen automatically).")
    parser.add_argument("--compliance-only", action="store_true", help="Run 3-stage compliance audit without writing files.")
    parser.add_argument("--skip-epub-xml", action="store_true", help="With --compliance-only, skip in-memory EPUB3 XML validation.")
    args = parser.parse_args()

    book_json_str = None
    if args.book_json:
        book_json_str = Path(args.book_json).read_text(encoding="utf-8")

    if args.compliance_only:
        res = tool_validate_export_compliance(
            story_id=args.story_id,
            book_json=book_json_str,
            lang=args.lang,
            age_band=args.age_band,
            check_epub_xml=not args.skip_epub_xml,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("overall_passed") else 1

    fn_map = {
        "epub": tool_export_epub3,
        "html5": tool_export_html5_flipbook,
        "bundle": tool_export_bundle,
    }
    res = fn_map[args.format](
        story_id=args.story_id,
        book_json=book_json_str,
        output_path=args.output_path,
        output_dir=args.output_dir,
        lang=args.lang,
        age_band=args.age_band,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
