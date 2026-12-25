"""Pre-illustration provider registry (defaults safely to offline mock)."""

from __future__ import annotations

import os

from .base import PreIllustrationProvider, PreIllustrationRequest
from .deepseek_provider import DeepSeekPreIllustrationProvider
from .mock_provider import MockPreIllustrationProvider


def get_provider(provider_name: str = "auto") -> PreIllustrationProvider:
    choice = (provider_name or "auto").strip().lower()
    if choice == "mock":
        return MockPreIllustrationProvider()
    if choice == "deepseek":
        return DeepSeekPreIllustrationProvider()
    env_p = os.getenv("PRE_ILLUSTRATION_PROVIDER", "").strip().lower()
    has_key = bool(os.getenv("DEEPSEEK_API_KEY", "").strip())
    if env_p == "deepseek" and has_key:
        return DeepSeekPreIllustrationProvider()
    return MockPreIllustrationProvider()


__all__ = [
    "PreIllustrationRequest",
    "PreIllustrationProvider",
    "MockPreIllustrationProvider",
    "DeepSeekPreIllustrationProvider",
    "get_provider",
]
