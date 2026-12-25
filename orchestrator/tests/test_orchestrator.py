"""Unit & integration tests for the CityTales Local Orchestrator."""

from __future__ import annotations

import json
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image

from orchestrator.pipeline import (
    PROJECT_ROOT,
    delete_custom_story,
    get_provider_capabilities,
    load_custom_stories,
    run_story_pipeline,
)
from orchestrator.server import CityTalesOrchestratorServer


class OrchestratorPipelineTests(unittest.TestCase):
    def test_capabilities_never_leak_keys(self) -> None:
        caps = get_provider_capabilities()
        self.assertIn("deepseek_configured", caps)
        self.assertIn("openrouter_configured", caps)
        self.assertIn("live_ready", caps)
        self.assertEqual(len(caps["mcp_servers"]), 5)
        self.assertIn("citytales-export", caps["mcp_servers"])
        blob = json.dumps(caps)
        self.assertNotIn("sk-", blob)

    def test_cultural_fact_language_alignment(self) -> None:
        from orchestrator.pipeline import _build_cultural_fact, _is_cjk_text

        mixed_sources = [
            {
                "title": "大三巴牌坊",
                "snippet": "大三巴牌坊是澳門聖保祿教堂前壁遺址，2005年列入世界文化遺產。",
                "source": "wikipedia_zh",
            },
            {
                "title": "Ruins of Saint Paul's",
                "snippet": "The Ruins of Saint Paul's are the facade of a 17th-century Catholic complex in Macau.",
                "source": "wikipedia_en",
            },
        ]
        fact = _build_cultural_fact(page_no=2, sources=mixed_sources, theme="澳門大三巴")
        self.assertIsNotNone(fact)
        assert fact is not None
        self.assertTrue(_is_cjk_text(fact["text"]["zh-TW"]))
        self.assertTrue(_is_cjk_text(fact["text"]["zh-CN"]))
        self.assertFalse(_is_cjk_text(fact["text"]["en"]))
        self.assertFalse(_is_cjk_text(fact["text"]["pt"]))
        self.assertEqual(fact["source"]["zh-TW"], "維基百科")
        self.assertEqual(fact["source"]["zh-CN"], "维基百科")
        self.assertEqual(fact["source"]["en"], "Wikipedia")
        self.assertEqual(fact["source"]["pt"], "Wikipédia")

        # Only English source available -> zh-TW/zh-CN stay empty (NO English leaked!)
        en_only = _build_cultural_fact(page_no=1, sources=[mixed_sources[1]], theme="Macau")
        assert en_only is not None
        self.assertEqual(en_only["text"]["zh-TW"], "")
        self.assertEqual(en_only["text"]["zh-CN"], "")
        self.assertIn("Ruins of Saint Paul's", en_only["text"]["en"])

        # Model-supplied fact keeps script-matched entries only
        model_fact = {
            "text": {
                "zh-TW": "English leaked into Chinese",
                "zh-CN": "大三巴是澳门著名地标。",
                "en": "The facade survived a fire in 1835.",
                "pt": "這段誤放了中文。",
            },
            "source": {"zh-TW": "維基百科", "zh-CN": "维基百科", "en": "Wikipedia", "pt": "Wikipédia"},
        }
        merged = _build_cultural_fact(page_no=1, sources=mixed_sources, theme="澳門大三巴", model_fact=model_fact)
        assert merged is not None
        self.assertTrue(_is_cjk_text(merged["text"]["zh-TW"]))
        self.assertEqual(merged["text"]["zh-CN"], "大三巴是澳门著名地标。")
        self.assertEqual(merged["text"]["en"], "The facade survived a fire in 1835.")
        self.assertFalse(_is_cjk_text(merged["text"]["pt"]))

    def test_mock_pipeline_direct_both_age_bands(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "custom_stories"
            events = []
            res = run_story_pipeline(
                theme="天星小輪",
                age_band="both",
                languages=["zh-TW", "zh-CN", "en", "pt"],
                species="bauhinia",
                mode="mock",
                transport="direct",
                output_root=root,
                progress_cb=lambda st, status, pct, detail: events.append((st, status, pct)),
            )
            story = res["story"]
            book = res["book"]
            slug = story["id"]
            story_dir = root / slug

            self.assertTrue(slug.startswith("custom-"))
            self.assertEqual(story["species"], "bauhinia")
            self.assertTrue(story["custom"])
            self.assertEqual(book["age_bands"], ["3-6", "7-10"])
            self.assertEqual(len(book["pages"]), 8)
            self.assertIn("3-6", book["variants"])
            self.assertIn("7-10", book["variants"])
            self.assertEqual(len(book["variants"]["3-6"]["pages"]), 8)
            self.assertEqual(len(book["variants"]["7-10"]["pages"]), 8)

            # Verify IDENTICAL choice page, choice options, and branch_id map between 3-6 and 7-10
            p36 = book["variants"]["3-6"]["pages"]
            p710 = book["variants"]["7-10"]["pages"]
            self.assertEqual([p.get("branch_id") for p in p36], [p.get("branch_id") for p in p710])
            c36 = [(p["page_no"], p.get("choice")) for p in p36 if isinstance(p.get("choice"), dict)]
            c710 = [(p["page_no"], p.get("choice")) for p in p710 if isinstance(p.get("choice"), dict)]
            self.assertEqual(c36, c710)
            self.assertEqual(len(c36), 1)

            # Verify 8 PNGs per language at 832x1280
            for sub in ("raw", "zh-TW", "zh-CN", "en", "pt"):
                folder = story_dir / "art" / sub
                pngs = sorted(folder.glob("page_*.png"))
                self.assertEqual(len(pngs), 8, f"Expected 8 PNGs in {folder}")
                with Image.open(pngs[0]) as im:
                    self.assertEqual(im.size, (832, 1280))

            # Verify 8 MP3s per voice lang (both 3-6 and 7-10)
            for vdir_name in ("voice", "voice_7_10"):
                for vl in ("yue", "zh-CN", "en", "pt"):
                    vfolder = story_dir / vdir_name / vl
                    mp3s = sorted(vfolder.glob("page_*.mp3"))
                    self.assertEqual(len(mp3s), 8, f"Expected 8 MP3s in {vfolder}")
                    self.assertGreater(mp3s[0].stat().st_size, 0)

            # Verify voice/ (3-6) and voice_7_10/ (7-10) synthesize their OWN distinct texts matching variants!
            m36 = json.loads((story_dir / "voice" / "manifest.json").read_text(encoding="utf-8"))
            m710 = json.loads((story_dir / "voice_7_10" / "manifest.json").read_text(encoding="utf-8"))
            texts_36 = [p["audio"]["yue"]["text"] for p in m36["pages"]]
            texts_710 = [p["audio"]["yue"]["text"] for p in m710["pages"]]
            self.assertNotEqual(texts_36, texts_710, "voice_7_10 must NOT duplicate 3-6 texts!")
            self.assertEqual(texts_36, [p["full_text"]["zh-TW"] for p in book["variants"]["3-6"]["pages"]])
            self.assertEqual(texts_710, [p["full_text"]["zh-TW"] for p in book["variants"]["7-10"]["pages"]])

            # Verify persistence and zero key leaks
            loaded = load_custom_stories(root)
            self.assertEqual(len(loaded["stories"]), 1)
            self.assertIn(slug, loaded["books"])
            raw_book_json = (story_dir / "book.json").read_text(encoding="utf-8")
            self.assertNotIn("sk-", raw_book_json)

            # Verify all 4 stages completed AND illustration || voice overlapped
            done_stages = {st for st, status, _ in events if status == "done"}
            self.assertEqual(done_stages, {"story", "pre_illustration", "illustration", "voice"})
            first_illu_run = next(i for i, (st, s, _) in enumerate(events) if st == "illustration" and s == "running")
            first_voice_run = next(i for i, (st, s, _) in enumerate(events) if st == "voice" and s == "running")
            illu_done_idx = next(i for i, (st, s, _) in enumerate(events) if st == "illustration" and s == "done")
            voice_done_idx = next(i for i, (st, s, _) in enumerate(events) if st == "voice" and s == "done")
            self.assertLess(first_voice_run, illu_done_idx)
            self.assertLess(first_illu_run, voice_done_idx)

            # Protect built-in stories from deletion
            with self.assertRaises(ValueError):
                delete_custom_story("cheungchau", output_root=root)

            # Clean custom deletion
            self.assertTrue(delete_custom_story(slug, output_root=root))
            self.assertFalse(story_dir.exists())
            self.assertEqual(len(load_custom_stories(root)["stories"]), 0)

    def test_mock_pipeline_stdio_transport(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "custom_stories"
            res = run_story_pipeline(
                theme="Macau Ruins",
                age_band="3-6",
                languages=["zh-TW", "en"],
                species="auto",
                mode="mock",
                transport="stdio",
                output_root=root,
            )
            book = res["book"]
            story_dir = root / book["id"]
            self.assertEqual(len(book["pages"]), 8)
            self.assertEqual(len(list((story_dir / "art" / "zh-TW").glob("page_*.png"))), 8)
            self.assertEqual(len(list((story_dir / "voice" / "yue").glob("page_*.mp3"))), 8)
            self.assertEqual(len(list((story_dir / "voice" / "en").glob("page_*.mp3"))), 8)


class OrchestratorHTTPServerTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.custom_dir = Path(self._tmp.name) / "custom_stories"
        self.server = CityTalesOrchestratorServer(
            ("127.0.0.1", 0),
            static_dir=PROJECT_ROOT,
            custom_stories_dir=self.custom_dir,
            default_transport="direct",
        )
        self.port = self.server.server_port
        self.base = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)
        self._tmp.cleanup()

    def _req(self, method: str, path: str, body: dict | None = None) -> tuple[int, dict]:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"Content-Type": "application/json"} if data is not None else {}
        req = urllib.request.Request(f"{self.base}{path}", data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            return err.code, json.loads(err.read().decode("utf-8"))

    def test_dotfiles_blocked_over_http(self) -> None:
        for path in ("/.env", "/.gitignore"):
            code, payload = self._req("GET", path)
            self.assertEqual(code, 404, f"Expected 404 for {path}, got {code}")
            self.assertFalse(payload["ok"])

    def test_http_server_lifecycle(self) -> None:
        # 1. Health check (works with or without .env; never leaks keys)
        code, health = self._req("GET", "/api/health")
        self.assertEqual(code, 200)
        self.assertTrue(health["ok"])
        expected_live = bool(
            health["providers"]["deepseek_configured"]
            and health["providers"]["openrouter_configured"]
        )
        self.assertEqual(health["providers"]["live_ready"], expected_live)
        self.assertIn("citytales-export", health["providers"]["mcp_servers"])
        self.assertEqual(health["custom_stories_count"], 0)
        self.assertNotIn("sk-", json.dumps(health))

        # 2. Generate custom story
        code, start = self._req(
            "POST",
            "/api/stories/generate",
            {
                "theme": "大坑舞火龍",
                "age_band": "both",
                "languages": ["zh-TW", "zh-CN", "en", "pt"],
                "species": "flame",
                "mode": "mock",
            },
        )
        self.assertEqual(code, 202)
        job_id = start["job_id"]

        # 3. Poll until completed
        deadline = time.time() + 30
        job = None
        while time.time() < deadline:
            code, payload = self._req("GET", f"/api/jobs/{job_id}")
            self.assertEqual(code, 200)
            job = payload["job"]
            if job["status"] in ("completed", "failed"):
                break
            time.sleep(0.15)
        self.assertIsNotNone(job)
        self.assertEqual(job["status"], "completed", f"Job failed: {job.get('error')}")
        self.assertEqual(job["progress_pct"], 100)
        for st_key in ("story", "pre_illustration", "illustration", "voice"):
            self.assertEqual(job["stages"][st_key]["status"], "done")

        new_id = job["result"]["story"]["id"]

        # 4. GET /api/stories lists the new story
        code, listed = self._req("GET", "/api/stories")
        self.assertEqual(code, 200)
        self.assertEqual(len(listed["stories"]), 1)
        self.assertEqual(listed["stories"][0]["id"], new_id)
        self.assertIn(new_id, listed["books"])

        # 5. Built-in story delete rejected
        code, err_del = self._req("DELETE", "/api/stories/cheungchau")
        self.assertEqual(code, 400)
        self.assertFalse(err_del["ok"])

        # 6. Delete custom story succeeds
        code, ok_del = self._req("DELETE", f"/api/stories/{new_id}")
        self.assertEqual(code, 200)
        self.assertTrue(ok_del["ok"])

        code, after = self._req("GET", "/api/stories")
        self.assertEqual(code, 200)
        self.assertEqual(len(after["stories"]), 0)

    def test_multiturn_cocreation_draft_revise_and_generate(self) -> None:
        # 1. Draft outline returns BOTH 3-6 and 7-10 + Stage-1 values/safety audit
        code, draft = self._req(
            "POST",
            "/api/stories/draft",
            {
                "theme": "天星小輪",
                "age_band": "both",
                "languages": ["zh-TW", "zh-CN", "en", "pt"],
                "mode": "mock",
            },
        )
        self.assertEqual(code, 200, draft)
        self.assertTrue(draft["ok"])
        self.assertEqual(draft["age_bands"], ["3-6", "7-10"])
        self.assertIn("3-6", draft["stories"])
        self.assertIn("7-10", draft["stories"])
        self.assertTrue(draft["stage1_compliance_by_band"]["3-6"]["passed"])
        self.assertTrue(draft["stage1_compliance_by_band"]["7-10"]["passed"])
        story_36 = draft["stories"]["3-6"]
        story_710 = draft["stories"]["7-10"]
        self.assertGreaterEqual(len(story_36["pages"]), 6)
        self.assertEqual(len(story_710["pages"]), len(story_36["pages"]))
        orig_p2_36 = story_36["pages"][1]["full_text"]["zh-TW"]

        # 2. AI revision on 3-6 page 2
        code, rev = self._req(
            "POST",
            "/api/stories/draft/revise",
            {
                "story": story_36,
                "page_no": 2,
                "instruction": "加入維港海風細節",
                "mode": "mock",
            },
        )
        self.assertEqual(code, 200, rev)
        self.assertTrue(rev["ok"])
        self.assertTrue(rev["stage1_compliance"]["passed"])
        revised_36 = rev["story"]
        new_p2_36 = revised_36["pages"][1]["full_text"]["zh-TW"]
        self.assertNotEqual(orig_p2_36, new_p2_36)

        # 3. Direct manual self-edit on 7-10 page 1 + zero-API Stage-1 validation
        manual_710_text = "小包和包媽媽一早來到天星碼頭，吹著涼爽的維港海風，看綠白小輪慢慢靠岸。"
        story_710["pages"][0]["full_text"]["zh-TW"] = manual_710_text
        code, val_ok = self._req("POST", "/api/stories/draft/validate", {"story": story_710})
        self.assertEqual(code, 200, val_ok)
        self.assertTrue(val_ok["ok"])
        self.assertTrue(val_ok["stage1_compliance"]["passed"])

        # Unsafe manual edit should be flagged
        unsafe_copy = json.loads(json.dumps(story_710, ensure_ascii=False))
        unsafe_copy["pages"][0]["full_text"]["zh-TW"] = "他拿起玩具刀說要用暴力毆打木偶。"
        code, val_bad = self._req("POST", "/api/stories/draft/validate", {"story": unsafe_copy})
        self.assertEqual(code, 200, val_bad)
        self.assertFalse(val_bad["stage1_compliance"]["passed"])

        # 4. Approve BOTH age-band drafts and run full pipeline
        code, start = self._req(
            "POST",
            "/api/stories/generate",
            {
                "theme": "天星小輪",
                "age_band": "both",
                "languages": ["zh-TW", "zh-CN", "en", "pt"],
                "species": "bauhinia",
                "mode": "mock",
                "approved_story": revised_36,
                "approved_stories": {"3-6": revised_36, "7-10": story_710},
            },
        )
        self.assertEqual(code, 202, start)
        job_id = start["job_id"]
        deadline = time.time() + 30
        job = None
        while time.time() < deadline:
            code, payload = self._req("GET", f"/api/jobs/{job_id}")
            self.assertEqual(code, 200)
            job = payload["job"]
            if job["status"] in ("completed", "failed"):
                break
            time.sleep(0.15)
        self.assertIsNotNone(job)
        self.assertEqual(job["status"], "completed", f"Job failed: {job.get('error')}")
        self.assertIn("co-created outline", job["stages"]["story"]["detail"])
        new_id = job["result"]["story"]["id"]
        book = job["result"]["book"]
        self.assertEqual(book["variants"]["3-6"]["pages"][1]["full_text"]["zh-TW"], new_p2_36)
        self.assertEqual(book["variants"]["7-10"]["pages"][0]["full_text"]["zh-TW"], manual_710_text)

        # Clean up
        code, ok_del = self._req("DELETE", f"/api/stories/{new_id}")
        self.assertEqual(code, 200)
        self.assertTrue(ok_del["ok"])

    def test_align_7_10_preserves_own_choice_and_branches(self) -> None:
        from orchestrator.pipeline import _align_story_pages_to_storyboard

        storyboard_36 = {
            "pages": [
                {"page_no": i, "source_scene_id": f"s_{i:02d}", "branch_id": ("A" if i == 5 else "B" if i == 6 else None), "narration_snippet": {"zh-TW": f"3-6 p{i}"}}
                for i in range(1, 9)
            ]
        }
        story_710 = {
            "theme": "測試",
            "pages": [
                {"page_no": 1, "scene_id": "x1", "branch_id": None, "full_text": {"zh-TW": "p1"}},
                {"page_no": 2, "scene_id": "x2", "branch_id": None, "full_text": {"zh-TW": "p2"}},
                {"page_no": 3, "scene_id": "x3", "branch_id": None, "full_text": {"zh-TW": "p3"}},
                {"page_no": 4, "scene_id": "x4", "branch_id": None, "full_text": {"zh-TW": "p4"}},
                {
                    "page_no": 5, "scene_id": "x5", "branch_id": "A", "full_text": {"zh-TW": "choose"},
                    "choice": {"prompt": {"zh-TW": "選？"}, "options": [{"id": "a", "target_branch_id": "A"}, {"id": "b", "target_branch_id": "B"}]},
                },
                {"page_no": 6, "scene_id": "x6", "branch_id": "A", "full_text": {"zh-TW": "branch A"}},
                {"page_no": 7, "scene_id": "x7", "branch_id": "B", "full_text": {"zh-TW": "branch B"}},
                {"page_no": 8, "scene_id": "x8", "branch_id": None, "full_text": {"zh-TW": "ending"}},
            ],
        }
        aligned = _align_story_pages_to_storyboard(storyboard_36, story_710, ["zh-TW"], prefer_story_text=True)
        # Choice page (page 5) MUST sit on trunk (branch_id=None) so branch filtering never hides it
        self.assertIsNotNone(aligned[4]["choice"])
        self.assertIsNone(aligned[4]["branch_id"])
        self.assertEqual(aligned[5]["branch_id"], "A")
        self.assertEqual(aligned[6]["branch_id"], "B")
        self.assertIsNone(aligned[7]["branch_id"])

    def test_enforce_branch_integrity_repairs_missing_branch_b(self) -> None:
        from orchestrator.pipeline import _align_story_pages_to_storyboard

        broken_sb = {
            "pages": [
                {"page_no": 1, "source_scene_id": "s1", "branch_id": None, "narration_snippet": {"zh-TW": "p1"}},
                {"page_no": 2, "source_scene_id": "s2", "branch_id": None, "narration_snippet": {"zh-TW": "p2"}},
                {"page_no": 3, "source_scene_id": "s3", "branch_id": None, "narration_snippet": {"zh-TW": "p3"}},
                {"page_no": 4, "source_scene_id": "s4", "branch_id": None, "narration_snippet": {"zh-TW": "p4"}},
                {"page_no": 5, "source_scene_id": "s5", "branch_id": None, "narration_snippet": {"zh-TW": "choose"}},
                {"page_no": 6, "source_scene_id": "s6A", "branch_id": "A", "narration_snippet": {"zh-TW": "branch A"}},
                {"page_no": 7, "source_scene_id": "s7A", "branch_id": "A", "narration_snippet": {"zh-TW": "still A"}},
                {"page_no": 8, "source_scene_id": "s8A", "branch_id": "A", "narration_snippet": {"zh-TW": "ending A"}},
            ]
        }
        broken_story = {
            "theme": "茶餐廳奶茶",
            "pages": [
                {"page_no": 1, "scene_id": "s1", "branch_id": None, "full_text": {"zh-TW": "p1"}},
                {"page_no": 2, "scene_id": "s2", "branch_id": None, "full_text": {"zh-TW": "p2"}},
                {"page_no": 3, "scene_id": "s3", "branch_id": None, "full_text": {"zh-TW": "p3"}},
                {"page_no": 4, "scene_id": "s4", "branch_id": None, "full_text": {"zh-TW": "p4"}},
                {
                    "page_no": 5, "scene_id": "s5", "branch_id": None, "full_text": {"zh-TW": "choose"},
                    "choice": {
                        "prompt": {"zh-TW": "先試哪一款？"},
                        "options": [
                            {"id": "A", "label": {"zh-TW": "先試菠蘿油", "en": "Try pineapple bun"}, "target_branch_id": "A"},
                            {"id": "B", "label": {"zh-TW": "先試西多士", "en": "Try French toast"}, "target_branch_id": "B"},
                        ],
                    },
                },
                {"page_no": 6, "scene_id": "s6A", "branch_id": "A", "full_text": {"zh-TW": "A1"}},
                {"page_no": 7, "scene_id": "s7A", "branch_id": "A", "full_text": {"zh-TW": "A2"}},
                {"page_no": 8, "scene_id": "s8A", "branch_id": "A", "full_text": {"zh-TW": "A3"}},
            ],
        }
        aligned = _align_story_pages_to_storyboard(broken_sb, broken_story, ["zh-TW", "en"])
        after = aligned[5:]
        bids_after = {p.get("branch_id") for p in after}
        self.assertIn("A", bids_after)
        self.assertIn("B", bids_after)
        self.assertIsNone(aligned[-1].get("branch_id"))
        b_page = next(p for p in after if p.get("branch_id") == "B")
        self.assertIn("西多士", b_page["full_text"]["zh-TW"])


if __name__ == "__main__":
    unittest.main()
