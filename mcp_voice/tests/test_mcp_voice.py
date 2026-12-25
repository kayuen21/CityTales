"""Unit & MCP stdio integration tests for CityTales MCP: voice."""

from __future__ import annotations

import base64
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mcp_story.providers import MockStoryProvider, StoryRequest
from mcp_voice.pronunciation import apply_pronunciation_lexicon, audit_pronunciation_risks
from mcp_voice.providers import (
    MockVoiceProvider,
    OpenRouterVoiceProvider,
    VoiceRequest,
)
from mcp_voice.voices import list_voice_presets, resolve_voice_preset


class TestVoicePresets(unittest.TestCase):
    def test_resolve_presets_all_languages_and_speakers(self) -> None:
        all_p = list_voice_presets()
        self.assertEqual(set(all_p.keys()), {"zh-TW", "zh-CN", "yue", "en", "pt"})
        for lang in ("zh-TW", "zh-CN", "yue", "en", "pt"):
            narrator = resolve_voice_preset(lang=lang, speaker="narrator", age_band="3-6")
            narrator_710 = resolve_voice_preset(lang=lang, speaker="narrator", age_band="7-10")
            self.assertEqual(narrator_710["voice"], narrator["voice"])
            self.assertEqual(narrator_710["speed"], 0.92)
            self.assertEqual(narrator_710["instructions"], narrator["instructions"])
            for spk in ("narrator", "char_mom", "char_ben"):
                p = resolve_voice_preset(lang=lang, speaker=spk, age_band="3-6")
                self.assertTrue(p["voice"])
                self.assertEqual(p["speed"], 0.92)
                self.assertTrue(p["instructions"])
                self.assertEqual(p["voice"], narrator["voice"])
                self.assertEqual(p["instructions"], narrator["instructions"])

        # Clamp speed into [0.5, 2.0]
        self.assertEqual(resolve_voice_preset("en", "char_ben", speed_override=5.0)["speed"], 2.0)
        self.assertEqual(resolve_voice_preset("en", "char_ben", speed_override=0.1)["speed"], 0.5)
        # Cantonese aliases map to yue with official CosyVoice/Qwen dialect trigger & NO negative priming
        yue_hk = resolve_voice_preset("zh-HK", "narrator")
        self.assertEqual(yue_hk["lang"], "yue")
        self.assertIn("请用广东话表达。", yue_hk["instructions"])
        self.assertNotIn("麻麻", yue_hk["instructions"])
        self.assertEqual(resolve_voice_preset("cantonese", "char_ben")["lang"], "yue")

    def test_pronunciation_lexicon_fixes_rare_chars(self) -> None:
        yue_txt, yue_fixes = apply_pronunciation_lexicon("今日係太平清醮呀！", "zh-HK")
        self.assertEqual(yue_txt, "今日係太平清照呀！")
        self.assertEqual(yue_fixes[0]["from"], "太平清醮")

        tw_txt, _ = apply_pronunciation_lexicon("今天是太平清醮！", "zh-TW")
        self.assertEqual(tw_txt, "今天是太平清叫！")

        cn_txt, _ = apply_pronunciation_lexicon("今天是太平清醮！", "zh-CN")
        self.assertEqual(cn_txt, "今天是太平清叫！")

        en_txt, en_fixes = apply_pronunciation_lexicon("Cheung Chau Bun Festival", "en")
        self.assertEqual(en_txt, "Cheung Chau Bun Festival")
        self.assertEqual(en_fixes, [])

        # Cantonese quote-boundary stripping & 包媽媽 / 媽媽 maa4 maa1 respelling (zh-TW/zh-CN untouched)
        raw_quote = "包媽媽說：「這就是澳門特別的地方呀！」"
        yue_quote, yue_qfixes = apply_pronunciation_lexicon(raw_quote, "yue")
        self.assertEqual(yue_quote, "包麻媽說，這就是澳門特別的地方呀！")
        self.assertTrue(any(f["source"] == "yue_quote_norm" for f in yue_qfixes))
        tw_quote, _ = apply_pronunciation_lexicon(raw_quote, "zh-TW")
        self.assertEqual(tw_quote, raw_quote)

        # Cantonese 繪本 -> 潰本 (kui2 bun2), zh-CN/en unchanged
        hui_yue, hui_fixes = apply_pronunciation_lexicon("就像讀不完的魔法繪本！", "yue")
        self.assertEqual(hui_yue, "就像讀不完的魔法潰本！")
        self.assertEqual(hui_fixes[0]["from"], "繪本")
        hui_cn, _ = apply_pronunciation_lexicon("就像读不完的魔法绘本！", "zh-CN")
        self.assertEqual(hui_cn, "就像读不完的魔法绘本！")

        # Cantonese 駛來 -> 洗來 (sai2 loi4, NOT si2)
        sai_yue, sai_fixes = apply_pronunciation_lexicon("一輛綠色電車慢慢駛來了。", "yue")
        self.assertEqual(sai_yue, "一輛綠色電車慢慢洗來了。")
        self.assertEqual(sai_fixes[0]["from"], "駛來")

        # Cantonese 胖 -> 伴 (bun6) for 白白胖胖/肥胖, 盤 (pun4) for 心廣體胖
        bun_yue, _ = apply_pronunciation_lexicon("上面排滿白白胖胖的包子。", "yue")
        self.assertEqual(bun_yue, "上面排滿白白伴伴的包子。")
        pun_yue, _ = apply_pronunciation_lexicon("心廣體胖。", "yue")
        self.assertEqual(pun_yue, "心廣體盤。")

        # Cantonese 甩 -> 揮 in literary water-sleeve phrases (avoids misread)
        sui_yue, _ = apply_pronunciation_lexicon("演員甩著長長的水袖。", "yue")
        self.assertEqual(sui_yue, "演員揮著長長的水袖。")
        hand_yue, _ = apply_pronunciation_lexicon("小包學著甩了甩手。", "yue")
        self.assertEqual(hand_yue, "小包學著揮了揮手。")

        # Custom override takes precedence over built-in lexicon
        custom_txt, custom_fixes = apply_pronunciation_lexicon("太平清醮", "yue", custom_overrides={"太平清醮": "太平清朝"})
        self.assertEqual(custom_txt, "太平清朝")
        self.assertEqual(custom_fixes[0]["source"], "custom")

        # Extended HK/Macau/GBA heritage terms (Cantonese & Mandarin)
        yue_multi, _ = apply_pronunciation_lexicon(
            "由東涌去大嶼山睇蜑家舢舨，再經深水埗大埔鰂魚涌鴨脷洲筲箕灣食茶粿糯米糍，睇盂蘭勝會同貔貅。",
            "yue",
        )
        for expected in ("東沖", "大余山", "蛋家", "舢板", "深水寶", "大布", "則魚沖", "鴨利洲", "梢基灣", "茶果", "糯米慈", "余蘭勝會", "皮休"):
            self.assertIn(expected, yue_multi)

        tw_multi, _ = apply_pronunciation_lexicon(
            "從紅磡到東涌、深水埗與澳門氹仔，吃缽仔糕和廿四味，看盂蘭勝會與楹聯。",
            "zh-TW",
        )
        for expected in ("紅看", "東沖", "深水步", "蕩仔", "波仔糕", "念四味", "余蘭勝會", "盈聯"):
            self.assertIn(expected, tw_multi)

        # Risk auditor flags unmapped watchlist / CJK-Ext-A chars and clears after override
        risk_rep = audit_pronunciation_risks("去紅磡食糉㐀", "yue")
        self.assertFalse(risk_rep["clean"])
        flagged = {r["char"] for r in risk_rep["remaining_risks"]}
        self.assertTrue({"磡", "糉", "㐀"}.issubset(flagged))

        cleared_rep = audit_pronunciation_risks(
            "去紅磡食糉㐀",
            "yue",
            custom_overrides={"紅磡": "紅坎", "糉": "眾", "㐀": "丘"},
        )
        self.assertTrue(cleared_rep["clean"])


