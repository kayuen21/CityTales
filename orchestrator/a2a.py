"""CityTales Agent2Agent (A2A) Protocol Layer.

Zero external dependencies (Python 3.12 stdlib only).
Implements:
  - Agent Card discovery (`/.well-known/agent.json` & `/.well-known/agent-card.json`)
  - JSON-RPC 2.0 A2A endpoint (`POST /a2a`):
      * `message/send` & `tasks/send` (v0.2 alias)
      * `tasks/get`
      * `tasks/cancel`
      * `agent/card`

Routes tasks across the 5 standalone CityTales MCP servers (`citytales-story`,
`citytales-pre-illustration`, `citytales-illustration`, `citytales-voice`,
`citytales-export`) and the existing `JobManager`.
"""

from __future__ import annotations

import copy
import json
import re
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from . import __version__
from .exporter import (
    SUPPORTED_AGE_BANDS,
    SUPPORTED_FORMATS,
    SUPPORTED_LANGS,
    load_book_for_export,
)
from .pipeline import (
    BUILTIN_STORY_IDS,
    DEFAULT_LANGUAGES,
    JobManager,
    _call_mcp_tool,
    get_provider_capabilities,
    load_custom_stories,
    load_local_env,
)

A2A_PROTOCOL_VERSION = "0.3.0"
A2A_AGENT_NAME = "CityTales · 童畫香江 HarbourTales"

# Standard JSON-RPC 2.0 + A2A error codes
ERR_PARSE = -32700
ERR_INVALID_REQUEST = -32600
ERR_METHOD_NOT_FOUND = -32601
ERR_INVALID_PARAMS = -32602
ERR_INTERNAL = -32603
ERR_TASK_NOT_FOUND = -32001
ERR_TASK_NOT_CANCELABLE = -32002

_TERMINAL_STATES = {"completed", "failed", "canceled"}

_SKILL_ALIASES = {
    "create_storybook": "create_storybook",
    "create": "create_storybook",
    "generate": "create_storybook",
    "generate_story": "create_storybook",
    "list_storybooks": "list_storybooks",
    "list": "list_storybooks",
    "list_stories": "list_storybooks",
    "validate_compliance": "validate_compliance",
    "compliance": "validate_compliance",
    "audit": "validate_compliance",
    "check_compliance": "validate_compliance",
    "export_storybook": "export_storybook",
    "export": "export_storybook",
    "package": "export_storybook",
    "revise_story_page": "revise_story_page",
    "revise": "revise_story_page",
    "revise_page": "revise_story_page",
}

_STORY_ID_RE = re.compile(r"\b(cheungchau|taio|opera|tram|custom-[a-z0-9_-]+)\b", re.IGNORECASE)
_PAGE_NO_RE = re.compile(r"(?:page|第)\s*(\d+)\s*(?:頁|页)?", re.IGNORECASE)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _jsonrpc_ok(req_id: Any, result: Any) -> Dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _jsonrpc_error(
    req_id: Any,
    code: int,
    message: str,
    data: Any = None,
) -> Dict[str, Any]:
    err: Dict[str, Any] = {"code": code, "message": message}
    if data is not None:
        err["data"] = data
    return {"jsonrpc": "2.0", "id": req_id, "error": err}


def _normalize_base_url(base_url: str) -> str:
    clean = (base_url or "").strip().rstrip("/")
    return clean or "http://127.0.0.1:8787"


