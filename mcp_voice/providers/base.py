"""Abstract provider contract for CityTales MCP: voice."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple


@dataclass
class VoiceRequest:
    text: str
    lang: str = "zh-TW"
    speaker: str = "narrator"
    voice: str | None = None
    speed: float = 0.92
    instructions: str | None = None
    response_format: str = "mp3"
    model: str = "qwen/qwen-audio-3.1-tts-flash"
    age_band: str = "3-6"
    pronunciation_overrides: Optional[Dict[str, str]] = None
    apply_pronunciation_fixes: bool = True


class VoiceProvider(ABC):
    """Base interface implemented by Mock and OpenRouter TTS providers."""

    name: str = "base"

    @abstractmethod
    def synthesize(self, req: VoiceRequest) -> Tuple[bytes, Dict[str, Any]]:
        """Synthesize speech audio and return (audio_bytes, metadata_dict)."""
