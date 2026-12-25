# CityTales — `MCP: pre-illustration`

Standalone **MCP (`citytales-pre-illustration`)** server that converts any output from **`MCP: story`** into **EXACTLY 8 vertical `0.65:1` (`832×1280`, API fallback `2:3`) 2-panel split-comic image generation prompts**:

- **Upper Panel (top 48%)** — wide/medium establishing setup beat
- **Gutter (4%)** — clean crisp white horizontal comic divider with rounded panel borders
- **Lower Panel (bottom 48%)** — reaction/interaction beat with a **clean bottom 20% text-safe zone** for programmatic multilingual overlay
- **Locked Cast & Style** — reuses `mcp_story/config.py`: **小包 (Ben)** & **包媽媽 (Mommy Bao / Mamã Bao)** in **`childish`, `colourful`, `cartoon`** style, **NO text / NO speech bubbles / NO panel numbers** inside images
- **Special Cultural Element Image Search** — automatically extracts distinctive landmarks, foods, costumes, and festival props from each story, searches verified reference photos via Wikipedia PageImages API (with Wikimedia Commons fallback), optionally downloads them locally, and injects English cartoon-grounding cues into each matching page prompt (`@Image2+` in `MCP: illustration`).
- **Stage-2 Pre-Illustration Compliance Gate** — automatically flags unsafe actions (e.g., climbing high bun towers or fire hazards) *before* spending image-generation API credits

## 1. Quick Offline Test (CLI)

```powershell
# Run full 2-stage pipeline (MCP: story -> MCP: pre-illustration) offline
python <PROJECT_ROOT>\mcp_pre_illustration\cli.py --theme "長洲太平清醮" --languages zh-TW en pt --age-band 3-6 --json-out <PROJECT_ROOT>\mcp_pre_illustration\sample_8pages_cheungchau.json

# Live element reference image search + download into generated/cheungchau_refs
python <PROJECT_ROOT>\mcp_pre_illustration\cli.py --theme "長洲太平清醮" --languages zh-TW en pt --age-band 3-6 --image-search live --download-refs <PROJECT_ROOT>\generated\cheungchau_refs --json-out <PROJECT_ROOT>\mcp_pre_illustration\sample_8pages_cheungchau.json

# Or feed an existing MCP: story JSON file directly (also shows Stage-2 safety flag detection!)
python <PROJECT_ROOT>\mcp_pre_illustration\cli.py --story-json <PROJECT_ROOT>\mcp_story\deepseek_cheungchau.json
```

## 2. Run Automated Tests

```powershell
python -m unittest discover -s <PROJECT_ROOT>\mcp_pre_illustration\tests -v
```

## 3. MCP Tools Exposed (`server.py`)

- `generate_comic_prompts(story_json, page_count=8, provider="auto", strict_safety=False, image_search="auto", reference_download_dir=None)`
- `revise_comic_page_prompt(storyboard_json, page_no, instruction, provider="auto")`
- `validate_comic_prompts(storyboard_json, strict_safety=False)`
- `search_element_reference_images(theme, elements=None, max_results_per_element=2, search_provider="auto", download_dir=None)`

Set `PRE_ILLUSTRATION_PROVIDER=deepseek` and `DEEPSEEK_API_KEY=sk-...` to use DeepSeek for storyboard beat planning later (Python still deterministically locks style, `0.65:1` split layout, and Ben/Mommy Bao anchors).
