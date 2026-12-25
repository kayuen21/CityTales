"""Unit & MCP stdio integration tests for CityTales MCP: pre-illustration."""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mcp_pre_illustration.image_search import (
    extract_special_elements,
    parse_commons_imageinfo_response,
    parse_wikipedia_pageimages_response,
)
from mcp_pre_illustration.providers import (
    DeepSeekPreIllustrationProvider,
    MockPreIllustrationProvider,
    PreIllustrationRequest,
)
from mcp_pre_illustration.schema import validate_comic_prompts
from mcp_story.providers import MockStoryProvider, StoryRequest


class TestMockPreIllustration(unittest.TestCase):
    def setUp(self) -> None:
        self.story_provider = MockStoryProvider()
        self.pre_provider = MockPreIllustrationProvider()

    def _assert_valid_8page_comic(self, sb: dict, expect_no_flags: bool = True) -> None:
        self.assertEqual(sb["page_count"], 8)
        self.assertEqual(len(sb["pages"]), 8)
        self.assertEqual([p["page_no"] for p in sb["pages"]], [1, 2, 3, 4, 5, 6, 7, 8])
        val = sb["validation"]
        self.assertTrue(val["passed"], msg=f"Validation errors: {val['errors']}")
        self.assertEqual(val["stats"]["aspect_ratio"], "0.65:1")
        self.assertEqual(val["stats"]["target_dimensions"], "832x1280")
        self.assertEqual(val["stats"]["split_type"], "vertical_two_panel_comic")
        self.assertEqual(val["stats"]["prompts_complete"], "8/8")
        for p in sb["pages"]:
            lp = p["image_prompt"].lower()
            for token in (
                "0.65:1",
                "832x1280",
                "upper panel",
                "lower panel",
                "childish",
                "colourful",
                "cartoon",
                "no text",
                "no speech bubbles",
                "no empty speech bubbles",
                "ben",
                "mommy bao",
                "1 ben + 1 mommy bao",
                "only one solo boy (ben) and one solo mother (mommy bao)",
                "character scale & grounding",
                "physical grounding & attached anatomy",
                "zero floating",
                "zero disembodied hands",
                "~1.6x ben's height",
                "time of day & lighting",
                "bottom 20%",
            ):
                self.assertIn(token, lp, msg=f"Page {p['page_no']} missing '{token}'")
            self.assertIn("duplicate character", p["negative_prompt"].lower())
            self.assertIn("giant oversized character", p["negative_prompt"].lower())
            self.assertIn("disembodied hand", p["negative_prompt"].lower())
            self.assertIn("floating objects", p["negative_prompt"].lower())
        self.assertTrue(val["stats"]["time_progression_valid"])
        if expect_no_flags:
            self.assertEqual(val["safety_flags"], [])

    def test_7page_story_expands_to_8_comic_pages(self) -> None:
        story = self.story_provider.generate_story(
            StoryRequest(theme="長洲太平清醮", target_languages=["zh-TW", "en", "pt"], age_band="3-6")
        )
        self.assertEqual(len(story["pages"]), 7)
        sb = self.pre_provider.generate_prompts(PreIllustrationRequest(story=story, page_count=8))
        self._assert_valid_8page_comic(sb)
        # Page 8 should be the Story Isle tree epilogue with evening_night lighting
        self.assertEqual(sb["pages"][7]["source_scene_id"], "story_isle_epilogue")
        self.assertEqual(sb["pages"][7]["time_of_day"], "evening_night")

    def test_monotonic_time_of_day_all_four_themes_and_reversal_rejected(self) -> None:
        for theme in ("長洲太平清醮", "大澳棚屋", "粵劇", "叮叮電車"):
            story = self.story_provider.generate_story(
                StoryRequest(theme=theme, target_languages=["zh-TW", "en"], age_band="3-6")
            )
            sb = self.pre_provider.generate_prompts(PreIllustrationRequest(story=story, page_count=8))
            self._assert_valid_8page_comic(sb)

        # Inject a time reversal (evening_night -> morning) and verify validator rejects it
        bad = json.loads(json.dumps(sb))
        bad["pages"][6]["time_of_day"] = "evening_night"
        bad["pages"][7]["time_of_day"] = "morning"
        res = validate_comic_prompts(bad)
        self.assertFalse(res["passed"])
        self.assertFalse(res["stats"]["time_progression_valid"])
        self.assertTrue(any("reversal" in e.lower() for e in res["errors"]))

    def test_9page_story_folds_to_8_comic_pages(self) -> None:
        story = self.story_provider.generate_story(
            StoryRequest(theme="天星小輪", target_languages=["zh-TW", "en"], age_band="7-10")
        )
        self.assertEqual(len(story["pages"]), 9)
        sb = self.pre_provider.generate_prompts(PreIllustrationRequest(story=story, page_count=8))
        self._assert_valid_8page_comic(sb)

    def test_deepseek_cheungchau_json_triggers_stage2_safety_flag(self) -> None:
        ds_file = ROOT / "mcp_story" / "deepseek_cheungchau.json"
        if not ds_file.exists():
            self.skipTest("deepseek_cheungchau.json not present")
        story = json.loads(ds_file.read_text(encoding="utf-8"))
        # Non-strict mode passes with safety flag warning
        sb = self.pre_provider.generate_prompts(
            PreIllustrationRequest(story=story, page_count=8, strict_safety=False)
        )
        self._assert_valid_8page_comic(sb, expect_no_flags=False)
        rules = [f["rule"] for f in sb["validation"]["safety_flags"]]
        self.assertIn("unsafe_climbing", rules)

        # Strict mode blocks until revised safely!
        strict_val = validate_comic_prompts(sb, strict_safety=True)
        self.assertFalse(strict_val["passed"])

        # Revising the flagged page clears the block
        flagged_page = sb["validation"]["safety_flags"][0]["page_no"]
        fixed = self.pre_provider.revise_page_prompt(sb, flagged_page, "Make it safe behind the fence")
        strict_after = validate_comic_prompts(fixed, strict_safety=True)
        self.assertTrue(strict_after["passed"], msg=strict_after["errors"])