def build_agent_card(base_url: str) -> Dict[str, Any]:
    """Build a spec-compliant A2A Agent Card without ever leaking API keys."""
    clean_base = _normalize_base_url(base_url)
    caps = get_provider_capabilities()

    return {
        "name": A2A_AGENT_NAME,
        "description": (
            "Multilingual (zh-TW / zh-CN / en / pt) AI children's interactive city-culture "
            "storybook orchestrator covering ages 3–6 and 7–10. Powered by 5 standalone MCP "
            "servers (story, pre-illustration, illustration, voice, export) with 3-stage "
            "values & safety compliance."
        ),
        "url": f"{clean_base}/a2a",
        "version": __version__,
        "protocolVersion": A2A_PROTOCOL_VERSION,
        "provider": {
            "organization": "童畫香江 HarbourTales (AC-EC-1107)",
            "url": clean_base,
        },
        "capabilities": {
            "streaming": False,
            "pushNotifications": False,
            "stateTransitionHistory": True,
        },
        "defaultInputModes": ["text/plain", "application/json"],
        "defaultOutputModes": ["application/json", "text/plain"],
        "skills": [
            {
                "id": "create_storybook",
                "name": "Create Interactive Storybook",
                "description": (
                    "End-to-end 5-MCP orchestration generating a dual-age (3–6 & 7–10) "
                    "multilingual illustrated picture book with narration audio, cultural "
                    "facts, branching choice, quiz, and 3-stage values & safety compliance."
                ),
                "tags": ["storytelling", "education", "multilingual", "heritage", "mcp"],
                "examples": [
                    "Create a bilingual storybook about 天星小輪 for ages 3-6 and 7-10",
                    "大坑舞火龍",
                ],
                "inputModes": ["text/plain", "application/json"],
                "outputModes": ["application/json", "text/plain"],
            },
            {
                "id": "list_storybooks",
                "name": "List Storybooks",
                "description": (
                    "List all 4 built-in Hong Kong cultural heritage storybooks "
                    "(cheungchau, taio, opera, tram) plus any custom generated stories."
                ),
                "tags": ["catalog", "stories", "listing"],
                "examples": ["list all stories", "列出所有故事"],
                "inputModes": ["text/plain", "application/json"],
                "outputModes": ["application/json", "text/plain"],
            },
            {
                "id": "validate_compliance",
                "name": "Validate 3-Stage Compliance",
                "description": (
                    "Run the 3-Stage Values & Safety Compliance audit (post-story, "
                    "pre-illustration, and pre-export asset/quiz/EPUB3-XML validation) "
                    "via mcp_export."
                ),
                "tags": ["compliance", "safety", "audit", "epub3"],
                "examples": [
                    "Check compliance for cheungchau",
                    "檢查 cheungchau 合規報告",
                ],
                "inputModes": ["text/plain", "application/json"],
                "outputModes": ["application/json", "text/plain"],
            },
            {
                "id": "export_storybook",
                "name": "Export EPUB3 / HTML5 Flipbook",
                "description": (
                    "Package a storybook into a dual-age EPUB3 + offline HTML5 3D Flipbook "
                    "bundle ZIP, a standalone EPUB 3.0 file, or an offline HTML5 ZIP via mcp_export."
                ),
                "tags": ["export", "epub3", "html5", "flipbook", "publishing"],
                "examples": [
                    "Export cheungchau as bundle",
                    "導出 tram 的 EPUB3",
                ],
                "inputModes": ["text/plain", "application/json"],
                "outputModes": ["application/json", "text/plain"],
            },
            {
                "id": "revise_story_page",
                "name": "Revise Story Page (Co-Creation)",
                "description": (
                    "Multi-turn story co-creation: revise a specific page's full narration "
                    "text and short image caption via mcp_story."
                ),
                "tags": ["co-creation", "revision", "editing", "mcp-story"],
                "examples": [
                    "Revise page 1 of cheungchau to sound warmer",
                    "修改 cheungchau 第 1 頁，語氣更溫暖",
                ],
                "inputModes": ["text/plain", "application/json"],
                "outputModes": ["application/json", "text/plain"],
            },
        ],
        "metadata": {
            "competition_id": "AC-EC-1107",
            "team": "童畫香江 HarbourTales",
            "mcp_servers": caps["mcp_servers"],
            "live_ready": caps["live_ready"],
            "supported_languages": list(SUPPORTED_LANGS),
            "supported_age_bands": list(SUPPORTED_AGE_BANDS),
        },
    }


