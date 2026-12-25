"""CityTales 4-MCP Local Orchestration Pipeline.

Sequentially drives:
  1. MCP: story            (fact grounding + dual-version outline + quiz)
  2. MCP: pre-illustration (8-page 0.65:1 2-panel comic prompts + element refs)
  3. MCP: illustration     (character-consistent PNGs + text overlays)
  4. MCP: voice            (unified narrator 0.92x MP3s, zh-TW -> Cantonese yue)

Supports both in-process `direct` calls (default) and real JSON-RPC 2.0
`stdio` subprocess calls (`--mcp-transport stdio`).
"""

from __future__ import annotations

import copy
import hashlib
from concurrent.futures import ThreadPoolExecutor
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

CUSTOM_STORIES_DIR = PROJECT_ROOT / "generated" / "custom_stories"
BUILTIN_STORY_IDS = frozenset({"cheungchau", "taio", "opera", "tram"})
DEFAULT_CHARACTER_SHEET = PROJECT_ROOT / "generated" / "cheungchau_seedream5" / "character_sheet.jpg"
VALID_SPECIES = ["bauhinia", "flame", "golden", "banyan", "jacaranda", "maple", "blossom"]
DEFAULT_LANGUAGES = ["zh-TW", "zh-CN", "en", "pt"]
STAGE_KEYS = ("story", "pre_illustration", "illustration", "voice")

_INDEX_LOCK = threading.Lock()
_ENV_LOADED = False


def load_local_env(env_path: Optional[Path] = None, force: bool = False) -> None:
    """Load key=value pairs from local `.env` into `os.environ` via setdefault."""
    global _ENV_LOADED
    if _ENV_LOADED and not force and env_path is None:
        return
    path = Path(env_path) if env_path else (PROJECT_ROOT / ".env")
    if path.exists() and path.is_file():
        try:
            for raw_line in path.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                key = k.strip()
                val = v.strip()
                if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
                    val = val[1:-1]
                if key:
                    os.environ.setdefault(key, val)
        except Exception:
            pass
    if env_path is None:
        _ENV_LOADED = True


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_provider_capabilities() -> Dict[str, Any]:
    """Return boolean readiness flags ONLY. Never exposes API key values."""
    load_local_env()
    deepseek_ok = bool(os.getenv("DEEPSEEK_API_KEY", "").strip())
    openrouter_ok = bool(os.getenv("OPENROUTER_API_KEY", "").strip())
    return {
        "deepseek_configured": deepseek_ok,
        "openrouter_configured": openrouter_ok,
        "live_ready": bool(deepseek_ok and openrouter_ok),
        "mcp_servers": [
            "citytales-story",
            "citytales-pre-illustration",
            "citytales-illustration",
            "citytales-voice",
            "citytales-export",
        ],
    }


def _make_story_slug(theme: str) -> str:
    """Create a 100% ASCII-safe filesystem/URL slug prefixed with `custom-`."""
    ascii_part = re.sub(r"[^a-z0-9]+", "-", theme.lower()).strip("-")[:28].strip("-")
    suffix = uuid.uuid4().hex[:6]
    if ascii_part:
        return f"custom-{ascii_part}-{suffix}"
    h = hashlib.sha1(theme.encode("utf-8")).hexdigest()[:4]
    return f"custom-story-{h}-{suffix}"


def _pick_species(theme: str, requested_species: Optional[str]) -> str:
    req = (requested_species or "auto").strip().lower()
    if req in VALID_SPECIES:
        return req
    digest = hashlib.sha256(theme.encode("utf-8")).digest()
    return VALID_SPECIES[digest[0] % len(VALID_SPECIES)]


def _fill_localized(mapping: Any, fallback: str = "") -> Dict[str, str]:
    """Ensure all 4 UI languages have a non-empty string."""
    if isinstance(mapping, str):
        base = mapping.strip() or fallback
        return {lang: base for lang in DEFAULT_LANGUAGES}
    if not isinstance(mapping, dict):
        return {lang: fallback for lang in DEFAULT_LANGUAGES}
    first = ""
    for k in ("zh-TW", "zh-CN", "en", "pt"):
        v = str(mapping.get(k) or "").strip()
        if v:
            first = v
            break
    if not first:
        for v in mapping.values():
            s = str(v or "").strip()
            if s:
                first = s
                break
    default_val = first or fallback
    return {
        lang: (str(mapping.get(lang) or "").strip() or default_val)
        for lang in DEFAULT_LANGUAGES
    }


def _build_default_tags(theme: str, mode: str) -> Dict[str, List[str]]:
    is_custom = mode == "live"
    return {
        "zh-TW": ["自創", "文化", "探索" if is_custom else "體驗"],
        "zh-CN": ["自创", "文化", "探索" if is_custom else "体验"],
        "en": ["Custom", "Heritage", "Explore" if is_custom else "Demo"],
        "pt": ["Criado", "Cultura", "Explorar" if is_custom else "Demo"],
    }


def _voice_langs_for(langs: List[str]) -> List[str]:
    """Map UI language `zh-TW` -> Cantonese `yue` expected by reader.js."""
    out: List[str] = []
    for lang in langs:
        v = "yue" if lang == "zh-TW" else lang
        if v not in out:
            out.append(v)
    return out


def _call_mcp_tool(
    server_module: str,
    tool_name: str,
    arguments: Dict[str, Any],
    transport: str = "direct",
) -> Dict[str, Any]:
    """Call one of the 5 CityTales MCP servers via direct import or JSON-RPC 2.0 stdio."""
    if transport == "stdio":
        return _call_mcp_stdio(server_module, tool_name, arguments)

    if server_module == "mcp_story":
        from mcp_story import server as mod
    elif server_module == "mcp_pre_illustration":
        from mcp_pre_illustration import server as mod
    elif server_module == "mcp_illustration":
        from mcp_illustration import server as mod
    elif server_module == "mcp_voice":
        from mcp_voice import server as mod
    elif server_module == "mcp_export":
        from mcp_export import server as mod
    else:
        raise ValueError(f"Unknown MCP server module: {server_module}")

    fn = getattr(mod, f"tool_{tool_name}", None)
    if fn is None:
        raise ValueError(f"Unknown tool {tool_name} in {server_module}")
    return fn(**arguments)


def _call_mcp_stdio(
    server_module: str,
    tool_name: str,
    arguments: Dict[str, Any],
) -> Dict[str, Any]:
    """Execute a genuine JSON-RPC 2.0 stdio handshake + tools/call against an MCP server."""
    cmd = [sys.executable, "-m", f"{server_module}.server", "--force-fallback"]
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"

    messages = [
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "citytales-orchestrator", "version": "1.0.0"},
            },
        },
        {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}},
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": tool_name, "arguments": arguments},
        },
    ]
    payload = "\n".join(json.dumps(m, ensure_ascii=False) for m in messages) + "\n"

    proc = subprocess.run(
        cmd,
        input=payload,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        cwd=str(PROJECT_ROOT),
        env=env,
        timeout=300,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"MCP stdio server {server_module} exited {proc.returncode}: {proc.stderr.strip()[:400]}"
        )

    call_resp: Optional[Dict[str, Any]] = None
    for line in proc.stdout.splitlines():
        raw = line.strip()
        if not raw:
            continue
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if obj.get("id") == 2:
            call_resp = obj
            break

    if call_resp is None:
        raise RuntimeError(
            f"MCP stdio server {server_module} returned no response for {tool_name}."
        )
    if "error" in call_resp:
        raise RuntimeError(f"MCP error from {server_module}.{tool_name}: {call_resp['error']}")

    result = call_resp.get("result") or {}
    if result.get("isError"):
        content = result.get("content") or []
        err_text = content[0].get("text", "Unknown MCP tool error") if content else "MCP tool error"
        raise RuntimeError(f"{server_module}.{tool_name} failed: {err_text}")

    structured = result.get("structuredContent")
    if isinstance(structured, dict):
        return structured

    content = result.get("content") or []
    if content and isinstance(content[0], dict) and content[0].get("text"):
        return json.loads(content[0]["text"])
    raise RuntimeError(f"{server_module}.{tool_name} returned empty payload.")


