"""CityTales MCP: illustration — OpenRouter Meta Muse Image 2 + multilingual text overlay."""

__version__ = "0.1.0"

from .overlay import fit_to_target_canvas, render_text_overlay
from .providers import (
    IllustrationRequest,
    IllustrationProvider,
    MockIllustrationProvider,
    OpenRouterIllustrationProvider,
    get_provider,
)

__all__ = [
    "__version__",
    "fit_to_target_canvas",
    "render_text_overlay",
    "IllustrationRequest",
    "IllustrationProvider",
    "MockIllustrationProvider",
    "OpenRouterIllustrationProvider",
    "get_provider",
]
