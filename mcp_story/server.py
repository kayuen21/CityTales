"""MCP Server: citytales-story

Exposes 5 independently callable MCP tools over stdio:
  1. search_cultural_facts(theme, max_results, provider)
  2. generate_story_outline(theme, target_languages, age_band, include_branch, provider)
  3. revise_story_section(story_json, page_no, instruction, provider)
  4. validate_story_text(story_json)
  5. generate_story_quiz(story_json, num_questions, provider)

Automatically uses official FastMCP if the `mcp` package is installed;
otherwise falls back to a built-in spec-compliant JSON-RPC 2.0 stdio server
using only the Python 3.12 standard library.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

# Allow running both as `python server.py` and `python -m mcp_story.server`
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from mcp_story import __version__
    from mcp_story.providers import StoryRequest, get_provider
    from mcp_story.schema import SUPPORTED_LANGUAGES, normalize_languages, validate_story
    from mcp_story.web_search import search_cultural_facts
else:
    from . import __version__
    from .providers import StoryRequest, get_provider
    from .schema import SUPPORTED_LANGUAGES, normalize_languages, validate_story
    from .web_search import search_cultural_facts

SERVER_NAME = "citytales-story"
PROTOCOL_VERSION = "2024-11-05"


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


# ---------------- Core Tool Implementations ---------------- #

def tool_search_cultural_facts(
    theme: str,
    max_results: int = 5,
    provider: str = "auto",
) -> Dict[str, Any]:
    return search_cultural_facts(
        theme=str(theme).strip(),
        max_results=int(max_results or 5),
        provider=str(provider or "auto").strip(),
        default_mode="live",
    )


def tool_generate_story_outline(
    theme: str,
    target_languages: List[str] | str | None = None,
    age_band: str = "3-6",
    include_branch: bool = True,
    provider: str = "auto",
    use_web_search: bool = True,
    search_provider: str = "auto",
) -> Dict[str, Any]:
    langs = normalize_languages(target_languages if target_languages is not None else ["zh-TW", "en"])
    req = StoryRequest(
        theme=str(theme).strip(),
        target_languages=langs,
        age_band=str(age_band or "3-6").strip(),
        include_branch=bool(include_branch),
        use_web_search=bool(use_web_search),
        search_provider=str(search_provider or "auto").strip(),
    )
    selected = get_provider(provider)
    return selected.generate_story(req)


def tool_revise_story_section(
    story_json: str | Dict[str, Any],
    page_no: int,
    instruction: str,
    provider: str = "auto",
) -> Dict[str, Any]:
    story = json.loads(story_json) if isinstance(story_json, str) else story_json
    selected = get_provider(provider)
    return selected.revise_page(story, int(page_no), str(instruction))


def tool_validate_story_text(story_json: str | Dict[str, Any]) -> Dict[str, Any]:
    story = json.loads(story_json) if isinstance(story_json, str) else story_json
    return validate_story(story)


def tool_generate_story_quiz(
    story_json: str | Dict[str, Any],
    num_questions: int | None = None,
    provider: str = "auto",
    age_band: str | None = None,
) -> Dict[str, Any]:
    story = json.loads(story_json) if isinstance(story_json, str) else story_json
    selected = get_provider(provider)
    return selected.generate_quiz(story, num_questions=num_questions, age_band=age_band)


TOOL_DEFINITIONS: List[Dict[str, Any]] = [
    {
        "name": "search_cultural_facts",
        "description": (
            "Search verified city culture & heritage facts (with cited URLs) before writing a story "
            "to ensure cultural/historical accuracy. Uses Wikimedia (zh/en) API + DuckDuckGo HTML fallback "
            "(zero extra API key; optional Tavily if TAVILY_API_KEY is set), or offline curated HK facts in mock mode."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "theme": {
                    "type": "string",
                    "description": "City culture theme to fact-check, e.g. '長洲太平清醮', '澳門大三巴'.",
                },
                "max_results": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 10,
                    "default": 5,
                },
                "provider": {
                    "type": "string",
                    "enum": ["auto", "live", "mock", "none"],
                    "default": "auto",
                    "description": "'auto' uses live web search (or STORY_WEB_SEARCH env var); 'mock' runs 100% offline.",
                },
            },
            "required": ["theme"],
        },
    },
    {
        "name": "generate_story_outline",
        "description": (
            "Generate an easy-to-understand multilingual city culture picture-book story outline "
            "starring 小包 (Ben) and his mom 包媽媽 (Mommy Bao / Mamã Bao), with locked "
            "childish/colourful/cartoon image generation prompts (`visual_bible` + per-page `image_prompt`) "
            "and TWO text versions per language: "
            "(1) `whole_story` / per-page `full_text` for reading aloud & TTS, and "
            "(2) `image_texts` / per-page `image_text` short captions for placing on images. "
            "Defaults to offline mock mode when no DeepSeek API key is configured."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "theme": {
                    "type": "string",
                    "description": "City culture theme, e.g. '長洲太平清醮', '大澳棚屋', '天星小輪'.",
                },
                "target_languages": {
                    "type": "array",
                    "items": {"type": "string"},
                    "default": ["zh-TW", "en"],
                    "description": f"Target languages ({', '.join(SUPPORTED_LANGUAGES)}, or aliases like 繁體中文/英文/葡文).",
                },
                "age_band": {
                    "type": "string",
                    "enum": ["3-6", "7-10"],
                    "default": "3-6",
                    "description": "Target children age band controlling sentence length and overlay budget.",
                },
                "include_branch": {
                    "type": "boolean",
                    "default": True,
                    "description": "Include one interactive choice branching into A/B paths.",
                },
                "provider": {
                    "type": "string",
                    "enum": ["auto", "mock", "deepseek"],
                    "default": "auto",
                    "description": "Provider backend ('auto' uses mock offline unless STORY_PROVIDER=deepseek and DEEPSEEK_API_KEY are set).",
                },
                "use_web_search": {
                    "type": "boolean",
                    "default": True,
                    "description": "Run cultural fact-grounding search before outlining the story.",
                },
                "search_provider": {
                    "type": "string",
                    "enum": ["auto", "live", "mock", "none"],
                    "default": "auto",
                    "description": "Web search backend ('auto': mock for offline provider, live for DeepSeek).",
                },
            },
            "required": ["theme"],
        },
    },
    {
        "name": "revise_story_section",
        "description": (
            "Revise a single page of an existing story JSON (multi-turn co-creation) "
            "and re-compile both `whole_story` and short `image_texts` views."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "story_json": {
                    "description": "Existing story JSON object or serialized JSON string.",
                    "oneOf": [{"type": "object"}, {"type": "string"}],
                },
                "page_no": {
                    "type": "integer",
                    "minimum": 1,
                    "description": "1-based page number to revise.",
                },
                "instruction": {
                    "type": "string",
                    "description": "Revision instruction, e.g. 'make it shorter and simpler' or 'warmer tone'.",
                },
                "provider": {
                    "type": "string",
                    "enum": ["auto", "mock", "deepseek"],
                    "default": "auto",
                },
            },
            "required": ["story_json", "page_no", "instruction"],
        },
    },
    {
        "name": "validate_story_text",
        "description": (
            "Validate a story JSON for schema completeness, presence of both text versions "
            "(`whole_story` and short `image_texts`), age-band overlay length caps, readability, and branching links."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "story_json": {
                    "description": "Story JSON object or serialized JSON string to validate.",
                    "oneOf": [{"type": "object"}, {"type": "string"}],
                }
            },
            "required": ["story_json"],
        },
    },
    {
        "name": "generate_story_quiz",
        "description": (
            "Generate a multilingual child-friendly comprehension quiz and explorer badge "
            "grounded in an MCP: story JSON so kids can unlock/master the story tree."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "story_json": {"oneOf": [{"type": "object"}, {"type": "string"}]},
                "num_questions": {"type": ["integer", "null"], "minimum": 1, "maximum": 5, "default": None},
                "age_band": {"type": ["string", "null"], "enum": ["3-6", "7-10", None], "default": None},
                "provider": {"type": "string", "enum": ["auto", "mock", "deepseek"], "default": "auto"},
            },
            "required": ["story_json"],
        },
    },
]


def _dispatch_tool(name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    if name == "search_cultural_facts":
        return tool_search_cultural_facts(
            theme=args["theme"],
            max_results=args.get("max_results", 5),
            provider=args.get("provider", "auto"),
        )
    if name == "generate_story_outline":
        return tool_generate_story_outline(
            theme=args["theme"],
            target_languages=args.get("target_languages", ["zh-TW", "en"]),
            age_band=args.get("age_band", "3-6"),
            include_branch=args.get("include_branch", True),
            provider=args.get("provider", "auto"),
            use_web_search=args.get("use_web_search", True),
            search_provider=args.get("search_provider", "auto"),
        )
    if name == "revise_story_section":
        return tool_revise_story_section(
            story_json=args["story_json"],
            page_no=int(args["page_no"]),
            instruction=args["instruction"],
            provider=args.get("provider", "auto"),
        )
    if name == "validate_story_text":
        return tool_validate_story_text(story_json=args["story_json"])
    if name == "generate_story_quiz":
        return tool_generate_story_quiz(
            story_json=args["story_json"],
            num_questions=args.get("num_questions"),
            provider=args.get("provider", "auto"),
            age_band=args.get("age_band"),
        )
    raise ValueError(f"Unknown tool: {name}")


# ---------------- Built-in JSON-RPC 2.0 Stdio MCP Fallback ---------------- #

def _write_jsonrpc(msg: Dict[str, Any]) -> None:
    line = json.dumps(msg, ensure_ascii=False)
    sys.stdout.write(line + "\n")
    sys.stdout.flush()


def run_stdlib_stdio_server() -> None:
    """Zero-dependency MCP JSON-RPC 2.0 server over UTF-8 newline-delimited stdio."""
    _ensure_utf8_stdio()
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as exc:
            _write_jsonrpc(
                {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": f"Parse error: {exc}"},
                }
            )
            continue

        req_id = req.get("id")
        method = req.get("method", "")
        params = req.get("params") or {}

        # Notifications have no id and expect no response
        if req_id is None:
            continue

        if method == "initialize":
            client_proto = params.get("protocolVersion") or PROTOCOL_VERSION
            _write_jsonrpc(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "protocolVersion": client_proto,
                        "capabilities": {"tools": {"listChanged": False}},
                        "serverInfo": {"name": SERVER_NAME, "version": __version__},
                    },
                }
            )
        elif method == "ping":
            _write_jsonrpc({"jsonrpc": "2.0", "id": req_id, "result": {}})
        elif method == "tools/list":
            _write_jsonrpc(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {"tools": TOOL_DEFINITIONS},
                }
            )
        elif method == "tools/call":
            tool_name = params.get("name", "")
            tool_args = params.get("arguments") or {}
            try:
                data = _dispatch_tool(tool_name, tool_args)
                _write_jsonrpc(
                    {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {
                            "content": [
                                {
                                    "type": "text",
                                    "text": json.dumps(data, ensure_ascii=False, indent=2),
                                }
                            ],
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
                        "result": {
                            "content": [{"type": "text", "text": f"Error: {exc}"}],
                            "isError": True,
                        },
                    }
                )
        else:
            _write_jsonrpc(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32601, "message": f"Method not found: {method}"},
                }
            )


def run_fastmcp_server() -> None:
    from mcp.server.fastmcp import FastMCP  # type: ignore

    mcp = FastMCP(SERVER_NAME)

    @mcp.tool()
    def search_cultural_facts(
        theme: str,
        max_results: int = 5,
        provider: str = "auto",
    ) -> Dict[str, Any]:
        """Search verified city culture & heritage facts with cited URLs."""
        return tool_search_cultural_facts(theme=theme, max_results=max_results, provider=provider)

    @mcp.tool()
    def generate_story_outline(
        theme: str,
        target_languages: List[str] | None = None,
        age_band: str = "3-6",
        include_branch: bool = True,
        provider: str = "auto",
        use_web_search: bool = True,
        search_provider: str = "auto",
    ) -> Dict[str, Any]:
        """Generate a city culture picture-book story grounded in web search with BOTH whole_story and short image_texts."""
        return tool_generate_story_outline(
            theme=theme,
            target_languages=target_languages or ["zh-TW", "en"],
            age_band=age_band,
            include_branch=include_branch,
            provider=provider,
            use_web_search=use_web_search,
            search_provider=search_provider,
        )

    @mcp.tool()
    def revise_story_section(
        story_json: str,
        page_no: int,
        instruction: str,
        provider: str = "auto",
    ) -> Dict[str, Any]:
        """Revise one page and refresh both whole_story and short image_texts."""
        return tool_revise_story_section(
            story_json=story_json,
            page_no=page_no,
            instruction=instruction,
            provider=provider,
        )

    @mcp.tool()
    def validate_story_text(story_json: str) -> Dict[str, Any]:
        """Validate dual text versions, overlay length budgets, readability, and branch links."""
        return tool_validate_story_text(story_json=story_json)

    @mcp.tool()
    def generate_story_quiz(
        story_json: str,
        num_questions: int | None = None,
        provider: str = "auto",
        age_band: str | None = None,
    ) -> Dict[str, Any]:
        """Generate a multilingual child-friendly comprehension quiz & explorer/scholar badge."""
        return tool_generate_story_quiz(
            story_json=story_json,
            num_questions=num_questions,
            provider=provider,
            age_band=age_band,
        )

    mcp.run(transport="stdio")


def main() -> None:
    parser = argparse.ArgumentParser(description="CityTales MCP: story server")
    parser.add_argument("--transport", choices=["stdio"], default="stdio")
    parser.add_argument(
        "--force-fallback",
        action="store_true",
        help="Use built-in stdlib JSON-RPC 2.0 stdio transport even if FastMCP is installed.",
    )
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