class TestOpenRouterVoiceOffline(unittest.TestCase):
    def test_missing_api_key_raises_helpful_error(self) -> None:
        p = OpenRouterVoiceProvider(api_key="")
        with self.assertRaises(RuntimeError) as ctx:
            p.synthesize(VoiceRequest(text="早安！"))
        self.assertIn("OPENROUTER_API_KEY", str(ctx.exception))

    def test_payload_and_binary_json_extractors(self) -> None:
        p = OpenRouterVoiceProvider(api_key="sk-or-test")
        req = VoiceRequest(
            text="早安！小包來到長洲！",
            lang="zh-TW",
            speaker="char_ben",
            speed=0.95,
            model="qwen/qwen-audio-3.1-tts-flash",
        )
        payload = p.build_payload(req)
        self.assertEqual(payload["model"], "qwen/qwen-audio-3.1-tts-flash")
        self.assertEqual(payload["voice"], "longanhuan_v3.1")
        self.assertEqual(payload["response_format"], "mp3")
        self.assertEqual(payload["speed"], 0.95)
        self.assertIn("instructions", payload)

        # Binary MP3 extraction
        fake_mp3 = b"ID3" + b"\x00" * 64
        resp_bin = SimpleNamespace(content=fake_mp3, headers={"content-type": "audio/mpeg"})
        self.assertEqual(p.extract_audio_bytes(resp_bin), fake_mp3)

        # JSON base64 fallback extraction
        b64 = base64.b64encode(fake_mp3).decode("ascii")
        resp_json = SimpleNamespace(
            content=b'{"data":[]}',
            headers={"content-type": "application/json"},
            json=lambda: {"data": [{"b64_json": b64}]},
        )
        self.assertEqual(p.extract_audio_bytes(resp_json), fake_mp3)

        # Pronunciation lexicon rewrites TTS input only (original req.text stays authentic)
        yue_req = VoiceRequest(text="今日係太平清醮！", lang="yue", speaker="narrator")
        yue_payload = p.build_payload(yue_req)
        self.assertEqual(yue_payload["input"], "今日係太平清照！")
        self.assertEqual(yue_req.text, "今日係太平清醮！")

    def test_in_flight_402_retries_but_real_402_fails_immediately(self) -> None:
        from unittest.mock import patch

        fake_mp3 = b"ID3" + b"\x00" * 64
        responses_inflight = [
            SimpleNamespace(status_code=402, text='{"error":{"metadata":{"reason":"in_flight_budget_exhausted"}}}', content=b"", headers={}),
            SimpleNamespace(status_code=200, text="", content=fake_mp3, headers={"content-type": "audio/mpeg"}),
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
                r = responses_inflight[idx["i"]]
                idx["i"] += 1
                return r

        p = OpenRouterVoiceProvider(api_key="sk-or-test", max_retries=3)
        with patch("httpx.Client", FakeClient), patch("mcp_voice.providers.openrouter_provider.time.sleep"):
            audio_bytes, meta = p.synthesize(VoiceRequest(text="你好！", lang="en"))
        self.assertEqual(audio_bytes, fake_mp3)
        self.assertEqual(meta["attempts"], 2)

        # Genuine out-of-credits 402 fails immediately (1 call only)
        calls = {"n": 0}

        class ZeroBalanceClient(FakeClient):
            def post(self, *a, **kw):
                calls["n"] += 1
                return SimpleNamespace(status_code=402, text='{"error":{"message":"Insufficient credits"}}', content=b"", headers={})

        with patch("httpx.Client", ZeroBalanceClient), patch("mcp_voice.providers.openrouter_provider.time.sleep"):
            with self.assertRaises(RuntimeError) as ctx:
                p.synthesize(VoiceRequest(text="Hello", lang="en"))
        self.assertIn("402", str(ctx.exception))
        self.assertEqual(calls["n"], 1)


class TestMockAndStdioServer(unittest.TestCase):
    def test_mock_provider_generates_mp3_bytes(self) -> None:
        audio_bytes, meta = MockVoiceProvider().synthesize(VoiceRequest(text="Hello Cheung Chau!", lang="en"))
        self.assertGreater(len(audio_bytes), 500)
        self.assertEqual(meta["provider"], "mock")
        self.assertEqual(meta["response_format"], "mp3")

    def test_stdio_jsonrpc_roundtrip(self) -> None:
        story = MockStoryProvider().generate_story(
            StoryRequest(theme="長洲太平清醮", target_languages=["zh-TW", "en"], age_band="3-6")
        )
        server_path = ROOT / "mcp_voice" / "server.py"

        with tempfile.TemporaryDirectory() as tmp:
            clip_path = str(Path(tmp) / "clip.mp3")
            batch_dir = str(Path(tmp) / "book_audio")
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
                    "params": {"name": "list_voice_presets", "arguments": {"lang": "zh-TW"}},
                },
                {
                    "jsonrpc": "2.0",
                    "id": 4,
                    "method": "tools/call",
                    "params": {
                        "name": "synthesize_speech",
                        "arguments": {
                            "text": "咚咚鼓聲，歡迎來到長洲！",
                            "output_path": clip_path,
                            "lang": "zh-TW",
                            "speaker": "narrator",
                            "provider": "mock",
                        },
                    },
                },
                {
                    "jsonrpc": "2.0",
                    "id": 5,
                    "method": "tools/call",
                    "params": {
                        "name": "synthesize_story_narration",
                        "arguments": {
                            "story_json": story,
                            "output_dir": batch_dir,
                            "languages": ["zh-TW", "en"],
                            "pages_subset": [1, 3],
                            "provider": "mock",
                        },
                    },
                },
                {
                    "jsonrpc": "2.0",
                    "id": 6,
                    "method": "tools/call",
                    "params": {
                        "name": "check_pronunciation",
                        "arguments": {"text": "今日係長洲太平清醮，仲有蜑家舢舨！", "lang": "yue"},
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
            self.assertEqual(len(lines), 6, msg=f"stdout: {proc.stdout}\nstderr: {proc.stderr}")
            self.assertEqual(json.loads(lines[0])["result"]["serverInfo"]["name"], "citytales-voice")
            tool_names = [t["name"] for t in json.loads(lines[1])["result"]["tools"]]
            self.assertEqual(
                tool_names,
                ["synthesize_speech", "synthesize_story_narration", "list_voice_presets", "check_pronunciation"],
            )
            self.assertIn("zh-TW", json.loads(lines[2])["result"]["structuredContent"]["presets"])
            self.assertTrue(Path(clip_path).exists())
            manifest = json.loads(lines[4])["result"]["structuredContent"]
            self.assertEqual(manifest["pages_synthesized"], 2)
            self.assertTrue((Path(batch_dir) / "zh-TW" / "page_01.mp3").exists())
            self.assertTrue((Path(batch_dir) / "en" / "page_03.mp3").exists())
            self.assertTrue((Path(batch_dir) / "manifest.json").exists())
            audit_res = json.loads(lines[5])["result"]["structuredContent"]
            self.assertTrue(audit_res["clean"])
            self.assertIn("太平清照", audit_res["tts_input"])
            self.assertIn("蛋家舢板", audit_res["tts_input"])

    def test_parallel_story_narration_sorted_manifest(self) -> None:
        from mcp_voice.server import tool_synthesize_story_narration

        story = MockStoryProvider().generate_story(
            StoryRequest(theme="長洲太平清醮", target_languages=["zh-TW", "en"], age_band="3-6")
        )
        cb_calls = []
        with tempfile.TemporaryDirectory() as tmp:
            manifest = tool_synthesize_story_narration(
                story_json=story,
                output_dir=tmp,
                languages=["zh-TW", "en"],
                provider="mock",
                max_workers=6,
                progress_cb=lambda done, total, pno, lang: cb_calls.append((done, total, pno, lang)),
            )
            expected_pages = [int(p["page_no"]) for p in story["pages"]]
            self.assertEqual(manifest["pages_synthesized"], len(expected_pages))
            self.assertEqual([p["page_no"] for p in manifest["pages"]], sorted(expected_pages))
            self.assertEqual(len(cb_calls), len(expected_pages) * 2)
            self.assertEqual(sorted(d for d, _, _, _ in cb_calls), list(range(1, len(expected_pages) * 2 + 1)))
            saved = json.loads((Path(tmp) / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual([p["page_no"] for p in saved["pages"]], sorted(expected_pages))


if __name__ == "__main__":
    unittest.main()
