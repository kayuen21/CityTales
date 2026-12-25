"""CityTales MCP: pre-illustration — 8-page 2-panel vertical comic prompt generator."""

__version__ = "0.1.0"

from .schema import (
    COMIC_PANEL_LAYOUT,
    compose_two_panel_comic_prompt,
    validate_comic_prompts,
)
from .providers import (
    DeepSeekPreIllustrationProvider,
    MockPreIllustrationProvider,
    PreIllustrationProvider,
    PreIllustrationRequest,
    get_provider,
)

__all__ = [
    "__version__",
    "COMIC_PANEL_LAYOUT",
    "compose_two_panel_comic_prompt",
    "validate_comic_prompts",
    "PreIllustrationRequest",
    "PreIllustrationProvider",
    "MockPreIllustrationProvider",
    "DeepSeekPreIllustrationProvider",
    "get_provider",
]
