"""Provider registry for CityTales MCP: voice."""

from __future__ import annotations

import os

from .base import VoiceProvider, VoiceRequest
from .mock_provider import MockVoiceProvider
from .openrouter_provider import OpenRouterVoiceProvider


def get_provider(name: str = "auto") -> VoiceProvider:
    choice = (name or "auto").strip().lower()
    if choice == "auto":
        env_p = os.getenv("VOICE_PROVIDER", "").strip().lower()
        if env_p in ("mock", "openrouter"):
            choice = env_p
        else:
            choice = "openrouter" if os.getenv("OPENROUTER_API_KEY", "").strip() else "mock"

    if choice == "openrouter":
        return OpenRouterVoiceProvider()
    if choice == "mock":
        return MockVoiceProvider()
    raise ValueError(f"Unknown voice provider: {name!r}. Use 'auto', 'mock', or 'openrouter'.")


__all__ = [
    "VoiceRequest",
    "VoiceProvider",
    "MockVoiceProvider",
    "OpenRouterVoiceProvider",
    "get_provider",
]
