# 童畫島 CityTales

**團隊 Team：** 童畫香江 HarbourTales（AC-EC-1107）  
**賽事 Competition：** 香港 AI 智能體應用大賽（Hong Kong AI Agent Challenge）— 指定賽道：教育與文化創意（Education & Cultural Creativity，場景 11 / Scenario 11）

[繁體中文](#繁體中文) | [English](#english)

---

<a id="繁體中文"></a>
## 繁體中文

> [!IMPORTANT]
> **版本說明：** 此 GitHub 公開版本**尚未連接即時 AI API（不含任何 API Key）**，因此**無法透過「+ 新故事」即時生成新繪本**。  
> 本版本已完整**內置 4 個香港文化主題繪本**（長洲太平清醮、大澳棚屋、粵劇、叮叮電車），可直接體驗 3D 童畫島、多語種插畫與旁白、互動分支、雙齡段切換、文化小測驗及一鍵導出 EPUB3 + HTML5 翻頁包。

### 內置 4 大香港文化繪本

| 繪本主題 | 特色內容 |
| --- | --- |
| **長洲太平清醮** | 8 頁雙格漫畫插畫、4 語種旁白（含粵語／普通話）、互動分支、文化小百科與小測驗 |
| **大澳棚屋** | 8 頁雙格漫畫插畫、4 語種旁白（含粵語／普通話）、互動分支、文化小百科與小測驗 |
| **粵劇** | 8 頁雙格漫畫插畫、4 語種旁白（含粵語／普通話）、互動分支、文化小百科與小測驗 |
| **叮叮電車** | 8 頁雙格漫畫插畫、4 語種旁白（含粵語／普通話）、互動分支、文化小百科與小測驗 |

### 核心功能

- **3D 童畫島（`Three.js`）**：每本繪本化為島上一棵特色樹木，支援背景音樂與電腦／平板／手機響應式瀏覽。
- **4 語種支援**：繁體中文（`zh-TW`，預設配香港粵語 `yue` 旁白，可一鍵切換普通話）、簡體中文（`zh-CN`）、英文（`en`）、葡文（`pt`）。
- **雙齡段分級**：**3–6 歲（學齡前）**預設開啟自動翻頁朗讀；**7–10 歲（小學低段）**新增「文化小百科」知識卡與進階測驗題，兩檔共用一致的互動分支頁與選項結構。
- **多輪雙齡段故事共創工作坊（`+ 新故事`）**：支援起草 `3–6 歲` 與 `7–10 歲` 雙版本大綱、四語種切換、**手動內嵌編輯**（零 API 費用即時價值觀自檢）及 **AI 改寫**，並保證非重複互動分支與共享結局。（即時 AI 生成需自行設定 API Key。）
- **三階段價值觀與安全合規自檢**：故事生成後（Stage 1）、插畫生成前（Stage 2）、最終導出前（Stage 3，含資源完整性、測驗有效性、**分支完整性 `branch_integrity_valid`** 與 EPUB3 XML 驗證）。
- **A2A 協議層（`protocolVersion: "0.3.0"`）**：提供 `GET /.well-known/agent.json`（Agent Card）與 `POST /a2a`（JSON-RPC 2.0：`message/send`、`tasks/send`、`tasks/get`、`tasks/cancel`、`agent/card`）。
- **一鍵導出 EPUB3 + HTML5 翻頁包**（需啟動本地伺服器）：支援導出單齡段 `.epub`（EPUB 3.0 標準，內嵌插畫與音訊）、完全離線的 HTML5 3D 翻頁包 `.zip`，或包含 **3–6 歲與 7–10 歲雙版本 EPUB3 + 雙齡段 HTML5 翻頁包 + 合規報告** 的整合壓縮包。

### 系統架構（5 個獨立 MCP 工具 + A2A 協調器）

| 模組 | 職責 |
| --- | --- |
| `mcp_story/` | 事實檢索、雙版故事腳本（全文＋插畫短句）、非重複 8 頁分支藍圖、文化小百科與測驗生成 |
| `mcp_pre_illustration/` | 8 頁 `0.65:1` 雙格漫畫分鏡、兒童安全檢查、時間線連貫性、分支保留與參考圖搜尋 |
| `mcp_illustration/` | 角色一致插畫生成、零文字與實體著地防錯規則、多語種排版疊字 |
| `mcp_voice/` | 多語種旁白語音合成、粵語破音字與聲調正規化 |
| `mcp_export/` | 獨立封裝的打包與合規 MCP 伺服器（`citytales-export`：Stage-3 合規稽核、EPUB 3.0、離線 HTML5 翻頁包、雙齡段整合包） |
| `orchestrator/` | 零額外依賴 Python HTTP 伺服器（`server.py`）、A2A 協議層（`a2a.py`）、平行調度管線（`pipeline.py`）與導出核心（`exporter.py`） |
| `index.html`, `js/`, `styles.css` | 前端 3D 童畫島、3D 翻書開場動畫、互動閱讀器與多輪共創工作坊介面 |

### 快速啟動

#### 方式一：直接瀏覽 4 本內置繪本（無須安裝）
直接以瀏覽器開啟 `index.html`（或透過靜態伺服器開啟）。

#### 方式二：啟動本地伺服器（支援一鍵導出 EPUB3 + HTML5 翻頁包與 A2A 端點）

```bash
pip install pillow httpx
python orchestrator/server.py --open
```

啟動後可存取：
- 前端與 REST API：`http://127.0.0.1:8787/`
- A2A Agent Card：`http://127.0.0.1:8787/.well-known/agent.json`
- A2A JSON-RPC：`http://127.0.0.1:8787/a2a`

（所有 `.env` 等隱藏檔均被伺服器阻擋並回傳 HTTP `404`。）

> 若需自行啟用「+ 新故事」即時生成功能，請將 `.env.example` 複製為 `.env`，並填入你自己的 `DEEPSEEK_API_KEY` 與 `OPENROUTER_API_KEY`。切勿將 `.env` 提交至 GitHub。

### 執行自動化測試

```bash
python -m unittest discover -s mcp_story/tests -v
python -m unittest discover -s mcp_pre_illustration/tests -v
python -m unittest discover -s mcp_illustration/tests -v
python -m unittest discover -s mcp_voice/tests -v
python -m unittest discover -s mcp_export/tests -v
python -m unittest discover -s orchestrator/tests -v
```

全部 6 組測試套件（共 **76 項測試**）皆可在無 API Key 狀態下通過。

---

<a id="english"></a>
## English

> [!IMPORTANT]
> **Version Notice:** This public GitHub version is **not connected to live AI APIs (no API keys included)**, so **creating new AI stories via `+ New Story` is not available** out of the box.  
> It includes **4 complete built-in Hong Kong cultural heritage stories** (*Cheung Chau Bun Festival*, *Tai O Stilt Houses*, *Cantonese Opera*, and *Ding Ding Tram*) ready to explore with the 3D Story Isle, multilingual illustrations and narration, branching paths, dual age bands, cultural quizzes, and one-click EPUB3 + HTML5 Flipbook export.

### 4 Built-In Hong Kong Heritage Stories

| Story Theme | Included Content |
| --- | --- |
| **Cheung Chau Bun Festival (長洲太平清醮)** | 8 two-panel comic spreads, 4-language narration (incl. Cantonese / Mandarin), branching choice, Cultural Facts & quiz |
| **Tai O Stilt Houses (大澳棚屋)** | 8 two-panel comic spreads, 4-language narration (incl. Cantonese / Mandarin), branching choice, Cultural Facts & quiz |
| **Cantonese Opera (粵劇)** | 8 two-panel comic spreads, 4-language narration (incl. Cantonese / Mandarin), branching choice, Cultural Facts & quiz |
| **Ding Ding Tram (叮叮電車)** | 8 two-panel comic spreads, 4-language narration (incl. Cantonese / Mandarin), branching choice, Cultural Facts & quiz |

### Key Features

- **3D Story Isle (`Three.js`)**: Each story is represented as a vibrant tree on an interactive 3D island surrounded by sea, with background music and responsive desktop / tablet / mobile layouts.
- **4 Languages**: Traditional Chinese (`zh-TW` with Cantonese `yue` narration and one-click Mandarin toggle), Simplified Chinese (`zh-CN`), English (`en`), and Portuguese (`pt`).
- **Dual Age Bands**: **Ages 3–6** (preschool, auto-play ON by default) and **Ages 7–10** (lower primary, with localized *文化小百科 / Did You Know?* fact cards and deeper quizzes), locked to the same branching choice spread and options.
- **Multi-Turn Dual-Age Co-Creation Studio (`+ New Story`)**: Draft both `3–6` and `7–10` outlines, switch across all 4 languages, **edit pages directly inline** (with instant zero-API safety validation) or **revise with AI**, with guaranteed non-redundant A/B branching and shared endings. *(Live AI generation requires your own API keys.)*
- **3-Stage Values & Safety Compliance Self-Check**: Audited post-story (Stage 1), pre-illustration (Stage 2), and pre-export (Stage 3, covering asset completeness, quiz integrity, **`branch_integrity_valid`**, and EPUB3 XML validation).
- **A2A Protocol Layer (`protocolVersion: "0.3.0"`)**: Exposes `GET /.well-known/agent.json` (Agent Card) and `POST /a2a` (JSON-RPC 2.0: `message/send`, `tasks/send`, `tasks/get`, `tasks/cancel`, `agent/card`).
- **One-Click EPUB3 + Offline HTML5 3D Flipbook Export** (requires local server): Export a single-band EPUB 3.0 `.epub` (with embedded illustrations, `<audio>` narration, cultural facts, and `<details>` quiz reveals), a zero-CDN offline HTML5 3D flipbook `.zip`, or a combined bundle `.zip` containing **both** `3–6` and `7–10` EPUB3 editions plus the dual-age HTML5 flipbook and `compliance_report.json`.

### Architecture (5 Standalone MCP Servers + A2A Orchestrator)

| Module | Role |
| --- | --- |
| `mcp_story/` | Factual web grounding, dual-text story scripting (`full_text` + `image_text`), non-redundant 8-page branching blueprint, cultural facts, and quiz generation |
| `mcp_pre_illustration/` | 8-page `0.65:1` two-panel comic planning, Stage-2 child-safety checks, time-of-day continuity, branch preservation, and reference lookup |
| `mcp_illustration/` | Character-consistent illustration pipeline, zero-text & physical-grounding prompt rules, and multilingual text overlays |
| `mcp_voice/` | Multilingual narration synthesis with Cantonese pronunciation and tone-boundary normalization |
| `mcp_export/` | Standalone packaging & compliance MCP server (`citytales-export`: Stage-3 audit, EPUB 3.0, offline HTML5 flipbook, dual-age bundle) |
| `orchestrator/` | Zero-extra-dependency Python HTTP server (`server.py`), A2A layer (`a2a.py`), parallel 5-MCP pipeline (`pipeline.py`), and exporter engine (`exporter.py`) |
| `index.html`, `js/`, `styles.css` | Frontend 3D Story Isle, 3D book-open animation, interactive reader, and multi-turn co-creation studio UI |

### Quickstart

#### Option 1: Browse the 4 Built-In Stories Directly
Open `index.html` in a modern browser (or serve via any static web server).

#### Option 2: Run the Local Server (Enables One-Click Export & A2A Endpoints)

```bash
pip install pillow httpx
python orchestrator/server.py --open
```

Endpoints available once running:
- App & REST API: `http://127.0.0.1:8787/`
- A2A Agent Card: `http://127.0.0.1:8787/.well-known/agent.json`
- A2A JSON-RPC: `http://127.0.0.1:8787/a2a`

*(Dotfiles such as `.env` are blocked with HTTP `404`.)*

> To enable live AI generation in `+ New Story`, copy `.env.example` to `.env` and supply your own `DEEPSEEK_API_KEY` and `OPENROUTER_API_KEY`. Never commit `.env`.

### Running Automated Tests

```bash
python -m unittest discover -s mcp_story/tests -v
python -m unittest discover -s mcp_pre_illustration/tests -v
python -m unittest discover -s mcp_illustration/tests -v
python -m unittest discover -s mcp_voice/tests -v
python -m unittest discover -s mcp_export/tests -v
python -m unittest discover -s orchestrator/tests -v
```

All 6 test suites (**76 tests total**) pass offline with no API keys.
