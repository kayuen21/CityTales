"""Unit & JSON-RPC 2.0 stdio integration tests for mcp_export."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from mcp_export.server import (
    SERVER_NAME,
    tool_export_bundle,
    tool_export_epub3,
    tool_export_html5_flipbook,
    tool_validate_export_compliance,
)
from orchestrator.pipeline import PROJECT_ROOT, _call_mcp_tool


class McpExportTests(unittest.TestCase):
    def test_validate_export_compliance_direct(self) -> None:
        res = tool_validate_export_compliance(
            story_id="cheungchau",
            lang="zh-TW",
            age_band="3-6",
            check_epub_xml=True,
        )
        self.assertTrue(res["ok"])
        self.assertTrue(res["overall_passed"], json.dumps(res, ensure_ascii=False))
        self.assertTrue(res["stages"]["stage_1_post_story"]["passed"])
        self.assertTrue(res["stages"]["stage_2_pre_illustration"]["passed"])
        s3 = res["stages"]["stage_3_pre_export"]
        self.assertTrue(s3["passed"])
        self.assertTrue(s3["checks"]["epub_xml_valid"])
        self.assertGreaterEqual(s3["stats"]["epubs_xml_checked"], 2)

    def test_export_epub3_direct(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            res = tool_export_epub3(
                story_id="cheungchau",
                lang="zh-TW",
                age_band="7-10",
                output_dir=tmp,
            )
            self.assertTrue(res["ok"])
            self.assertEqual(res["format"], "epub")
            self.assertEqual(res["content_type"], "application/epub+zip")
            self.assertGreater(res["size_bytes"], 1000)
            self.assertTrue(res["compliance"]["overall_passed"])

            out = Path(res["output_path"])
            self.assertTrue(out.exists())
            with zipfile.ZipFile(out, "r") as zf:
                infos = zf.infolist()
                self.assertEqual(infos[0].filename, "mimetype")
                self.assertEqual(infos[0].compress_type, zipfile.ZIP_STORED)
                self.assertEqual(zf.read("mimetype"), b"application/epub+zip")

    def test_export_html5_flipbook_direct(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            res = tool_export_html5_flipbook(
                story_id="taio",
                lang="en",
                age_band="3-6",
                output_dir=tmp,
            )
            self.assertTrue(res["ok"])
            self.assertEqual(res["format"], "html5")
            self.assertEqual(res["content_type"], "application/zip")
            self.assertTrue(res["compliance"]["overall_passed"])

            out = Path(res["output_path"])
            self.assertTrue(out.exists())
            with zipfile.ZipFile(out, "r") as zf:
                names = set(zf.namelist())
                self.assertIn("index.html", names)
                self.assertIn("compliance_report.json", names)
                self.assertTrue(any(n.startswith("assets/") for n in names))

    def test_export_bundle_direct(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            res = tool_export_bundle(
                story_id="tram",
                lang="zh-TW",
                age_band="3-6",
                output_dir=tmp,
            )
            self.assertTrue(res["ok"])
            self.assertEqual(res["format"], "bundle")
            self.assertEqual(len(res["included_epubs"]), 2)
            self.assertTrue(any("3-6.epub" in n for n in res["included_epubs"]))
            self.assertTrue(any("7-10.epub" in n for n in res["included_epubs"]))
            self.assertTrue(res["compliance"]["overall_passed"])

            out = Path(res["output_path"])
            self.assertTrue(out.exists())
            with zipfile.ZipFile(out, "r") as zf:
                names = set(zf.namelist())
                self.assertIn("html5_flipbook/index.html", names)
                self.assertIn("compliance_report.json", names)
                self.assertIn("README.txt", names)

    def test_stdio_jsonrpc_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ)
            env["PYTHONUTF8"] = "1"
            env["PYTHONIOENCODING"] = "utf-8"

            messages = [
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {},
                        "clientInfo": {"name": "test-client", "version": "1.0.0"},
                    },
                },
                {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {
                        "name": "validate_export_compliance",
                        "arguments": {
                            "story_id": "cheungchau",
                            "lang": "zh-TW",
                            "age_band": "3-6",
                            "check_epub_xml": True,
                        },
                    },
                },
                {
                    "jsonrpc": "2.0",
                    "id": 4,
                    "method": "tools/call",
                    "params": {
                        "name": "export_epub3",
                        "arguments": {
                            "story_id": "cheungchau",
                            "lang": "zh-TW",
                            "age_band": "3-6",
                            "output_dir": tmp,
                        },
                    },
                },
            ]
            payload = "\n".join(json.dumps(m, ensure_ascii=False) for m in messages) + "\n"
            proc = subprocess.run(
                [sys.executable, str(PROJECT_ROOT / "mcp_export" / "server.py"), "--force-fallback"],
                input=payload,
                text=True,
                encoding="utf-8",
                errors="replace",
                capture_output=True,
                cwd=tmp,  # verify standalone launch outside PROJECT_ROOT
                env=env,
                timeout=120,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            responses = {}
            for line in proc.stdout.splitlines():
                raw = line.strip()
                if not raw:
                    continue
                obj = json.loads(raw)
                if "id" in obj:
                    responses[obj["id"]] = obj

            self.assertEqual(responses[1]["result"]["serverInfo"]["name"], SERVER_NAME)
            tool_names = {t["name"] for t in responses[2]["result"]["tools"]}
            self.assertEqual(
                tool_names,
                {
                    "validate_export_compliance",
                    "export_epub3",
                    "export_html5_flipbook",
                    "export_bundle",
                },
            )

            self.assertFalse(responses[3]["result"]["isError"])
            comp = responses[3]["result"]["structuredContent"]
            self.assertTrue(comp["ok"])
            self.assertTrue(comp["overall_passed"])

            self.assertFalse(responses[4]["result"]["isError"])
            exp = responses[4]["result"]["structuredContent"]
            self.assertTrue(exp["ok"])
            self.assertTrue(Path(exp["output_path"]).exists())

    def test_orchestrator_call_mcp_tool_stdio_export(self) -> None:
        res = _call_mcp_tool(
            "mcp_export",
            "validate_export_compliance",
            {
                "story_id": "opera",
                "lang": "zh-TW",
                "age_band": "3-6",
                "check_epub_xml": False,
            },
            transport="stdio",
        )
        self.assertTrue(res["ok"])
        self.assertTrue(res["overall_passed"])
        self.assertTrue(res["stages"]["stage_3_pre_export"]["passed"])


if __name__ == "__main__":
    unittest.main()
