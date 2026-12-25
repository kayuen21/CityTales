"""Unit & HTTP integration tests for the CityTales A2A Protocol Layer."""

from __future__ import annotations

import json
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, Tuple

from orchestrator.pipeline import PROJECT_ROOT
from orchestrator.server import CityTalesOrchestratorServer


class A2AProtocolTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.custom_dir = Path(self._tmp.name) / "custom_stories"
        self.custom_dir.mkdir(parents=True, exist_ok=True)
        self.server = CityTalesOrchestratorServer(
            ("127.0.0.1", 0),
            static_dir=PROJECT_ROOT,
            custom_stories_dir=self.custom_dir,
            default_transport="direct",
        )
        self.port = self.server.server_port
        self.base = f"http://127.0.0.1:{self.port}"
        self._thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self._thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self._tmp.cleanup()

    def _get(self, path: str) -> Tuple[int, Dict[str, Any]]:
        req = urllib.request.Request(f"{self.base}{path}", method="GET")
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8")
            try:
                return exc.code, json.loads(body)
            except Exception:
                return exc.code, {"raw": body}

    def _post_raw(self, path: str, raw: bytes) -> Tuple[int, Dict[str, Any]]:
        req = urllib.request.Request(
            f"{self.base}{path}",
            data=raw,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8")
            return exc.code, json.loads(body)

    def _rpc(self, method: str, params: Dict[str, Any] | None = None, req_id: Any = 1) -> Dict[str, Any]:
        payload: Dict[str, Any] = {"jsonrpc": "2.0", "id": req_id, "method": method}
        if params is not None:
            payload["params"] = params
        code, data = self._post_raw("/a2a", json.dumps(payload, ensure_ascii=False).encode("utf-8"))
        self.assertEqual(code, 200)
        return data

    def _extract_artifact_data(self, task: Dict[str, Any]) -> Dict[str, Any]:
        artifacts = task.get("artifacts") or []
        self.assertGreaterEqual(len(artifacts), 1, f"Expected artifact in task: {task}")
        for part in artifacts[0].get("parts") or []:
            if part.get("kind") == "data":
                return part["data"]
        self.fail(f"No data part found in artifact: {artifacts[0]}")

    def test_agent_card_discovery_and_dotfile_security(self) -> None:
        for path in ("/.well-known/agent.json", "/.well-known/agent-card.json"):
            code, card = self._get(path)
            self.assertEqual(code, 200)
            self.assertEqual(card["protocolVersion"], "0.3.0")
            self.assertTrue(card["url"].endswith("/a2a"))
            skill_ids = {s["id"] for s in card["skills"]}
            self.assertEqual(
                skill_ids,
                {
                    "create_storybook",
                    "list_storybooks",
                    "validate_compliance",
                    "export_storybook",
                    "revise_story_page",
                },
            )
            self.assertEqual(len(card["metadata"]["mcp_servers"]), 5)
            self.assertIn("citytales-export", card["metadata"]["mcp_servers"])
            self.assertNotIn("sk-", json.dumps(card))

        # HEAD also returns 200 for Agent Card
        head_req = urllib.request.Request(f"{self.base}/.well-known/agent.json", method="HEAD")
        with urllib.request.urlopen(head_req, timeout=10) as resp:
            self.assertEqual(resp.status, 200)

        # Health endpoint advertises A2A metadata
        code, health = self._get("/api/health")
        self.assertEqual(code, 200)
        self.assertTrue(health["a2a"]["enabled"])
        self.assertEqual(health["a2a"]["agent_card"], "/.well-known/agent.json")
        self.assertEqual(health["a2a"]["rpc_endpoint"], "/a2a")

        # Dotfiles and unknown /.well-known/* paths remain strictly 404
        for blocked in ("/.env", "/.gitignore", "/.well-known/secret"):
            code, _ = self._get(blocked)
            self.assertEqual(code, 404, f"Expected 404 for {blocked}, got {code}")

    def test_a2a_list_storybooks_structured_and_text(self) -> None:
        resp = self._rpc(
            "message/send",
            {"message": {"role": "user", "parts": [{"kind": "data", "data": {"skill": "list_storybooks"}}]}},
        )
        self.assertNotIn("error", resp)
        task = resp["result"]
        self.assertEqual(task["status"]["state"], "completed")
        data = self._extract_artifact_data(task)
        ids = {s["id"] for s in data["stories"]}
        self.assertTrue({"cheungchau", "taio", "opera", "tram"}.issubset(ids))

        # Natural-language text routing
        resp_txt = self._rpc(
            "message/send",
            {"message": {"role": "user", "parts": [{"kind": "text", "text": "list all stories"}]}},
            req_id=2,
        )
        self.assertNotIn("error", resp_txt)
        task_txt = resp_txt["result"]
        self.assertEqual(task_txt["status"]["state"], "completed")
        self.assertGreaterEqual(self._extract_artifact_data(task_txt)["count"], 4)

    def test_a2a_validate_compliance(self) -> None:
        resp = self._rpc(
            "message/send",
            {
                "message": {
                    "role": "user",
                    "parts": [
                        {
                            "kind": "data",
                            "data": {
                                "skill": "validate_compliance",
                                "story_id": "cheungchau",
                                "lang": "zh-TW",
                                "age_band": "3-6",
                                "check_epub_xml": False,
                            },
                        }
                    ],
                }
            },
        )
        self.assertNotIn("error", resp)
        task = resp["result"]
        self.assertEqual(task["status"]["state"], "completed")
        data = self._extract_artifact_data(task)
        self.assertTrue(data["ok"])
        self.assertTrue(data["overall_passed"])

    def test_a2a_export_storybook(self) -> None:
        out_dir = Path(self._tmp.name) / "exports"
        resp = self._rpc(
            "message/send",
            {
                "message": {
                    "role": "user",
                    "parts": [
                        {
                            "kind": "data",
                            "data": {
                                "skill": "export_storybook",
                                "story_id": "cheungchau",
                                "format": "epub",
                                "lang": "zh-TW",
                                "age_band": "7-10",
                                "output_dir": str(out_dir),
                            },
                        }
                    ],
                }
            },
        )
        self.assertNotIn("error", resp)
        task = resp["result"]
        self.assertEqual(task["status"]["state"], "completed")
        data = self._extract_artifact_data(task)
        self.assertTrue(data["ok"])
        self.assertTrue(Path(data["output_path"]).exists())
        self.assertIn("/api/stories/cheungchau/export?format=epub", data["download_url"])
        self.assertTrue(data["compliance"]["overall_passed"])

    def test_a2a_revise_story_page(self) -> None:
        resp = self._rpc(
            "message/send",
            {
                "message": {
                    "role": "user",
                    "parts": [
                        {
                            "kind": "data",
                            "data": {
                                "skill": "revise_story_page",
                                "story_id": "cheungchau",
                                "page_no": 1,
                                "instruction": "語氣更溫暖",
                                "provider": "mock",
                            },
                        }
                    ],
                }
            },
        )
        self.assertNotIn("error", resp)
        task = resp["result"]
        self.assertEqual(task["status"]["state"], "completed")
        data = self._extract_artifact_data(task)
        self.assertEqual(data["page_no"], 1)
        self.assertIsNotNone(data["revised_page"])

    def test_a2a_create_storybook_async_and_tasks_get(self) -> None:
        resp = self._rpc(
            "tasks/send",
            {
                "message": {
                    "role": "user",
                    "parts": [
                        {
                            "kind": "data",
                            "data": {
                                "skill": "create_storybook",
                                "theme": "大坑舞火龍",
                                "age_band": "both",
                                "mode": "mock",
                            },
                        }
                    ],
                },
                "configuration": {"blocking": False},
            },
        )
        self.assertNotIn("error", resp)
        task = resp["result"]
        task_id = task["id"]
        self.assertIn(task["status"]["state"], ("submitted", "working", "completed"))

        deadline = time.time() + 30
        cur = task
        while cur["status"]["state"] not in ("completed", "failed") and time.time() < deadline:
            time.sleep(0.15)
            polled = self._rpc("tasks/get", {"id": task_id}, req_id=9)
            self.assertNotIn("error", polled)
            cur = polled["result"]

        self.assertEqual(cur["status"]["state"], "completed", f"Task failed: {cur}")
        data = self._extract_artifact_data(cur)
        self.assertIn("export_urls", data)
        self.assertTrue(data["export_urls"]["bundle"].endswith("format=bundle"))
        self.assertTrue(data["compliance"]["overall_passed"])

    def test_a2a_jsonrpc_errors_and_cancel(self) -> None:
        # Parse error (-32700)
        code, bad_json = self._post_raw("/a2a", b"{not-json")
        self.assertEqual(code, 200)
        self.assertEqual(bad_json["error"]["code"], -32700)

        # Method not found (-32601)
        unknown = self._rpc("does/not/exist")
        self.assertEqual(unknown["error"]["code"], -32601)

        # Task not found (-32001)
        missing = self._rpc("tasks/get", {"id": "nonexistent-task"})
        self.assertEqual(missing["error"]["code"], -32001)

        # agent/card RPC works
        card_rpc = self._rpc("agent/card")
        self.assertNotIn("error", card_rpc)
        self.assertEqual(card_rpc["result"]["protocolVersion"], "0.3.0")

        # Cancel completed task (-32002)
        sent = self._rpc(
            "message/send",
            {"message": {"role": "user", "parts": [{"kind": "data", "data": {"skill": "list_storybooks"}}]}},
        )
        tid = sent["result"]["id"]
        cancel = self._rpc("tasks/cancel", {"id": tid})
        self.assertEqual(cancel["error"]["code"], -32002)


if __name__ == "__main__":
    unittest.main()
