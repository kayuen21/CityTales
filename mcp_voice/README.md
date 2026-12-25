# CityTales — `MCP: voice`

Standalone **MCP (`citytales-voice`)** server that synthesizes warm multilingual children's storybook MP3 narration via **OpenRouter Qwen-Audio-3.1-TTS Flash (`qwen/qwen-audio-3.1-tts-flash`)**, with tailored character voice presets for **narrator**, **Ben (`小包`)**, and **Mommy Bao (`包媽媽`)**, plus a built-in **HK/Macau/GBA TTS-only pronunciation lexicon** (keeping authentic display text untouched).

## Quick Commands

```powershell
# Single test MP3 clip via OpenRouter Qwen-Audio-3.1-TTS Flash
$env:OPENROUTER_API_KEY = "sk-or-v1-your-key"
python <PROJECT_ROOT>\mcp_voice\cli.py `
  --text "早安！小包牽著包媽媽的手，搭小船來到長洲。海風輕輕吹過，碼頭傳來咚咚鼓聲，今天是熱鬧的太平清醮！" `
  --lang zh-TW `
  --speaker narrator `
  --speed 0.92 `
  --provider openrouter `
  --output <PROJECT_ROOT>\generated\voice_test\cheungchau_p01_test.mp3

# Audit a full story JSON for rare / mispronounced characters without calling the API
python <PROJECT_ROOT>\mcp_voice\cli.py `
  --storyboard-json <PROJECT_ROOT>\mcp_pre_illustration\sample_8pages_cheungchau.json `
  --languages yue zh-TW en pt `
  --check-only

# Batch narration for an entire MCP: pre-illustration storyboard (or MCP: story JSON)
python <PROJECT_ROOT>\mcp_voice\cli.py `
  --storyboard-json <PROJECT_ROOT>\mcp_pre_illustration\sample_8pages_cheungchau.json `
  --output-dir <PROJECT_ROOT>\generated\cheungchau_voice `
  --languages zh-TW en pt `
  --provider openrouter `
  --skip-existing
```

## Automated Tests

```powershell
python -m unittest discover -s <PROJECT_ROOT>\mcp_voice\tests -v
```

## MCP Tools Exposed (`server.py`)
- `synthesize_speech(text, output_path, lang="zh-TW", speaker="narrator", voice=None, speed=None, instructions=None, provider="auto", model="qwen/qwen-audio-3.1-tts-flash", age_band="3-6", pronunciation_overrides=None)`
- `synthesize_story_narration(story_json, output_dir, languages=None, text_source="full_text", pages_subset=None, provider="auto", model="qwen/qwen-audio-3.1-tts-flash", skip_existing=False, pronunciation_overrides=None)`
- `list_voice_presets(lang=None)`
- `check_pronunciation(text, lang="zh-TW", pronunciation_overrides=None)`

Pass `--pronounce "FROM=TO"` on the CLI (or `pronunciation_overrides` in MCP calls) for any future custom homophone replacements.
