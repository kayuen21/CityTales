"""CityTales Local Orchestrator HTTP Server.

Zero extra dependencies (Python 3.12 stdlib `ThreadingHTTPServer`).
Serves the CityTales static app, REST API endpoints, and A2A Protocol layer:
  - GET    /.well-known/agent.json      (A2A Agent Card)
  - GET    /.well-known/agent-card.json (A2A Agent Card alias)
  - POST   /a2a                         (A2A JSON-RPC 2.0 endpoint)
  - GET    /api/health
  - GET    /api/stories
  - POST   /api/stories/generate
  - GET    /api/jobs/<job_id>
  - DELETE /api/stories/<story_id>

Usage:
  python orchestrator/server.py --host 127.0.0.1 --port 8787
"""

from __future__ import annotations

import argparse
import functools
import json
import mimetypes
import re
import sys
import webbrowser
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import parse_qs, unquote, urlparse

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from orchestrator import __version__
    from orchestrator.a2a import (
        A2A_PROTOCOL_VERSION,
        A2AHandler,
        build_agent_card,
    )
    from orchestrator.exporter import (
        SUPPORTED_AGE_BANDS,
        SUPPORTED_FORMATS,
        SUPPORTED_LANGS,
        build_export_package,
        load_book_for_export,
        run_stage3_export_compliance,
    )
    from orchestrator.pipeline import (
        BUILTIN_STORY_IDS,
        CUSTOM_STORIES_DIR,
        DEFAULT_LANGUAGES,
        PROJECT_ROOT,
        JobManager,
        create_story_draft,
        delete_custom_story,
        get_provider_capabilities,
        load_custom_stories,
        load_local_env,
        revise_story_draft_page,
        validate_story_draft,
    )
else:
    from . import __version__
    from .a2a import (
        A2A_PROTOCOL_VERSION,
        A2AHandler,
        build_agent_card,
    )
    from .exporter import (
        SUPPORTED_AGE_BANDS,
        SUPPORTED_FORMATS,
        SUPPORTED_LANGS,
        build_export_package,
        load_book_for_export,
        run_stage3_export_compliance,
    )
    from .pipeline import (
        BUILTIN_STORY_IDS,
        CUSTOM_STORIES_DIR,
        DEFAULT_LANGUAGES,
        PROJECT_ROOT,
        JobManager,
        create_story_draft,
        delete_custom_story,
        get_provider_capabilities,
        load_custom_stories,
        load_local_env,
        revise_story_draft_page,
        validate_story_draft,
    )

mimetypes.add_type("audio/mpeg", ".mp3")
mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("application/json", ".json")
mimetypes.add_type("image/svg+xml", ".svg")

_NO_CACHE_EXTS = {".html", ".js", ".css", ".json"}
_MAX_JSON_BODY = 512 * 1024
_AGENT_CARD_PATHS = {"/.well-known/agent.json", "/.well-known/agent-card.json"}


