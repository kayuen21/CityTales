# CityTales — `MCP: story`

Standalone **MCP (`citytales-story`)** server for Hong Kong AI Agent Challenge **Scenario 11 (城市文化多語種互動繪本)**.

Every story consistently stars **小包 (Ben)** and his mom **包媽媽 (Mommy Bao / Mamã Bao)** with a locked **`childish`, `colourful`, `cartoon`** illustration style and vertical **`0.65:1` (`832×1280`, API fallback `2:3`)** portrait layout (`config.py`), generating:
- **`visual_bible.character_sheet_prompt`** — master reference-sheet prompt showing Ben and Mommy Bao side by side.
- **`visual_bible.image_layout`** — reserves a clean **bottom 22% text-safe zone** for programmatic multilingual caption/vector speech-bubble overlay (no AI-drawn empty speech bubbles).
- **Per-page `image_prompt` & `overlay_layout`** — self-contained cartoon prompt anchoring both characters' exact outfits, hair, colours, `0.65:1` framing, and `NO text` rule, plus whether to render a `speech_bubble` (Ben/Mommy Bao dialogue) or `caption_card` (narrator).

Given a **city culture theme** and **target languages**, it produces an easy-to-understand children's picture-book story with **two distinct text versions** per language:

1. **Whole Story (`whole_story` + per-page `full_text`)** — warm, easy-to-understand narrative for reading aloud and TTS narration.
2. **Image Overlay Text (`image_texts` + per-page `image_text`)** — ultra-short captions designed to overlay on illustrations (strictly shorter than `full_text` and capped by age band: `<= 18` CJK chars / `<= 12` words for `3–6`; `<= 28` CJK chars / `<= 18` words for `7–10`).

Works **100% offline right now** (no API key needed) using `MockStoryProvider` with 4 curated Hong Kong heritage templates (`長洲太平清醮`, `大澳棚屋`, `粵劇`, `叮叮電車`) plus a dynamic generator for **any unseen theme**.

## 1. Quick Offline Test (CLI)

```powershell
# Run live web search only (zero extra API key — Wikimedia zh/en + DuckDuckGo fallback)
python <PROJECT_ROOT>\mcp_story\cli.py --theme "長洲太平清醮" --search-only --search-provider live

# Offline test with curated HK heritage facts (no API key, no network)
python <PROJECT_ROOT>\mcp_story\cli.py --theme "長洲太平清醮" --languages zh-TW en pt --age-band 3-6

# Any unseen city culture theme grounded by live web search (age 7-10)
python <PROJECT_ROOT>\mcp_story\cli.py --theme "澳門大三巴" --languages zh-TW en pt --age-band 7-10 --search-provider live --json-out story.json
```

## 2. Run Automated Tests (incl. Real MCP stdio Round-Trip)

```powershell
python -m unittest discover -s <PROJECT_ROOT>\mcp_story\tests -v
```

## 3. MCP Tools Exposed (`server.py`)

- `search_cultural_facts(theme, max_results, provider)` — verifies real city-culture facts with cited URLs (Wikimedia `zh`/`en` API + DuckDuckGo HTML fallback, optional `TAVILY_API_KEY`, or offline curated HK facts).
- `generate_story_outline(theme, target_languages, age_band, include_branch, provider, use_web_search, search_provider)` — grounds story generation in search results and returns BOTH `whole_story` and short `image_texts`.
- `revise_story_section(story_json, page_no, instruction, provider)`
- `validate_story_text(story_json)` — checks dual text versions, overlay length budgets, readability, branch integrity, and `fact_grounding` stats.

Automatically uses official `FastMCP` if `mcp` is installed (`pip install -r requirements.txt`), and falls back cleanly to a built-in zero-dependency **JSON-RPC 2.0 stdio** MCP server when running on standard Python 3.12.

## 4. Enable DeepSeek API Later

No code changes needed — just set environment variables:

```powershell
$env:STORY_PROVIDER = "deepseek"
$env:DEEPSEEK_API_KEY = "sk-your-key-here"
# Optional overrides:
# $env:DEEPSEEK_MODEL = "deepseek-chat"
# $env:DEEPSEEK_BASE_URL = "https://api.deepseek.com/v1/chat/completions"

python <PROJECT_ROOT>\mcp_story\cli.py --theme "西貢地質公園" --languages zh-TW en pt
```
