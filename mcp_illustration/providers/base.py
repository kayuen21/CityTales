"""Abstract provider contract for MCP: illustration."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Tuple


@dataclass
class IllustrationRequest:
    prompt: str
    negative_prompt: str = ""
    reference_image_path: str | None = None
    extra_references: List[Dict[str, str]] = field(default_factory=list)
    aspect_ratio: str = "2:3"
    resolution: str = "1K"
    output_format: str = "png"
    model: str = "bytedance-seed/seedream-5-5"
    page_no: int = 1


class IllustrationProvider(ABC):
    """Base interface implemented by Mock and OpenRouter image providers."""

    name: str = "base"

    @abstractmethod
    def generate_image(self, req: IllustrationRequest) -> Tuple[bytes, Dict[str, Any]]:
        """Generate an image and return (raw_image_bytes, metadata_dict)."""