class CityTalesRequestHandler(SimpleHTTPRequestHandler):
    """Serves static CityTales files with no-store cache + REST API routes."""

    server_version = f"CityTalesOrchestrator/{__version__}"

    def __init__(self, *args: Any, directory: str, **kwargs: Any) -> None:
        super().__init__(*args, directory=directory, **kwargs)

    def log_message(self, format: str, *args: Any) -> None:
        sys.stderr.write(f"[orchestrator] {self.address_string()} - {format % args}\n")

    def end_headers(self) -> None:
        parsed = urlparse(self.path)
        ext = Path(parsed.path).suffix.lower()
        if (
            parsed.path.startswith("/api/")
            or parsed.path.startswith("/.well-known/")
            or parsed.path in ("", "/", "/a2a", "/a2a/")
            or ext in _NO_CACHE_EXTS
        ):
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
            self.send_header("Pragma", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def _send_json(self, status: int, payload: Dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _base_url(self) -> str:
        host = (self.headers.get("Host") or "").strip()
        if not host:
            host = f"127.0.0.1:{self.server.server_port}"  # type: ignore[attr-defined]
        return f"http://{host}"

    def _read_raw_body(self) -> bytes:
        raw_len = self.headers.get("Content-Length")
        if not raw_len:
            return b""
        try:
            length = int(raw_len)
        except ValueError as exc:
            raise ValueError("Invalid Content-Length header.") from exc
        if length <= 0:
            return b""
        if length > _MAX_JSON_BODY:
            raise ValueError("Request body too large.")
        return self.rfile.read(length)

    def _read_json_body(self) -> Dict[str, Any]:
        raw = self._read_raw_body()
        if not raw:
            return {}
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object.")
        return data

    # ---------------- HTTP Method Dispatch ---------------- #

    def _is_dotfile_path(self, path: str) -> bool:
        return any(seg.startswith(".") for seg in path.split("/") if seg)

    def do_HEAD(self) -> None:
        path = unquote(urlparse(self.path).path)
        if path in _AGENT_CARD_PATHS:
            body = json.dumps(build_agent_card(self._base_url()), ensure_ascii=False).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            return
        if self._is_dotfile_path(path):
            self.send_response(HTTPStatus.NOT_FOUND)
            self.end_headers()
            return
        super().do_HEAD()

    def do_GET(self) -> None:
        path = unquote(urlparse(self.path).path)
        if path in _AGENT_CARD_PATHS:
            self._send_json(HTTPStatus.OK, build_agent_card(self._base_url()))
            return
        if self._is_dotfile_path(path):
            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Not found."})
            return
        if path == "/api/health":
            custom = load_custom_stories(self.server.custom_stories_dir)  # type: ignore[attr-defined]
            self._send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "service": "citytales-orchestrator",
                    "version": __version__,
                    "providers": get_provider_capabilities(),
                    "a2a": {
                        "enabled": True,
                        "protocol_version": A2A_PROTOCOL_VERSION,
                        "agent_card": "/.well-known/agent.json",
                        "rpc_endpoint": "/a2a",
                    },
                    "custom_stories_count": len(custom["stories"]),
                },
            )
            return

        if path == "/api/stories":
            custom = load_custom_stories(self.server.custom_stories_dir)  # type: ignore[attr-defined]
            self._send_json(
                HTTPStatus.OK,
                {"ok": True, "stories": custom["stories"], "books": custom["books"]},
            )
            return

        m_comp = re.match(r"^/api/stories/([^/]+)/compliance$", path)
        if m_comp:
            story_id = m_comp.group(1)
            qs = parse_qs(urlparse(self.path).query)
            lang = (qs.get("lang", ["zh-TW"])[0] or "zh-TW").strip()
            if lang not in SUPPORTED_LANGS:
                lang = "zh-TW"
            age_band = (qs.get("age_band", ["3-6"])[0] or "3-6").strip()
            if age_band not in SUPPORTED_AGE_BANDS:
                age_band = "3-6"
            try:
                book = load_book_for_export(
                    story_id,
                    static_dir=self.server.static_dir,  # type: ignore[attr-defined]
                    custom_stories_dir=self.server.custom_stories_dir,  # type: ignore[attr-defined]
                )
            except ValueError as exc:
                self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": str(exc)})
                return
            if book is None:
                self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Story not found."})
                return
            report = run_stage3_export_compliance(
                book,
                lang=lang,
                age_band=age_band,
                static_dir=self.server.static_dir,  # type: ignore[attr-defined]
                custom_stories_dir=self.server.custom_stories_dir,  # type: ignore[attr-defined]
            )
            self._send_json(HTTPStatus.OK, {"ok": True, "compliance": report})
            return

        m_export = re.match(r"^/api/stories/([^/]+)/export$", path)
        if m_export:
            story_id = m_export.group(1)
            qs = parse_qs(urlparse(self.path).query)
            fmt = (qs.get("format", ["bundle"])[0] or "bundle").strip().lower()
            if fmt not in SUPPORTED_FORMATS:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"ok": False, "error": f"Invalid export format '{fmt}'. Expected one of: {', '.join(SUPPORTED_FORMATS)}."},
                )
                return
            lang = (qs.get("lang", ["zh-TW"])[0] or "zh-TW").strip()
            if lang not in SUPPORTED_LANGS:
                lang = "zh-TW"
            age_band = (qs.get("age_band", ["3-6"])[0] or "3-6").strip()
            if age_band not in SUPPORTED_AGE_BANDS:
                age_band = "3-6"

            try:
                book = load_book_for_export(
                    story_id,
                    static_dir=self.server.static_dir,  # type: ignore[attr-defined]
                    custom_stories_dir=self.server.custom_stories_dir,  # type: ignore[attr-defined]
                )
            except ValueError as exc:
                self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": str(exc)})
                return

            if book is None:
                self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Story not found."})
                return

            data, content_type, filename = build_export_package(
                book,
                fmt=fmt,
                lang=lang,
                age_band=age_band,
                static_dir=self.server.static_dir,  # type: ignore[attr-defined]
                custom_stories_dir=self.server.custom_stories_dir,  # type: ignore[attr-defined]
            )
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        m_job = re.match(r"^/api/jobs/([a-zA-Z0-9_-]+)$", path)
        if m_job:
            job = self.server.jobs.get_job(m_job.group(1))  # type: ignore[attr-defined]
            if job is None:
                self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Job not found."})
                return
            self._send_json(HTTPStatus.OK, {"ok": True, "job": job})
            return

        if path.startswith("/api/"):
            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "API endpoint not found."})
            return

        super().do_GET()

    def do_POST(self) -> None:
        path = unquote(urlparse(self.path).path)
        if path in ("/a2a", "/a2a/"):
            try:
                raw_bytes = self._read_raw_body()
            except Exception as exc:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {
                        "jsonrpc": "2.0",
                        "id": None,
                        "error": {"code": -32600, "message": str(exc)},
                    },
                )
                return
            resp = self.server.a2a.handle_jsonrpc(raw_bytes, base_url=self._base_url())  # type: ignore[attr-defined]
            self._send_json(HTTPStatus.OK, resp)
            return
        if path == "/api/stories/draft":
            try:
                body = self._read_json_body()
            except Exception as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
                return

            mode = str(body.get("mode") or "auto").strip().lower()
            if mode == "live":
                load_local_env()
                caps = get_provider_capabilities()
                if not caps["live_ready"]:
                    missing = []
                    if not caps["deepseek_configured"]:
                        missing.append("DEEPSEEK_API_KEY")
                    if not caps["openrouter_configured"]:
                        missing.append("OPENROUTER_API_KEY")
                    self._send_json(
                        HTTPStatus.BAD_REQUEST,
                        {"ok": False, "error": f"Live AI mode requires environment variable(s): {', '.join(missing)}."},
                    )
                    return

            transport = str(body.get("transport") or self.server.default_transport).strip().lower()  # type: ignore[attr-defined]
            raw_langs = body.get("languages")
            languages = raw_langs if isinstance(raw_langs, list) and raw_langs else list(DEFAULT_LANGUAGES)
            try:
                draft_res = create_story_draft(
                    theme=str(body.get("theme") or ""),
                    age_band=str(body.get("age_band") or "both"),
                    languages=languages,
                    include_branch=bool(body.get("include_branch", True)),
                    mode=mode,
                    transport=transport,
                )
            except ValueError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
                return
            except Exception as exc:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": str(exc)})
                return
            self._send_json(HTTPStatus.OK, {"ok": True, **draft_res})
            return

        if path == "/api/stories/draft/validate":
            try:
                body = self._read_json_body()
            except Exception as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
                return
            try:
                val_res = validate_story_draft(body.get("story"))  # type: ignore[arg-type]
            except ValueError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
                return
            except Exception as exc:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": str(exc)})
                return
            self._send_json(HTTPStatus.OK, {"ok": True, **val_res})
            return

        if path == "/api/stories/draft/revise":
            try:
                body = self._read_json_body()
            except Exception as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
                return

            transport = str(body.get("transport") or self.server.default_transport).strip().lower()  # type: ignore[attr-defined]
            try:
                rev_res = revise_story_draft_page(
                    story=body.get("story"),  # type: ignore[arg-type]
                    page_no=body.get("page_no"),  # type: ignore[arg-type]
                    instruction=str(body.get("instruction") or ""),
                    mode=str(body.get("mode") or "auto"),
                    transport=transport,
                )
            except ValueError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
                return
            except Exception as exc:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": str(exc)})
                return
            self._send_json(HTTPStatus.OK, {"ok": True, **rev_res})
            return

        if path != "/api/stories/generate":
            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "API endpoint not found."})
            return

        try:
            body = self._read_json_body()
        except Exception as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
            return

        theme = str(body.get("theme") or "").strip()
        if not theme:
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Theme is required."})
            return
        if len(theme) > 80:
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Theme must be 80 characters or fewer."})
            return

        age_band = str(body.get("age_band") or "both").strip().lower()
        if age_band not in ("3-6", "7-10", "both"):
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Invalid age_band."})
            return

        mode = str(body.get("mode") or "auto").strip().lower()
        if mode not in ("auto", "mock", "live"):
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Invalid mode."})
            return

        if mode == "live":
            load_local_env()
            caps = get_provider_capabilities()
            if not caps["live_ready"]:
                missing = []
                if not caps["deepseek_configured"]:
                    missing.append("DEEPSEEK_API_KEY")
                if not caps["openrouter_configured"]:
                    missing.append("OPENROUTER_API_KEY")
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {
                        "ok": False,
                        "error": f"Live AI mode requires environment variable(s): {', '.join(missing)}.",
                    },
                )
                return

        transport = str(body.get("transport") or self.server.default_transport).strip().lower()  # type: ignore[attr-defined]
        if transport not in ("direct", "stdio"):
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Invalid transport."})
            return

        raw_langs = body.get("languages")
        languages = raw_langs if isinstance(raw_langs, list) and raw_langs else list(DEFAULT_LANGUAGES)
        species = str(body.get("species") or "auto").strip().lower()
        include_branch = bool(body.get("include_branch", True))

        approved_story = body.get("approved_story")
        if approved_story is not None and not isinstance(approved_story, dict):
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "approved_story must be an object."})
            return
        approved_quiz = body.get("approved_quiz")
        if approved_quiz is not None and not isinstance(approved_quiz, dict):
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "approved_quiz must be an object."})
            return

        approved_stories = body.get("approved_stories")
        if approved_stories is not None and not isinstance(approved_stories, dict):
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "approved_stories must be an object."})
            return

        job = self.server.jobs.start_job(  # type: ignore[attr-defined]
            {
                "theme": theme,
                "age_band": age_band,
                "languages": languages,
                "species": species,
                "mode": mode,
                "transport": transport,
                "include_branch": include_branch,
                "approved_story": approved_story,
                "approved_quiz": approved_quiz,
                "approved_stories": approved_stories,
            }
        )
        self._send_json(
            HTTPStatus.ACCEPTED,
            {"ok": True, "job_id": job["job_id"], "status": job["status"]},
        )

    def do_DELETE(self) -> None:
        path = unquote(urlparse(self.path).path)
        m_del = re.match(r"^/api/stories/([a-zA-Z0-9_-]+)$", path)
        if not m_del:
            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "API endpoint not found."})
            return

        story_id = m_del.group(1)
        if story_id in BUILTIN_STORY_IDS:
            self._send_json(
                HTTPStatus.BAD_REQUEST,
                {"ok": False, "error": f"Built-in story '{story_id}' cannot be deleted."},
            )
            return

        try:
            deleted = delete_custom_story(story_id, output_root=self.server.custom_stories_dir)  # type: ignore[attr-defined]
        except ValueError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
            return

        if not deleted:
            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Story not found."})
            return

        self._send_json(HTTPStatus.OK, {"ok": True, "deleted": story_id})


