"""Unit & MCP stdio integration tests for CityTales MCP: story."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mcp_story.providers import (
    DeepSeekStoryProvider,
    MockStoryProvider,
    StoryRequest,
    get_provider,
)
from mcp_story.schema import (
    AGE_BAND_RULES,
    is_cjk_lang,
    measure_text,
    normalize_languages,
    validate_story,
)
from mcp_story.web_search import (
    parse_duckduckgo_html,
    parse_wikipedia_query_response,
    search_cultural_facts,
)


class TestSchemaAndLanguages(unittest.TestCase):
    def test_language_aliases_and_dedupe(self) -> None:
        langs = normalize_languages(["繁體中文", "zh-HK", "英文", "葡文", "簡體"])
        self.assertEqual(langs, ["zh-TW", "en", "pt", "zh-CN"])

    def test_invalid_language_raises(self) -> None:
        with self.assertRaises(ValueError):
            normalize_languages(["klingon"])

    def test_default_provider_is_mock_without_key(self) -> None:
        old_p = os.environ.pop("STORY_PROVIDER", None)
        old_k = os.environ.pop("DEEPSEEK_API_KEY", None)
        try:
            self.assertIsInstance(get_provider("auto"), MockStoryProvider)
        finally:
            if old_p is not None:
                os.environ["STORY_PROVIDER"] = old_p
            if old_k is not None:
                os.environ["DEEPSEEK_API_KEY"] = old_k


class TestMockStoryProvider(unittest.TestCase):
    def setUp(self) -> None:
        self.provider = MockStoryProvider()

    def _assert_dual_versions_valid(self, story: dict, langs: list[str], age_band: str, allow_ungrounded_warn: bool = False) -> None:
        val = validate_story(story)
        self.assertTrue(val["passed"], msg=f"Validation errors: {val['errors']}")
        self.assertIn("cultural_sources", story)
        self.assertIn("fact_grounding", val["stats"])
        self.assertIn("visual_bible", story)
        self.assertEqual(story["visual_bible"]["image_style"]["tags"], ["childish", "colourful", "cartoon"])
        layout = story["visual_bible"]["image_layout"]
        self.assertEqual(layout["aspect_ratio"], "0.65:1")
        self.assertEqual(layout["width_to_height"], 0.65)
        self.assertEqual(layout["target_width"], 832)
        self.assertEqual(layout["target_height"], 1280)
        self.assertEqual(layout["text_overlay_strategy"], "programmatic_safe_zone_overlay")
        self.assertTrue(val["stats"]["visual_consistency"]["canonical_cast_locked"])
        char_ids = [c["id"] for c in story["characters"]]
        self.assertEqual(char_ids, ["char_ben", "char_mom"])
        for lang in langs:
            if lang in ("zh-TW", "zh-CN"):
                self.assertIn("小包", story["whole_story"][lang])
                self.assertIn("包媽媽" if lang == "zh-TW" else "包妈妈", story["whole_story"][lang])
            elif lang == "en":
                self.assertIn("Ben", story["whole_story"][lang])
                self.assertIn("Mommy Bao", story["whole_story"][lang])
            elif lang == "pt":
                self.assertIn("Ben", story["whole_story"][lang])
                self.assertIn("Mamã Bao", story["whole_story"][lang])
        for p in story["pages"]:
            ip = p["image_prompt"].lower()
            self.assertIn("childish", ip)
            self.assertIn("colourful", ip)
            self.assertIn("cartoon", ip)
            self.assertIn("0.65:1", ip)
            self.assertIn("832x1280", ip)
            self.assertIn("bottom 22%", ip)
            self.assertIn("no text", ip)
            self.assertIn("ben", ip)
            self.assertIn("mommy bao", ip)
            self.assertIn("overlay_layout", p)
            self.assertIn(p["overlay_layout"]["render_style"], ("speech_bubble", "caption_card"))
        if not allow_ungrounded_warn:
            self.assertEqual(val["warnings"], [], msg=f"Unexpected warnings: {val['warnings']}")
            self.assertTrue(val["stats"]["fact_grounding"]["grounded"])

        rules = AGE_BAND_RULES[age_band]
        for lang in langs:
            self.assertIn(lang, story["whole_story"])
            self.assertIn(lang, story["image_texts"])
            self.assertEqual(len(story["image_texts"][lang]), len(story["pages"]))
            limit = rules["image_text_max_cjk"] if is_cjk_lang(lang) else rules["image_text_max_words"]
            for page in story["pages"]:
                full_m = measure_text(page["full_text"][lang], lang)["count"]
                img_m = measure_text(page["image_text"][lang], lang)["count"]
                self.assertGreater(full_m, img_m, f"Page {page['page_no']} ({lang}) overlay not shorter than full_text")
                self.assertLessEqual(img_m, limit, f"Page {page['page_no']} ({lang}) overlay exceeded budget")

    def test_curated_themes_all_four_languages_both_ages(self) -> None:
        langs = ["zh-TW", "zh-CN", "en", "pt"]
        for theme in ("長洲太平清醮", "大澳棚屋", "粵劇", "叮叮電車"):
            for age_band in ("3-6", "7-10"):
                story = self.provider.generate_story(
                    StoryRequest(theme=theme, target_languages=langs, age_band=age_band, include_branch=True)
                )
                self.assertEqual(story["provider"], "mock")
                self.assertTrue(story["source_mode"].startswith("offline_curated:"))
                self._assert_dual_versions_valid(story, langs, age_band)
                # Verify age-tiered quiz counts, option counts, and badges
                quiz = story["quiz"]
                self.assertEqual(quiz["age_band"], age_band)
                if age_band == "7-10":
                    self.assertEqual(len(quiz["questions"]), 4)
                    self.assertTrue(all(len(q["options"]) == 4 for q in quiz["questions"]))
                    self.assertIn("scholar", quiz["badge"]["id"])
                else:
                    self.assertEqual(len(quiz["questions"]), 3)
                    self.assertTrue(all(len(q["options"]) == 3 for q in quiz["questions"]))

    def test_age_7_10_book_content_complete(self) -> None:
        from mcp_story.age_7_10_content import AGE_7_10_BOOKS

        langs = ("zh-TW", "zh-CN", "en", "pt")
        self.assertEqual(set(AGE_7_10_BOOKS.keys()), {"cheungchau", "taio", "opera", "tram"})
        for key, pages in AGE_7_10_BOOKS.items():
            self.assertEqual(len(pages), 8, msg=f"{key} should have 8 pages")
            for idx, pg in enumerate(pages, start=1):
                self.assertEqual(pg["page_no"], idx)
                for lang in langs:
                    self.assertTrue(pg["full_text"][lang].strip())
                    self.assertTrue(pg["cultural_fact"]["text"][lang].strip())
                    self.assertTrue(pg["cultural_fact"]["source"][lang].strip())

    def test_unseen_custom_themes(self) -> None:
        langs = ["zh-TW", "zh-CN", "en", "pt"]
        for theme in ("澳門大三巴", "天星小輪"):
            story = self.provider.generate_story(
                StoryRequest(theme=theme, target_languages=langs, age_band="7-10", include_branch=True)
            )
            self.assertEqual(story["source_mode"], "offline_dynamic_template")
            self._assert_dual_versions_valid(story, langs, "7-10", allow_ungrounded_warn=True)

    def test_revise_page_updates_both_views(self) -> None:
        story = self.provider.generate_story(
            StoryRequest(theme="長洲太平清醮", target_languages=["zh-TW", "en"], age_band="3-6")
        )
        old_p1_full = story["pages"][0]["full_text"]["en"]
        revised = self.provider.revise_page(story, 1, "Make page 1 warmer and happier")
        new_p1_full = revised["pages"][0]["full_text"]["en"]
        self.assertNotEqual(old_p1_full, new_p1_full)
        self.assertIn(new_p1_full, revised["whole_story"]["en"])
        self.assertEqual(revised["pages"][0]["image_text"]["en"], revised["image_texts"]["en"][0]["text"])
        self.assertTrue(revised["validation"]["passed"], msg=revised["validation"]["errors"])


class TestDeepSeekProviderOffline(unittest.TestCase):
    def test_missing_api_key_raises_helpful_error(self) -> None:
        ds = DeepSeekStoryProvider(api_key="")
        with self.assertRaises(RuntimeError) as ctx:
            ds.generate_story(StoryRequest(theme="天星小輪", target_languages=["zh-TW", "en"]))
        self.assertIn("DEEPSEEK_API_KEY", str(ctx.exception))
        self.assertIn("mock", str(ctx.exception))

    def test_payload_and_response_parser(self) -> None:
        ds = DeepSeekStoryProvider(api_key="sk-test-offline")
        mock_sources = search_cultural_facts("長洲太平清醮", provider="mock")
        req = StoryRequest(
            theme="西貢地質公園",
            target_languages=["zh-TW", "en"],
            age_band="3-6",
            include_branch=False,
            cultural_sources=mock_sources,
        )
        payload = ds.build_payload(req)
        self.assertEqual(payload["response_format"], {"type": "json_object"})
        sys_msg = payload["messages"][0]["content"]
        self.assertIn("full_text", sys_msg)
        self.assertIn("image_text", sys_msg)
        self.assertIn("verified_cultural_facts", sys_msg)
        self.assertIn("child-safe", sys_msg)
        self.assertIn("pt-PT", sys_msg)
        self.assertIn("小包", sys_msg)
        self.assertIn("Ben", sys_msg)
        self.assertIn("包媽媽", sys_msg)
        self.assertIn("childish, colourful, cartoon", sys_msg)
        user_obj = json.loads(payload["messages"][1]["content"])
        self.assertGreaterEqual(len(user_obj["verified_cultural_facts"]), 1)
        self.assertEqual([c["id"] for c in user_obj["locked_characters"]], ["char_ben", "char_mom"])
        self.assertEqual(user_obj["locked_image_style"]["tags"], ["childish", "colourful", "cartoon"])

        mock_api_json = json.dumps(
            {
                "story_id": "saikung-test",
                "title": {"zh-TW": "奇石海灣", "en": "Sea of Stones"},
                "characters": [{"id": "c1", "name": {"zh-TW": "小安", "en": "Andy"}, "role": "protagonist", "visual_traits": "kid"}],
                "outline": {"hook": {"zh-TW": "出發", "en": "Start"}, "takeaway": {"zh-TW": "愛護海岸", "en": "Love coast"}},
                "pages": [
                    {
                        "page_no": 1,
                        "scene_id": "s1",
                        "speaker": "narrator",
                        "illustration_brief": "Hexagonal rock cliffs by blue sea.",
                        "full_text": {
                            "zh-TW": "小安來到西貢海邊。高高的石柱整整齊齊排在海上，好像大自然搭的積木一樣神奇。",
                            "en": "Andy visits the bright coast of Sai Kung. Tall rock columns stand neatly beside the blue waves like giant blocks.",
                        },
                        "image_text": {
                            "zh-TW": "這是一句故意寫得非常非常非常長而且超過限制的圖片文字內容",
                            "en": "This overlay caption is intentionally way too long for a tiny picture book page spread",
                        },
                    },
                    {
                        "page_no": 1,
                        "scene_id": "s2",
                        "speaker": "narrator",
                        "illustration_brief": "Smiling family by calm bay.",
                        "full_text": {
                            "zh-TW": "大家愛護美麗海岸，把快樂回憶帶回家。",
                            "en": "Everyone cares for the bright coast and brings happy memories home.",
                        },
                        "image_text": {
                            "zh-TW": "愛護美麗海岸！",
                            "en": "Care for our coast!",
                        },
                    },
                ],
            },
            ensure_ascii=False,
        )
        parsed = ds.parse_response_content(mock_api_json, req)
        self.assertEqual(parsed["provider"], "deepseek")
        # Sequential unique page_no normalization
        self.assertEqual([p["page_no"] for p in parsed["pages"]], [1, 2])

    def test_lenient_json_and_retry_on_malformed_response(self) -> None:
        ds = DeepSeekStoryProvider(api_key="sk-test-offline", max_retries=2)
        mock_sources = search_cultural_facts("長洲太平清醮", provider="mock")
        req = StoryRequest(
            theme="天星小輪",
            target_languages=["zh-TW", "en"],
            age_band="3-6",
            include_branch=False,
            cultural_sources=mock_sources,
        )
        valid_fenced = (
            "```json\n"
            + json.dumps(
                {
                    "story_id": "star-ferry-retry",
                    "title": {"zh-TW": "小包搭小輪", "en": "Ben on the Ferry"},
                    "outline": {"hook": {"zh-TW": "出發", "en": "Go"}, "takeaway": {"zh-TW": "開心", "en": "Joy"}},
                    "pages": [
                        {
                            "page_no": 1,
                            "scene_id": "s1",
                            "speaker": "narrator",
                            "illustration_brief": "Ben and Mommy Bao on green ferry.",
                            "full_text": {"zh-TW": "小包和包媽媽搭天星小輪過海。", "en": "Ben and Mommy Bao ride the Star Ferry across the harbour."},
                            "image_text": {"zh-TW": "搭小輪囉！", "en": "Ferry ride!"},
                        }
                    ],
                },
                ensure_ascii=False,
            ).replace("}]", "},]")
            + "\n```"
        )
        calls = []

        def fake_call(payload):
            calls.append(payload.get("temperature"))
            if len(calls) == 1:
                return '{"title": {"zh-TW": "壞掉的"引號", "en": "broken"}}'
            return valid_fenced

        ds._call_api = fake_call  # type: ignore[method-assign]
        parsed = ds.generate_story(req)
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[1], 0.35)
        self.assertEqual(parsed["story_id"], "star-ferry-retry")
        # Grounding attached & validated
        self.assertTrue(parsed["validation"]["stats"]["fact_grounding"]["grounded"])
        # Locked canonical cast & visual bible override whatever LLM returned
        self.assertEqual([c["id"] for c in parsed["characters"]], ["char_ben", "char_mom"])
        self.assertEqual(parsed["visual_bible"]["image_style"]["tags"], ["childish", "colourful", "cartoon"])
        self.assertTrue(parsed["validation"]["stats"]["visual_consistency"]["canonical_cast_locked"])
        self.assertIn("no text", parsed["pages"][0]["image_prompt"].lower())
        # Defensive truncation ensures overlay stays within 3-6 limits
        self.assertTrue(parsed["validation"]["passed"], msg=parsed["validation"]["errors"])
        self.assertLessEqual(measure_text(parsed["image_texts"]["zh-TW"][0]["text"], "zh-TW")["count"], 18)
        self.assertLessEqual(measure_text(parsed["image_texts"]["en"][0]["text"], "en")["count"], 12)


class TestWebSearchOffline(unittest.TestCase):
    def test_mock_search_curated_and_unseen(self) -> None:
        curated = search_cultural_facts("長洲太平清醮", provider="mock")
        self.assertEqual(curated["provider"], "mock_web")
        self.assertTrue(curated["search_used"])
        self.assertGreaterEqual(len(curated["sources"]), 1)
        self.assertTrue(curated["sources"][0]["url"].startswith("https://"))

        unseen = search_cultural_facts("神秘火星城市", provider="mock")
        self.assertEqual(unseen["sources"][0]["source"], "offline_unverified")
        self.assertTrue(len(unseen["warnings"]) >= 1)

    def test_wikipedia_parser(self) -> None:
        sample = {
            "query": {
                "pages": {
                    "2": {
                        "index": 2,
                        "title": "長洲太平清醮",
                        "extract": "<p>長洲太平清醮是香港傳統節慶。</p>",
                        "fullurl": "https://zh.wikipedia.org/wiki/%E9%95%B7%E6%B4%B2%E5%A4%AA%E5%B9%B3%E6%B8%85%E9%86%AE",
                    },
                    "1": {
                        "index": 1,
                        "title": "Cheung Chau",
                        "extract": "Cheung Chau is an island in Hong Kong.",
                        "fullurl": "https://en.wikipedia.org/wiki/Cheung_Chau",
                    },
                }
            }
        }
        items = parse_wikipedia_query_response(sample, source_label="wikipedia_zh")
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]["title"], "Cheung Chau")
        self.assertNotIn("<p>", items[1]["snippet"])

    def test_duckduckgo_parser_unwraps_uddg(self) -> None:
        html_doc = (
            '<a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.org%2Fheritage">'
            'HK Heritage <b>Guide</b></a>'
            '<div class="result__snippet">Verified festival overview.</div>'
        )
        items = parse_duckduckgo_html(html_doc, max_results=5)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["url"], "https://example.org/heritage")
        self.assertEqual(items[0]["title"], "HK Heritage Guide")
        self.assertEqual(items[0]["snippet"], "Verified festival overview.")


class TestMcpStdioServer(unittest.TestCase):
    def test_stdio_jsonrpc_roundtrip(self) -> None:
        server_path = ROOT / "mcp_story" / "server.py"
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
                    "name": "generate_story_outline",
                    "arguments": {
                        "theme": "長洲太平清醮",
                        "target_languages": ["繁體中文", "en", "pt"],
                        "age_band": "3-6",
                        "provider": "mock",
                    },
                },
            },
        ]
        input_payload = "\n".join(json.dumps(r, ensure_ascii=False) for r in requests) + "\n"
        proc = subprocess.run(
            [sys.executable, str(server_path), "--force-fallback"],
            input=input_payload,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=15,
            check=True,
        )
        lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
        self.assertEqual(len(lines), 3, msg=f"Unexpected stdout: {proc.stdout}\nstderr: {proc.stderr}")

        init_resp = json.loads(lines[0])
        self.assertEqual(init_resp["result"]["serverInfo"]["name"], "citytales-story")

        list_resp = json.loads(lines[1])
        tool_names = [t["name"] for t in list_resp["result"]["tools"]]
        self.assertEqual(
            tool_names,
            [
                "search_cultural_facts",
                "generate_story_outline",
                "revise_story_section",
                "validate_story_text",
                "generate_story_quiz",
            ],
        )

        call_resp = json.loads(lines[2])
        self.assertFalse(call_resp["result"]["isError"])
        story = call_resp["result"]["structuredContent"]
        self.assertEqual(story["target_languages"], ["zh-TW", "en", "pt"])
        self.assertEqual([c["id"] for c in story["characters"]], ["char_ben", "char_mom"])
        self.assertEqual(story["visual_bible"]["image_style"]["tags"], ["childish", "colourful", "cartoon"])
        self.assertTrue(story["validation"]["passed"])

        # Follow-up search_cultural_facts + validate_story_text + revise_story_section call
        followup = [
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {
                    "name": "search_cultural_facts",
                    "arguments": {"theme": "長洲太平清醮", "provider": "mock"},
                },
            },
            {
                "jsonrpc": "2.0",
                "id": 5,
                "method": "tools/call",
                "params": {"name": "validate_story_text", "arguments": {"story_json": story}},
            },
            {
                "jsonrpc": "2.0",
                "id": 6,
                "method": "tools/call",
                "params": {
                    "name": "revise_story_section",
                    "arguments": {
                        "story_json": json.dumps(story, ensure_ascii=False),
                        "page_no": 2,
                        "instruction": "Make it shorter and simpler",
                        "provider": "mock",
                    },
                },
            },
            {
                "jsonrpc": "2.0",
                "id": 7,
                "method": "tools/call",
                "params": {
                    "name": "generate_story_quiz",
                    "arguments": {
                        "story_json": story,
                        "num_questions": 3,
                        "provider": "mock",
                    },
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
        search_resp = json.loads(lines2[0])["result"]["structuredContent"]
        self.assertEqual(search_resp["provider"], "mock_web")
        self.assertGreaterEqual(len(search_resp["sources"]), 1)
        val_resp = json.loads(lines2[1])["result"]["structuredContent"]
        self.assertTrue(val_resp["passed"])
        rev_resp = json.loads(lines2[2])["result"]["structuredContent"]
        self.assertTrue(rev_resp["validation"]["passed"])
        quiz_resp = json.loads(lines2[3])["result"]["structuredContent"]
        self.assertEqual(len(quiz_resp["questions"]), 3)
        self.assertIn("badge", quiz_resp)
        self.assertIn("zh-TW", quiz_resp["badge"]["title"])


class TestStage1ValuesSafety(unittest.TestCase):
    def test_clean_heritage_stories_pass_stage1(self) -> None:
        from mcp_story.schema import scan_story_values_safety

        prov = MockStoryProvider()
        for theme in ("長洲太平清醮", "大澳棚屋", "粵劇", "叮叮電車"):
            st = prov.generate_story(
                StoryRequest(theme=theme, target_languages=["zh-TW", "zh-CN", "en", "pt"], age_band="3-6")
            )
            rep = scan_story_values_safety(st)
            self.assertTrue(rep["passed"], msg=f"{theme} falsely flagged: {rep['flags']}")
            self.assertTrue(rep["has_positive_takeaway"])
            self.assertEqual(rep["stage"], 1)

    def test_unsafe_content_flagged_and_blocks_validation(self) -> None:
        from mcp_story.schema import scan_story_values_safety

        prov = MockStoryProvider()
        st = prov.generate_story(
            StoryRequest(theme="長洲太平清醮", target_languages=["zh-TW", "en"], age_band="3-6")
        )
        st["pages"][0]["full_text"]["en"] = "Ben climbs up the tall bun tower while playing with fire and a scary monster attacks."
        st["pages"][1]["full_text"]["zh-TW"] = "他們在故事裡暴力毆打別人，非常恐怖。"
        rep = scan_story_values_safety(st)
        self.assertFalse(rep["passed"])
        rules = {f["rule"] for f in rep["flags"]}
        self.assertIn("unsafe_imitable_behavior", rules)
        self.assertIn("fear_or_horror", rules)
        self.assertIn("violence_or_weapons", rules)
        val = validate_story(st)
        self.assertFalse(val["passed"])
        self.assertIn("values_safety", val)
        self.assertFalse(val["values_safety"]["passed"])

    def test_cultural_terminology_grounding_and_warning(self) -> None:
        res = search_cultural_facts("長洲太平清醮", provider="mock")
        self.assertIn("terminology", res)
        self.assertIn("平安包", res["terminology"]["preferred_terms"])
        self.assertIn("麵包", res["terminology"]["avoid_terms"])

        prov = MockStoryProvider()
        st = prov.generate_story(
            StoryRequest(theme="長洲太平清醮", target_languages=["zh-TW", "en"], age_band="3-6")
        )
        st["pages"][0]["full_text"]["zh-TW"] += "這裡有很多小麵包。"
        val = validate_story(st)
        self.assertTrue(any("平安包" in w and "麵包" in w for w in val["warnings"]))


if __name__ == "__main__":
    unittest.main()
