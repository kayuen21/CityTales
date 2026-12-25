"""MCP Server: citytales-export

Exposes 4 independently callable MCP tools over UTF-8 stdio:
  1. validate_export_compliance(story_id, book_json, lang, age_band, check_epub_xml, static_dir, custom_stories_dir)
  2. export_epub3(story_id, book_json, output_path, output_dir, lang, age_band, static_dir, custom_stories_dir)
  3. export_html5_flipbook(story_id, book_json, output_path, output_dir, lang, age_band, static_dir, custom_stories_dir)
  4. export_bundle(story_id, book_json, output_path, output_dir, lang, age_band, static_dir, custom_stories_dir)

Automatically uses official FastMCP if installed; otherwise runs a built-in
spec-compliant JSON-RPC 2.0 stdio server using Python 3.12 stdlib only.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import sys
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from mcp_export import __version__
else:
    from . import __version__

from orchestrator.exporter import (
    SUPPORTED_AGE_BANDS,
    SUPPORTED_FORMATS,
    SUPPORTED_LANGS,
    _available_age_bands,
    _safe_slug,
    build_epub3_bytes,
    build_export_package,
    load_book_for_export,
    run_stage3_export_compliance,
)
from orchestrator.pipeline import CUSTOM_STORIES_DIR, PROJECT_ROOT

SERVER_NAME = "citytales-export"
PROTOCOL_VERSION = "2024-11-05"


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _normalize_lang(lang: Optional[str]) -> str:
    val = (lang or "zh-TW").strip()
    return val if val in SUPPORTED_LANGS else "zh-TW"


def _normalize_age_band(age_band: Optional[str]) -> str:
    val = (age_band or "3-6").strip()
    return val if val in SUPPORTED_AGE_BANDS else "3-6"


def _resolve_book(
    story_id: Optional[str] = None,
    book_json: Optional[str | Dict[str, Any]] = None,
    static_dir: Optional[str] = None,
    custom_stories_dir: Optional[str] = None,
) -> tuple[Dict[str, Any], Path, Path]:
    s_dir = Path(static_dir) if static_dir else PROJECT_ROOT
    c_dir = Path(custom_stories_dir) if custom_stories_dir else CUSTOM_STORIES_DIR

    if book_json is not None:
        if isinstance(book_json, str):
            parsed = json.loads(book_json)
        elif isinstance(book_json, dict):
            parsed = book_json
        else:
            raise ValueError("book_json must be a JSON object or JSON string.")
        if not isinstance(parsed, dict):
            raise ValueError("book_json must deserialize to a JSON object.")
        return parsed, s_dir, c_dir

    sid = (story_id or "").strip()
    if not sid:
        raise ValueError("Either story_id or book_json is required.")
    book = load_book_for_export(sid, static_dir=s_dir, custom_stories_dir=c_dir)
    if book is None:
        raise ValueError(f"Story not found: {sid}")
    return book, s_dir, c_dir


def _write_bytes_atomic(
    data: bytes,
    default_filename: str,
    output_path: Optional[str] = None,
    output_dir: Optional[str] = None,
) -> Path:
    if output_path:
        target = Path(output_path)
    elif output_dir:
        target = Path(output_dir) / default_filename
    else:
        target = PROJECT_ROOT / "generated" / "exports" / default_filename

    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target.with_name(f"{target.name}.tmp")
    tmp_path.write_bytes(data)
    os.replace(tmp_path, target)
    return target.resolve()


def _extract_compliance_from_zip(data: bytes) -> Optional[Dict[str, Any]]:
    try:
        with zipfile.ZipFile(io.BytesIO(data), "r") as zf:
            if "compliance_report.json" in zf.namelist():
                raw = zf.read("compliance_report.json").decode("utf-8")
                obj = json.loads(raw)
                if isinstance(obj, dict):
                    return obj
    except Exception:
        pass
    return None


def _extract_included_epubs(data: bytes) -> List[str]:
    try:
        with zipfile.ZipFile(io.BytesIO(data), "r") as zf:
            return sorted(name for name in zf.namelist() if name.lower().endswith(".epub"))
    except Exception:
        return []


def tool_validate_export_compliance(
    story_id: Optional[str] = None,
    book_json: Optional[str | Dict[str, Any]] = None,
    lang: str = "zh-TW",
    age_band: str = "3-6",
    check_epub_xml: bool = True,
    static_dir: Optional[str] = None,
    custom_stories_dir: Optional[str] = None,
) -> Dict[str, Any]:
    book, s_dir, c_dir = _resolve_book(story_id, book_json, static_dir, custom_stories_dir)
    norm_lang = _normalize_lang(lang)
    norm_band = _normalize_age_band(age_band)

    epub_bytes_map: Optional[Dict[str, bytes]] = None
    if check_epub_xml:
        slug = _safe_slug(str(book.get("id") or book.get("story_id") or story_id or "story"))
        epub_bytes_map = {}
        for band in _available_age_bands(book, norm_band):
            b_name = f"citytales_{slug}_{norm_lang}_{band}.epub"
            epub_bytes_map[b_name] = build_epub3_bytes(
                book,
                lang=norm_lang,
                age_band=band,
                static_dir=s_dir,
                custom_stories_dir=c_dir,
            )

    report = run_stage3_export_compliance(
        book,
        lang=norm_lang,
        age_band=norm_band,
        static_dir=s_dir,
        custom_stories_dir=c_dir,
        epub_bytes_map=epub_bytes_map,
    )
    return {"ok": True, **report}


def tool_export_epub3(
    story_id: Optional[str] = None,
    book_json: Optional[str | Dict[str, Any]] = None,
    output_path: Optional[str] = None,
    output_dir: Optional[str] = None,
    lang: str = "zh-TW",
    age_band: str = "3-6",
    static_dir: Optional[str] = None,
    custom_stories_dir: Optional[str] = None,
) -> Dict[str, Any]:
    book, s_dir, c_dir = _resolve_book(story_id, book_json, static_dir, custom_stories_dir)
    norm_lang = _normalize_lang(lang)
    norm_band = _normalize_age_band(age_band)

    data, content_type, filename = build_export_package(
        book,
        fmt="epub",
        lang=norm_lang,
        age_band=norm_band,
        static_dir=s_dir,
        custom_stories_dir=c_dir,
    )
    compliance = run_stage3_export_compliance(
        book,
        lang=norm_lang,
        age_band=norm_band,
        static_dir=s_dir,
        custom_stories_dir=c_dir,
        epub_bytes_map={filename: data},
    )
    out_path = _write_bytes_atomic(data, filename, output_path=output_path, output_dir=output_dir)
    resolved_id = str(book.get("id") or book.get("story_id") or story_id or "")
    return {
        "ok": True,
        "story_id": resolved_id,
        "format": "epub",
        "lang": norm_lang,
        "age_band": norm_band,
        "filename": filename,
        "output_path": str(out_path),
        "size_bytes": len(data),
        "content_type": content_type,
        "compliance": compliance,
    }


def tool_export_html5_flipbook(
    story_id: Optional[str] = None,
    book_json: Optional[str | Dict[str, Any]] = None,
    output_path: Optional[str] = None,
    output_dir: Optional[str] = None,
    lang: str = "zh-TW",
    age_band: str = "3-6",
    static_dir: Optional[str] = None,
    custom_stories_dir: Optional[str] = None,
) -> Dict[str, Any]:
    book, s_dir, c_dir = _resolve_book(story_id, book_json, static_dir, custom_stories_dir)
    norm_lang = _normalize_lang(lang)
    norm_band = _normalize_age_band(age_band)

    data, content_type, filename = build_export_package(
        book,
        fmt="html5",
        lang=norm_lang,
        age_band=norm_band,
        static_dir=s_dir,
        custom_stories_dir=c_dir,
    )
    compliance = _extract_compliance_from_zip(data) or run_stage3_export_compliance(
        book,
        lang=norm_lang,
        age_band=norm_band,
        static_dir=s_dir,
        custom_stories_dir=c_dir,
    )
    out_path = _write_bytes_atomic(data, filename, output_path=output_path, output_dir=output_dir)
    resolved_id = str(book.get("id") or book.get("story_id") or story_id or "")
    return {
        "ok": True,
        "story_id": resolved_id,
        "format": "html5",
        "lang": norm_lang,
        "age_band": norm_band,
        "filename": filename,
        "output_path": str(out_path),
        "size_bytes": len(data),
        "content_type": content_type,
        "compliance": compliance,
    }


def tool_export_bundle(
    story_id: Optional[str] = None,
    book_json: Optional[str | Dict[str, Any]] = None,
    output_path: Optional[str] = None,
    output_dir: Optional[str] = None,
    lang: str = "zh-TW",
    age_band: str = "3-6",
    static_dir: Optional[str] = None,
    custom_stories_dir: Optional[str] = None,
) -> Dict[str, Any]:
    book, s_dir, c_dir = _resolve_book(story_id, book_json, static_dir, custom_stories_dir)
    norm_lang = _normalize_lang(lang)
    norm_band = _normalize_age_band(age_band)

    data, content_type, filename = build_export_package(
        book,
        fmt="bundle",
        lang=norm_lang,
        age_band=norm_band,
        static_dir=s_dir,
        custom_stories_dir=c_dir,
    )
    compliance = _extract_compliance_from_zip(data) or run_stage3_export_compliance(
        book,
        lang=norm_lang,
        age_band=norm_band,
        static_dir=s_dir,
        custom_stories_dir=c_dir,
    )
    included_epubs = _extract_included_epubs(data)
    out_path = _write_bytes_atomic(data, filename, output_path=output_path, output_dir=output_dir)
    resolved_id = str(book.get("id") or book.get("story_id") or story_id or "")
    return {
        "ok": True,
        "story_id": resolved_id,
        "format": "bundle",
        "lang": norm_lang,
        "age_band": norm_band,
        "filename": filename,
        "output_path": str(out_path),
        "size_bytes": len(data),
        "content_type": content_type,
        "included_epubs": included_epubs,
        "compliance": compliance,
    }


_COMMON_SOURCE_PROPS: Dict[str, Any] = {
    "story_id": {"type": ["string", "null"], "description": "Built-in or custom story ID."},
    "book_json": {"oneOf": [{"type": "object"}, {"type": "string"}, {"type": "null"}]},
    "lang": {"type": "string", "enum": list(SUPPORTED_LANGS), "default": "zh-TW"},
    "age_band": {"type": "string", "enum": list(SUPPORTED_AGE_BANDS), "default": "3-6"},
    "static_dir": {"type": ["string", "null"]},
    "custom_stories_dir": {"type": ["string", "null"]},
}

_COMMON_OUTPUT_PROPS: Dict[str, Any] = {
    **_COMMON_SOURCE_PROPS,
    "output_path": {"type": ["string", "null"], "description": "Exact output file path."},
    "output_dir": {"type": ["string", "null"], "description": "Output directory (uses default filename)."},
}

TOOL_DEFINITIONS: List[Dict[str, Any]] = [
    {
        "name": "validate_export_compliance",
        "description": (
            "Run CityTales 3-Stage Values & Safety Compliance audit (post-story, pre-illustration, "
            "and pre-export asset/quiz/EPUB3-XML validation) for a story."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_SOURCE_PROPS,
                "check_epub_xml": {"type": "boolean", "default": True},
            },
        },
    },
    {
        "name": "export_epub3",
        "description": (
            "Package a CityTales story into a standards-compliant EPUB 3.0 file with uncompressed "
            "mimetype, illustrations, embedded audio, cultural facts, and interactive quiz reveals."
        ),
        "inputSchema": {
            "type": "object",
            "properties": _COMMON_OUTPUT_PROPS,
        },
    },
    {
        "name": "export_html5_flipbook",
        "description": (
            "Package a CityTales story into a zero-CDN, offline file://-compatible HTML5 3D Flipbook "
            "ZIP archive with embedded compliance_report.json."
        ),
        "inputSchema": {
            "type": "object",
            "properties": _COMMON_OUTPUT_PROPS,
        },
    },
    {
        "name": "export_bundle",
        "description": (
            "Package a CityTales story into a combined publishing ZIP containing EPUB3 files for all "
            "available age bands (3-6 and 7-10), offline HTML5 3D Flipbook, compliance_report.json, and README.txt."
        ),
        "inputSchema": {
            "type": "object",
            "properties": _COMMON_OUTPUT_PROPS,
        },
    },
]


def _dispatch_tool(name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    if name == "validate_export_compliance":
        return tool_validate_export_compliance(
            story_id=args.get("story_id"),
            book_json=args.get("book_json"),
            lang=args.get("lang", "zh-TW"),
            age_band=args.get("age_band", "3-6"),
            check_epub_xml=bool(args.get("check_epub_xml", True)),
            static_dir=args.get("static_dir"),
            custom_stories_dir=args.get("custom_stories_dir"),
        )
    if name == "export_epub3":
        return tool_export_epub3(
            story_id=args.get("story_id"),
            book_json=args.get("book_json"),
            output_path=args.get("output_path"),
            output_dir=args.get("output_dir"),
            lang=args.get("lang", "zh-TW"),
            age_band=args.get("age_band", "3-6"),
            static_dir=args.get("static_dir"),
            custom_stories_dir=args.get("custom_stories_dir"),
        )
    if name == "export_html5_flipbook":
        return tool_export_html5_flipbook(
            story_id=args.get("story_id"),
            book_json=args.get("book_json"),
            output_path=args.get("output_path"),
            output_dir=args.get("output_dir"),
            lang=args.get("lang", "zh-TW"),
            age_band=args.get("age_band", "3-6"),
            static_dir=args.get("static_dir"),
            custom_stories_dir=args.get("custom_stories_dir"),
        )
    if name == "export_bundle":
        return tool_export_bundle(
            story_id=args.get("story_id"),
            book_json=args.get("book_json"),
            output_path=args.get("output_path"),
            output_dir=args.get("output_dir"),
            lang=args.get("lang", "zh-TW"),
            age_band=args.get("age_band", "3-6"),
            static_dir=args.get("static_dir"),
            custom_stories_dir=args.get("custom_stories_dir"),
        )
    raise ValueError(f"Unknown tool: {name}")


def _write_jsonrpc(msg: Dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(msg, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def run_stdlib_stdio_server() -> None:
    _ensure_utf8_stdio()
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as exc:
            _write_jsonrpc({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {exc}"}})
            continue

        req_id = req.get("id")
        method = req.get("method", "")
        params = req.get("params") or {}
        if req_id is None:
            continue

        if method == "initialize":
            _write_jsonrpc(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "protocolVersion": params.get("protocolVersion") or PROTOCOL_VERSION,
                        "capabilities": {"tools": {"listChanged": False}},
                        "serverInfo": {"name": SERVER_NAME, "version": __version__},
                    },
                }
            )
        elif method == "ping":
            _write_jsonrpc({"jsonrpc": "2.0", "id": req_id, "result": {}})
        elif method == "tools/list":
            _write_jsonrpc({"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOL_DEFINITIONS}})
        elif method == "tools/call":
            try:
                data = _dispatch_tool(params.get("name", ""), params.get("arguments") or {})
                _write_jsonrpc(
                    {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {
                            "content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False, indent=2)}],
                            "structuredContent": data,
                            "isError": False,
                        },
                    }
                )
            except Exception as exc:
                _write_jsonrpc(
                    {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {"content": [{"type": "text", "text": f"Error: {exc}"}], "isError": True},
                    }
                )
        else:
            _write_jsonrpc({"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}})


def run_fastmcp_server() -> None:
    from mcp.server.fastmcp import FastMCP  # type: ignore

    mcp = FastMCP(SERVER_NAME)

    @mcp.tool()
    def validate_export_compliance(
        story_id: str | None = None,
        book_json: str | None = None,
        lang: str = "zh-TW",
        age_band: str = "3-6",
        check_epub_xml: bool = True,
        static_dir: str | None = None,
        custom_stories_dir: str | None = None,
    ) -> Dict[str, Any]:
        """Run 3-Stage Values & Safety Compliance audit (including optional EPUB3 XML check)."""
        return tool_validate_export_compliance(
            story_id=story_id,
            book_json=book_json,
            lang=lang,
            age_band=age_band,
            check_epub_xml=check_epub_xml,
            static_dir=static_dir,
            custom_stories_dir=custom_stories_dir,
        )

    @mcp.tool()
    def export_epub3(
        story_id: str | None = None,
        book_json: str | None = None,
        output_path: str | None = None,
        output_dir: str | None = None,
        lang: str = "zh-TW",
        age_band: str = "3-6",
        static_dir: str | None = None,
        custom_stories_dir: str | None = None,
    ) -> Dict[str, Any]:
        """Export a CityTales story to a standards-compliant EPUB 3.0 file."""
        return tool_export_epub3(
            story_id=story_id,
            book_json=book_json,
            output_path=output_path,
            output_dir=output_dir,
            lang=lang,
            age_band=age_band,
            static_dir=static_dir,
            custom_stories_dir=custom_stories_dir,
        )

    @mcp.tool()
    def export_html5_flipbook(
        story_id: str | None = None,
        book_json: str | None = None,
        output_path: str | None = None,
        output_dir: str | None = None,
        lang: str = "zh-TW",
        age_band: str = "3-6",
        static_dir: str | None = None,
        custom_stories_dir: str | None = None,
    ) -> Dict[str, Any]:
        """Export a CityTales story to an offline HTML5 3D Flipbook ZIP archive."""
        return tool_export_html5_flipbook(
            story_id=story_id,
            book_json=book_json,
            output_path=output_path,
            output_dir=output_dir,
            lang=lang,
            age_band=age_band,
            static_dir=static_dir,
            custom_stories_dir=custom_stories_dir,
        )

    @mcp.tool()
    def export_bundle(
        story_id: str | None = None,
        book_json: str | None = None,
        output_path: str | None = None,
        output_dir: str | None = None,
        lang: str = "zh-TW",
        age_band: str = "3-6",
        static_dir: str | None = None,
        custom_stories_dir: str | None = None,
    ) -> Dict[str, Any]:
        """Export dual-age EPUB3 files + offline HTML5 3D Flipbook + compliance report bundle ZIP."""
        return tool_export_bundle(
            story_id=story_id,
            book_json=book_json,
            output_path=output_path,
            output_dir=output_dir,
            lang=lang,
            age_band=age_band,
            static_dir=static_dir,
            custom_stories_dir=custom_stories_dir,
        )

    mcp.run(transport="stdio")


def main() -> None:
    parser = argparse.ArgumentParser(description="CityTales MCP: export server")
    parser.add_argument("--transport", choices=["stdio"], default="stdio")
    parser.add_argument("--force-fallback", action="store_true")
    args = parser.parse_args()

    _ensure_utf8_stdio()
    if args.force_fallback:
        run_stdlib_stdio_server()
        return
    try:
        import mcp.server.fastmcp  # type: ignore  # noqa: F401
    except ImportError:
        run_stdlib_stdio_server()
    else:
        run_fastmcp_server()


if __name__ == "__main__":
    main()