class CityTalesOrchestratorServer(ThreadingHTTPServer):
    """ThreadingHTTPServer hosting static frontend + 5-MCP orchestration API."""

    daemon_threads = True
    allow_reuse_address = True

    def __init__(
        self,
        server_address: tuple[str, int],
        static_dir: Optional[Path] = None,
        custom_stories_dir: Optional[Path] = None,
        default_transport: str = "direct",
    ) -> None:
        load_local_env()
        self.static_dir = Path(static_dir) if static_dir else PROJECT_ROOT
        self.custom_stories_dir = Path(custom_stories_dir) if custom_stories_dir else CUSTOM_STORIES_DIR
        self.default_transport = default_transport
        self.jobs = JobManager(
            output_root=self.custom_stories_dir,
            default_transport=default_transport,
        )
        self.a2a = A2AHandler(
            jobs=self.jobs,
            static_dir=self.static_dir,
            custom_stories_dir=self.custom_stories_dir,
            default_transport=default_transport,
        )
        handler = functools.partial(CityTalesRequestHandler, directory=str(self.static_dir))
        super().__init__(server_address, handler)


def main() -> None:
    parser = argparse.ArgumentParser(description="CityTales Local Orchestrator Server")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8787, help="Bind port (default 8787)")
    parser.add_argument(
        "--mcp-transport",
        choices=["direct", "stdio"],
        default="direct",
        help="How to invoke the 5 MCP servers ('direct' or JSON-RPC 2.0 'stdio')",
    )
    parser.add_argument("--open", action="store_true", help="Open browser automatically")
    args = parser.parse_args()

    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass

    load_local_env()
    caps = get_provider_capabilities()
    server = CityTalesOrchestratorServer(
        (args.host, args.port),
        static_dir=PROJECT_ROOT,
        custom_stories_dir=CUSTOM_STORIES_DIR,
        default_transport=args.mcp_transport,
    )
    url = f"http://{args.host}:{server.server_port}/"
    print("=" * 56)
    print(f"CityTales Orchestrator v{__version__}")
    print(f"  App & API URL      : {url}")
    print(f"  A2A Agent Card     : {url}.well-known/agent.json")
    print(f"  A2A JSON-RPC       : {url}a2a")
    print(f"  MCP Transport      : {args.mcp_transport}")
    print(f"  DeepSeek Key Ready : {caps['deepseek_configured']}")
    print(f"  OpenRouter Ready   : {caps['openrouter_configured']}")
    print(f"  Live AI Ready      : {caps['live_ready']}")
    print("=" * 56)

    if args.open:
        try:
            webbrowser.open(url)
        except Exception:
            pass

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down CityTales Orchestrator…")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
