"""Abstract provider contract and request dataclass for MCP: story."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class StoryRequest:
    theme: str
    target_languages: List[str] = field(default_factory=lambda: ["zh-TW", "en"])
    age_band: str = "3-6"
    include_branch: bool = True
    tone: str = "warm_wonder"
    use_web_search: bool = True
    search_provider: str = "auto"
    cultural_sources: Dict[str, Any] | None = None


class StoryProvider(ABC):
    """Base interface implemented by MockStoryProvider and DeepSeekStoryProvider."""

    name: str = "base"

    @abstractmethod
    def generate_story(self, req: StoryRequest) -> Dict[str, Any]:
        """Return a structured story dict with BOTH whole_story and image_texts."""

    @abstractmethod
    def revise_page(self, story: Dict[str, Any], page_no: int, instruction: str) -> Dict[str, Any]:
        """Revise a single page's full_text and image_text, refreshing both views."""
