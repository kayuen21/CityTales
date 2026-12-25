"""Abstract provider contract for MCP: pre-illustration."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Dict


@dataclass
class PreIllustrationRequest:
    story: Dict[str, Any]
    page_count: int = 8
    strict_safety: bool = False
    image_search: str = "auto"
    reference_download_dir: str | None = None


class PreIllustrationProvider(ABC):
    """Base interface implemented by Mock and DeepSeek pre-illustration providers."""

    name: str = "base"

    @abstractmethod
    def generate_prompts(self, req: PreIllustrationRequest) -> Dict[str, Any]:
        """Generate an exact-N (default 8) 2-panel vertical comic prompt storyboard."""

    @abstractmethod
    def revise_page_prompt(
        self,
        storyboard: Dict[str, Any],
        page_no: int,
        instruction: str,
    ) -> Dict[str, Any]:
        """Revise a single comic page's upper/lower panels and recompose its image_prompt."""