class TestDeepSeekPreIllustrationOffline(unittest.TestCase):
    def test_missing_key_raises_helpful_error(self) -> None:
        story = MockStoryProvider().generate_story(StoryRequest(theme="粵劇", target_languages=["zh-TW", "en"]))
        ds = DeepSeekPreIllustrationProvider(api_key="")
        with self.assertRaises(RuntimeError) as ctx:
            ds.generate_prompts(PreIllustrationRequest(story=story))
        self.assertIn("DEEPSEEK_API_KEY", str(ctx.exception))

    def test_payload_and_parser(self) -> None:
        story = MockStoryProvider().generate_story(StoryRequest(theme="粵劇", target_languages=["zh-TW", "en"]))
        req = PreIllustrationRequest(story=story, page_count=8)
        ds = DeepSeekPreIllustrationProvider(api_key="sk-test-offline")
        payload = ds.build_payload(req)
        self.assertEqual(payload["response_format"], {"type": "json_object"})
        self.assertIn("EXACTLY 8", payload["messages"][0]["content"])
        self.assertIn("UPPER PANEL", payload["messages"][0]["content"])
        self.assertIn("PHYSICAL GROUNDING & FULL-BODY ANATOMY", payload["messages"][0]["content"])

        mock_pages = [
            {
                "page_no": i,
                "source_scene_id": f"op_{i:02d}",
                "speaker": "char_ben" if i % 2 else "char_mom",
                "upper_panel": {"camera_shot": "wide shot", "action": f"Ben and Mommy Bao enjoy scene {i}.", "mood": "happy"},
                "lower_panel": {"camera_shot": "close-up", "action": f"Ben laughs with Mommy Bao at moment {i}.", "mood": "joyful"},
            }
            for i in range(1, 9)
        ]
        parsed = ds.parse_response_content(json.dumps({"pages": mock_pages}), req)
        self.assertEqual(parsed["provider"], "deepseek")
        self.assertEqual(len(parsed["pages"]), 8)
        self.assertTrue(parsed["validation"]["passed"], msg=parsed["validation"]["errors"])

    def test_retry_on_malformed_json_response(self) -> None:
        story = MockStoryProvider().generate_story(StoryRequest(theme="粵劇", target_languages=["zh-TW", "en"]))
        req = PreIllustrationRequest(story=story, page_count=8, image_search="none")
        ds = DeepSeekPreIllustrationProvider(api_key="sk-test-offline", max_retries=2)
        mock_pages = [
            {
                "page_no": i,
                "source_scene_id": f"op_{i:02d}",
                "speaker": "narrator",
                "upper_panel": {"camera_shot": "wide shot", "action": f"Ben and Mommy Bao see scene {i}.", "mood": "happy"},
                "lower_panel": {"camera_shot": "close-up", "action": f"Ben smiles beside Mommy Bao at moment {i}.", "mood": "joyful"},
            }
            for i in range(1, 9)
        ]
        calls = []

        def fake_call(payload):
            calls.append(payload.get("temperature"))
            if len(calls) == 1:
                return '{"pages": [{"upper_panel": "broken "quote"}]}'
            return "```json\n" + json.dumps({"pages": mock_pages}) + "\n```"

        ds._call_api = fake_call  # type: ignore[method-assign]
        parsed = ds.generate_prompts(req)
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[1], 0.35)
        self.assertEqual(len(parsed["pages"]), 8)