def _match_story_page_for_spread(
    sp: Dict[str, Any],
    story_pages: List[Dict[str, Any]],
    src_by_scene: Dict[str, tuple[int, Dict[str, Any]]],
    used_indices: set[int],
) -> Dict[str, Any]:
    """Match a storyboard spread to the best unused page from `story_pages`."""
    scene_id = str(sp.get("source_scene_id") or "")
    if scene_id and scene_id in src_by_scene:
        i, p = src_by_scene[scene_id]
        if i not in used_indices:
            used_indices.add(i)
            return p

    bid = sp.get("branch_id")
    if bid:
        for i, p in enumerate(story_pages):
            if i not in used_indices and p.get("branch_id") == bid:
                used_indices.add(i)
                return p
        return {}

    if scene_id == "story_isle_epilogue":
        # Only use an explicit unused non-branched trailing page; never duplicate Page 6.
        for i, p in enumerate(story_pages):
            if i not in used_indices and not p.get("branch_id"):
                used_indices.add(i)
                return p
        return {}

    for i, p in enumerate(story_pages):
        if i not in used_indices and not p.get("branch_id"):
            used_indices.add(i)
            return p
    return {}


def _align_story_pages_to_storyboard(
    storyboard: Dict[str, Any],
    story: Dict[str, Any],
    langs: List[str],
    prefer_story_text: bool = False,
) -> List[Dict[str, Any]]:
    """Produce an exact 8-page aligned list matching storyboard page_no 1..N.

    When `prefer_story_text=True` (used for the `7-10` variant in dual-age-band mode),
    `story`'s own `full_text` ALWAYS takes priority over the `3-6` storyboard snippet.
    """
    story_pages = list(story.get("pages") or [])
    src_by_scene: Dict[str, tuple[int, Dict[str, Any]]] = {
        str(p.get("scene_id") or ""): (i, p)
        for i, p in enumerate(story_pages)
        if p.get("scene_id")
    }
    used_indices: set[int] = set()
    used_choice_scenes: set[str] = set()
    aligned: List[Dict[str, Any]] = []
    sb_pages = list(storyboard.get("pages") or [])

    def _has_text(d: Any) -> bool:
        return isinstance(d, dict) and any(str(d.get(l) or "").strip() for l in langs)

    for idx, sp in enumerate(sb_pages):
        pno = int(sp.get("page_no") or (idx + 1))
        scene_id = str(sp.get("source_scene_id") or f"p_{pno:02d}")
        if prefer_story_text:
            # Independent 7–10 story keeps its own sequential page order & branch layout
            src = story_pages[idx] if idx < len(story_pages) else {}
            page_branch_id = src.get("branch_id") if isinstance(src, dict) else None
            if isinstance(src, dict) and src.get("scene_id"):
                scene_id = str(src.get("scene_id"))
        else:
            src = _match_story_page_for_spread(sp, story_pages, src_by_scene, used_indices)
            page_branch_id = sp.get("branch_id")

        src_full = src.get("full_text") if isinstance(src, dict) else None
        sb_full = sp.get("narration_snippet")
        if prefer_story_text:
            raw_full = src_full if _has_text(src_full) else (sb_full if _has_text(sb_full) else {})
        else:
            raw_full = sb_full if _has_text(sb_full) else (src_full if _has_text(src_full) else {})
        if not _has_text(raw_full):
            raw_full = src_full or sb_full or sp.get("overlay_text") or {}

        raw_overlay = sp.get("overlay_text") or (src.get("image_text") if isinstance(src, dict) else None) or {}

        choice = None
        raw_choice = src.get("choice") if isinstance(src, dict) else None
        if isinstance(raw_choice, dict) and scene_id not in used_choice_scenes:
            choice = raw_choice
            used_choice_scenes.add(scene_id)
            # Invariant: a choice page must sit on the trunk so branch filtering never hides it
            page_branch_id = None

        aligned.append(
            {
                "page_no": pno,
                "scene_id": scene_id,
                "branch_id": page_branch_id,
                "speaker": "narrator",
                "full_text": _fill_localized(raw_full, str(story.get("theme") or "")),
                "image_text": _fill_localized(raw_overlay, ""),
                "choice": choice,
                "model_cultural_fact": src.get("cultural_fact") if isinstance(src, dict) else None,
            }
        )

    # Normalize branch continuity & guarantee every choice option has a working branch + shared ending
    return _enforce_branch_integrity(aligned, story, langs)


def _enforce_branch_integrity(
    aligned: List[Dict[str, Any]],
    story: Dict[str, Any],
    langs: List[str],
) -> List[Dict[str, Any]]:
    """Guarantee that after any choice page, EVERY option target branch ('A', 'B') exists
    AND at least one shared ending page (branch_id=None) follows the branches so neither
    Branch A nor Branch B can ever jump straight to the quiz.
    """
    c_idx = next((i for i, p in enumerate(aligned) if isinstance(p.get("choice"), dict)), -1)
    if c_idx < 0 or c_idx + 1 >= len(aligned):
        return aligned

    opts = list((aligned[c_idx]["choice"] or {}).get("options") or [])
    req_bids: List[str] = []
    opt_by_bid: Dict[str, Dict[str, Any]] = {}
    for opt in opts:
        if isinstance(opt, dict):
            tb = str(opt.get("target_branch_id") or "").strip()
            if tb and tb not in req_bids:
                req_bids.append(tb)
                opt_by_bid[tb] = opt

    if not req_bids:
        return aligned

    # 1. Ensure trailing ending page(s) sit on the trunk (branch_id=None) so both branches converge
    after_count = len(aligned) - (c_idx + 1)
    if after_count >= 4 and len(req_bids) == 2:
        aligned[-1]["branch_id"] = None
        if after_count >= 4:
            aligned[-2]["branch_id"] = None
    elif after_count >= 3:
        aligned[-1]["branch_id"] = None

    # 2. Check which required branch IDs are present after the choice page
    after = aligned[c_idx + 1 :]
    present_bids = {str(p.get("branch_id") or "") for p in after if p.get("branch_id")}
    story_pages = list(story.get("pages") or [])

    for b_pos, bid in enumerate(req_bids):
        if bid in present_bids:
            continue
        target_idx = c_idx + 1 + b_pos
        if target_idx >= len(aligned) - 1:
            # Never overwrite the final shared ending if we have >=2 pages after choice
            if after_count >= 2:
                target_idx = len(aligned) - 2
            else:
                continue
        # Try recovering an authentic matching branch page from the source story first
        recovered = next(
            (sp for sp in story_pages if isinstance(sp, dict) and str(sp.get("branch_id") or "") == bid),
            None,
        )
        if recovered and isinstance(recovered.get("full_text"), dict):
            aligned[target_idx]["branch_id"] = bid
            aligned[target_idx]["full_text"] = _fill_localized(
                recovered.get("full_text"), str(story.get("theme") or "")
            )
            if recovered.get("image_text"):
                aligned[target_idx]["image_text"] = _fill_localized(recovered.get("image_text"), "")
            if recovered.get("cultural_fact"):
                aligned[target_idx]["model_cultural_fact"] = recovered.get("cultural_fact")
        else:
            # Fallback: construct a clean localized branch scene from the choice option label
            opt_label = (opt_by_bid.get(bid) or {}).get("label") or {}
            lbl_tw = str(opt_label.get("zh-TW") or bid).strip()
            lbl_cn = str(opt_label.get("zh-CN") or lbl_tw).strip()
            lbl_en = str(opt_label.get("en") or bid).strip()
            lbl_pt = str(opt_label.get("pt") or lbl_en).strip()
            aligned[target_idx]["branch_id"] = bid
            aligned[target_idx]["full_text"] = _fill_localized(
                {
                    "zh-TW": f"小包決定{lbl_tw}，包媽媽陪他在旁邊仔細看，還一起分享了剛剛發現的小細節。",
                    "zh-CN": f"小包决定{lbl_cn}，包妈妈陪他在旁边仔细看，还一起分享了刚刚发现的小细节。",
                    "en": f"Ben decides to {lbl_en.lower()}. Mommy Bao stays right beside him as they explore and talk about what they notice.",
                    "pt": f"O Ben decide {lbl_pt.lower()}. A Mamã Bao fica ao lado dele enquanto exploram e conversam sobre o que descobrem.",
                },
                lbl_tw,
            )
            aligned[target_idx]["image_text"] = _fill_localized(
                {"zh-TW": lbl_tw, "zh-CN": lbl_cn, "en": lbl_en, "pt": lbl_pt},
                lbl_tw,
            )
        present_bids.add(bid)

    # 3. Ensure no stray trunk page sits BETWEEN Branch A and Branch B
    after = aligned[c_idx + 1 :]
    if any(p.get("branch_id") == "A" for p in after) and any(p.get("branch_id") == "B" for p in after):
        first_b = next(i for i, p in enumerate(after) if p.get("branch_id") == "B")
        for p in after[:first_b]:
            if p.get("branch_id") is None:
                p["branch_id"] = "A"

    return aligned


