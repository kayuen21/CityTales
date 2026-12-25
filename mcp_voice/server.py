"""MCP Server: citytales-voice

Exposes 4 independently callable MCP tools over UTF-8 stdio:
  1. synthesize_speech(text, output_path, lang="zh-TW", speaker="narrator", voice=None, speed=None, instructions=None, provider="auto", model="qwen/qwen-audio-3.1-tts-flash", age_band="3-6", pronunciation_overrides=None)
  2. synthesize_story_narration(story_json, output_dir, languages=None, text_source="full_text", pages_subset=None, provider="auto", model="qwen/qwen-audio-3.1-tts-flash", skip_existing=False, pronunciation_overrides=None)
  3. list_voice_presets(lang=None)
  4. check_pronunciation(text, lang="zh-TW", pronunciation_overrides=None)

Automatically uses official FastMCP if installed; otherwise runs a built-in
spec-compliant JSON-RPC 2.0 stdio server using Python 3.12 stdlib + httpx.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import sys
import threading
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from mcp_voice import __version__
    from mcp_voice.pronunciation import audit_pronunciation_risks
    from mcp_voice.providers import VoiceRequest, get_provider
    from mcp_voice.providers.openrouter_provider import DEFAULT_MODEL, probe_audio_duration
    from mcp_voice.voices import list_voice_presets as _list_presets, resolve_voice_preset
else:
    from . import __version__
    from .pronunciation import audit_pronunciation_risks
    from .providers import VoiceRequest, get_provider
    from .providers.openrouter_provider import DEFAULT_MODEL, probe_audio_duration
    from .voices import list_voice_presets as _list_presets, resolve_voice_preset

SERVER_NAME = "citytales-voice"
PROTOCOL_VERSION = "2024-11-05"


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def tool_list_voice_presets(lang: Optional[str] = None) -> Dict[str, Any]:
    return {"model": DEFAULT_MODEL, "presets": _list_presets(lang)}


def tool_check_pronunciation(
    text: str,
    lang: str = "zh-TW",
    pronunciation_overrides: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    return audit_pronunciation_risks(
        text=str(text or ""),
        lang=str(lang or "zh-TW"),
        custom_overrides=pronunciation_overrides,
    )


def tool_synthesize_speech(
    text: str,
    output_path: str,
    lang: str = "zh-TW",
    speaker: str = "narrator",
    voice: Optional[str] = None,
    speed: Optional[float] = None,
    instructions: Optional[str] = None,
    provider: str = "auto",
    model: str = DEFAULT_MODEL,
    age_band: str = "3-6",
    pronunciation_overrides: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    clean_text = (text or "").strip()
    if not clean_text:
        raise ValueError("Input text must not be empty.")

    preset = resolve_voice_preset(
        lang=lang,
        speaker=speaker,
        voice_override=voice,
        speed_override=speed,
        instructions_override=instructions,
        age_band=age_band,
    )
    selected = get_provider(provider)
    audio_bytes, meta = selected.synthesize(
        VoiceRequest(
            text=clean_text,
            lang=preset["lang"],
            speaker=preset["speaker"],
            voice=preset["voice"],
            speed=preset["speed"],
            instructions=preset["instructions"],
            response_format="mp3",
            model=model or DEFAULT_MODEL,
            age_band=age_band,
            pronunciation_overrides=pronunciation_overrides,
        )
    )

    out_p = Path(output_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_bytes(audio_bytes)
    duration = probe_audio_duration(out_p)
    audit = audit_pronunciation_risks(clean_text, preset["lang"], pronunciation_overrides)

    return {
        "output_path": str(out_p),
        "text": clean_text,
        "duration_seconds": duration,
        "bytes": len(audio_bytes),
        "remaining_pronunciation_risks": audit["remaining_risks"],
        "generation": meta,
    }


def _extract_page_text(page: Dict[str, Any], lang: str, text_source: str) -> str:
    """Support both MCP: story JSON (`full_text`/`image_text`) and storyboard JSON (`narration_snippet`/`overlay_text`)."""
    if text_source == "image_text":
        order = ("image_text", "overlay_text", "full_text", "narration_snippet")
    else:
        order = ("full_text", "narration_snippet", "image_text", "overlay_text")
    for key in order:
        bucket = page.get(key)
        if isinstance(bucket, dict):
            txt = str(bucket.get(lang) or bucket.get("zh-TW") or "").strip()
            if txt:
                return txt
    return ""


def tool_synthesize_story_narration(
    story_json: str | Dict[str, Any],
    output_dir: str,
    languages: Optional[List[str]] = None,
    text_source: str = "full_text",
    pages_subset: Optional[List[int]] = None,
    provider: str = "auto",
    model: str = DEFAULT_MODEL,
    skip_existing: bool = False,
    pronunciation_overrides: Optional[Dict[str, str]] = None,
    max_workers: int = 3,
    progress_cb: Optional[Callable[[int, int, int, str], None]] = None,
) -> Dict[str, Any]:
    data = json.loads(story_json) if isinstance(story_json, str) else story_json
    out_root = Path(output_dir)
    out_root.mkdir(parents=True, exist_ok=True)

    target_langs = list(languages or data.get("target_languages") or ["zh-TW", "en"])
    for lang in target_langs:
        (out_root / lang).mkdir(parents=True, exist_ok=True)

    allowed_pages = set(int(x) for x in pages_subset) if pages_subset else None
    age_band = str(data.get("age_band") or "3-6")
    selected = get_provider(provider)

    pages_selected: List[int] = []
    audio_by_page: Dict[int, Dict[str, Any]] = {}
    tasks: List[Tuple[int, str, str, Path]] = []

    for page in data.get("pages") or []:
        pno = int(page.get("page_no") or 0)
        if allowed_pages is not None and pno not in allowed_pages:
            continue
        if pno not in audio_by_page:
            pages_selected.append(pno)
            audio_by_page[pno] = {}
        for lang in target_langs:
            text = _extract_page_text(page, lang, text_source)
            if not text:
                continue
            out_p = out_root / lang / f"page_{pno:02d}.mp3"
            tasks.append((pno, lang, text, out_p))

    def _synthesize_clip(task: Tuple[int, str, str, Path]) -> Tuple[int, str, Dict[str, Any]]:
        pno, lang, text, out_p = task
        if skip_existing and out_p.exists() and out_p.stat().st_size > 0:
            return pno, lang, {
                "output_path": str(out_p),
                "text": text,
                "duration_seconds": probe_audio_duration(out_p),
                "bytes": out_p.stat().st_size,
                "skipped_existing": True,
            }
        preset = resolve_voice_preset(lang=lang, speaker="narrator", age_band=age_band)
        audio_bytes, meta = selected.synthesize(
            VoiceRequest(
                text=text,
                lang=preset["lang"],
                speaker=preset["speaker"],
                voice=preset["voice"],
                speed=preset["speed"],
                instructions=preset["instructions"],
                response_format="mp3",
                model=model or DEFAULT_MODEL,
                age_band=age_band,
                pronunciation_overrides=pronunciation_overrides,
            )
        )
        out_p.write_bytes(audio_bytes)
        return pno, lang, {
            "output_path": str(out_p),
            "text": text,
            "duration_seconds": probe_audio_duration(out_p),
            "bytes": len(audio_bytes),
            "generation": meta,
        }

    total_clips = len(tasks)
    workers = max(1, min(int(max_workers or 1), total_clips or 1))
    cb_lock = threading.Lock()
    done_clips = 0

    if workers > 1 and total_clips > 1:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(_synthesize_clip, t) for t in tasks]
            for fut in as_completed(futures):
                pno, lang, clip_meta = fut.result()
                audio_by_page[pno][lang] = clip_meta
                if progress_cb is not None:
                    with cb_lock:
                        done_clips += 1
                        progress_cb(done_clips, total_clips, pno, lang)
    else:
        for t in tasks:
            pno, lang, clip_meta = _synthesize_clip(t)
            audio_by_page[pno][lang] = clip_meta
            if progress_cb is not None:
                done_clips += 1
                progress_cb(done_clips, total_clips, pno, lang)

    results = [
        {"page_no": pno, "speaker": "narrator", "audio": audio_by_page[pno]}
        for pno in sorted(pages_selected)
    ]

    manifest = {
        "story_id": data.get("story_id"),
        "theme": data.get("theme"),
        "provider": selected.name,
        "model": model or DEFAULT_MODEL,
        "languages": target_langs,
        "text_source": text_source,
        "pages_synthesized": len(results),
        "pages": results,
    }
    manifest_path = out_root / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    manifest["manifest_path"] = str(manifest_path)
    return manifest


TOOL_DEFINITIONS: List[Dict[str, Any]] = [
    {
        "name": "synthesize_speech",
        "description": (
            "Synthesize a single multilingual MP3 voice clip via OpenRouter Qwen-Audio-3.1-TTS Flash "
            "(`qwen/qwen-audio-3.1-tts-flash`) with character voice presets for narrator, Ben (小包), "
            "and Mommy Bao (包媽媽)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "output_path": {"type": "string"},
                "lang": {"type": "string", "default": "zh-TW"},
                "speaker": {"type": "string", "enum": ["narrator", "char_ben", "char_mom"], "default": "narrator"},
                "voice": {"type": ["string", "null"], "default": None},
                "speed": {"type": ["number", "null"], "default": None},
                "instructions": {"type": ["string", "null"], "default": None},
                "provider": {"type": "string", "enum": ["auto", "mock", "openrouter"], "default": "auto"},
                "model": {"type": "string", "default": DEFAULT_MODEL},
                "age_band": {"type": "string", "default": "3-6"},
                "pronunciation_overrides": {"type": ["object", "null"], "default": None},
            },
            "required": ["text", "output_path"],
        },
    },
    {
        "name": "synthesize_story_narration",
        "description": (
            "Generate per-page MP3 narration clips across target languages from either an MCP: story JSON "
            "or an MCP: pre-illustration storyboard JSON, writing <lang>/page_XX.mp3 and manifest.json."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "story_json": {"oneOf": [{"type": "object"}, {"type": "string"}]},
                "output_dir": {"type": "string"},
                "languages": {"type": "array", "items": {"type": "string"}},
                "text_source": {"type": "string", "enum": ["full_text", "image_text"], "default": "full_text"},
                "pages_subset": {"type": "array", "items": {"type": "integer"}},
                "provider": {"type": "string", "enum": ["auto", "mock", "openrouter"], "default": "auto"},
                "model": {"type": "string", "default": DEFAULT_MODEL},
                "skip_existing": {"type": "boolean", "default": False},
                "pronunciation_overrides": {"type": ["object", "null"], "default": None},
                "max_workers": {"type": "integer", "minimum": 1, "maximum": 12, "default": 3},
            },
            "required": ["story_json", "output_dir"],
        },
    },
    {
        "name": "list_voice_presets",
        "description": "List verified Qwen-Audio-3.1-TTS Flash character voice presets per language.",
        "inputSchema": {
            "type": "object",
            "properties": {"lang": {"type": ["string", "null"], "default": None}},
        },
    },
    {
        "name": "check_pronunciation",
        "description": (
            "Apply the HK/Macau/GBA TTS-only pronunciation lexicon (preserving authentic display text) "
            "and flag any remaining rare or CJK Extension A/B characters that may be mispronounced."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "lang": {"type": "string", "default": "zh-TW"},
                "pronunciation_overrides": {"type": ["object", "null"], "default": None},
            },
            "required": ["text"],
        },
    },
]


def _dispatch_tool(name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    if name == "synthesize_speech":
        return tool_synthesize_speech(
            text=args["text"],
            output_path=args["output_path"],
            lang=args.get("lang", "zh-TW"),
            speaker=args.get("speaker", "narrator"),
            voice=args.get("voice"),
            speed=args.get("speed"),
            instructions=args.get("instructions"),
            provider=args.get("provider", "auto"),
            model=args.get("model", DEFAULT_MODEL),
            age_band=args.get("age_band", "3-6"),
            pronunciation_overrides=args.get("pronunciation_overrides"),
        )
    if name == "synthesize_story_narration":
        return tool_synthesize_story_narration(
            story_json=args["story_json"],
            output_dir=args["output_dir"],
            languages=args.get("languages"),
            text_source=args.get("text_source", "full_text"),
            pages_subset=args.get("pages_subset"),
            provider=args.get("provider", "auto"),
            model=args.get("model", DEFAULT_MODEL),
            skip_existing=args.get("skip_existing", False),
            pronunciation_overrides=args.get("pronunciation_overrides"),
            max_workers=int(args.get("max_workers", 3)),
        )
    if name == "list_voice_presets":
        return tool_list_voice_presets(lang=args.get("lang"))
    if name == "check_pronunciation":
        return tool_check_pronunciation(
            text=args["text"],
            lang=args.get("lang", "zh-TW"),
            pronunciation_overrides=args.get("pronunciation_overrides"),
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
    def synthesize_speech(
        text: str,
        output_path: str,
        lang: str = "zh-TW",
        speaker: str = "narrator",
        voice: str | None = None,
        speed: float | None = None,
        instructions: str | None = None,
        provider: str = "auto",
        model: str = DEFAULT_MODEL,
        age_band: str = "3-6",
        pronunciation_overrides: Dict[str, str] | None = None,
    ) -> Dict[str, Any]:
        """Synthesize a single multilingual MP3 clip via Qwen-Audio-3.1-TTS Flash."""
        return tool_synthesize_speech(
            text, output_path, lang, speaker, voice, speed, instructions, provider, model, age_band, pronunciation_overrides
        )

    @mcp.tool()
    def synthesize_story_narration(
        story_json: str,
        output_dir: str,
        languages: List[str] | None = None,
        text_source: str = "full_text",
        pages_subset: List[int] | None = None,
        provider: str = "auto",
        model: str = DEFAULT_MODEL,
        skip_existing: bool = False,
        pronunciation_overrides: Dict[str, str] | None = None,
        max_workers: int = 3,
    ) -> Dict[str, Any]:
        """Generate per-page MP3 narration clips from an MCP: story or storyboard JSON."""
        return tool_synthesize_story_narration(
            story_json, output_dir, languages, text_source, pages_subset, provider, model, skip_existing, pronunciation_overrides, max_workers
        )

    @mcp.tool()
    def list_voice_presets(lang: str | None = None) -> Dict[str, Any]:
        """List verified Qwen-Audio-3.1-TTS Flash character voice presets."""
        return tool_list_voice_presets(lang)

    @mcp.tool()
    def check_pronunciation(
        text: str,
        lang: str = "zh-TW",
        pronunciation_overrides: Dict[str, str] | None = None,
    ) -> Dict[str, Any]:
        """Audit text for rare HK/Macau/GBA characters and preview TTS-only homophone fixes."""
        return tool_check_pronunciation(text, lang, pronunciation_overrides)

    mcp.run(transport="stdio")


def main() -> None:
    parser = argparse.ArgumentParser(description="CityTales MCP: voice server")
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
