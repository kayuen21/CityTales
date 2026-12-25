"""CityTales MCP: story — multilingual interactive picture-book story generator."""

__version__ = "0.1.0"

from .config import (
    DEFAULT_CHARACTERS,
    DEFAULT_IMAGE_LAYOUT,
    DEFAULT_IMAGE_STYLE,
    build_character_sheet_prompt,
    build_page_overlay_spec,
    build_visual_bible,
    compose_page_image_prompt,
)
from .schema import (
    AGE_BAND_RULES,
    SUPPORTED_LANGUAGES,
    compile_story_views,
    measure_text,
    normalize_languages,
    validate_story,
)
from .providers import (
    DeepSeekStoryProvider,
    MockStoryProvider,
    StoryProvider,
    StoryRequest,
    get_provider,
)
from .web_search import (
    LiveWebSearchProvider,
    MockWebSearchProvider,
    search_cultural_facts,
)

__all__ = [
    "__version__",
    "AGE_BAND_RULES",
    "SUPPORTED_LANGUAGES",
    "compile_story_views",
    "measure_text",
    "normalize_languages",
    "validate_story",
    "StoryRequest",
    "StoryProvider",
    "MockStoryProvider",
    "DeepSeekStoryProvider",
    "get_provider",
    "LiveWebSearchProvider",
    "MockWebSearchProvider",
    "search_cultural_facts",
    "DEFAULT_CHARACTERS",
    "DEFAULT_IMAGE_LAYOUT",
    "DEFAULT_IMAGE_STYLE",
    "build_character_sheet_prompt",
    "build_page_overlay_spec",
    "build_visual_bible",
    "compose_page_image_prompt",
]
