"""Unit & HTTP integration tests for CityTales EPUB3 + HTML5 Flipbook Exporter."""

from __future__ import annotations

import io
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from orchestrator.exporter import (
    build_epub3_bytes,
    build_export_package,
    build_html5_flipbook_zip_bytes,
    load_book_for_export,
)
from orchestrator.pipeline import PROJECT_ROOT, run_story_pipeline
from orchestrator.server import CityTalesOrchestratorServer


class ExporterUnitTests(unittest.TestCase):
    def _assert_valid_epub3(self, epub_bytes: bytes, expect_fact: bool = False) -> list[str]:
        with zipfile.ZipFile(io.BytesIO(epub_bytes), "r") as zf:
            infos = zf.infolist()
            self.assertGreater(len(infos), 5)
            # EPUB 3.0 requirement: mimetype MUST be first and uncompressed (ZIP_STORED)
            self.assertEqual(infos[0].filename, "mimetype")
            self.assertEqual(infos[0].compress_type, zipfile.ZIP_STORED)
            self.assertEqual(zf.read("mimetype"), b"application/epub+zip")

            names = zf.namelist()
            self.assertIn("META-INF/container.xml", names)
            self.assertIn("OEBPS/content.opf", names)
            self.assertIn("OEBPS/nav.xhtml", names)
            self.assertIn("OEBPS/cover.xhtml", names)
            self.assertIn("OEBPS/style.css", names)
            self.assertIn("OEBPS/quiz.xhtml", names)

            # Parse every XML / XHTML / OPF file strictly
            xml_files = [n for n in names if n.endswith((".xml", ".opf", ".xhtml"))]
            for xname in xml_files:
                raw = zf.read(xname)
                try:
                    ET.fromstring(raw)
                except ET.ParseError as exc:
                    self.fail(f"XML parse error in {xname}: {exc}")

            # Verify OPF version="3.0"
            opf = ET.fromstring(zf.read("OEBPS/content.opf"))
            self.assertEqual(opf.attrib.get("version"), "3.0")

            # Verify quiz options and answers are non-empty (no blank 1, 2, 3 items!)
            quiz_root = ET.fromstring(zf.read("OEBPS/quiz.xhtml"))
            ns = {"h": "http://www.w3.org/1999/xhtml"}
            quiz_lis = quiz_root.findall(".//h:article[@class='quiz-card']//h:li", ns)
            self.assertGreaterEqual(len(quiz_lis), 3)
            for li in quiz_lis:
                self.assertTrue((li.text or "").strip(), f"Empty quiz option <li> in {names}")
            answer_ps = quiz_root.findall(".//h:details[@class='answer-reveal']/h:p", ns)
            self.assertGreaterEqual(len(answer_ps), 1)
            self.assertTrue("".join(answer_ps[0].itertext()).strip())

            # Embedded assets check
            self.assertTrue(any(n.startswith("OEBPS/images/page_") and n.endswith(".png") for n in names))
            self.assertTrue(any(n.startswith("OEBPS/audio/page_") and n.endswith(".mp3") for n in names))

            # Verify branch labels (A / B) appear properly on choice spread
            if any("choice-box" in zf.read(n).decode("utf-8") for n in names if n.startswith("OEBPS/page_")):
                combined = b"".join(zf.read(n) for n in names if n.startswith("OEBPS/page_")).decode("utf-8")
                self.assertIn("<strong>A:</strong>", combined)
                self.assertIn("<strong>B:</strong>", combined)

            if expect_fact:
                combined_pages = b"".join(
                    zf.read(n) for n in names if n.startswith("OEBPS/page_") and n.endswith(".xhtml")
                ).decode("utf-8")
                self.assertIn("fact-box", combined_pages)
            return names

    def test_builtin_epub3_both_age_bands(self) -> None:
        book = load_book_for_export("cheungchau", static_dir=PROJECT_ROOT)
        self.assertIsNotNone(book)
        assert book is not None

        epub_36 = build_epub3_bytes(book, lang="zh-TW", age_band="3-6", static_dir=PROJECT_ROOT)
        self._assert_valid_epub3(epub_36, expect_fact=False)

        epub_710 = build_epub3_bytes(book, lang="zh-TW", age_band="7-10", static_dir=PROJECT_ROOT)
        self._assert_valid_epub3(epub_710, expect_fact=True)

        epub_en = build_epub3_bytes(book, lang="en", age_band="7-10", static_dir=PROJECT_ROOT)
        self._assert_valid_epub3(epub_en, expect_fact=True)

    def test_quiz_non_zero_correct_option_id(self) -> None:
        synthetic_book = {
            "id": "synthetic-quiz",
            "title": {"zh-TW": "測驗測試", "en": "Quiz Test"},
            "pages": [],
            "quiz": {
                "badge": {"title": {"zh-TW": "測試徽章", "en": "Test Badge"}},
                "questions": [
                    {
                        "id": "q1",
                        "question": {"zh-TW": "哪一個是正確答案？", "en": "Which is correct?"},
                        "options": [
                            {"id": "a", "label": {"zh-TW": "錯誤選項", "en": "Wrong"}},
                            {"id": "b", "label": {"zh-TW": "正確選項B", "en": "Correct B"}},
                            {"id": "c", "label": {"zh-TW": "其他選項", "en": "Other"}},
                        ],
                        "correct_option_id": "b",
                        "explanation": {"zh-TW": "B 是對的！", "en": "B is right!"},
                    }
                ],
            },
        }
        epub = build_epub3_bytes(synthetic_book, lang="zh-TW", age_band="3-6", static_dir=PROJECT_ROOT)
        with zipfile.ZipFile(io.BytesIO(epub), "r") as zf:
            qxml = zf.read("OEBPS/quiz.xhtml").decode("utf-8")
            self.assertIn("<li>錯誤選項</li>", qxml)
            self.assertIn("<li>正確選項B</li>", qxml)
            self.assertIn("正確答案：</strong>正確選項B", qxml)

    def test_builtin_html5_flipbook_offline_zip(self) -> None:
        book = load_book_for_export("cheungchau", static_dir=PROJECT_ROOT)
        assert book is not None
        flip_bytes = build_html5_flipbook_zip_bytes(
            book, default_lang="zh-TW", default_age_band="3-6", static_dir=PROJECT_ROOT
        )
        with zipfile.ZipFile(io.BytesIO(flip_bytes), "r") as zf:
            names = zf.namelist()
            self.assertIn("index.html", names)
            self.assertIn("README.txt", names)
            self.assertIn("assets/images/zh-TW/page_01.png", names)
            self.assertIn("assets/images/en/page_01.png", names)
            self.assertTrue(any(n.startswith("assets/audio/") and n.endswith("/page_01.mp3") for n in names))
            html = zf.read("index.html").decode("utf-8")
            self.assertIn("CITYTALES_FLIPBOOK_DATA", html)
            self.assertIn("opt.target_branch_id", html)
            self.assertIn("o.label", html)
            self.assertIn("q.correct_option_id", html)
            self.assertNotIn('<script src="https://', html)
            self.assertNotIn('<link rel="stylesheet" href="https://', html)
            self.assertIn('"3-6"', html)
            self.assertIn('"7-10"', html)

    def test_bundle_and_custom_story_export(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "custom_stories"
            res = run_story_pipeline(
                theme="天星小輪",
                age_band="both",
                languages=["zh-TW", "zh-CN", "en", "pt"],
                species="bauhinia",
                mode="mock",
                transport="direct",
                output_root=root,
            )
            slug = res["story"]["id"]
            book = load_book_for_export(slug, static_dir=PROJECT_ROOT, custom_stories_dir=root)
            self.assertIsNotNone(book)
            assert book is not None

            data, ctype, fname = build_export_package(
                book,
                fmt="bundle",
                lang="zh-TW",
                age_band="7-10",
                static_dir=PROJECT_ROOT,
                custom_stories_dir=root,
            )
            self.assertEqual(ctype, "application/zip")
            self.assertTrue(fname.endswith("_epub3_html5_bundle.zip"))
            with zipfile.ZipFile(io.BytesIO(data), "r") as zf:
                names = zf.namelist()
                epubs = sorted(n for n in names if n.endswith(".epub"))
                self.assertEqual(len(epubs), 2, f"Expected both 3-6 and 7-10 EPUBs, got: {epubs}")
                self.assertTrue(any(n.endswith("_3-6.epub") for n in epubs))
                self.assertTrue(any(n.endswith("_7-10.epub") for n in epubs))
                for ename in epubs:
                    band = "7-10" if ename.endswith("_7-10.epub") else "3-6"
                    has_fact = any(
                        isinstance(p.get("cultural_fact"), dict) and p["cultural_fact"].get("text", {}).get("zh-TW")
                        for p in (book.get("variants", {}).get(band, {}).get("pages") or [])
                    )
                    self._assert_valid_epub3(zf.read(ename), expect_fact=has_fact)
                self.assertIn("html5_flipbook/index.html", names)
                self.assertIn("README.txt", names)
                self.assertIn("compliance_report.json", names)
                comp = json.loads(zf.read("compliance_report.json").decode("utf-8"))
                self.assertTrue(comp["overall_passed"], msg=json.dumps(comp, ensure_ascii=False))
                self.assertIn("stage_1_post_story", comp["stages"])
                self.assertIn("stage_2_pre_illustration", comp["stages"])
                self.assertIn("stage_3_pre_export", comp["stages"])

    def test_invalid_story_id_rejected(self) -> None:
        with self.assertRaises(ValueError):
            load_book_for_export("../secret", static_dir=PROJECT_ROOT)

    def test_compliance_flags_missing_branch_b(self) -> None:
        from orchestrator.exporter import run_stage3_export_compliance

        book = load_book_for_export("cheungchau", static_dir=PROJECT_ROOT)
        assert book is not None
        ok_rep = run_stage3_export_compliance(book, lang="zh-TW", age_band="3-6", static_dir=PROJECT_ROOT)
        self.assertTrue(ok_rep["stages"]["stage_3_pre_export"]["checks"]["branch_integrity_valid"])

        broken = json.loads(json.dumps(book, ensure_ascii=False))
        for p in broken["variants"]["3-6"]["pages"]:
            if p.get("branch_id") == "B":
                p["branch_id"] = "A"
        bad_rep = run_stage3_export_compliance(broken, lang="zh-TW", age_band="3-6", static_dir=PROJECT_ROOT)
        self.assertFalse(bad_rep["stages"]["stage_3_pre_export"]["checks"]["branch_integrity_valid"])
        self.assertFalse(bad_rep["overall_passed"])


class ExporterHTTPTests(unittest.TestCase):
    def test_http_export_endpoints(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            custom_dir = Path(tmp) / "custom_stories"
            server = CityTalesOrchestratorServer(
                ("127.0.0.1", 0),
                static_dir=PROJECT_ROOT,
                custom_stories_dir=custom_dir,
                default_transport="direct",
            )
            port = server.server_port
            th = threading.Thread(target=server.serve_forever, daemon=True)
            th.start()
            base = f"http://127.0.0.1:{port}"
            try:
                # Combined bundle
                with urllib.request.urlopen(
                    f"{base}/api/stories/cheungchau/export?format=bundle&lang=zh-TW&age_band=3-6",
                    timeout=30,
                ) as r:
                    self.assertEqual(r.status, 200)
                    self.assertEqual(r.headers.get("Content-Type"), "application/zip")
                    self.assertIn("attachment; filename=", r.headers.get("Content-Disposition") or "")
                    body = r.read()
                    with zipfile.ZipFile(io.BytesIO(body), "r") as zf:
                        znames = zf.namelist()
                        epubs = sorted(n for n in znames if n.endswith(".epub"))
                        self.assertEqual(len(epubs), 2, f"Expected 3-6 + 7-10 EPUBs in bundle, got: {epubs}")
                        self.assertTrue(any(n.endswith("_3-6.epub") for n in epubs))
                        self.assertTrue(any(n.endswith("_7-10.epub") for n in epubs))
                        self.assertIn("html5_flipbook/index.html", znames)

                # EPUB only
                with urllib.request.urlopen(
                    f"{base}/api/stories/cheungchau/export?format=epub&lang=en&age_band=7-10",
                    timeout=30,
                ) as r:
                    self.assertEqual(r.status, 200)
                    self.assertEqual(r.headers.get("Content-Type"), "application/epub+zip")
                    raw = r.read()
                    with zipfile.ZipFile(io.BytesIO(raw), "r") as zf:
                        self.assertEqual(zf.infolist()[0].filename, "mimetype")

                # HTML5 only
                with urllib.request.urlopen(
                    f"{base}/api/stories/cheungchau/export?format=html5",
                    timeout=30,
                ) as r:
                    self.assertEqual(r.status, 200)
                    self.assertEqual(r.headers.get("Content-Type"), "application/zip")
                    with zipfile.ZipFile(io.BytesIO(r.read()), "r") as zfh:
                        self.assertIn("compliance_report.json", zfh.namelist())

                # 3-Stage Compliance endpoint
                with urllib.request.urlopen(
                    f"{base}/api/stories/cheungchau/compliance?lang=zh-TW&age_band=7-10",
                    timeout=15,
                ) as r:
                    self.assertEqual(r.status, 200)
                    cp = json.loads(r.read().decode("utf-8"))
                    self.assertTrue(cp["ok"])
                    self.assertTrue(cp["compliance"]["overall_passed"], msg=json.dumps(cp, ensure_ascii=False))
                    self.assertTrue(cp["compliance"]["stages"]["stage_1_post_story"]["passed"])
                    self.assertTrue(cp["compliance"]["stages"]["stage_2_pre_illustration"]["passed"])
                    self.assertTrue(cp["compliance"]["stages"]["stage_3_pre_export"]["passed"])

                # Compliance missing story -> 404
                with self.assertRaises(urllib.error.HTTPError) as ctx_c:
                    urllib.request.urlopen(f"{base}/api/stories/does_not_exist/compliance", timeout=5)
                self.assertEqual(ctx_c.exception.code, 404)

                # Invalid format -> 400
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(f"{base}/api/stories/cheungchau/export?format=pdf", timeout=5)
                self.assertEqual(ctx.exception.code, 400)

                # Missing story -> 404
                with self.assertRaises(urllib.error.HTTPError) as ctx2:
                    urllib.request.urlopen(f"{base}/api/stories/does_not_exist/export?format=bundle", timeout=5)
                self.assertEqual(ctx2.exception.code, 404)

                # Path traversal -> 404
                with self.assertRaises(urllib.error.HTTPError) as ctx3:
                    urllib.request.urlopen(f"{base}/api/stories/..%2F.env/export?format=bundle", timeout=5)
                self.assertEqual(ctx3.exception.code, 404)
            finally:
                server.shutdown()
                server.server_close()


if __name__ == "__main__":
    unittest.main()
