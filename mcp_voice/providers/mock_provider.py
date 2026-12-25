"""Offline deterministic MockVoiceProvider for tests and zero-cost dry runs."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, Tuple

from ..pronunciation import apply_pronunciation_lexicon
from ..voices import resolve_voice_preset
from .base import VoiceProvider, VoiceRequest

# Minimal valid MPEG-1 Layer 3 frame (44.1 kHz, 128 kbps, stereo = 417 bytes padded)
_MINIMAL_MP3_HEADER = bytes([0xFF, 0xFB, 0x90, 0x00]) + bytes(413)


class MockVoiceProvider(VoiceProvider):
    """Produces a valid short MP3 clip offline without calling any external API."""

    name = "mock"
    _CACHED_DUMMY_MP3: bytes | None = None

    def synthesize(self, req: VoiceRequest) -> Tuple[bytes, Dict[str, Any]]:
        preset = resolve_voice_preset(
            lang=req.lang,
            speaker=req.speaker,
            voice_override=req.voice,
            speed_override=req.speed,
            instructions_override=req.instructions,
            age_band=req.age_band,
        )

        tts_input = (req.text or "").strip()
        fixes = []
        if req.apply_pronunciation_fixes:
            tts_input, fixes = apply_pronunciation_lexicon(
                tts_input, preset["lang"], req.pronunciation_overrides
            )

        audio_bytes = self._make_dummy_mp3()
        return audio_bytes, {
            "provider": self.name,
            "model": req.model or "mock-tts",
            "voice": preset["voice"],
            "speed": preset["speed"],
            "lang": preset["lang"],
            "speaker": preset["speaker"],
            "response_format": "mp3",
            "bytes": len(audio_bytes),
            "tts_input": tts_input,
            "pronunciation_fixes": fixes,
            "attempts": 1,
        }

    def _make_dummy_mp3(self) -> bytes:
        if MockVoiceProvider._CACHED_DUMMY_MP3 is not None:
            return MockVoiceProvider._CACHED_DUMMY_MP3
        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg:
            with tempfile.TemporaryDirectory() as tmp:
                out_p = Path(tmp) / "mock.mp3"
                proc = subprocess.run(
                    [
                        ffmpeg,
                        "-y",
                        "-f",
                        "lavfi",
                        "-i",
                        "sine=frequency=440:duration=0.6",
                        "-af",
                        "volume=0.05",
                        "-codec:a",
                        "libmp3lame",
                        "-b:a",
                        "64k",
                        str(out_p),
                    ],
                    capture_output=True,
                    timeout=15,
                )
                if proc.returncode == 0 and out_p.exists() and out_p.stat().st_size > 0:
                    MockVoiceProvider._CACHED_DUMMY_MP3 = out_p.read_bytes()
                    return MockVoiceProvider._CACHED_DUMMY_MP3
        # Fallback if ffmpeg is unavailable
        MockVoiceProvider._CACHED_DUMMY_MP3 = _MINIMAL_MP3_HEADER * 8
        return MockVoiceProvider._CACHED_DUMMY_MP3
