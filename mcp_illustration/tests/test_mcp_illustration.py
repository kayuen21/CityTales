"""Unit & MCP stdio integration tests for CityTales MCP: illustration."""

from __future__ import annotations

import base64
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mcp_illustration.overlay import fit_to_target_canvas, render_text_overlay
from mcp_illustration.providers import (
    IllustrationRequest,
    MockIllustrationProvider,
    OpenRouterIllustrationProvider,
)
from mcp_illustration.providers.openrouter_provider import _extract_single_pose_bytes
from mcp_pre_illustration.providers import MockPreIllustrationProvider, PreIllustrationRequest
from mcp_story.providers import MockStoryProvider, StoryRequest


class TestOverlayAndCanvas(unittest.TestCase):
    def test_fit_to_exact_065_ratio(self) -> None:
        # 2:3 input (832x1248) crops smoothly to exact 832x1280 (0.65:1)
        src = Image.new("RGB", (832, 1248), (120, 180, 220))
        fitted = fit_to_target_canvas(src, 832, 1280)
        self.assertEqual(fitted.size, (832, 1280))
        self.assertAlmostEqual(fitted.width / fitted.height, 0.65, places=4)

    def test_multilingual_caption_and_speech_bubble_overlays(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raw_bytes, _ = MockIllustrationProvider().generate_image(IllustrationRequest(prompt="test", page_no=1))
            raw_path = Path(tmp) / "raw.png"
            raw_path.write_bytes(raw_bytes)

            cases = [
                ("zh-TW", "咚咚鼓聲，歡迎來到長洲！", "caption_card", "narrator"),
                ("zh-CN", "红红“平安”印，暖暖祝福心。", "speech_bubble", "char_mom"),
                ("en", "One neat stamp spreads island joy!", "speech_bubble", "char_ben"),
                ("pt", "Um carimbo leva alegria à ilha!", "speech_bubble", "char_ben"),
            ]
            for lang, txt, style, spk in cases:
                out_p = Path(tmp) / f"{lang}.png"
                res = render_text_overlay(raw_path, txt, out_p, lang=lang, render_style=style, speaker=spk)
                self.assertTrue(out_p.exists())
                self.assertEqual((res["width"], res["height"]), (832, 1280))
                with Image.open(out_p) as im:
                    self.assertEqual(im.size, (832, 1280))


class TestOpenRouterProviderOffline(unittest.TestCase):
    def test_missing_api_key_raises_helpful_error(self) -> None:
        p = OpenRouterIllustrationProvider(api_key="")
        with self.assertRaises(RuntimeError) as ctx:
            p.generate_image(IllustrationRequest(prompt="cartoon ferry"))
        self.assertIn("OPENROUTER_API_KEY", str(ctx.exception))

    def test_payload_with_reference_and_extractor(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ref_path = Path(tmp) / "sheet.jpg"
            Image.new("RGB", (64, 36), (255, 220, 180)).save(ref_path, format="JPEG")

            provider = OpenRouterIllustrationProvider(api_key="sk-or-test")
            req = IllustrationRequest(
                prompt="Childish colourful cartoon 長洲太平清醮 with 小包 and 包媽媽",
                reference_image_path=str(ref_path),
                aspect_ratio="2:3",
                model="meta/muse-image-2",
            )
            payload = provider.build_payload(req)
            self.assertEqual(payload["model"], "meta/muse-image-2")
            self.assertEqual(payload["aspect_ratio"], "2:3")
            self.assertIn("@Image1", payload["prompt"])
            self.assertIn("solo pair of 2 characters", payload["prompt"])
            self.assertIn("never duplicate ben or mommy bao", payload["prompt"].lower())
            self.assertIn("STRICT PHYSICAL GROUNDING & ANATOMY RULE", payload["prompt"])
            self.assertIn("ZERO disembodied hands", payload["prompt"])
            self.assertIn("~1.6x Ben's height", payload["prompt"])
            self.assertIn("grounded on the same solid surface", payload["prompt"])
            self.assertNotIn("長洲太平清醮", payload["prompt"])
            self.assertIn("Cheung Chau Bun Festival", payload["prompt"])
            self.assertEqual(len(payload["input_references"]), 1)
            self.assertTrue(payload["input_references"][0]["image_url"]["url"].startswith("data:image/jpeg;base64,"))

            # Verify b64_json extraction
            buf = io.BytesIO()
            Image.new("RGB", (10, 10), (20, 40, 60)).save(buf, format="PNG")
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            extracted = provider.extract_image_bytes({"data": [{"b64_json": b64}]})
            self.assertEqual(extracted, buf.getvalue())

    def test_extract_single_pose_crops_turnaround_sheet_only(self) -> None:
        from PIL import ImageDraw

        with tempfile.TemporaryDirectory() as tmp:
            # Wide 4-pose turnaround sheet on pure white background
            sheet = Image.new("RGB", (800, 400), (255, 255, 255))
            draw = ImageDraw.Draw(sheet)
            for i in range(4):
                x = 20 + i * 195
                draw.rectangle([x, 60, x + 140, 360], fill=(80, 140, 200))
            sheet_path = Path(tmp) / "turnaround.jpg"
            sheet.save(sheet_path, format="JPEG")

            cropped_bytes, mime = _extract_single_pose_bytes(sheet_path)
            self.assertEqual(mime, "image/png")
            with Image.open(io.BytesIO(cropped_bytes)) as cim:
                self.assertLess(cim.width, sheet.width * 0.4)
                self.assertEqual(cim.height, 400)

            # Single-pose portrait stays untouched
            portrait_path = Path(tmp) / "single.jpg"
            Image.new("RGB", (300, 500), (255, 255, 255)).save(portrait_path, format="JPEG")
            raw_bytes, pmime = _extract_single_pose_bytes(portrait_path)
            self.assertEqual(pmime, "image/jpeg")
            self.assertEqual(raw_bytes, portrait_path.read_bytes())

    def test_payload_attaches_element_reference_as_image2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            char_sheet = Path(tmp) / "sheet.jpg"
            Image.new("RGB", (64, 36), (255, 220, 180)).save(char_sheet, format="JPEG")
            elem_photo = Path(tmp) / "elem_bun_tower.jpg"
            Image.new("RGB", (120, 90), (200, 210, 230)).save(elem_photo, format="JPEG")

            provider = OpenRouterIllustrationProvider(api_key="sk-or-test")
            req = IllustrationRequest(
                prompt="Childish colourful cartoon courtyard",
                reference_image_path=str(char_sheet),
                extra_references=[
                    {
                        "name": "Bamboo Bun Tower (包山)",
                        "visual_focus": "tall cylindrical bamboo lattice towers covered in white buns",
                        "path": str(elem_photo),
                    }
                ],
                aspect_ratio="2:3",
            )
            payload = provider.build_payload(req)
            self.assertEqual(payload["model"], "bytedance-seed/seedream-5-5")
            self.assertEqual(len(payload["input_references"]), 2)
            self.assertIn("@Image1", payload["prompt"])
            self.assertIn("@Image2", payload["prompt"])
            self.assertIn("Bamboo Bun Tower", payload["prompt"])
            self.assertNotIn("包山", payload["prompt"])
            self.assertIn("re-drawn seamlessly", payload["prompt"])
            self.assertIn("NEVER copy daytime blue sky brightness from @Image2", payload["prompt"])
            self.assertIn("STRICT ZERO TEXT RULE", payload["prompt"])
            self.assertIn("STRICTLY OMIT/ERASE any text", payload["prompt"])

    def test_sanitize_scrubs_signboards_and_enforces_zero_text(self) -> None:
        from mcp_illustration.providers.openrouter_provider import _sanitize_prompt_for_image_model

        cleaned = _sanitize_prompt_for_image_model(
            "Ben stands under a shop signboard and menu board outside a cafe with neon sign"
        )
        self.assertNotIn("shop signboard", cleaned.lower())
        self.assertNotIn("menu board", cleaned.lower())
        self.assertNotIn("neon sign", cleaned.lower())
        self.assertIn("blank colourful awning", cleaned.lower())

    def test_sanitize_rewrites_disembodied_hands_and_floating_props(self) -> None:
        from mcp_illustration.providers.openrouter_provider import _sanitize_prompt_for_image_model

        cleaned = _sanitize_prompt_for_image_model(
            "close-up of a hand pouring tea with a floating tea strainer under floating lanterns and thought bubbles"
        )
        self.assertNotIn("close-up of a hand", cleaned.lower())
        self.assertNotIn("floating tea strainer", cleaned.lower())
        self.assertNotIn("floating lanterns", cleaned.lower())
        self.assertNotIn("thought bubbles", cleaned.lower())
        self.assertIn("medium waist-up view of a visible person", cleaned.lower())
        self.assertIn("grounded item resting on the counter", cleaned.lower())
        self.assertIn("lanterns strung overhead on cords", cleaned.lower())
        self.assertIn("cheerful smiling expression", cleaned.lower())

        # Normal narration text remains intact
        normal = _sanitize_prompt_for_image_model("Ben and Mommy Bao smile beside a warm tea cup on a wooden counter.")
        self.assertEqual(normal, "Ben and Mommy Bao smile beside a warm tea cup on a wooden counter.")

    def test_recraft_text_only_payload_omits_input_references(self) -> None:
        from mcp_illustration.providers.openrouter_provider import DEFAULT_MODEL

        self.assertEqual(DEFAULT_MODEL, "bytedance-seed/seedream-5-5")
        provider = OpenRouterIllustrationProvider(api_key="sk-or-test")
        req = IllustrationRequest(
            prompt="Vertical 2-panel split comic page with Ben and Mommy Bao by Star Ferry",
            reference_image_path="/tmp/nonexistent_sheet.jpg",
            extra_references=[
                {
                    "name": "Star Ferry (天星小輪)",
                    "visual_focus": "green and white double-deck harbour ferry",
                    "path": "/tmp/nonexistent_elem.jpg",
                }
            ],
            aspect_ratio="2:3",
            model="recraft/recraft-v4.1-flash-v2",
        )
        payload = provider.build_payload(req)
        self.assertEqual(payload["model"], "recraft/recraft-v4.1-flash-v2")
        self.assertEqual(payload["aspect_ratio"], "2:3")
        self.assertEqual(payload["n"], 1)
        self.assertNotIn("input_references", payload)
        self.assertNotIn("resolution", payload)
        self.assertNotIn("output_format", payload)
        self.assertNotIn("@Image1", payload["prompt"])
        self.assertNotIn("@Image2", payload["prompt"])
        self.assertIn("Ben", payload["prompt"])
        self.assertIn("Mommy Bao", payload["prompt"])
        self.assertIn("Star Ferry", payload["prompt"])
        self.assertNotIn("天星小輪", payload["prompt"])
        self.assertIn("STRICT PHYSICAL GROUNDING & ANATOMY RULE", payload["prompt"])
        self.assertIn("ZERO disembodied hands", payload["prompt"])

    def test_in_flight_402_retries_but_real_402_fails_immediately(self) -> None:
        from types import SimpleNamespace
        from unittest.mock import patch

        buf = io.BytesIO()
        Image.new("RGB", (8, 8), (10, 20, 30)).save(buf, format="PNG")
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        resps = [
            SimpleNamespace(status_code=402, text='{"error":{"metadata":{"reason":"in_flight_budget_exhausted"}}}', json=lambda: {}),
            SimpleNamespace(status_code=200, text="", json=lambda: {"data": [{"b64_json": b64}]}),
        ]
        idx = {"i": 0}

        class FakeClient:
            def __init__(self, *a, **kw):
                pass
            def __enter__(self):
                return self
            def __exit__(self, *a):
                return False
            def post(self, *a, **kw):
                r = resps[idx["i"]]
                idx["i"] += 1
                return r

        p = OpenRouterIllustrationProvider(api_key="sk-or-test", max_retries=3)
        with patch("httpx.Client", FakeClient), patch("mcp_illustration.providers.openrouter_provider.time.sleep"):
            raw, meta = p.generate_image(IllustrationRequest(prompt="happy cartoon"))
        self.assertEqual(raw, buf.getvalue())
        self.assertEqual(meta["attempts"], 2)

        calls = {"n": 0}

        class ZeroBalanceClient(FakeClient):
            def post(self, *a, **kw):
                calls["n"] += 1
                return SimpleNamespace(status_code=402, text='{"error":{"message":"Insufficient credits"}}', json=lambda: {})

        with patch("httpx.Client", ZeroBalanceClient), patch("mcp_illustration.providers.openrouter_provider.time.sleep"):
            with self.assertRaises(RuntimeError) as ctx:
                p.generate_image(IllustrationRequest(prompt="happy cartoon"))
        self.assertIn("402", str(ctx.exception))
        self.assertEqual(calls["n"], 1)


class TestMcpStdioServer(unittest.TestCase):
    def test_stdio_jsonrpc_roundtrip(self) -> None:
        story = MockStoryProvider().generate_story(
            StoryRequest(theme="長洲太平清醮", target_languages=["zh-TW", "en"], age_band="3-6")
        )
        sb = MockPreIllustrationProvider().generate_prompts(PreIllustrationRequest(story=story, page_count=8))
        server_path = ROOT / "mcp_illustration" / "server.py"

        with tempfile.TemporaryDirectory() as tmp:
            requests = [
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "test", "version": "0.1"}},
                },
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {
                        "name": "generate_book_illustrations",
                        "arguments": {
                            "storyboard_json": sb,
                            "reference_sheet_path": None,
                            "output_dir": tmp,
                            "languages": ["zh-TW", "en"],
                            "provider": "mock",
                            "pages_subset": [1, 3],
                        },
                    },
                },
            ]
            proc = subprocess.run(
                [sys.executable, str(server_path), "--force-fallback"],
                input="\n".join(json.dumps(r, ensure_ascii=False) for r in requests) + "\n",
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=30,
                check=True,
            )
            lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
            self.assertEqual(len(lines), 3, msg=f"stdout: {proc.stdout}\nstderr: {proc.stderr}")
            self.assertEqual(json.loads(lines[0])["result"]["serverInfo"]["name"], "citytales-illustration")
            tool_names = [t["name"] for t in json.loads(lines[1])["result"]["tools"]]
            self.assertEqual(tool_names, ["generate_book_illustrations", "apply_text_overlay"])
            manifest = json.loads(lines[2])["result"]["structuredContent"]
            self.assertEqual(manifest["pages_generated"], 2)
            self.assertTrue((Path(tmp) / "zh-TW" / "page_01.png").exists())
            self.assertTrue((Path(tmp) / "en" / "page_03.png").exists())
            self.assertTrue((Path(tmp) / "manifest.json").exists())

    def test_parallel_book_illustrations_sorted_manifest(self) -> None:
        from mcp_illustration.server import tool_generate_book_illustrations

        story = MockStoryProvider().generate_story(
            StoryRequest(theme="長洲太平清醮", target_languages=["zh-TW", "en"], age_band="3-6")
        )
        sb = MockPreIllustrationProvider().generate_prompts(PreIllustrationRequest(story=story, page_count=8))
        cb_calls = []
        with tempfile.TemporaryDirectory() as tmp:
            manifest = tool_generate_book_illustrations(
                storyboard_json=sb,
                reference_sheet_path=None,
                output_dir=tmp,
                languages=["zh-TW", "en"],
                provider="mock",
                max_workers=4,
                progress_cb=lambda done, total, pno: cb_calls.append((done, total, pno)),
            )
            self.assertEqual(manifest["pages_generated"], 8)
            self.assertEqual([p["page_no"] for p in manifest["pages"]], list(range(1, 9)))
            self.assertEqual(len(cb_calls), 8)
            self.assertEqual(sorted(d for d, _, _ in cb_calls), list(range(1, 9)))
            saved = json.loads((Path(tmp) / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual([p["page_no"] for p in saved["pages"]], list(range(1, 9)))


if __name__ == "__main__":
    unittest.main()
