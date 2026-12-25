"""MCP Server: citytales-illustration

Exposes 2 independently callable MCP tools over UTF-8 stdio:
  1. generate_book_illustrations(storyboard_json, reference_sheet_path, output_dir, languages, provider, model, pages_subset, skip_existing)
  2. apply_text_overlay(image_path, text, output_path, lang, render_style, speaker)

Automatically uses official FastMCP if installed; otherwise runs a built-in
spec-compliant JSON-RPC 2.0 stdio server using Python 3.12 stdlib + Pillow/httpx.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import io
import json
import shutil
import sys
import threading
from pathlib import Path
from typing import Any, Callable, Dict, List

from PIL import Image

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from mcp_illustration import __version__
    from mcp_illustration.overlay import fit_to_target_canvas, render_text_overlay
    from mcp_illustration.providers import IllustrationRequest, get_provider
else:
    from . import __version__
    from .overlay import fit_to_target_canvas, render_text_overlay
    from .providers import IllustrationRequest, get_provider

SERVER_NAME = "citytales-illustration"
PROTOCOL_VERSION = "2024-11-05"


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def tool_apply_text_overlay(
    image_path: str,
    text: str,
    output_path: str,
    lang: str = "zh-TW",
    render_style: str = "caption_card",
    speaker: str = "narrator",
    target_w: int = 832,
    target_h: int = 1280,
) -> Dict[str, Any]:
    return render_text_overlay(
        image_path=image_path,
        text=text,
        output_path=output_path,
        lang=lang,
        render_style=render_style,
        speaker=speaker,
        target_w=int(target_w),
        target_h=int(target_h),
    )


def _resolve_page_element_refs(page: Dict[str, Any], global_refs: List[Dict[str, Any]]) -> List[Dict[str, str]]:
    """Collect existing local reference photo paths linked to a single comic page."""
    by_id = {str(e.get("id")): e for e in (global_refs or []) if e.get("id")}
    resolved: List[Dict[str, str]] = []
    seen = set()

    candidates = list(page.get("element_references") or [])
    if not candidates and page.get("element_reference_ids"):
        candidates = [by_id[eid] for eid in page["element_reference_ids"] if eid in by_id]

    for item in candidates:
        lp = item.get("local_path") or (by_id.get(str(item.get("id") or "")) or {}).get("local_path") or ""
        if not lp or not Path(lp).exists():
            continue
        key = str(Path(lp).resolve()).lower()
        if key in seen:
            continue
        seen.add(key)
        resolved.append(
            {
                "id": str(item.get("id") or ""),
                "name": str(item.get("name") or ""),
                "visual_focus": str(item.get("visual_focus") or ""),
                "path": str(lp),
            }
        )
    return resolved


def tool_generate_book_illustrations(
    storyboard_json: str | Dict[str, Any],
    reference_sheet_path: str | None,
    output_dir: str,
    languages: List[str] | None = None,
    provider: str = "auto",
    model: str = "bytedance-seed/seedream-5-5",
    pages_subset: List[int] | None = None,
    skip_existing: bool = False,
    use_element_references: bool = True,
    max_workers: int = 2,
    progress_cb: Callable[[int, int, int], None] | None = None,
) -> Dict[str, Any]:
    sb = json.loads(storyboard_json) if isinstance(storyboard_json, str) else storyboard_json
    out_root = Path(output_dir)
    raw_dir = out_root / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    layout = sb.get("comic_layout") or {}
    target_w = int(layout.get("target_width") or 832)
    target_h = int(layout.get("target_height") or 1280)
    api_ratio = str(layout.get("api_fallback_ratio") or "2:3")

    target_langs = list(languages or sb.get("target_languages") or ["zh-TW", "en"])
    for lang in target_langs:
        (out_root / lang).mkdir(parents=True, exist_ok=True)
    allowed_pages = set(int(x) for x in pages_subset) if pages_subset else None

    if reference_sheet_path and Path(reference_sheet_path).exists():
        dst_ref = out_root / Path(reference_sheet_path).name
        if Path(reference_sheet_path).resolve() != dst_ref.resolve():
            shutil.copy2(reference_sheet_path, dst_ref)

    selected = get_provider(provider)
    global_elem_refs = list(sb.get("element_references") or [])
    pages_to_run = [
        page for page in (sb.get("pages") or [])
        if allowed_pages is None or int(page.get("page_no") or 0) in allowed_pages
    ]

    def _process_page(page: Dict[str, Any]) -> Dict[str, Any]:
        pno = int(page.get("page_no") or 0)
        raw_path = raw_dir / f"page_{pno:02d}.png"
        gen_meta: Dict[str, Any] = {}
        extra_refs = _resolve_page_element_refs(page, global_elem_refs) if use_element_references else []

        if skip_existing and raw_path.exists():
            gen_meta = {
                "skipped_existing": True,
                "provider": selected.name,
                "model": model,
                "extra_references_used": [e["name"] for e in extra_refs],
            }
        else:
            raw_bytes, gen_meta = selected.generate_image(
                IllustrationRequest(
                    prompt=str(page.get("image_prompt") or ""),
                    negative_prompt=str(page.get("negative_prompt") or ""),
                    reference_image_path=reference_sheet_path,
                    extra_references=extra_refs,
                    aspect_ratio=api_ratio,
                    resolution="1K",
                    output_format="png",
                    model=model,
                    page_no=pno,
                )
            )
            # Fit cleanly to exact 0.65:1 (832x1280) lossless PNG
            raw_img = Image.open(io.BytesIO(raw_bytes))
            fitted = fit_to_target_canvas(raw_img, target_w=target_w, target_h=target_h)
            fitted.save(raw_path, format="PNG")

        # Overlay MCP: story short image_text for every target language
        overlay_map = page.get("overlay_text") or {}
        render_style = str(page.get("overlay_render_style") or "caption_card")
        speaker = str(page.get("speaker") or "narrator")
        rendered_langs: Dict[str, Any] = {}

        for lang in target_langs:
            caption = str(overlay_map.get(lang) or overlay_map.get("zh-TW") or "")
            lang_out = out_root / lang / f"page_{pno:02d}.png"
            rendered_langs[lang] = render_text_overlay(
                image_path=raw_path,
                text=caption,
                output_path=lang_out,
                lang=lang,
                render_style=render_style,
                speaker=speaker,
                target_w=target_w,
                target_h=target_h,
            )

        return {
            "page_no": pno,
            "source_scene_id": page.get("source_scene_id"),
            "branch_id": page.get("branch_id"),
            "raw_image_path": str(raw_path),
            "element_references_used": [e["name"] for e in extra_refs],
            "generation": gen_meta,
            "overlays": rendered_langs,
        }

    results: List[Dict[str, Any]] = []
    total_pages = len(pages_to_run)
    workers = max(1, min(int(max_workers or 1), total_pages or 1))
    cb_lock = threading.Lock()
    done_count = 0

    if workers > 1 and total_pages > 1:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {pool.submit(_process_page, page): page for page in pages_to_run}
            for fut in as_completed(futures):
                res = fut.result()
                results.append(res)
                if progress_cb is not None:
                    with cb_lock:
                        done_count += 1
                        progress_cb(done_count, total_pages, int(res["page_no"]))
    else:
        for page in pages_to_run:
            res = _process_page(page)
            results.append(res)
            if progress_cb is not None:
                done_count += 1
                progress_cb(done_count, total_pages, int(res["page_no"]))

    results.sort(key=lambda r: int(r.get("page_no") or 0))

    manifest = {
        "story_id": sb.get("story_id"),
        "theme": sb.get("theme"),
        "title": sb.get("title"),
        "provider": selected.name,
        "model": model,
        "target_dimensions": f"{target_w}x{target_h}",
        "aspect_ratio": "0.65:1",
        "reference_sheet_path": reference_sheet_path,
        "languages": target_langs,
        "pages_generated": len(results),
        "pages": results,
    }
    manifest_path = out_root / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    manifest["manifest_path"] = str(manifest_path)
    return manifest


TOOL_DEFINITIONS: List[Dict[str, Any]] = [
    {
        "name": "generate_book_illustrations",
        "description": (
            "Generate 0.65:1 (832x1280) 2-panel comic illustrations from an MCP: pre-illustration storyboard "
            "using OpenRouter (`bytedance-seed/seedream-5-5` by default; overrideable via `model`) conditioned on the Character Reference Sheet "
            "(or offline mock placeholders), and programmatically overlay MCP: story's short `image_text` per language."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "storyboard_json": {"oneOf": [{"type": "object"}, {"type": "string"}]},
                "reference_sheet_path": {"type": ["string", "null"]},
                "output_dir": {"type": "string"},
                "languages": {"type": "array", "items": {"type": "string"}},
                "provider": {"type": "string", "enum": ["auto", "mock", "openrouter"], "default": "auto"},
                "model": {"type": "string", "default": "bytedance-seed/seedream-5-5"},
                "pages_subset": {"type": "array", "items": {"type": "integer"}},
                "skip_existing": {"type": "boolean", "default": False},
                "use_element_references": {"type": "boolean", "default": True},
                "max_workers": {"type": "integer", "minimum": 1, "maximum": 8, "default": 2},
            },
            "required": ["storyboard_json", "output_dir"],
        },
    },
    {
        "name": "apply_text_overlay",
        "description": "Overlay crisp multilingual caption card or cartoon speech bubble onto an 832x1280 (0.65:1) comic page.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "image_path": {"type": "string"},
                "text": {"type": "string"},
                "output_path": {"type": "string"},
                "lang": {"type": "string", "default": "zh-TW"},
                "render_style": {"type": "string", "enum": ["caption_card", "speech_bubble"], "default": "caption_card"},
                "speaker": {"type": "string", "default": "narrator"},
            },
            "required": ["image_path", "text", "output_path"],
        },
    },
]


def _dispatch_tool(name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    if name == "generate_book_illustrations":
        return tool_generate_book_illustrations(
            storyboard_json=args["storyboard_json"],
            reference_sheet_path=args.get("reference_sheet_path"),
            output_dir=args["output_dir"],
            languages=args.get("languages"),
            provider=args.get("provider", "auto"),
            model=args.get("model", "bytedance-seed/seedream-5-5"),
            pages_subset=args.get("pages_subset"),
            skip_existing=args.get("skip_existing", False),
            use_element_references=args.get("use_element_references", True),
            max_workers=int(args.get("max_workers", 2)),
        )
    if name == "apply_text_overlay":
        return tool_apply_text_overlay(
            image_path=args["image_path"],
            text=args["text"],
            output_path=args["output_path"],
            lang=args.get("lang", "zh-TW"),
            render_style=args.get("render_style", "caption_card"),
            speaker=args.get("speaker", "narrator"),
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
    def generate_book_illustrations(
        storyboard_json: str,
        reference_sheet_path: str | None = None,
        output_dir: str = "./generated/book",
        languages: List[str] | None = None,
        provider: str = "auto",
        model: str = "bytedance-seed/seedream-5-5",
        pages_subset: List[int] | None = None,
        skip_existing: bool = False,
        use_element_references: bool = True,
        max_workers: int = 2,
    ) -> Dict[str, Any]:
        """Generate 0.65:1 comic pages via OpenRouter (default: Seedream 5.5) + multilingual text overlays."""
        return tool_generate_book_illustrations(
            storyboard_json,
            reference_sheet_path,
            output_dir,
            languages,
            provider,
            model,
            pages_subset,
            skip_existing,
            use_element_references,
            max_workers,
        )

    @mcp.tool()
    def apply_text_overlay(
        image_path: str,
        text: str,
        output_path: str,
        lang: str = "zh-TW",
        render_style: str = "caption_card",
        speaker: str = "narrator",
    ) -> Dict[str, Any]:
        """Apply crisp multilingual caption card or speech bubble to an 832x1280 comic image."""
        return tool_apply_text_overlay(image_path, text, output_path, lang, render_style, speaker)

    mcp.run(transport="stdio")


def main() -> None:
    parser = argparse.ArgumentParser(description="CityTales MCP: illustration server")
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
