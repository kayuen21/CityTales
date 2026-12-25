"""OpenRouter Unified Speech API provider for `qwen/qwen-audio-3.1-tts-flash`.

Reads API key strictly from environment:
  OPENROUTER_API_KEY=sk-or-v1-...
Optional overrides:
  OPENROUTER_SPEECH_URL=https://openrouter.ai/api/v1/audio/speech
  OPENROUTER_TTS_MODEL=qwen/qwen-audio-3.1-tts-flash
"""

from __future__ import annotations

import base64
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..pronunciation import apply_pronunciation_lexicon
from ..voices import resolve_voice_preset
from .base import VoiceProvider, VoiceRequest

DEFAULT_SPEECH_URL = "https://openrouter.ai/api/v1/audio/speech"
DEFAULT_MODEL = "qwen/qwen-audio-3.1-tts-flash"


def probe_audio_duration(file_path: str | Path) -> Optional[float]:
    """Return audio duration in seconds using ffprobe (or ffmpeg -i) if available."""
    p = str(file_path)
    ffprobe = shutil.which("ffprobe")
    if ffprobe:
        try:
            proc = subprocess.run(
                [
                    ffprobe,
                    "-v",
                    "error",
                    "-show_entries",
                    "format=duration",
                    "-of",
                    "default=noprint_wrappers=1:nokey=1",
                    p,
                ],
                capture_output=True,
                text=True,
                timeout=10,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                return round(float(proc.stdout.strip()), 2)
        except Exception:
            pass

    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        try:
            proc = subprocess.run([ffmpeg, "-i", p], capture_output=True, text=True, timeout=10)
            m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", proc.stderr or "")
            if m:
                h, mins, secs = int(m.group(1)), int(m.group(2)), float(m.group(3))
                return round(h * 3600 + mins * 60 + secs, 2)
        except Exception:
            pass
    return None


class OpenRouterVoiceProvider(VoiceProvider):
    """Synthesizes warm multilingual storybook narration via OpenRouter Qwen-Audio-3.1-TTS Flash."""

    name = "openrouter"

    def __init__(
        self,
        api_key: str | None = None,
        endpoint: str | None = None,
        model: str | None = None,
        timeout: float = 90.0,
        max_retries: int = 5,
    ) -> None:
        self.api_key = (api_key if api_key is not None else os.getenv("OPENROUTER_API_KEY", "")).strip()
        self.endpoint = (endpoint or os.getenv("OPENROUTER_SPEECH_URL", DEFAULT_SPEECH_URL)).strip()
        self.model = (model or os.getenv("OPENROUTER_TTS_MODEL", DEFAULT_MODEL)).strip()
        self.timeout = timeout
        self.max_retries = max_retries

    def _require_key(self) -> None:
        if not self.api_key:
            raise RuntimeError(
                "OPENROUTER_API_KEY is not set. Export OPENROUTER_API_KEY and pass provider='openrouter', "
                "or pass provider='mock' to run offline without an API key."
            )

    def _prepare_payload(self, req: VoiceRequest) -> Tuple[Dict[str, Any], str, List[Dict[str, str]]]:
        preset = resolve_voice_preset(
            lang=req.lang,
            speaker=req.speaker,
            voice_override=req.voice,
            speed_override=req.speed,
            instructions_override=req.instructions,
            age_band=req.age_band,
        )
        tts_input = (req.text or "").strip()
        fixes: List[Dict[str, str]] = []
        if req.apply_pronunciation_fixes:
            tts_input, fixes = apply_pronunciation_lexicon(
                tts_input, preset["lang"], req.pronunciation_overrides
            )

        model_id = (req.model or self.model or DEFAULT_MODEL).strip()
        payload: Dict[str, Any] = {
            "model": model_id,
            "input": tts_input,
            "voice": preset["voice"],
            "response_format": (req.response_format or "mp3").strip().lower(),
            "speed": preset["speed"],
        }
        if preset["instructions"]:
            payload["instructions"] = preset["instructions"]
        return payload, tts_input, fixes

    def build_payload(self, req: VoiceRequest) -> Dict[str, Any]:
        payload, _, _ = self._prepare_payload(req)
        return payload

    def extract_audio_bytes(self, resp: Any, client: Any = None) -> bytes:
        """Extract raw MP3/audio bytes from either binary or JSON OpenRouter responses."""
        content = getattr(resp, "content", b"") or b""
        headers = getattr(resp, "headers", {}) or {}
        ctype = str(headers.get("content-type") or "").lower()

        # 1) Direct binary audio response (standard /v1/audio/speech behavior)
        if (
            ctype.startswith("audio/")
            or "octet-stream" in ctype
            or content[:3] == b"ID3"
            or (len(content) >= 2 and content[0] == 0xFF and (content[1] & 0xE0) == 0xE0)
        ):
            if not content:
                raise ValueError("OpenRouter returned empty binary audio body.")
            return content

        # 2) Fallback JSON envelope (b64_json / audio / url)
        data = resp.json() if hasattr(resp, "json") else resp
        if isinstance(data, dict):
            if isinstance(data.get("audio"), str) and data["audio"]:
                raw_b64 = data["audio"]
                if raw_b64.startswith("data:") and "," in raw_b64:
                    raw_b64 = raw_b64.split(",", 1)[1]
                return base64.b64decode(raw_b64)
            items = data.get("data")
            if isinstance(items, list) and items and isinstance(items[0], dict):
                first = items[0]
                if first.get("b64_json"):
                    raw_b64 = str(first["b64_json"])
                    if raw_b64.startswith("data:") and "," in raw_b64:
                        raw_b64 = raw_b64.split(",", 1)[1]
                    return base64.b64decode(raw_b64)
                if first.get("url"):
                    url = str(first["url"])
                    if client is None:
                        import httpx

                        dl = httpx.get(url, timeout=60.0, follow_redirects=True)
                        dl.raise_for_status()
                        return dl.content
                    dl = client.get(url, follow_redirects=True)
                    dl.raise_for_status()
                    return dl.content

        raise ValueError(f"Could not extract audio bytes from OpenRouter response (content-type={ctype!r}).")

    def synthesize(self, req: VoiceRequest) -> Tuple[bytes, Dict[str, Any]]:
        self._require_key()
        if not (req.text or "").strip():
            raise ValueError("Text to synthesize must not be empty.")
        import httpx

        payload, tts_input, fixes = self._prepare_payload(req)
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://www.cyberport.hk/",
            "X-Title": "CityTales MCP Voice",
        }

        last_err: Exception | None = None
        with httpx.Client(timeout=self.timeout, follow_redirects=True) as client:
            for attempt in range(self.max_retries + 1):
                try:
                    resp = client.post(self.endpoint, headers=headers, json=payload)
                    is_in_flight_402 = (
                        resp.status_code == 402
                        and "in_flight_budget_exhausted" in (resp.text or "")
                    )
                    if is_in_flight_402 and attempt < self.max_retries:
                        time.sleep(min(15.0, 4.0 * (attempt + 1)))
                        continue
                    if resp.status_code in (429, 500, 502, 503, 504) and attempt < self.max_retries:
                        time.sleep(2.0 * (attempt + 1))
                        continue
                    if resp.status_code >= 400:
                        raise RuntimeError(f"OpenRouter HTTP {resp.status_code}: {resp.text[:500]}")
                    audio_bytes = self.extract_audio_bytes(resp, client=client)
                    return audio_bytes, {
                        "provider": self.name,
                        "model": payload["model"],
                        "voice": payload["voice"],
                        "speed": payload["speed"],
                        "lang": req.lang,
                        "speaker": req.speaker,
                        "response_format": payload["response_format"],
                        "bytes": len(audio_bytes),
                        "tts_input": tts_input,
                        "pronunciation_fixes": list(fixes),
                        "attempts": attempt + 1,
                    }
                except RuntimeError:
                    raise
                except Exception as exc:
                    last_err = exc
                    if attempt < self.max_retries:
                        time.sleep(1.5 * (attempt + 1))
                        continue
                    raise
        raise RuntimeError(f"OpenRouter speech synthesis failed: {last_err}")
