"""CLI runner for CityTales MCP: voice (OpenRouter Qwen-Audio-3.1-TTS Flash)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_CITYTALES_ROOT = str(Path(__file__).resolve().parent.parent)
if _CITYTALES_ROOT not in sys.path:
    sys.path.insert(0, _CITYTALES_ROOT)

from mcp_voice.providers.openrouter_provider import DEFAULT_MODEL  # noqa: E402
from mcp_voice.server import (  # noqa: E402
    _extract_page_text,
    tool_check_pronunciation,
    tool_synthesize_speech,
    tool_synthesize_story_narration,
)


def _ensure_utf8() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def main() -> None:
    _ensure_utf8()
    parser = argparse.ArgumentParser(description="Synthesize multilingual MP3 narration via Qwen-Audio-3.1-TTS Flash.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--text", help="Single text clip to synthesize")
    mode.add_argument("--story-json", help="Path to MCP: story JSON for batch narration")
    mode.add_argument("--storyboard-json", help="Path to MCP: pre-illustration storyboard JSON for batch narration")

    parser.add_argument("--output", help="Output MP3 path (for --text mode)")
    parser.add_argument("--output-dir", help="Output directory (for --story-json / --storyboard-json mode)")
    parser.add_argument("--lang", default="zh-TW")
    parser.add_argument("--languages", nargs="+", default=None)
    parser.add_argument("--speaker", choices=["narrator", "char_ben", "char_mom"], default="narrator")
    parser.add_argument("--voice", default=None)
    parser.add_argument("--speed", type=float, default=None)
    parser.add_argument("--instructions", default=None)
    parser.add_argument("--text-source", choices=["full_text", "image_text"], default="full_text")
    parser.add_argument("--pages", nargs="+", type=int, default=None)
    parser.add_argument("--provider", choices=["auto", "mock", "openrouter"], default="auto")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--age-band", default="3-6")
    parser.add_argument("--skip-existing", action="store_true")
    parser.add_argument("--pronounce", action="append", default=[], help="Custom TTS-only replacement FROM=TO (repeatable)")
    parser.add_argument("--check-only", action="store_true", help="Audit pronunciation risks without calling TTS API")
    args = parser.parse_args()

    overrides = {}
    for pair in args.pronounce or []:
        if "=" in pair:
            src, dst = pair.split("=", 1)
            if src.strip():
                overrides[src.strip()] = dst.strip()
    overrides_arg = overrides or None

    if args.check_only:
        if args.text:
            report = tool_check_pronunciation(args.text, args.lang, overrides_arg)
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return
        src_file = args.story_json or args.storyboard_json
        data = json.loads(Path(src_file).read_text(encoding="utf-8"))
        langs = args.languages or data.get("target_languages") or ["zh-TW", "en"]
        total_risks = 0
        for p in data.get("pages") or []:
            pno = int(p.get("page_no") or 0)
            for lang in langs:
                txt = _extract_page_text(p, lang, args.text_source)
                if not txt:
                    continue
                rep = tool_check_pronunciation(txt, lang, overrides_arg)
                if rep["applied_fixes"] or rep["remaining_risks"]:
                    print(f"P{pno:02d} [{lang}] fixes={rep['applied_fixes']} risks={rep['remaining_risks']}")
                    total_risks += len(rep["remaining_risks"])
        print(f"Audit complete. Remaining risks: {total_risks}")
        return

    if args.text:
        if not args.output:
            parser.error("--output is required with --text")
        res = tool_synthesize_speech(
            text=args.text,
            output_path=args.output,
            lang=args.lang,
            speaker=args.speaker,
            voice=args.voice,
            speed=args.speed,
            instructions=args.instructions,
            provider=args.provider,
            model=args.model,
            age_band=args.age_band,
            pronunciation_overrides=overrides_arg,
        )
        gen = res["generation"]
        print("=" * 72)
        print(f"CityTales MCP: voice  |  Provider: {gen['provider']}  |  Model: {gen['model']}")
        print(f"Voice: {gen['voice']}  |  Speed: {gen['speed']}  |  Lang: {gen['lang']}  |  Speaker: {gen['speaker']}")
        print(f"Duration: {res['duration_seconds']}s  |  Size: {res['bytes']} bytes  |  Attempts: {gen.get('attempts', 1)}")
        print(f"Output: {res['output_path']}")
        print(f"Text: {res['text']}")
        if gen.get("pronunciation_fixes"):
            fx = ", ".join(f"{f['from']}->{f['to']}" for f in gen["pronunciation_fixes"])
            print(f"Pronunciation fixes: {fx}")
            print(f"TTS input: {gen.get('tts_input')}")
        if res.get("remaining_pronunciation_risks"):
            rk = ", ".join(f"{r['char']} ({r['hint']})" for r in res["remaining_pronunciation_risks"])
            print(f"Remaining pronunciation risks: {rk}")
        print("=" * 72)
        return

    src_file = args.story_json or args.storyboard_json
    if not args.output_dir:
        parser.error("--output-dir is required with --story-json / --storyboard-json")
    data = json.loads(Path(src_file).read_text(encoding="utf-8"))
    manifest = tool_synthesize_story_narration(
        story_json=data,
        output_dir=args.output_dir,
        languages=args.languages,
        text_source=args.text_source,
        pages_subset=args.pages,
        provider=args.provider,
        model=args.model,
        skip_existing=args.skip_existing,
        pronunciation_overrides=overrides_arg,
    )
    print("=" * 72)
    print(f"CityTales MCP: voice  |  Story ID: {manifest['story_id']}")
    print(f"Provider: {manifest['provider']}  |  Model: {manifest['model']}  |  Pages: {manifest['pages_synthesized']}")
    print(f"Languages: {', '.join(manifest['languages'])}  |  Manifest: {manifest['manifest_path']}")
    print("=" * 72)
    for p in manifest["pages"]:
        for lang, info in p["audio"].items():
            dur = info.get("duration_seconds")
            print(f"  P{p['page_no']:02d} [{lang}] ({dur}s, {info['bytes']}B) -> {info['output_path']}")
    print("=" * 72)


if __name__ == "__main__":
    main()