def _make_agent_message(text: str, data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    parts: List[Dict[str, Any]] = [{"kind": "text", "text": text}]
    if data is not None:
        parts.append({"kind": "data", "data": data})
    return {
        "role": "agent",
        "messageId": uuid.uuid4().hex,
        "kind": "message",
        "parts": parts,
    }


def _make_artifact(name: str, text: str, data: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "artifactId": uuid.uuid4().hex,
        "name": name,
        "parts": [
            {"kind": "text", "text": text},
            {"kind": "data", "data": data},
        ],
    }


class A2AHandler:
    """Thread-safe A2A JSON-RPC 2.0 handler backed by JobManager & 5 MCP servers."""

    def __init__(
        self,
        jobs: JobManager,
        static_dir: Path,
        custom_stories_dir: Path,
        default_transport: str = "direct",
    ) -> None:
        self.jobs = jobs
        self.static_dir = Path(static_dir)
        self.custom_stories_dir = Path(custom_stories_dir)
        self.default_transport = default_transport
        self._lock = threading.Lock()
        self._tasks: Dict[str, Dict[str, Any]] = {}

    # ---------------- Intent Extraction ---------------- #

    def _extract_intent(self, params: Dict[str, Any]) -> Tuple[str, Dict[str, Any], str, Optional[Dict[str, Any]]]:
        message = params.get("message")
        if not isinstance(message, dict):
            raise ValueError("params.message must be an object.")
        parts = message.get("parts")
        if not isinstance(parts, list) or not parts:
            raise ValueError("params.message.parts must be a non-empty array.")

        text_chunks: List[str] = []
        data_args: Dict[str, Any] = {}
        for part in parts:
            if not isinstance(part, dict):
                continue
            kind = str(part.get("kind") or part.get("type") or "").strip().lower()
            if kind == "text" or ("text" in part and kind == ""):
                txt = str(part.get("text") or "").strip()
                if txt:
                    text_chunks.append(txt)
            elif kind == "data" or ("data" in part and isinstance(part.get("data"), dict)):
                d = part.get("data")
                if isinstance(d, dict):
                    data_args.update(d)

        text_prompt = " ".join(text_chunks).strip()

        # 1. Explicit skill / action field
        raw_skill = str(data_args.get("skill") or data_args.get("action") or "").strip().lower()
        if raw_skill:
            mapped = _SKILL_ALIASES.get(raw_skill)
            if not mapped:
                raise ValueError(f"Unknown A2A skill '{raw_skill}'.")
            return mapped, data_args, text_prompt, message

        # 2. Natural-language routing from text prompt
        lower = text_prompt.lower()
        sid_match = _STORY_ID_RE.search(text_prompt)
        matched_sid = sid_match.group(1) if sid_match else None

        if any(k in lower for k in ("list", "stories", "列出", "所有故事")):
            return "list_storybooks", data_args, text_prompt, message

        if any(k in lower for k in ("compliance", "合規", "安全")) and (matched_sid or data_args.get("story_id")):
            if matched_sid and not data_args.get("story_id"):
                data_args["story_id"] = matched_sid
            return "validate_compliance", data_args, text_prompt, message

        if any(k in lower for k in ("export", "導出", "epub", "html5", "bundle")) and (matched_sid or data_args.get("story_id")):
            if matched_sid and not data_args.get("story_id"):
                data_args["story_id"] = matched_sid
            if "format" not in data_args:
                if "epub" in lower and "bundle" not in lower:
                    data_args["format"] = "epub"
                elif "html5" in lower and "bundle" not in lower:
                    data_args["format"] = "html5"
                else:
                    data_args["format"] = "bundle"
            return "export_storybook", data_args, text_prompt, message

        if any(k in lower for k in ("revise", "修改", "改寫")) and (
            "page" in lower or "頁" in text_prompt or "页" in text_prompt
        ):
            if matched_sid and not data_args.get("story_id"):
                data_args["story_id"] = matched_sid
            if "page_no" not in data_args:
                pm = _PAGE_NO_RE.search(text_prompt)
                if pm:
                    data_args["page_no"] = int(pm.group(1))
            if "instruction" not in data_args:
                data_args["instruction"] = text_prompt
            return "revise_story_page", data_args, text_prompt, message

        # Default: create_storybook
        if not data_args.get("theme") and text_prompt:
            data_args["theme"] = text_prompt
        return "create_storybook", data_args, text_prompt, message

    # ---------------- Task Projection ---------------- #

    def _project_task(
        self,
        record: Dict[str, Any],
        base_url: str,
        history_length: Optional[int] = None,
    ) -> Dict[str, Any]:
        clean_base = _normalize_base_url(base_url)
        rec = copy.deepcopy(record)
        job_id = rec.get("job_id")

        if job_id and not rec.get("canceled"):
            job = self.jobs.get_job(job_id)
            if job is not None:
                j_status = str(job.get("status") or "queued")
                state_map = {
                    "queued": "submitted",
                    "running": "working",
                    "completed": "completed",
                    "failed": "failed",
                }
                state = state_map.get(j_status, "working")
                rec["metadata"]["job_id"] = job_id
                rec["metadata"]["progress_pct"] = job.get("progress_pct", 0)
                rec["metadata"]["stages"] = job.get("stages", {})

                if state == "completed" and isinstance(job.get("result"), dict):
                    res = job["result"]
                    story = res.get("story") or {}
                    book = res.get("book") or {}
                    sid = str(story.get("id") or book.get("id") or "")
                    summary = {
                        "story": story,
                        "book": {
                            "id": sid,
                            "title": book.get("title"),
                            "age_bands": book.get("age_bands"),
                            "target_languages": book.get("target_languages"),
                            "pages_count": len(book.get("pages") or []),
                        },
                        "compliance": book.get("compliance"),
                        "export_urls": {
                            "bundle": f"{clean_base}/api/stories/{sid}/export?format=bundle",
                            "epub": f"{clean_base}/api/stories/{sid}/export?format=epub",
                            "html5": f"{clean_base}/api/stories/{sid}/export?format=html5",
                            "compliance": f"{clean_base}/api/stories/{sid}/compliance",
                        } if sid else {},
                    }
                    rec["status"] = {
                        "state": "completed",
                        "message": _make_agent_message(f"Storybook '{sid}' created successfully."),
                        "timestamp": job.get("updated_at") or _now_iso(),
                    }
                    rec["artifacts"] = [_make_artifact("storybook_result", f"Created storybook: {sid}", summary)]
                elif state == "failed":
                    err_msg = str(job.get("error") or "Storybook generation failed.")
                    rec["status"] = {
                        "state": "failed",
                        "message": _make_agent_message(err_msg),
                        "timestamp": job.get("updated_at") or _now_iso(),
                    }
                else:
                    pct = int(job.get("progress_pct") or 0)
                    rec["status"] = {
                        "state": state,
                        "message": _make_agent_message(f"Storybook job {job_id} is {j_status} ({pct}%)."),
                        "timestamp": job.get("updated_at") or _now_iso(),
                    }
        elif rec.get("canceled"):
            rec["status"] = {
                "state": "canceled",
                "message": _make_agent_message("Task canceled by client."),
                "timestamp": rec.get("canceled_at") or _now_iso(),
            }

        history = rec.get("history") or []
        if isinstance(history_length, int) and history_length >= 0:
            history = history[-history_length:] if history_length > 0 else []

        return {
            "id": rec["id"],
            "contextId": rec["contextId"],
            "kind": "task",
            "status": rec["status"],
            "artifacts": rec.get("artifacts") or [],
            "history": history,
            "metadata": rec.get("metadata") or {},
        }

    # ---------------- Skill Implementations ---------------- #

    def _run_list_storybooks(self) -> Tuple[str, List[Dict[str, Any]], Dict[str, Any]]:
        items: List[Dict[str, Any]] = []
        for sid in sorted(BUILTIN_STORY_IDS):
            book = load_book_for_export(
                sid,
                static_dir=self.static_dir,
                custom_stories_dir=self.custom_stories_dir,
            )
            if book is None:
                continue
            items.append(
                {
                    "id": sid,
                    "title": book.get("title"),
                    "age_bands": book.get("age_bands") or list(SUPPORTED_AGE_BANDS),
                    "target_languages": book.get("target_languages") or list(SUPPORTED_LANGS),
                    "builtin": True,
                }
            )
        custom = load_custom_stories(self.custom_stories_dir)
        for meta in custom.get("stories") or []:
            entry = dict(meta)
            entry["builtin"] = False
            items.append(entry)

        msg = f"Found {len(items)} storybook(s)."
        artifacts = [_make_artifact("storybooks", msg, {"count": len(items), "stories": items})]
        return msg, artifacts, {"count": len(items)}

    def _run_validate_compliance(self, args: Dict[str, Any]) -> Tuple[str, List[Dict[str, Any]], Dict[str, Any]]:
        story_id = str(args.get("story_id") or "").strip()
        if not story_id and args.get("book_json") is None:
            raise ValueError("validate_compliance requires 'story_id' or 'book_json'.")
        lang = str(args.get("lang") or "zh-TW").strip()
        if lang not in SUPPORTED_LANGS:
            lang = "zh-TW"
        age_band = str(args.get("age_band") or "3-6").strip()
        if age_band not in SUPPORTED_AGE_BANDS:
            age_band = "3-6"
        check_epub_xml = bool(args.get("check_epub_xml", True))

        report = _call_mcp_tool(
            "mcp_export",
            "validate_export_compliance",
            {
                "story_id": story_id or None,
                "book_json": args.get("book_json"),
                "lang": lang,
                "age_band": age_band,
                "check_epub_xml": check_epub_xml,
                "static_dir": str(self.static_dir),
                "custom_stories_dir": str(self.custom_stories_dir),
            },
            transport=self.default_transport,
        )
        passed = bool(report.get("overall_passed"))
        msg = f"Compliance audit for '{story_id or 'custom'}': {'PASSED' if passed else 'FAILED'}."
        artifacts = [_make_artifact("compliance_report", msg, report)]
        return msg, artifacts, {"overall_passed": passed, "story_id": report.get("story_id")}

    def _run_export_storybook(
        self,
        args: Dict[str, Any],
        base_url: str,
    ) -> Tuple[str, List[Dict[str, Any]], Dict[str, Any]]:
        clean_base = _normalize_base_url(base_url)
        story_id = str(args.get("story_id") or "").strip()
        if not story_id and args.get("book_json") is None:
            raise ValueError("export_storybook requires 'story_id' or 'book_json'.")
        fmt = str(args.get("format") or "bundle").strip().lower()
        if fmt not in SUPPORTED_FORMATS:
            raise ValueError(f"Unsupported format '{fmt}'. Expected one of: {', '.join(SUPPORTED_FORMATS)}.")
        lang = str(args.get("lang") or "zh-TW").strip()
        if lang not in SUPPORTED_LANGS:
            lang = "zh-TW"
        age_band = str(args.get("age_band") or "3-6").strip()
        if age_band not in SUPPORTED_AGE_BANDS:
            age_band = "3-6"

        tool_map = {
            "bundle": "export_bundle",
            "epub": "export_epub3",
            "html5": "export_html5_flipbook",
        }
        tool_args: Dict[str, Any] = {
            "story_id": story_id or None,
            "book_json": args.get("book_json"),
            "lang": lang,
            "age_band": age_band,
            "output_path": args.get("output_path"),
            "output_dir": args.get("output_dir"),
            "static_dir": str(self.static_dir),
            "custom_stories_dir": str(self.custom_stories_dir),
        }
        res = _call_mcp_tool(
            "mcp_export",
            tool_map[fmt],
            tool_args,
            transport=self.default_transport,
        )
        sid = str(res.get("story_id") or story_id)
        if sid:
            res["download_url"] = (
                f"{clean_base}/api/stories/{sid}/export?format={fmt}&lang={lang}&age_band={age_band}"
            )
        msg = f"Exported '{sid}' ({fmt}, {res.get('size_bytes', 0)} bytes)."
        artifacts = [_make_artifact("export_manifest", msg, res)]
        return msg, artifacts, {"story_id": sid, "format": fmt, "filename": res.get("filename")}

    def _run_revise_story_page(self, args: Dict[str, Any]) -> Tuple[str, List[Dict[str, Any]], Dict[str, Any]]:
        story_obj: Optional[Dict[str, Any]] = None
        if args.get("story_json") is not None:
            raw_sj = args["story_json"]
            story_obj = json.loads(raw_sj) if isinstance(raw_sj, str) else copy.deepcopy(raw_sj)
        else:
            story_id = str(args.get("story_id") or "").strip()
            if not story_id:
                raise ValueError("revise_story_page requires 'story_id' or 'story_json'.")
            book = load_book_for_export(
                story_id,
                static_dir=self.static_dir,
                custom_stories_dir=self.custom_stories_dir,
            )
            if book is None:
                raise ValueError(f"Story not found: {story_id}")
            age_band = str(args.get("age_band") or "3-6").strip()
            variants = book.get("variants") if isinstance(book.get("variants"), dict) else {}
            pages = (
                variants.get(age_band, {}).get("pages")
                if age_band in variants and isinstance(variants.get(age_band), dict)
                else book.get("pages")
            )
            story_obj = {
                "story_id": str(book.get("story_id") or book.get("id") or story_id),
                "theme": book.get("theme") or story_id,
                "title": book.get("title") or {},
                "target_languages": list(book.get("target_languages") or SUPPORTED_LANGS),
                "pages": copy.deepcopy(pages or []),
            }

        if not isinstance(story_obj, dict):
            raise ValueError("story_json must be an object.")

        try:
            page_no = int(args.get("page_no"))
        except (TypeError, ValueError) as exc:
            raise ValueError("revise_story_page requires integer 'page_no'.") from exc
        instruction = str(args.get("instruction") or "").strip()
        if not instruction:
            raise ValueError("revise_story_page requires non-empty 'instruction'.")
        provider = str(args.get("provider") or "auto").strip()

        revised_story = _call_mcp_tool(
            "mcp_story",
            "revise_story_section",
            {
                "story_json": story_obj,
                "page_no": page_no,
                "instruction": instruction,
                "provider": provider,
            },
            transport=self.default_transport,
        )
        revised_page = next(
            (p for p in (revised_story.get("pages") or []) if int(p.get("page_no") or 0) == page_no),
            None,
        )
        msg = f"Revised page {page_no} of '{story_obj.get('story_id') or story_obj.get('theme')}'."
        artifacts = [
            _make_artifact(
                "revised_story",
                msg,
                {"page_no": page_no, "revised_page": revised_page, "story": revised_story},
            )
        ]
        return msg, artifacts, {"page_no": page_no, "provider": provider}

    def _start_create_storybook(
        self,
        args: Dict[str, Any],
        params: Dict[str, Any],
        task_id: str,
        context_id: str,
        user_message: Optional[Dict[str, Any]],
        base_url: str,
    ) -> Dict[str, Any]:
        theme = str(args.get("theme") or "").strip()
        if not theme:
            raise ValueError("create_storybook requires non-empty 'theme'.")
        if len(theme) > 80:
            raise ValueError("Theme must be 80 characters or fewer.")

        age_band = str(args.get("age_band") or "both").strip().lower()
        if age_band not in ("3-6", "7-10", "both"):
            raise ValueError("Invalid age_band. Expected '3-6', '7-10', or 'both'.")

        mode = str(args.get("mode") or "auto").strip().lower()
        if mode not in ("auto", "mock", "live"):
            raise ValueError("Invalid mode. Expected 'auto', 'mock', or 'live'.")

        if mode == "live":
            load_local_env()
            caps = get_provider_capabilities()
            if not caps["live_ready"]:
                missing = []
                if not caps["deepseek_configured"]:
                    missing.append("DEEPSEEK_API_KEY")
                if not caps["openrouter_configured"]:
                    missing.append("OPENROUTER_API_KEY")
                raise ValueError(
                    f"Live AI mode requires environment variable(s): {', '.join(missing)}."
                )

        raw_langs = args.get("languages")
        languages = raw_langs if isinstance(raw_langs, list) and raw_langs else list(DEFAULT_LANGUAGES)
        species = str(args.get("species") or "auto").strip().lower()
        include_branch = bool(args.get("include_branch", True))
        transport = str(args.get("transport") or self.default_transport).strip().lower()
        if transport not in ("direct", "stdio"):
            transport = self.default_transport

        job = self.jobs.start_job(
            {
                "theme": theme,
                "age_band": age_band,
                "languages": languages,
                "species": species,
                "mode": mode,
                "transport": transport,
                "include_branch": include_branch,
            }
        )
        job_id = job["job_id"]
        now = _now_iso()
        record: Dict[str, Any] = {
            "id": task_id,
            "contextId": context_id,
            "skill": "create_storybook",
            "job_id": job_id,
            "canceled": False,
            "status": {
                "state": "submitted",
                "message": _make_agent_message(f"Storybook job {job_id} queued for '{theme}'."),
                "timestamp": now,
            },
            "artifacts": [],
            "history": [user_message] if user_message else [],
            "metadata": {
                "skill": "create_storybook",
                "theme": theme,
                "age_band": age_band,
                "mode": mode,
                "job_id": job_id,
                "progress_pct": job.get("progress_pct", 0),
                "stages": job.get("stages", {}),
            },
        }
        with self._lock:
            self._tasks[task_id] = record

        config = params.get("configuration") if isinstance(params.get("configuration"), dict) else {}
        if bool(config.get("blocking", False)):
            deadline = time.time() + 120.0
            while time.time() < deadline:
                cur = self.jobs.get_job(job_id)
                if cur is None or cur.get("status") in ("completed", "failed"):
                    break
                time.sleep(0.1)

        with self._lock:
            snapshot = self._tasks[task_id]
        return self._project_task(snapshot, base_url=base_url, history_length=config.get("historyLength"))

    # ---------------- JSON-RPC 2.0 Dispatcher ---------------- #

    def handle_jsonrpc(self, raw_bytes: bytes, base_url: str) -> Dict[str, Any]:
        """Handle a single JSON-RPC 2.0 A2A request payload."""
        try:
            req = json.loads(raw_bytes.decode("utf-8"))
        except Exception as exc:
            return _jsonrpc_error(None, ERR_PARSE, f"Parse error: {exc}")

        if not isinstance(req, dict):
            return _jsonrpc_error(None, ERR_INVALID_REQUEST, "JSON-RPC request must be an object.")

        req_id = req.get("id")
        if req.get("jsonrpc") != "2.0" or not isinstance(req.get("method"), str):
            return _jsonrpc_error(req_id, ERR_INVALID_REQUEST, "Invalid JSON-RPC 2.0 request envelope.")

        method = req["method"]
        params = req.get("params")
        if params is None:
            params = {}
        if not isinstance(params, dict):
            return _jsonrpc_error(req_id, ERR_INVALID_PARAMS, "params must be an object.")

        try:
            if method == "agent/card":
                return _jsonrpc_ok(req_id, build_agent_card(base_url))

            if method in ("message/send", "tasks/send"):
                return self._handle_send(req_id, params, base_url)

            if method == "tasks/get":
                return self._handle_get(req_id, params, base_url)

            if method == "tasks/cancel":
                return self._handle_cancel(req_id, params, base_url)

            return _jsonrpc_error(req_id, ERR_METHOD_NOT_FOUND, f"Method not found: {method}")
        except ValueError as exc:
            return _jsonrpc_error(req_id, ERR_INVALID_PARAMS, str(exc))
        except Exception as exc:
            return _jsonrpc_error(req_id, ERR_INTERNAL, str(exc))

    def _handle_send(self, req_id: Any, params: Dict[str, Any], base_url: str) -> Dict[str, Any]:
        skill, data_args, _text_prompt, user_message = self._extract_intent(params)
        message = params.get("message") or {}
        task_id = str(params.get("id") or message.get("taskId") or uuid.uuid4().hex)
        context_id = str(message.get("contextId") or params.get("contextId") or uuid.uuid4().hex)
        config = params.get("configuration") if isinstance(params.get("configuration"), dict) else {}

        if skill == "create_storybook":
            task = self._start_create_storybook(
                data_args, params, task_id, context_id, user_message, base_url
            )
            return _jsonrpc_ok(req_id, task)

        if skill == "list_storybooks":
            msg, artifacts, meta = self._run_list_storybooks()
        elif skill == "validate_compliance":
            msg, artifacts, meta = self._run_validate_compliance(data_args)
        elif skill == "export_storybook":
            msg, artifacts, meta = self._run_export_storybook(data_args, base_url)
        elif skill == "revise_story_page":
            msg, artifacts, meta = self._run_revise_story_page(data_args)
        else:
            return _jsonrpc_error(req_id, ERR_INVALID_PARAMS, f"Unsupported skill: {skill}")

        now = _now_iso()
        agent_msg = _make_agent_message(msg)
        history = [m for m in (user_message, agent_msg) if m is not None]
        record: Dict[str, Any] = {
            "id": task_id,
            "contextId": context_id,
            "skill": skill,
            "job_id": None,
            "canceled": False,
            "status": {"state": "completed", "message": agent_msg, "timestamp": now},
            "artifacts": artifacts,
            "history": history,
            "metadata": {"skill": skill, **meta},
        }
        with self._lock:
            self._tasks[task_id] = record
        return _jsonrpc_ok(
            req_id,
            self._project_task(record, base_url=base_url, history_length=config.get("historyLength")),
        )

    def _handle_get(self, req_id: Any, params: Dict[str, Any], base_url: str) -> Dict[str, Any]:
        task_id = str(params.get("id") or "").strip()
        if not task_id:
            return _jsonrpc_error(req_id, ERR_INVALID_PARAMS, "tasks/get requires params.id.")
        with self._lock:
            record = self._tasks.get(task_id)
        if record is None:
            return _jsonrpc_error(req_id, ERR_TASK_NOT_FOUND, f"Task not found: {task_id}")
        history_len = params.get("historyLength")
        hl = int(history_len) if isinstance(history_len, int) else None
        return _jsonrpc_ok(req_id, self._project_task(record, base_url=base_url, history_length=hl))

    def _handle_cancel(self, req_id: Any, params: Dict[str, Any], base_url: str) -> Dict[str, Any]:
        task_id = str(params.get("id") or "").strip()
        if not task_id:
            return _jsonrpc_error(req_id, ERR_INVALID_PARAMS, "tasks/cancel requires params.id.")
        with self._lock:
            record = self._tasks.get(task_id)
            if record is None:
                return _jsonrpc_error(req_id, ERR_TASK_NOT_FOUND, f"Task not found: {task_id}")
            projected = self._project_task(record, base_url=base_url)
            cur_state = str(projected["status"]["state"])
            if cur_state in _TERMINAL_STATES:
                return _jsonrpc_error(
                    req_id,
                    ERR_TASK_NOT_CANCELABLE,
                    f"Task '{task_id}' is already in terminal state '{cur_state}'.",
                )
            record["canceled"] = True
            record["canceled_at"] = _now_iso()
            updated = self._project_task(record, base_url=base_url)
        return _jsonrpc_ok(req_id, updated)
