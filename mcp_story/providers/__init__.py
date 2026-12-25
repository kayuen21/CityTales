"""Story provider registry (defaults safely to offline MockStoryProvider)."""

from __future__ import annotations

import os

from .base import StoryProvider, StoryRequest
from .deepseek_provider import DeepSeekStoryProvider
from .mock_provider import MockStoryProvider


def get_provider(provider_name: str = "auto") -> StoryProvider:
    """Resolve provider:
      - 'mock'     -> MockStoryProvider (zero API key required)
      - 'deepseek' -> DeepSeekStoryProvider (uses DEEPSEEK_API_KEY)
      - 'auto'     -> DeepSeek ONLY if STORY_PROVIDER=deepseek AND DEEPSEEK_API_KEY is set;
                      otherwise MockStoryProvider.
    """
    choice = (provider_name or "auto").strip().lower()
    if choice == "mock":
        return MockStoryProvider()
    if choice == "deepseek":
        return DeepSeekStoryProvider()
    # auto mode
    env_provider = os.getenv("STORY_PROVIDER", "").strip().lower()
    has_key = bool(os.getenv("DEEPSEEK_API_KEY", "").strip())
    if env_provider == "deepseek" and has_key:
        return DeepSeekStoryProvider()
    return MockStoryProvider()


__all__ = [
    "StoryRequest",
    "StoryProvider",
    "MockStoryProvider",
    "DeepSeekStoryProvider",
    "get_provider",
]