class TestMcpStdioServer(unittest.TestCase):
    def test_stdio_jsonrpc_roundtrip(self) -> None:
        story = MockStoryProvider().generate_story(
            StoryRequest(theme="叮叮電車", target_languages=["zh-TW", "en"], age_band="3-6")
        )
        server_path = ROOT / "mcp_pre_illustration" / "server.py"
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
                    "name": "generate_comic_prompts",
                    "arguments": {"story_json": story, "page_count": 8, "provider": "mock"},
                },
            },
        ]
        proc = subprocess.run(
            [sys.executable, str(server_path), "--force-fallback"],
            input="\n".join(json.dumps(r, ensure_ascii=False) for r in requests) + "\n",
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=15,
            check=True,
        )
        lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
        self.assertEqual(len(lines), 3, msg=f"stdout: {proc.stdout}\nstderr: {proc.stderr}")
        self.assertEqual(json.loads(lines[0])["result"]["serverInfo"]["name"], "citytales-pre-illustration")
        tool_names = [t["name"] for t in json.loads(lines[1])["result"]["tools"]]
        self.assertEqual(
            tool_names,
            [
                "generate_comic_prompts",
                "revise_comic_page_prompt",
                "validate_comic_prompts",
                "search_element_reference_images",
            ],
        )
        sb = json.loads(lines[2])["result"]["structuredContent"]
        self.assertEqual(len(sb["pages"]), 8)
        self.assertTrue(sb["validation"]["passed"])
        self.assertGreaterEqual(sb["validation"]["stats"]["element_references_count"], 1)

        # Follow-up revise + validate + search_element_reference_images
        followup = [
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {
                    "name": "revise_comic_page_prompt",
                    "arguments": {
                        "storyboard_json": sb,
                        "page_no": 3,
                        "instruction": "Make the lower panel extra sunny and cheerful",
                        "provider": "mock",
                    },
                },
            },
            {
                "jsonrpc": "2.0",
                "id": 5,
                "method": "tools/call",
                "params": {"name": "validate_comic_prompts", "arguments": {"storyboard_json": sb}},
            },
            {
                "jsonrpc": "2.0",
                "id": 6,
                "method": "tools/call",
                "params": {
                    "name": "search_element_reference_images",
                    "arguments": {"theme": "長洲太平清醮", "search_provider": "mock"},
                },
            },
        ]
        proc2 = subprocess.run(
            [sys.executable, str(server_path), "--force-fallback"],
            input="\n".join(json.dumps(r, ensure_ascii=False) for r in followup) + "\n",
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=15,
            check=True,
        )
        lines2 = [ln for ln in proc2.stdout.splitlines() if ln.strip()]
        rev = json.loads(lines2[0])["result"]["structuredContent"]
        self.assertIn("extra sunny", rev["pages"][2]["image_prompt"])
        self.assertTrue(json.loads(lines2[1])["result"]["structuredContent"]["passed"])
        img_res = json.loads(lines2[2])["result"]["structuredContent"]
        self.assertEqual(img_res["provider"], "mock_image_search")
        self.assertGreaterEqual(len(img_res["elements"]), 3)


