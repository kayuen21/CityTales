# CityTales — `MCP: illustration`

Standalone **MCP (`citytales-illustration`)** server that takes any **`MCP: pre-illustration`** 8-page storyboard JSON + the master **Ben (`小包`) & Mommy Bao (`包媽媽`)** Character Reference Sheet, generates clean **`0.65:1` (`832×1280`)** 2-panel comic artwork via **OpenRouter (default: `bytedance-seed/seedream-5-0-flash`)**, and programmatically overlays **`MCP: story`'s short `image_text`** (`zh-TW`, `zh-CN`, `en`, `pt`) with crisp Pillow/Noto typography.

## Features
- **Exact `0.65:1` (`832×1280`) canvas** — requests `2:3` from OpenRouter (`bytedance-seed/seedream-5-0-flash` default; region-compatible), center-crops gently to exact `832×1280` lossless PNG.
- **Reference-conditioned consistency** — passes the saved `character_sheet.jpg` as `@Image1` via `input_references` base64 data URL.
- **Multilingual text overlays** — renders reusable raw art once into `raw/page_XX.png`, then composites crisp **caption cards** (narrator) and **cartoon speech bubbles with speaker badge** (Ben / Mommy Bao) into `zh-TW/`, `en/`, `pt/` folders.
- **Resumable** — `--skip-existing` reuses already generated `raw/page_XX.png` files so re-rendering overlays costs \$0.

## Quick Commands

```powershell
# Offline mock test (zero API cost)
python <PROJECT_ROOT>\mcp_illustration\cli.py `
  --storyboard-json <PROJECT_ROOT>\mcp_pre_illustration\sample_8pages_cheungchau.json `
  --reference-sheet <PROJECT_ROOT>\generated\cheungchau\character_sheet.jpg `
  --output-dir <PROJECT_ROOT>\generated\mock_test `
  --provider mock

# Live generation via OpenRouter (default: bytedance-seed/seedream-5-0-flash)
$env:OPENROUTER_API_KEY = "sk-or-v1-your-key"
python <PROJECT_ROOT>\mcp_illustration\cli.py `
  --storyboard-json <PROJECT_ROOT>\mcp_pre_illustration\sample_8pages_cheungchau.json `
  --reference-sheet <PROJECT_ROOT>\generated\cheungchau\character_sheet.jpg `
  --output-dir <PROJECT_ROOT>\generated\cheungchau_seedream5 `
  --languages zh-TW en pt `
  --provider openrouter `
  --model bytedance-seed/seedream-5-0-flash `
  --skip-existing
```

## Automated Tests

```powershell
python -m unittest discover -s <PROJECT_ROOT>\mcp_illustration\tests -v
```

## MCP Tools Exposed (`server.py`)
- `generate_book_illustrations(storyboard_json, reference_sheet_path, output_dir, languages, provider, model, pages_subset, skip_existing)`
- `apply_text_overlay(image_path, text, output_path, lang, render_style, speaker)`
