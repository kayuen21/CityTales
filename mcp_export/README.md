# CityTales MCP: export (`citytales-export`)

Standalone, zero-API-key MCP server encapsulating CityTales **Stage-3 Values & Safety Compliance**, **EPUB 3.0 packaging**, and **offline HTML5 3D Flipbook bundling**.

Built on Python 3.12 stdlib only (auto-uses official `FastMCP` if installed, otherwise falls back seamlessly to a spec-compliant JSON-RPC 2.0 stdio server).

## Exposed MCP Tools

| Tool | Description |
| --- | --- |
| `validate_export_compliance` | Runs the 3-Stage Values & Safety Compliance audit (Stage 1 post-story, Stage 2 pre-illustration, Stage 3 pre-export asset/quiz/EPUB3-XML validation). |
| `export_epub3` | Packages a story into a standards-compliant EPUB 3.0 `.epub` file (uncompressed `mimetype` entry 0, embedded images, narration MP3s, cultural facts, and `<details>` quiz reveals). |
| `export_html5_flipbook` | Packages a story into a zero-CDN, `file://`-compatible offline HTML5 3D Flipbook `.zip` archive with `compliance_report.json`. |
| `export_bundle` | Packages a combined publishing `.zip` containing EPUB3 files for **all available age bands** (`3-6` and `7-10`), offline `html5_flipbook/`, `compliance_report.json`, and `README.txt`. |

All export tools accept either `story_id` (built-in or custom) or `book_json` (dict or JSON string), write artifacts atomically to `output_path` / `output_dir` (default: `<PROJECT_ROOT>/generated/exports/`), and return a structured JSON manifest containing `output_path`, `size_bytes`, `content_type`, and the `compliance` report.

## Running as an MCP Server (stdio)

```bash
python -m mcp_export.server
```

Force the built-in JSON-RPC 2.0 stdlib fallback:

```bash
python -m mcp_export.server --force-fallback
```

### Example MCP Client Configuration

```json
{
  "mcpServers": {
    "citytales-export": {
      "command": "python",
      "args": ["-m", "mcp_export.server"],
      "cwd": "<PROJECT_ROOT>",
      "env": {
        "PYTHONUTF8": "1"
      }
    }
  }
}
```

## Standalone CLI Usage

Run the 3-stage compliance audit without writing files:

```bash
python -m mcp_export.cli --story-id cheungchau --compliance-only
```

Export a dual-age publishing bundle:

```bash
python -m mcp_export.cli --story-id cheungchau --format bundle --lang zh-TW --age-band 3-6 --output-dir ./generated/exports
```

Export a single EPUB 3.0 file for ages 7–10:

```bash
python -m mcp_export.cli --story-id tram --format epub --lang zh-TW --age-band 7-10 --output-dir ./generated/exports
```

Export an offline HTML5 3D Flipbook ZIP:

```bash
python -m mcp_export.cli --story-id taio --format html5 --lang en --age-band 3-6 --output-dir ./generated/exports
```

## Tests

```bash
python -m unittest discover -s mcp_export/tests -v
```