class TestElementImageSearchOffline(unittest.TestCase):
    def test_extract_curated_and_unseen_elements(self) -> None:
        story = MockStoryProvider().generate_story(
            StoryRequest(theme="長洲太平清醮", target_languages=["zh-TW", "en"], age_band="3-6")
        )
        sb = MockPreIllustrationProvider().generate_prompts(
            PreIllustrationRequest(story=story, page_count=8, image_search="mock")
        )
        names = [e["name"] for e in sb["element_references"]]
        self.assertTrue(any("Bun Tower" in n for n in names))
        self.assertTrue(any("Ping On Bun" in n for n in names))
        self.assertGreaterEqual(sb["validation"]["stats"]["pages_with_element_refs"], 3)

        unseen = extract_special_elements("京都金閣寺", pages=sb["pages"][:2])
        self.assertEqual(len(unseen), 1)
        self.assertIn("京都金閣寺", unseen[0]["name"])
        self.assertEqual(unseen[0]["page_numbers"], [1, 2])

    def test_parse_wikipedia_and_commons_filters(self) -> None:
        wiki_json = {
            "query": {
                "pages": {
                    "1": {
                        "index": 1,
                        "title": "Cheung Chau Bun Festival",
                        "fullurl": "https://en.wikipedia.org/wiki/Cheung_Chau_Bun_Festival",
                        "extract": "Tall bamboo bun towers.",
                        "thumbnail": {"source": "https://upload.wikimedia.org/a/bun.jpg", "width": 640, "height": 428},
                    },
                    "2": {
                        "index": 2,
                        "title": "Flag icon",
                        "fullurl": "https://en.wikipedia.org/wiki/Flag",
                        "thumbnail": {"source": "https://upload.wikimedia.org/a/Flag_of_HK.svg", "width": 640, "height": 428},
                    },
                    "3": {
                        "index": 3,
                        "title": "Tiny thumb",
                        "fullurl": "https://en.wikipedia.org/wiki/Tiny",
                        "thumbnail": {"source": "https://upload.wikimedia.org/a/small.jpg", "width": 80, "height": 60},
                    },
                }
            }
        }
        parsed = parse_wikipedia_pageimages_response(wiki_json, lang="en")
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0]["title"], "Cheung Chau Bun Festival")

        # Commons busy error returns empty list gracefully
        self.assertEqual(parse_commons_imageinfo_response({"error": {"code": "cirrussearch-too-busy-error"}}), [])

        commons_ok = {
            "query": {
                "pages": {
                    "9": {
                        "index": 1,
                        "title": "File:Bun_tower.jpg",
                        "imageinfo": [
                            {
                                "mime": "image/jpeg",
                                "thumburl": "https://upload.wikimedia.org/b/bun_tower.jpg",
                                "thumbwidth": 640,
                                "thumbheight": 480,
                                "descriptionurl": "https://commons.wikimedia.org/wiki/File:Bun_tower.jpg",
                                "extmetadata": {"LicenseShortName": {"value": "CC BY-SA 4.0"}},
                            }
                        ],
                    }
                }
            }
        }
        cp = parse_commons_imageinfo_response(commons_ok)
        self.assertEqual(len(cp), 1)
        self.assertEqual(cp[0]["license"], "CC BY-SA 4.0")


if __name__ == "__main__":
    unittest.main()