_CJK_CHARS_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")


def _is_cjk_text(text: str) -> bool:
    """True when CJK characters make up >= 15% of non-whitespace characters."""
    compact = re.sub(r"\s+", "", text or "")
    if not compact:
        return False
    return (len(_CJK_CHARS_RE.findall(compact)) / len(compact)) >= 0.15


def _localize_source_name(raw_source: str) -> Dict[str, str]:
    """Map raw search provider tags to clean, localized display source names."""
    key = (raw_source or "").strip().lower()
    if "hk_ich" in key or "hkich" in key:
        return {
            "zh-TW": "香港非物質文化遺產資料庫",
            "zh-CN": "香港非物质文化遗产资料库",
            "en": "HK ICH Database",
            "pt": "Base de Dados do PCI de HK",
        }
    if "wikipedia" in key or "wiki" in key:
        return {
            "zh-TW": "維基百科",
            "zh-CN": "维基百科",
            "en": "Wikipedia",
            "pt": "Wikipédia",
        }
    if "duckduckgo" in key or "tavily" in key or "web" in key:
        return {
            "zh-TW": "網絡資料",
            "zh-CN": "网络资料",
            "en": "Web Archive",
            "pt": "Arquivo Web",
        }
    if key == "offline_unverified":
        return {
            "zh-TW": "離線參考",
            "zh-CN": "离线参考",
            "en": "Offline Reference",
            "pt": "Referência Offline",
        }
    clean = (raw_source or "CityTales Archive").strip()[:40]
    return {lang: clean for lang in DEFAULT_LANGUAGES}


def _script_matches_lang(text: str, lang: str) -> bool:
    s = (text or "").strip()
    if not s:
        return False
    is_cjk = _is_cjk_text(s)
    if lang in ("zh-TW", "zh-CN"):
        return is_cjk
    return not is_cjk


def _normalize_model_cultural_fact(raw_fact: Any) -> Optional[Dict[str, Dict[str, str]]]:
    """Validate a model-supplied cultural_fact dict, keeping ONLY script-matched entries."""
    if not isinstance(raw_fact, dict):
        return None
    raw_text = raw_fact.get("text")
    if not isinstance(raw_text, dict):
        return None
    text_out: Dict[str, str] = {}
    for lang in DEFAULT_LANGUAGES:
        val = str(raw_text.get(lang) or "").strip()
        if _script_matches_lang(val, lang):
            text_out[lang] = val[:160] + ("…" if len(val) > 160 else "")
    if not text_out:
        return None
    raw_src = raw_fact.get("source")
    if isinstance(raw_src, dict):
        src_out = {
            lang: (str(raw_src.get(lang) or "").strip() or "CityTales")[:40]
            for lang in DEFAULT_LANGUAGES
        }
    else:
        src_out = _localize_source_name(str(raw_src or "CityTales"))
    return {"text": text_out, "source": src_out}


def _build_cultural_fact(
    page_no: int,
    sources: List[Dict[str, Any]],
    theme: str,
    model_fact: Any = None,
) -> Optional[Dict[str, Any]]:
    """Attach a strictly language-aligned cultural fact card for 7–10 mode pages.

    NEVER puts English text inside `zh-TW`/`zh-CN` or Chinese text inside `en`/`pt`.
    """
    zh_sources = [
        s for s in (sources or [])
        if _is_cjk_text(str(s.get("snippet") or s.get("summary") or s.get("title") or ""))
    ]
    latin_sources = [
        s for s in (sources or [])
        if (str(s.get("snippet") or s.get("summary") or s.get("title") or "").strip())
        and not _is_cjk_text(str(s.get("snippet") or s.get("summary") or s.get("title") or ""))
    ]

    norm_model = _normalize_model_cultural_fact(model_fact)
    text_map: Dict[str, str] = {}
    src_map: Dict[str, str] = {}

    if norm_model:
        text_map.update(norm_model["text"])
        src_map.update(norm_model["source"])

    def _pick_snippet(pool: List[Dict[str, Any]]) -> tuple[str, Dict[str, str]]:
        if not pool:
            return "", {}
        item = pool[(page_no - 1) % len(pool)]
        snip = str(item.get("snippet") or item.get("summary") or item.get("title") or "").strip()
        if len(snip) > 130:
            snip = snip[:127].rstrip() + "…"
        raw_sname = str(item.get("source") or item.get("domain") or "CityTales Archive").strip()
        return snip, _localize_source_name(raw_sname)

    zh_snip, zh_sname = _pick_snippet(zh_sources)
    en_snip, en_sname = _pick_snippet(latin_sources)

    for lang in ("zh-TW", "zh-CN"):
        if not text_map.get(lang):
            text_map[lang] = zh_snip
            if zh_sname:
                src_map[lang] = zh_sname.get(lang, "")
    for lang in ("en", "pt"):
        if not text_map.get(lang):
            text_map[lang] = en_snip
            if en_sname:
                src_map[lang] = en_sname.get(lang, "")

    if not any(v.strip() for v in text_map.values()):
        return None

    for lang in DEFAULT_LANGUAGES:
        text_map.setdefault(lang, "")
        src_map.setdefault(lang, "")

    return {"text": text_map, "source": src_map}


def _relative_url(path: Path) -> str:
    """Return a clean `./generated/...` URL relative to PROJECT_ROOT."""
    try:
        rel = path.resolve().relative_to(PROJECT_ROOT.resolve())
        return "./" + rel.as_posix()
    except ValueError:
        return "./" + path.name


