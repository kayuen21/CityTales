"""Illustration provider registry (defaults safely to offline mock)."""

from __future__ import annotations

import os

from .base import IllustrationProvider, IllustrationRequest
from .mock_provider import MockIllustrationProvider
from .openrouter_provider import OpenRouterIllustrationProvider


def get_provider(provider_name: str = "auto") -> IllustrationProvider:
    choice = (provider_name or "auto").strip().lower()
    if choice == "mock":
        return MockIllustrationProvider()
    if choice == "openrouter":
        return OpenRouterIllustrationProvider()
    env_p = os.getenv("ILLUSTRATION_PROVIDER", "").strip().lower()
    has_key = bool(os.getenv("OPENROUTER_API_KEY", "").strip())
    if env_p == "openrouter" and has_key:
        return OpenRouterIllustrationProvider()
    return MockIllustrationProvider()


__all__ = [
    "IllustrationRequest",
    "IllustrationProvider",
    "MockIllustrationProvider",
    "OpenRouterIllustrationProvider",
    "get_provider",
]
