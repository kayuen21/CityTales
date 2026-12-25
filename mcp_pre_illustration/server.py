"""MCP Server: citytales-pre-illustration

Exposes 4 independently callable MCP tools over UTF-8 stdio:
  1. generate_comic_prompts(story_json, page_count=8, provider="auto", strict_safety=False, image_search="auto", reference_download_dir=None)
  2. revise_comic_page_prompt(storyboard_json, page_no, instruction, provider="auto")
  3. validate_comic_prompts(storyboard_json, strict_safety=False)
  4. search_element_reference_images(theme, elements=None, max_results_per_element=2, search_provider="auto", download_dir=None)

Automatically uses official FastMCP if installed; otherwise runs a built-in
spec-compliant JSON-RPC 2.0 stdio server using Python 3.12 stdlib only.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from mcp_pre_illustration import __version__
    from mcp_pre_illustration.image_search import search_element_reference_images as _search_element_images
    from mcp_pre_illustration.providers import PreIllustrationRequest, get_provider
    from mcp_pre_illustration.schema import validate_comic_prompts
else:
    from . import __version__
    from .image_search import search_element_reference_images as _search_element_images
    from .providers import PreIllustrationRequest, get_provider
    from .schema import validate_comic_prompts

SERVER_NAME = "citytales-pre-illustration"
PROTOCOL_VERSION = "2024-11-05"


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def tool_generate_comic_prompts(
    story_json: str | Dict[str, Any],
    page_count: int = 8,
    provider: str = "auto",
    strict_safety: bool = False,
    image_search: str = "auto",
    reference_download_dir: str | None = None,
) -> Dict[str, Any]:
    story = json.loads(story_json) if isinstance(story_json, str) else story_json
    req = PreIllustrationRequest(
        story=story,
        page_count=int(page_count or 8),
        strict_safety=bool(strict_safety),
        image_search=str(image_search or "auto"),
        reference_download_dir=reference_download_dir,
    )
    return get_provider(provider).generate_prompts(req)


def tool_search_element_reference_images(
    theme: str,
    elements: List[Any] | None = None,
    max_results_per_element: int = 2,
    search_provider: str = "auto",
    download_dir: str | None = None,
) -> Dict[str, Any]:
    return _search_element_images(
        theme=str(theme),
        elements=elements,
        max_results_per_element=int(max_results_per_element or 2),
        provider=str(search_provider or "auto"),
        default_mode="mock",
        download_dir=download_dir,
    )


def tool_revise_comic_page_prompt(
    storyboard_json: str | Dict[str, Any],
    page_no: int,
    instruction: str,
    provider: str = "auto",
) -> Dict[str, Any]:
    sb = json.loads(storyboard_json) if isinstance(storyboard_json, str) else storyboard_json
    return get_provider(provider).revise_page_prompt(sb, int(page_no), str(instruction))


def tool_validate_comic_prompts(
    storyboard_json: str | Dict[str, Any],
    strict_safety: bool = False,
) -> Dict[str, Any]:
    sb = json.loads(storyboard_json) if isinstance(storyboard_json, str) else storyboard_json
    return validate_comic_prompts(sb, strict_safety=bool(strict_safety))


TOOL_DEFINITIONS: List[Dict[str, Any]] = [
    {
        "name": "generate_comic_prompts",
        "description": (
            "Convert an MCP: story JSON into EXACTLY 8 (default) vertical 0.65:1 (832x1280) "
            "2-panel split-comic image generation prompts (UPPER PANEL + LOWER PANEL), "
            "locked to Ben (小包) & Mommy Bao (包媽媽) in childish, colourful, cartoon style "
            "with NO text/speech bubbles and a Stage-2 child-safety pre-illustration check."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "story_json": {
                    "description": "Output JSON object or JSON string from MCP: story.",
                    "oneOf": [{"type": "object"}, {"type": "string"}],
                },
                "page_count": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 20,
                    "default": 8,
                    "description": "Exact number of comic page prompts to produce (default 8).",
                },
                "provider": {
                    "type": "string",
                    "enum": ["auto", "mock", "deepseek"],
                    "default": "auto",
                },
                "strict_safety": {
                    "type": "boolean",
                    "default": False,
                    "description": "Treat child-safety flags as blocking errors instead of warnings.",
                },
                "image_search": {
                    "type": "string",
                    "enum": ["auto", "live", "mock", "none"],
                    "default": "auto",
                    "description": "Search reference photos for special cultural elements in the story.",
                },
                "reference_download_dir": {
                    "type": ["string", "null"],
                    "default": None,
                    "description": "Optional directory to download verified reference photos for MCP: illustration (@Image2+).",
                },
            },
            "required": ["story_json"],
        },
    },
    {
        "name": "revise_comic_page_prompt",
        "description": "Revise a single comic page's upper/lower panels and recompose its locked 0.65:1 prompt.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "storyboard_json": {
                    "oneOf": [{"type": "object"}, {"type": "string"}],
                },
                "page_no": {"type": "integer", "minimum": 1},
                "instruction": {"type": "string"},
                "provider": {"type": "string", "enum": ["auto", "mock", "deepseek"], "default": "auto"},
            },
            "required": ["storyboard_json", "page_no", "instruction"],
        },
    },
    {
        "name": "validate_comic_prompts",
        "description": "Run the Stage-2 pre-illustration compliance & prompt-completeness gate.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "storyboard_json": {"oneOf": [{"type": "object"}, {"type": "string"}]},
                "strict_safety": {"type": "boolean", "default": False},
            },
            "required": ["storyboard_json"],
        },
    },
    {
        "name": "search_element_reference_images",
        "description": (
            "Search Wikimedia reference photos for special cultural elements (landmarks, foods, costumes, "
            "props, parade floats) in a city-culture story theme and optionally download verified images."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "theme": {"type": "string"},
                "elements": {"type": ["array", "null"], "items": {"oneOf": [{"type": "string"}, {"type": "object"}]}, "default": None},
                "max_results_per_element": {"type": "integer", "minimum": 1, "maximum": 5, "default": 2},
                "search_provider": {"type": "string", "enum": ["auto", "live", "mock", "none"], "default": "auto"},
                "download_dir": {"type": ["string", "null"], "default": None},
            },
            "required": ["theme"],
        },
    },
]


def _dispatch_tool(name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    if name == "generate_comic_prompts":
        return tool_generate_comic_prompts(
            story_json=args["story_json"],
            page_count=args.get("page_count", 8),
            provider=args.get("provider", "auto"),
            strict_safety=args.get("strict_safety", False),
            image_search=args.get("image_search", "auto"),
            reference_download_dir=args.get("reference_download_dir"),
        )
    if name == "search_element_reference_images":
        return tool_search_element_reference_images(
            theme=args["theme"],
            elements=args.get("elements"),
            max_results_per_element=args.get("max_results_per_element", 2),
            search_provider=args.get("search_provider", "auto"),
            download_dir=args.get("download_dir"),
        )
    if name == "revise_comic_page_prompt":
        return tool_revise_comic_page_prompt(
            storyboard_json=args["storyboard_json"],
            page_no=int(args["page_no"]),
            instruction=args["instruction"],
            provider=args.get("provider", "auto"),
        )
    if name == "validate_comic_prompts":
        return tool_validate_comic_prompts(
            storyboard_json=args["storyboard_json"],
            strict_safety=args.get("strict_safety", False),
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
    def generate_comic_prompts(
        story_json: str,
        page_count: int = 8,
        provider: str = "auto",
        strict_safety: bool = False,
        image_search: str = "auto",
        reference_download_dir: str | None = None,
    ) -> Dict[str, Any]:
        """Generate 8 vertical 0.65:1 2-panel split-comic image prompts from an MCP: story JSON."""
        return tool_generate_comic_prompts(
            story_json, page_count, provider, strict_safety, image_search, reference_download_dir
        )

    @mcp.tool()
    def search_element_reference_images(
        theme: str,
        elements: List[str] | None = None,
        max_results_per_element: int = 2,
        search_provider: str = "auto",
        download_dir: str | None = None,
    ) -> Dict[str, Any]:
        """Search verified Wikimedia reference photos for distinctive cultural elements in a story."""
        return tool_search_element_reference_images(
            theme, elements, max_results_per_element, search_provider, download_dir
        )

    @mcp.tool()
    def revise_comic_page_prompt(
        storyboard_json: str,
        page_no: int,
        instruction: str,
        provider: str = "auto",
    ) -> Dict[str, Any]:
        """Revise a single comic page's upper/lower panels and recompose its locked prompt."""
        return tool_revise_comic_page_prompt(storyboard_json, page_no, instruction, provider)

    @mcp.tool()
    def validate_comic_prompts(storyboard_json: str, strict_safety: bool = False) -> Dict[str, Any]:
        """Run Stage-2 pre-illustration compliance and completeness validation."""
        return tool_validate_comic_prompts(storyboard_json, strict_safety)

    mcp.run(transport="stdio")


def main() -> None:
    parser = argparse.ArgumentParser(description="CityTales MCP: pre-illustration server")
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