def _assemble_frontend_pages(
    storyboard: Dict[str, Any],
    story: Dict[str, Any],
    slug: str,
    langs: List[str],
    voice_langs: List[str],
    art_dir: Path,
    voice_dir: Path,
    attach_facts: bool = False,
    sources: Optional[List[Dict[str, Any]]] = None,
    age_band: str = "3-6",
    aligned_pages: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """Build frontend `pages` using the EXACT same aligned text synthesized to MP3."""
    if aligned_pages is None:
        aligned_pages = _align_story_pages_to_storyboard(
            storyboard,
            story,
            langs,
            prefer_story_text=(age_band == "7-10"),
        )
    pages: List[Dict[str, Any]] = []

    for ap_item in aligned_pages:
        pno = int(ap_item["page_no"])
        num = f"{pno:02d}"
        scene_id = str(ap_item["scene_id"])

        # Always provide all 4 image URLs (fallback to first available lang file if subset chosen)
        first_lang = langs[0] if langs else "zh-TW"
        images: Dict[str, str] = {}
        for ui_lang in DEFAULT_LANGUAGES:
            target = art_dir / ui_lang / f"page_{num}.png"
            if not target.exists():
                target = art_dir / first_lang / f"page_{num}.png"
            images[ui_lang] = _relative_url(target)

        # Always provide audio map keys expected by reader.js (`yue`, `zh-CN`, `en`, `pt`)
        audio: Dict[str, str] = {}
        first_vlang = voice_langs[0] if voice_langs else "yue"
        for vl in ("yue", "zh-CN", "en", "pt"):
            ap = voice_dir / vl / f"page_{num}.mp3"
            if ap.exists():
                audio[vl] = _relative_url(ap)
            else:
                fb = voice_dir / first_vlang / f"page_{num}.mp3"
                if fb.exists():
                    audio[vl] = _relative_url(fb)

        fact = (
            _build_cultural_fact(
                pno,
                sources or [],
                str(story.get("theme") or ""),
                model_fact=ap_item.get("model_cultural_fact"),
            )
            if attach_facts
            else None
        )

        # Strip internal `yue` mirror key from stored display `full_text` / `image_text`
        full_clean = {l: ap_item["full_text"].get(l, "") for l in DEFAULT_LANGUAGES}
        img_clean = {l: ap_item["image_text"].get(l, "") for l in DEFAULT_LANGUAGES}

        pages.append(
            {
                "page_no": pno,
                "scene_id": scene_id,
                "branch_id": ap_item.get("branch_id"),
                "speaker": "narrator",
                "full_text": full_clean,
                "image_text": img_clean,
                "cultural_fact": fact,
                "choice": ap_item.get("choice"),
                "images": images,
                "audio": audio,
            }
        )
    return pages


def _index_path(output_root: Path) -> Path:
    return output_root / "index.json"


def _write_json_atomic(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _persist_custom_story(
    output_root: Path,
    story_dir: Path,
    story_meta: Dict[str, Any],
    book: Dict[str, Any],
) -> None:
    _write_json_atomic(story_dir / "book.json", {"story": story_meta, "book": book})
    with _INDEX_LOCK:
        idx_p = _index_path(output_root)
        items: List[Dict[str, Any]] = []
        if idx_p.exists():
            try:
                loaded = json.loads(idx_p.read_text(encoding="utf-8"))
                if isinstance(loaded, list):
                    items = [x for x in loaded if isinstance(x, dict) and x.get("id") != story_meta["id"]]
            except Exception:
                items = []
        items.append(
            {
                "id": story_meta["id"],
                "species": story_meta["species"],
                "title": story_meta["title"],
                "created_at": story_meta.get("created_at"),
                "mode": story_meta.get("mode", "mock"),
                "book_json": f"{story_meta['id']}/book.json",
            }
        )
        _write_json_atomic(idx_p, items)


def load_custom_stories(output_root: Optional[Path] = None) -> Dict[str, Any]:
    """Load persisted custom stories & books safely from `index.json`."""
    root = Path(output_root) if output_root else CUSTOM_STORIES_DIR
    idx_p = _index_path(root)
    if not idx_p.exists():
        return {"stories": [], "books": {}}

    try:
        entries = json.loads(idx_p.read_text(encoding="utf-8"))
        if not isinstance(entries, list):
            return {"stories": [], "books": {}}
    except Exception:
        return {"stories": [], "books": {}}

    stories: List[Dict[str, Any]] = []
    books: Dict[str, Any] = {}
    root_resolved = root.resolve()

    for entry in entries:
        if not isinstance(entry, dict):
            continue
        rel = str(entry.get("book_json") or "").strip()
        if not rel:
            continue
        book_path = (root / rel).resolve()
        try:
            book_path.relative_to(root_resolved)
        except ValueError:
            continue
        if not book_path.exists():
            continue
        try:
            payload = json.loads(book_path.read_text(encoding="utf-8"))
            st = payload.get("story")
            bk = payload.get("book")
            if isinstance(st, dict) and isinstance(bk, dict) and st.get("id"):
                stories.append(st)
                books[st["id"]] = bk
        except Exception:
            continue

    return {"stories": stories, "books": books}


def delete_custom_story(story_id: str, output_root: Optional[Path] = None) -> bool:
    """Delete a custom story by id. Protects all 4 built-in stories & blocks traversal."""
    clean_id = (story_id or "").strip()
    if not clean_id:
        raise ValueError("Story ID is required.")
    if clean_id in BUILTIN_STORY_IDS:
        raise ValueError(f"Built-in story '{clean_id}' cannot be deleted.")
    if not re.match(r"^[a-zA-Z0-9_-]+$", clean_id):
        raise ValueError("Invalid story ID.")

    root = (Path(output_root) if output_root else CUSTOM_STORIES_DIR).resolve()
    target = (root / clean_id).resolve()
    try:
        target.relative_to(root)
    except ValueError as exc:
        raise ValueError("Invalid story path.") from exc

    existed = False
    with _INDEX_LOCK:
        idx_p = _index_path(root)
        if idx_p.exists():
            try:
                loaded = json.loads(idx_p.read_text(encoding="utf-8"))
                if isinstance(loaded, list):
                    kept = [x for x in loaded if isinstance(x, dict) and x.get("id") != clean_id]
                    if len(kept) != len(loaded):
                        existed = True
                    _write_json_atomic(idx_p, kept)
            except Exception:
                pass
        if target.exists() and target.is_dir():
            shutil.rmtree(target)
            existed = True
    return existed


def create_story_draft(
    theme: str,
    age_band: str = "both",
    languages: Optional[List[str]] = None,
    include_branch: bool = True,
    mode: str = "auto",
    transport: str = "direct",
) -> Dict[str, Any]:
    """Generate an editable story outline draft + Stage-1 safety audit for multi-turn co-creation."""
    from mcp_story.schema import normalize_languages, scan_story_values_safety

    load_local_env()

    clean_theme = (theme or "").strip()
    if not clean_theme:
        raise ValueError("Theme must not be empty.")
    if len(clean_theme) > 80:
        raise ValueError("Theme must be 80 characters or fewer.")

    clean_age = (age_band or "both").strip().lower()
    if clean_age not in ("3-6", "7-10", "both"):
        raise ValueError("age_band must be '3-6', '7-10', or 'both'.")

    requested_mode = (mode or "auto").strip().lower()
    if requested_mode not in ("auto", "mock", "live"):
        raise ValueError("mode must be 'auto', 'mock', or 'live'.")

    caps = get_provider_capabilities()
    clean_mode = ("live" if caps["live_ready"] else "mock") if requested_mode == "auto" else requested_mode

    clean_transport = (transport or "direct").strip().lower()
    if clean_transport not in ("direct", "stdio"):
        raise ValueError("transport must be 'direct' or 'stdio'.")

    if clean_mode == "live":
        missing = []
        if not caps["deepseek_configured"]:
            missing.append("DEEPSEEK_API_KEY")
        if not caps["openrouter_configured"]:
            missing.append("OPENROUTER_API_KEY")
        if missing:
            raise ValueError(
                f"Live AI mode requires environment variable(s): {', '.join(missing)}."
            )

    langs = normalize_languages(languages if languages else list(DEFAULT_LANGUAGES))
    if not langs:
        langs = list(DEFAULT_LANGUAGES)

    story_provider = "mock" if clean_mode == "mock" else "deepseek"
    search_provider = "mock" if clean_mode == "mock" else "live"
    primary_band = "3-6" if clean_age in ("3-6", "both") else "7-10"

    story = _call_mcp_tool(
        "mcp_story",
        "generate_story_outline",
        {
            "theme": clean_theme,
            "target_languages": langs,
            "age_band": primary_band,
            "include_branch": bool(include_branch),
            "provider": story_provider,
            "use_web_search": True,
            "search_provider": search_provider,
        },
        transport=clean_transport,
    )

    def _ensure_safe(st: Dict[str, Any]) -> Dict[str, Any]:
        rep = scan_story_values_safety(st)
        if rep["passed"] or story_provider == "mock":
            return rep
        flagged_pages = sorted({
            int(m.group(1))
            for f in rep["flags"]
            if (m := re.match(r"page_(\d+)\.", str(f.get("location") or "")))
        })
        for pno in flagged_pages:
            st_upd = _call_mcp_tool(
                "mcp_story",
                "revise_story_section",
                {
                    "story_json": st,
                    "page_no": pno,
                    "instruction": (
                        "Rewrite this page to be 100% child-safe, warm, respectful, and positive "
                        "(no violence, weapons, fear, unsafe climbing/fire, bullying, or adult substances)."
                    ),
                    "provider": story_provider,
                },
                transport=clean_transport,
            )
            st.update(st_upd)
        return scan_story_values_safety(st)

    # Stage-1 Values & Safety Compliance Check (+ live auto-remediation if flagged)
    stage1_primary = _ensure_safe(story)
    stories_map: Dict[str, Dict[str, Any]] = {primary_band: story}
    compliance_map: Dict[str, Dict[str, Any]] = {primary_band: stage1_primary}

    if clean_age == "both":
        from mcp_story.providers import get_provider as get_story_provider

        s_prov = get_story_provider(story_provider)
        primary_sources = (story.get("cultural_sources") or {}).get("sources") or []
        adapted_pages = s_prov.adapt_pages_to_age_band(
            base_pages=copy.deepcopy(story.get("pages") or []),
            theme=clean_theme,
            target_languages=langs,
            target_age_band="7-10",
            cultural_sources=primary_sources,
            terminology=(story.get("cultural_sources") or {}).get("terminology"),
        )
        story_710: Dict[str, Any] = {
            "story_id": f"{story.get('story_id') or 'draft'}-7-10",
            "theme": clean_theme,
            "age_band": "7-10",
            "target_languages": langs,
            "title": copy.deepcopy(story.get("title") or {}),
            "outline": copy.deepcopy(story.get("outline") or {}),
            "pages": adapted_pages,
            "cultural_sources": copy.deepcopy(story.get("cultural_sources") or {}),
        }
        stage1_710 = _ensure_safe(story_710)
        stories_map["7-10"] = story_710
        compliance_map["7-10"] = stage1_710

    return {
        "story": story,
        "stories": stories_map,
        "age_bands": list(stories_map.keys()),
        "stage1_compliance": stage1_primary,
        "stage1_compliance_by_band": compliance_map,
        "primary_band": primary_band,
        "mode": clean_mode,
    }


def validate_story_draft(story: Dict[str, Any]) -> Dict[str, Any]:
    """Run instant zero-API-cost Stage-1 values & safety check on a manually edited draft."""
    from mcp_story.schema import scan_story_values_safety

    if not isinstance(story, dict) or not isinstance(story.get("pages"), list) or not story["pages"]:
        raise ValueError("story must be an object containing a non-empty 'pages' array.")
    return {"stage1_compliance": scan_story_values_safety(story)}


def revise_story_draft_page(
    story: Dict[str, Any],
    page_no: int,
    instruction: str,
    mode: str = "auto",
    transport: str = "direct",
) -> Dict[str, Any]:
    """Revise one page of an editable story draft during multi-turn co-creation."""
    from mcp_story.schema import scan_story_values_safety

    load_local_env()

    if not isinstance(story, dict) or not isinstance(story.get("pages"), list) or not story["pages"]:
        raise ValueError("story must be an object containing a non-empty 'pages' array.")

    try:
        pno = int(page_no)
    except (TypeError, ValueError) as exc:
        raise ValueError("page_no must be an integer.") from exc
    if pno < 1:
        raise ValueError("page_no must be >= 1.")

    clean_instruction = (instruction or "").strip()
    if not clean_instruction:
        raise ValueError("instruction must not be empty.")
    if len(clean_instruction) > 300:
        raise ValueError("instruction must be 300 characters or fewer.")

    requested_mode = (mode or "auto").strip().lower()
    if requested_mode not in ("auto", "mock", "live"):
        raise ValueError("mode must be 'auto', 'mock', or 'live'.")

    caps = get_provider_capabilities()
    clean_mode = ("live" if caps["live_ready"] else "mock") if requested_mode == "auto" else requested_mode

    clean_transport = (transport or "direct").strip().lower()
    if clean_transport not in ("direct", "stdio"):
        raise ValueError("transport must be 'direct' or 'stdio'.")

    if clean_mode == "live" and not caps["deepseek_configured"]:
        raise ValueError("Live AI mode requires environment variable: DEEPSEEK_API_KEY.")

    story_provider = "mock" if clean_mode == "mock" else "deepseek"

    orig_pages_by_no = {
        int(p.get("page_no") or 0): p
        for p in story["pages"]
        if isinstance(p, dict)
    }

    revised_story = _call_mcp_tool(
        "mcp_story",
        "revise_story_section",
        {
            "story_json": copy.deepcopy(story),
            "page_no": pno,
            "instruction": clean_instruction,
            "provider": story_provider,
        },
        transport=clean_transport,
    )

    # Preserve structural metadata (branch_id / choice) if the revision omitted them
    for rp in revised_story.get("pages") or []:
        if not isinstance(rp, dict):
            continue
        rpno = int(rp.get("page_no") or 0)
        orig = orig_pages_by_no.get(rpno)
        if not orig:
            continue
        if "branch_id" not in rp and "branch_id" in orig:
            rp["branch_id"] = orig["branch_id"]
        if not rp.get("choice") and orig.get("choice"):
            rp["choice"] = copy.deepcopy(orig["choice"])

    stage1_report = scan_story_values_safety(revised_story)
    return {
        "story": revised_story,
        "page_no": pno,
        "stage1_compliance": stage1_report,
        "mode": clean_mode,
    }


def run_story_pipeline(
    theme: str,
    age_band: str = "both",
    languages: Optional[List[str]] = None,
    species: str = "auto",
    mode: str = "auto",
    include_branch: bool = True,
    transport: str = "direct",
    output_root: Optional[Path] = None,
    progress_cb: Optional[Callable[[str, str, int, str], None]] = None,
    approved_story: Optional[Dict[str, Any]] = None,
    approved_quiz: Optional[Dict[str, Any]] = None,
    approved_stories: Optional[Dict[str, Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Execute the full 4-MCP pipeline and persist the new storybook.

    `progress_cb(stage_key, status, progress_pct, detail)` is called on each transition.
    """
    from mcp_story.schema import normalize_languages

    load_local_env()

    clean_theme = (theme or "").strip()
    if not clean_theme:
        raise ValueError("Theme must not be empty.")
    if len(clean_theme) > 80:
        raise ValueError("Theme must be 80 characters or fewer.")

    clean_age = (age_band or "both").strip().lower()
    if clean_age not in ("3-6", "7-10", "both"):
        raise ValueError("age_band must be '3-6', '7-10', or 'both'.")

    requested_mode = (mode or "auto").strip().lower()
    if requested_mode not in ("auto", "mock", "live"):
        raise ValueError("mode must be 'auto', 'mock', or 'live'.")

    caps = get_provider_capabilities()
    if requested_mode == "auto":
        clean_mode = "live" if caps["live_ready"] else "mock"
    else:
        clean_mode = requested_mode

    clean_transport = (transport or "direct").strip().lower()
    if clean_transport not in ("direct", "stdio"):
        raise ValueError("transport must be 'direct' or 'stdio'.")

    if clean_mode == "live":
        missing = []
        if not caps["deepseek_configured"]:
            missing.append("DEEPSEEK_API_KEY")
        if not caps["openrouter_configured"]:
            missing.append("OPENROUTER_API_KEY")
        if missing:
            raise ValueError(
                f"Live AI mode requires environment variable(s): {', '.join(missing)}."
            )

    langs = normalize_languages(languages if languages else list(DEFAULT_LANGUAGES))
    if not langs:
        langs = list(DEFAULT_LANGUAGES)
    voice_langs = _voice_langs_for(langs)

    chosen_species = _pick_species(clean_theme, species)
    slug = _make_story_slug(clean_theme)
    root = Path(output_root) if output_root else CUSTOM_STORIES_DIR
    story_dir = root / slug
    refs_dir = story_dir / "refs"
    art_dir = story_dir / "art"
    voice_dir = story_dir / "voice"
    voice_710_dir = story_dir / "voice_7_10"
    story_dir.mkdir(parents=True, exist_ok=True)

    def emit(stage: str, status: str, pct: int, detail: str) -> None:
        if progress_cb:
            progress_cb(stage, status, pct, detail)

    story_provider = "mock" if clean_mode == "mock" else "deepseek"
    search_provider = "mock" if clean_mode == "mock" else "live"
    pre_provider = "mock" if clean_mode == "mock" else "deepseek"
    image_search = "mock" if clean_mode == "mock" else "live"
    illu_provider = "mock" if clean_mode == "mock" else "openrouter"
    voice_provider = "mock" if clean_mode == "mock" else "openrouter"

    primary_band = "3-6" if clean_age in ("3-6", "both") else "7-10"

    # ---------------- Stage 1: MCP: story ---------------- #
    emit("story", "running", 8, f"Generating {primary_band} outline & quiz for 「{clean_theme}」…")
    try:
        def _gen_story_band(band: str) -> tuple[Dict[str, Any], Dict[str, Any]]:
            st = _call_mcp_tool(
                "mcp_story",
                "generate_story_outline",
                {
                    "theme": clean_theme,
                    "target_languages": langs,
                    "age_band": band,
                    "include_branch": bool(include_branch),
                    "provider": story_provider,
                    "use_web_search": True,
                    "search_provider": search_provider,
                },
                transport=clean_transport,
            )
            qz = _call_mcp_tool(
                "mcp_story",
                "generate_story_quiz",
                {
                    "story_json": st,
                    "age_band": band,
                    "provider": story_provider,
                },
                transport=clean_transport,
            )
            return st, qz

        story_710: Optional[Dict[str, Any]] = None
        quiz_710: Optional[Dict[str, Any]] = None
        approved_map = approved_stories if isinstance(approved_stories, dict) else {}
        primary_approved = approved_map.get(primary_band) if isinstance(approved_map.get(primary_band), dict) else approved_story
        approved_710 = approved_map.get("7-10") if (clean_age == "both" and isinstance(approved_map.get("7-10"), dict)) else None
        used_cocreated = False
        if isinstance(primary_approved, dict) and isinstance(primary_approved.get("pages"), list) and primary_approved["pages"]:
            used_cocreated = True
            primary_story = copy.deepcopy(primary_approved)
            if isinstance(approved_quiz, dict) and isinstance(approved_quiz.get("questions"), list):
                primary_quiz = copy.deepcopy(approved_quiz)
            else:
                primary_quiz = _call_mcp_tool(
                    "mcp_story",
                    "generate_story_quiz",
                    {
                        "story_json": primary_story,
                        "age_band": primary_band,
                        "provider": story_provider,
                    },
                    transport=clean_transport,
                )
        else:
            primary_story, primary_quiz = _gen_story_band(primary_band)

        # Stage-1 Values & Safety Compliance Check (+ live auto-remediation if flagged)
        from mcp_story.schema import scan_story_values_safety

        def _ensure_stage1_safe(st: Dict[str, Any]) -> Dict[str, Any]:
            rep = scan_story_values_safety(st)
            if rep["passed"] or story_provider == "mock":
                return rep
            flagged_pages = sorted({
                int(m.group(1))
                for f in rep["flags"]
                if (m := re.match(r"page_(\d+)\.", str(f.get("location") or "")))
            })
            for pno in flagged_pages:
                st_upd = _call_mcp_tool(
                    "mcp_story",
                    "revise_story_section",
                    {
                        "story_json": st,
                        "page_no": pno,
                        "instruction": (
                            "Rewrite this page to be 100% child-safe, warm, respectful, and positive "
                            "(no violence, weapons, fear, unsafe climbing/fire, bullying, or adult substances)."
                        ),
                        "provider": story_provider,
                    },
                    transport=clean_transport,
                )
                st.update(st_upd)
            return scan_story_values_safety(st)

        stage1_primary = _ensure_stage1_safe(primary_story)
        s1_passed = bool(stage1_primary["passed"])

        emit(
            "story",
            "done",
            28,
            f"Ready: {len(primary_story.get('pages') or [])} pages & {len(primary_quiz.get('questions') or [])} quiz Qs"
            + (" (co-created outline)" if used_cocreated else "")
            + (" (dual age bands)" if clean_age == "both" else "")
            + (" · Stage-1 safety ✓" if s1_passed else " · Stage-1 safety flagged"),
        )
    except Exception as exc:
        emit("story", "failed", 8, str(exc))
        raise

    # ---------------- Stage 2: MCP: pre-illustration ---------------- #
    emit("pre_illustration", "running", 34, "Building 8 vertical 0.65:1 2-panel comic prompts…")
    try:
        storyboard = _call_mcp_tool(
            "mcp_pre_illustration",
            "generate_comic_prompts",
            {
                "story_json": primary_story,
                "page_count": 8,
                "provider": pre_provider,
                "strict_safety": False,
                "image_search": image_search,
                "reference_download_dir": str(refs_dir),
            },
            transport=clean_transport,
        )
        # Stage-2 Pre-Illustration Safety Auto-Remediation
        sb_flags = list((storyboard.get("validation") or {}).get("safety_flags") or [])
        if sb_flags and pre_provider != "mock":
            flagged_sb_pages = sorted({int(f["page_no"]) for f in sb_flags if str(f.get("page_no", "")).isdigit()})
            for pno in flagged_sb_pages:
                storyboard = _call_mcp_tool(
                    "mcp_pre_illustration",
                    "revise_comic_page_prompt",
                    {
                        "storyboard_json": storyboard,
                        "page_no": pno,
                        "instruction": (
                            "Keep the scene 100% child-safe behind railings alongside Mommy Bao; "
                            "no climbing high towers/scaffolding, no fire/flames, no sharp items, cheerful warm mood."
                        ),
                        "provider": pre_provider,
                    },
                    transport=clean_transport,
                )
        stage2_report = (storyboard.get("validation") or {}).get("stage2_compliance") or {
            "stage": 2,
            "name": "pre_illustration_safety",
            "passed": len((storyboard.get("validation") or {}).get("safety_flags") or []) == 0,
            "flags": list((storyboard.get("validation") or {}).get("safety_flags") or []),
        }
        sb_count = len(storyboard.get("pages") or [])
        emit(
            "pre_illustration",
            "done",
            52,
            f"Prepared {sb_count} storyboard spreads (0.65:1)"
            + (" · Stage-2 safety ✓" if stage2_report.get("passed") else " · Stage-2 safety warning"),
        )
    except Exception as exc:
        emit("pre_illustration", "failed", 34, str(exc))
        raise

    # ---------------- Stages 3 & 4 IN PARALLEL: illustration || voice ---------------- #
    sb_pages_list = list(storyboard.get("pages") or [])
    ref_sheet = str(DEFAULT_CHARACTER_SHEET) if DEFAULT_CHARACTER_SHEET.exists() else None
    aligned_primary = {
        "story_id": primary_story.get("story_id"),
        "theme": clean_theme,
        "age_band": primary_band,
        "target_languages": voice_langs,
        "pages": _align_story_pages_to_storyboard(
            storyboard,
            primary_story,
            langs,
            prefer_story_text=(primary_band == "7-10" or used_cocreated),
        ),
    }
    for p in aligned_primary["pages"]:
        p["full_text"]["yue"] = p["full_text"].get("zh-TW", "")
        p["image_text"]["yue"] = p["image_text"].get("zh-TW", "")

    has_dual_voice = bool(clean_age == "both")
    aligned_710: Optional[Dict[str, Any]] = None
    if has_dual_voice:
        if isinstance(approved_710, dict) and isinstance(approved_710.get("pages"), list) and approved_710["pages"]:
            story_710 = copy.deepcopy(approved_710)
            _ensure_stage1_safe(story_710)
            adapted_pages = _align_story_pages_to_storyboard(
                storyboard,
                story_710,
                langs,
                prefer_story_text=True,
            )
            # Keep Page-4 choice & branch_id map locked to primary 3-6 spread layout
            for idx, ap in enumerate(adapted_pages):
                if idx < len(aligned_primary["pages"]):
                    ref_p = aligned_primary["pages"][idx]
                    ap["branch_id"] = ref_p.get("branch_id")
                    if ref_p.get("choice") and not ap.get("choice"):
                        ap["choice"] = copy.deepcopy(ref_p["choice"])
            story_710["pages"] = adapted_pages
            story_710.setdefault("story_id", f"{primary_story.get('story_id') or slug}-7-10")
        else:
            from mcp_story.providers import get_provider as get_story_provider

            s_prov = get_story_provider(story_provider)
            primary_sources = (primary_story.get("cultural_sources") or {}).get("sources") or []
            adapted_pages = s_prov.adapt_pages_to_age_band(
                base_pages=aligned_primary["pages"],
                theme=clean_theme,
                target_languages=langs,
                target_age_band="7-10",
                cultural_sources=primary_sources,
                terminology=(primary_story.get("cultural_sources") or {}).get("terminology"),
            )
            story_710 = {
                "story_id": f"{primary_story.get('story_id') or slug}-7-10",
                "theme": clean_theme,
                "age_band": "7-10",
                "target_languages": langs,
                "title": primary_story.get("title") or {},
                "outline": primary_story.get("outline") or {},
                "pages": adapted_pages,
                "cultural_sources": primary_story.get("cultural_sources") or {},
            }
        quiz_710 = _call_mcp_tool(
            "mcp_story",
            "generate_story_quiz",
            {
                "story_json": story_710,
                "age_band": "7-10",
                "provider": story_provider,
            },
            transport=clean_transport,
        )
        aligned_710 = {
            "story_id": story_710["story_id"],
            "theme": clean_theme,
            "age_band": "7-10",
            "target_languages": voice_langs,
            "pages": adapted_pages,
        }
        for p in aligned_710["pages"]:
            p["full_text"]["yue"] = p["full_text"].get("zh-TW", "")
            p["image_text"]["yue"] = p["image_text"].get("zh-TW", "")

    prog_lock = threading.Lock()
    illu_frac = 0.0
    voice_frac = 0.0
    voice_done_clips = {"primary": 0, "710": 0}
    total_primary_clips = max(1, len(aligned_primary["pages"]) * len(voice_langs))
    total_710_clips = (len(aligned_710["pages"]) * len(voice_langs)) if aligned_710 else 0
    total_all_clips = max(1, total_primary_clips + total_710_clips)

    def _overall_pct() -> int:
        return min(96, 52 + int(illu_frac * 23) + int(voice_frac * 21))

    # Emit running for BOTH stages immediately so UI shows concurrent execution
    emit("illustration", "running", 52, f"Illustrating {len(sb_pages_list)} pages × {len(langs)} langs in parallel…")
    emit("voice", "running", 52, f"Synthesizing narration ({', '.join(voice_langs)}) in parallel…")

    def _run_illustration_stage() -> None:
        nonlocal illu_frac
        try:
            if clean_transport == "direct":
                from mcp_illustration.server import tool_generate_book_illustrations

                def _on_illu_progress(done: int, total: int, _pno: int) -> None:
                    nonlocal illu_frac
                    with prog_lock:
                        illu_frac = done / max(1, total)
                        pct = _overall_pct()
                    emit("illustration", "running", pct, f"Illustrated {done}/{total} pages…")

                illu_manifest = tool_generate_book_illustrations(
                    storyboard_json=storyboard,
                    reference_sheet_path=ref_sheet,
                    output_dir=str(art_dir),
                    languages=langs,
                    provider=illu_provider,
                    max_workers=2,
                    progress_cb=_on_illu_progress,
                )
            else:
                illu_manifest = _call_mcp_tool(
                    "mcp_illustration",
                    "generate_book_illustrations",
                    {
                        "storyboard_json": storyboard,
                        "reference_sheet_path": ref_sheet,
                        "output_dir": str(art_dir),
                        "languages": langs,
                        "provider": illu_provider,
                        "max_workers": 2,
                    },
                    transport="stdio",
                )
            with prog_lock:
                illu_frac = 1.0
                pct = _overall_pct()
            emit("illustration", "done", pct, f"Rendered {illu_manifest.get('pages_generated', len(sb_pages_list))} pages in parallel.")
        except Exception as exc:
            with prog_lock:
                pct = _overall_pct()
            emit("illustration", "failed", pct, str(exc))
            raise

    def _run_voice_stage() -> None:
        nonlocal voice_frac
        try:
            if clean_transport == "direct":
                from mcp_voice.server import tool_synthesize_story_narration

                def _make_voice_cb(bucket: str) -> Callable[[int, int, int, str], None]:
                    def _cb(done: int, _total: int, _pno: int, _lang: str) -> None:
                        nonlocal voice_frac
                        with prog_lock:
                            voice_done_clips[bucket] = done
                            agg_done = voice_done_clips["primary"] + voice_done_clips["710"]
                            voice_frac = min(1.0, agg_done / total_all_clips)
                            pct = _overall_pct()
                        emit("voice", "running", pct, f"Synthesized {agg_done}/{total_all_clips} narration clips…")
                    return _cb

                if has_dual_voice and aligned_710 is not None:
                    with ThreadPoolExecutor(max_workers=2) as vpool:
                        fp = vpool.submit(
                            tool_synthesize_story_narration,
                            aligned_primary,
                            str(voice_dir),
                            voice_langs,
                            "full_text",
                            None,
                            voice_provider,
                            "qwen/qwen-audio-3.1-tts-flash",
                            False,
                            None,
                            1,
                            _make_voice_cb("primary"),
                        )
                        f7 = vpool.submit(
                            tool_synthesize_story_narration,
                            aligned_710,
                            str(voice_710_dir),
                            voice_langs,
                            "full_text",
                            None,
                            voice_provider,
                            "qwen/qwen-audio-3.1-tts-flash",
                            False,
                            None,
                            1,
                            _make_voice_cb("710"),
                        )
                        voice_manifest = fp.result()
                        f7.result()
                else:
                    voice_manifest = tool_synthesize_story_narration(
                        story_json=aligned_primary,
                        output_dir=str(voice_dir),
                        languages=voice_langs,
                        text_source="full_text",
                        provider=voice_provider,
                        max_workers=2,
                        progress_cb=_make_voice_cb("primary"),
                    )
                voice_count = int(voice_manifest.get("pages_synthesized", len(aligned_primary["pages"])))
            else:
                if has_dual_voice and aligned_710 is not None:
                    with ThreadPoolExecutor(max_workers=2) as vpool:
                        fp = vpool.submit(
                            _call_mcp_tool,
                            "mcp_voice",
                            "synthesize_story_narration",
                            {
                                "story_json": aligned_primary,
                                "output_dir": str(voice_dir),
                                "languages": voice_langs,
                                "text_source": "full_text",
                                "provider": voice_provider,
                                "max_workers": 1,
                            },
                            "stdio",
                        )
                        f7 = vpool.submit(
                            _call_mcp_tool,
                            "mcp_voice",
                            "synthesize_story_narration",
                            {
                                "story_json": aligned_710,
                                "output_dir": str(voice_710_dir),
                                "languages": voice_langs,
                                "text_source": "full_text",
                                "provider": voice_provider,
                                "max_workers": 1,
                            },
                            "stdio",
                        )
                        voice_manifest = fp.result()
                        f7.result()
                else:
                    voice_manifest = _call_mcp_tool(
                        "mcp_voice",
                        "synthesize_story_narration",
                        {
                            "story_json": aligned_primary,
                            "output_dir": str(voice_dir),
                            "languages": voice_langs,
                            "text_source": "full_text",
                            "provider": voice_provider,
                            "max_workers": 2,
                        },
                        transport="stdio",
                    )
                voice_count = int(voice_manifest.get("pages_synthesized", 8))

            with prog_lock:
                voice_frac = 1.0
                pct = _overall_pct()
            emit("voice", "done", pct, f"Synthesized {voice_count} narration pages in parallel (0.92×).")
        except Exception as exc:
            with prog_lock:
                pct = _overall_pct()
            emit("voice", "failed", pct, str(exc))
            raise

    with ThreadPoolExecutor(max_workers=2) as stage_pool:
        illu_fut = stage_pool.submit(_run_illustration_stage)
        voice_fut = stage_pool.submit(_run_voice_stage)
        # Wait for both stages to finish before assembling book.json & index.json
        illu_fut.result()
        voice_fut.result()

    # ---------------- Assemble & Persist ---------------- #
    sources = (primary_story.get("cultural_sources") or {}).get("sources") or []
    created_at = _now_iso()
    title_map = _fill_localized(primary_story.get("title"), clean_theme)

    primary_pages = _assemble_frontend_pages(
        storyboard=storyboard,
        story=primary_story,
        slug=slug,
        langs=langs,
        voice_langs=voice_langs,
        art_dir=art_dir,
        voice_dir=voice_dir,
        attach_facts=(primary_band == "7-10"),
        sources=sources,
        age_band=primary_band,
        aligned_pages=aligned_primary["pages"],
    )

    variants: Dict[str, Any] = {
        primary_band: {"pages": primary_pages, "quiz": primary_quiz}
    }
    age_bands_out = [primary_band]

    if clean_age == "both" and story_710 is not None and quiz_710 is not None and aligned_710 is not None:
        sources_710 = (story_710.get("cultural_sources") or {}).get("sources") or sources
        pages_710 = _assemble_frontend_pages(
            storyboard=storyboard,
            story=story_710,
            slug=slug,
            langs=langs,
            voice_langs=voice_langs,
            art_dir=art_dir,
            voice_dir=voice_710_dir,
            attach_facts=True,
            sources=sources_710,
            age_band="7-10",
            aligned_pages=aligned_710["pages"],
        )
        variants["7-10"] = {"pages": pages_710, "quiz": quiz_710}
        age_bands_out = ["3-6", "7-10"]

    book: Dict[str, Any] = {
        "id": slug,
        "story_id": primary_story.get("story_id") or slug,
        "theme": clean_theme,
        "title": title_map,
        "outline": primary_story.get("outline") or {},
        "target_languages": langs,
        "age_bands": age_bands_out,
        "has_illustrations": True,
        "has_audio": True,
        "pages": primary_pages,
        "quiz": primary_quiz,
        "variants": variants,
        "cultural_sources": sources,
        "created_at": created_at,
        "generation_mode": clean_mode,
        "custom": True,
    }

    # Stage-3 Final Pre-Export Compliance Report (Stage 1 + Stage 2 + Stage 3)
    from orchestrator.exporter import run_stage3_export_compliance

    book["compliance"] = {
        "stages": {
            "stage_1_post_story": stage1_primary,
            "stage_2_pre_illustration": stage2_report,
        }
    }
    book["compliance"] = run_stage3_export_compliance(
        book,
        lang=langs[0] if langs else "zh-TW",
        age_band=primary_band,
        static_dir=PROJECT_ROOT,
        custom_stories_dir=root,
    )

    story_meta: Dict[str, Any] = {
        "id": slug,
        "species": chosen_species,
        "title": title_map,
        "tags": _build_default_tags(clean_theme, clean_mode),
        "custom": True,
        "created_at": created_at,
        "mode": clean_mode,
    }

    _persist_custom_story(root, story_dir, story_meta, book)
    return {"story": story_meta, "book": book}


class JobManager:
    """Thread-safe in-memory background job tracker for live 4-stage polling."""

    def __init__(self, output_root: Optional[Path] = None, default_transport: str = "direct") -> None:
        self._lock = threading.Lock()
        self._jobs: Dict[str, Dict[str, Any]] = {}
        self.output_root = Path(output_root) if output_root else CUSTOM_STORIES_DIR
        self.default_transport = default_transport

    def start_job(self, params: Dict[str, Any]) -> Dict[str, Any]:
        job_id = uuid.uuid4().hex
        now = _now_iso()
        job: Dict[str, Any] = {
            "job_id": job_id,
            "theme": params["theme"],
            "age_band": params.get("age_band", "both"),
            "languages": params.get("languages", list(DEFAULT_LANGUAGES)),
            "species": params.get("species", "auto"),
            "mode": params.get("mode", "auto"),
            "transport": params.get("transport") or self.default_transport,
            "status": "queued",
            "progress_pct": 0,
            "stages": {
                k: {"status": "pending", "detail": ""} for k in STAGE_KEYS
            },
            "logs": [],
            "result": None,
            "error": None,
            "created_at": now,
            "updated_at": now,
        }
        with self._lock:
            self._jobs[job_id] = job

        worker = threading.Thread(
            target=self._run_worker,
            args=(job_id, params),
            name=f"citytales-job-{job_id[:8]}",
            daemon=True,
        )
        worker.start()
        return self.get_job(job_id) or job

    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return None
            return json.loads(json.dumps(job, ensure_ascii=False))

    def _update(self, job_id: str, stage: str, status: str, pct: int, detail: str) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return
            job["status"] = "running"
            job["progress_pct"] = max(job["progress_pct"], int(pct))
            if stage in job["stages"]:
                job["stages"][stage] = {"status": status, "detail": detail}
            job["logs"].append({"ts": _now_iso(), "stage": stage, "status": status, "detail": detail})
            job["updated_at"] = _now_iso()

    def _run_worker(self, job_id: str, params: Dict[str, Any]) -> None:
        try:
            with self._lock:
                if job_id in self._jobs:
                    self._jobs[job_id]["status"] = "running"
                    self._jobs[job_id]["updated_at"] = _now_iso()

            result = run_story_pipeline(
                theme=params["theme"],
                age_band=params.get("age_band", "both"),
                languages=params.get("languages"),
                species=params.get("species", "auto"),
                mode=params.get("mode", "auto"),
                include_branch=bool(params.get("include_branch", True)),
                transport=params.get("transport") or self.default_transport,
                output_root=self.output_root,
                progress_cb=lambda st, status, pct, detail: self._update(job_id, st, status, pct, detail),
                approved_story=params.get("approved_story"),
                approved_quiz=params.get("approved_quiz"),
                approved_stories=params.get("approved_stories"),
            )
            with self._lock:
                job = self._jobs.get(job_id)
                if job:
                    job["status"] = "completed"
                    job["progress_pct"] = 100
                    job["result"] = result
                    job["updated_at"] = _now_iso()
        except Exception as exc:
            with self._lock:
                job = self._jobs.get(job_id)
                if job:
                    job["status"] = "failed"
                    job["error"] = str(exc)
                    job["updated_at"] = _now_iso()
