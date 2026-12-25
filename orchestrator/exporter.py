"""CityTales One-Click EPUB3 + HTML5 3D Flipbook Exporter.

Zero external dependencies (Python 3.12 stdlib only: zipfile, json, xml.sax.saxutils).
Supports all 4 built-in stories (`js/books_data.js`) and all custom-generated stories
(`generated/custom_stories/<id>/book.json`), across all 4 languages (`zh-TW`, `zh-CN`,
`en`, `pt`) and both age bands (`3-6`, `7-10`).
"""

from __future__ import annotations

import copy
import io
import json
import mimetypes
import re
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape as xml_escape
from xml.sax.saxutils import quoteattr as xml_quoteattr

from .pipeline import CUSTOM_STORIES_DIR, PROJECT_ROOT

_SAFE_ID_RE = re.compile(r"^[a-zA-Z0-9_-]+$")
SUPPORTED_LANGS = ("zh-TW", "zh-CN", "en", "pt")
SUPPORTED_AGE_BANDS = ("3-6", "7-10")
SUPPORTED_FORMATS = ("bundle", "epub", "html5")

_BCP47_MAP = {
    "zh-TW": "zh-Hant",
    "zh-CN": "zh-Hans",
    "en": "en",
    "pt": "pt",
}

_LABELS: Dict[str, Dict[str, str]] = {
    "zh-TW": {
        "brand": "童畫島 · 童畫香江 HarbourTales",
        "cover": "封面",
        "page": "第 {n} 頁",
        "quiz": "文化小測驗",
        "fact": "文化小百科",
        "source": "資料來源",
        "answer_toggle": "點按查看答案與解說",
        "correct_prefix": "正確答案：",
        "badge_label": "完成徽章",
        "speaker_narrator": "旁白",
        "speaker_ben": "小包",
        "speaker_mom": "包媽媽",
        "branch": "分支 {b}",
        "choice_note": "互動分支頁",
        "age_36": "3–6歲 學齡前",
        "age_710": "7–10歲 小學低段",
    },
    "zh-CN": {
        "brand": "童画岛 · 童画香江 HarbourTales",
        "cover": "封面",
        "page": "第 {n} 页",
        "quiz": "文化小测验",
        "fact": "文化小百科",
        "source": "资料来源",
        "answer_toggle": "点按查看答案与解说",
        "correct_prefix": "正确答案：",
        "badge_label": "完成徽章",
        "speaker_narrator": "旁白",
        "speaker_ben": "小包",
        "speaker_mom": "包妈妈",
        "branch": "分支 {b}",
        "choice_note": "互动分支页",
        "age_36": "3–6岁 学龄前",
        "age_710": "7–10岁 小学低段",
    },
    "en": {
        "brand": "Story Isle · HarbourTales",
        "cover": "Cover",
        "page": "Page {n}",
        "quiz": "Cultural Quiz",
        "fact": "Did You Know?",
        "source": "Source",
        "answer_toggle": "Tap to reveal answer & explanation",
        "correct_prefix": "Answer: ",
        "badge_label": "Badge Unlocked",
        "speaker_narrator": "Narrator",
        "speaker_ben": "Ben",
        "speaker_mom": "Mommy Bao",
        "branch": "Branch {b}",
        "choice_note": "Interactive Choice Spread",
        "age_36": "Ages 3–6",
        "age_710": "Ages 7–10",
    },
    "pt": {
        "brand": "Ilha das Histórias · HarbourTales",
        "cover": "Capa",
        "page": "Página {n}",
        "quiz": "Quiz Cultural",
        "fact": "Sabias que…?",
        "source": "Fonte",
        "answer_toggle": "Toca para ver a resposta e explicação",
        "correct_prefix": "Resposta: ",
        "badge_label": "Medalha Desbloqueada",
        "speaker_narrator": "Narrador",
        "speaker_ben": "Ben",
        "speaker_mom": "Mamã Bao",
        "branch": "Ramo {b}",
        "choice_note": "Página de Escolha Interativa",
        "age_36": "3–6 anos",
        "age_710": "7–10 anos",
    },
}


def _safe_slug(story_id: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "-", (story_id or "").strip()).strip("-")
    return cleaned or "story"


def _pick_text(obj: Any, lang: str) -> str:
    if not obj:
        return ""
    if isinstance(obj, str):
        return obj
    if isinstance(obj, dict):
        return str(
            obj.get(lang)
            or obj.get("zh-TW")
            or obj.get("en")
            or obj.get("zh-CN")
            or obj.get("pt")
            or ""
        )
    return str(obj)


def _pick_strict_lang_text(obj: Any, lang: str) -> str:
    """Return text strictly for `lang` when present (used for Cultural Facts to avoid cross-script leak)."""
    if not obj or not isinstance(obj, dict):
        return ""
    return str(obj.get(lang) or "").strip()


def _quiz_option_text(opt: Any, lang: str) -> str:
    """Extract localized text from either `{id, label: {...}}` or plain string/dict quiz options."""
    if isinstance(opt, dict) and "label" in opt:
        return _pick_text(opt.get("label"), lang)
    return _pick_text(opt, lang)


def _quiz_correct_answer_text(q: Dict[str, Any], lang: str) -> str:
    """Resolve the correct answer label using `correct_option_id`, falling back to `answer_index`."""
    opts = q.get("options") or []
    cid = str(q.get("correct_option_id") or "").strip().lower()
    if cid:
        for opt in opts:
            if isinstance(opt, dict) and str(opt.get("id") or "").strip().lower() == cid:
                return _quiz_option_text(opt, lang)
    ans_idx = int(q.get("answer_index", 0) or 0)
    if 0 <= ans_idx < len(opts):
        return _quiz_option_text(opts[ans_idx], lang)
    return ""


def _available_age_bands(book: Dict[str, Any], fallback_band: str) -> List[str]:
    """Return all age bands available in `book['variants']` (e.g. `['3-6', '7-10']`)."""
    variants = book.get("variants") if isinstance(book.get("variants"), dict) else {}
    bands = [
        b for b in SUPPORTED_AGE_BANDS
        if isinstance(variants.get(b), dict) and (variants[b].get("pages") or [])
    ]
    return bands if bands else [fallback_band]


def _speaker_label(speaker: str, lang: str) -> str:
    labels = _LABELS.get(lang, _LABELS["zh-TW"])
    if speaker == "char_ben":
        return labels["speaker_ben"]
    if speaker == "char_mom":
        return labels["speaker_mom"]
    return labels["speaker_narrator"]


def _resolve_voice_audio_rel(audio_map: Dict[str, Any] | None, lang: str) -> Optional[str]:
    if not isinstance(audio_map, dict):
        return None
    if lang == "zh-TW":
        return audio_map.get("yue") or audio_map.get("zh-CN") or None
    if lang == "zh-CN":
        return audio_map.get("zh-CN") or audio_map.get("yue") or None
    if lang == "en":
        return audio_map.get("en") or None
    if lang == "pt":
        return audio_map.get("pt") or None
    return audio_map.get("yue") or audio_map.get("en") or None


def _is_within(child: Path, parent: Path) -> bool:
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False


def _resolve_asset_path(
    rel_path: Optional[str],
    static_dir: Path = PROJECT_ROOT,
    custom_stories_dir: Path = CUSTOM_STORIES_DIR,
    story_id: Optional[str] = None,
    asset_kind: Optional[str] = None,
    sub_key: Optional[str] = None,
    age_band: Optional[str] = None,
) -> Optional[Path]:
    """Safely resolve a relative media path strictly inside static_dir or custom_stories_dir."""
    if not rel_path or not isinstance(rel_path, str):
        return None
    raw = rel_path.strip().replace("\\", "/")
    if raw.startswith(("http://", "https://", "data:")):
        return None
    norm = raw.lstrip("./")
    if norm.startswith("/"):
        norm = norm.lstrip("/")
    if not norm or ".." in Path(norm).parts:
        return None

    static_root = static_dir.resolve()
    custom_root = custom_stories_dir.resolve()

    cand = (static_root / norm).resolve()
    if _is_within(cand, static_root) and cand.is_file():
        return cand

    prefix = "generated/custom_stories/"
    if norm.startswith(prefix):
        sub = norm[len(prefix) :]
        cand2 = (custom_root / sub).resolve()
        if _is_within(cand2, custom_root) and cand2.is_file():
            return cand2

    # Fallback for custom stories saved outside PROJECT_ROOT (bare './page_01.png' / './page_01.mp3')
    if story_id and _SAFE_ID_RE.match(story_id) and "/" not in norm:
        base_story = (custom_root / story_id).resolve()
        if _is_within(base_story, custom_root) and base_story.is_dir():
            cands: List[Path] = []
            if asset_kind == "image" and sub_key:
                cands.append((base_story / "art" / sub_key / norm).resolve())
            elif asset_kind == "audio" and sub_key:
                if age_band == "7-10":
                    cands.append((base_story / "voice_7_10" / sub_key / norm).resolve())
                cands.append((base_story / "voice" / sub_key / norm).resolve())
                cands.append((base_story / "voice_7_10" / sub_key / norm).resolve())
            for cand_f in cands:
                if _is_within(cand_f, custom_root) and cand_f.is_file():
                    return cand_f

    return None


def _guess_image_media_type(path: Path) -> Tuple[str, str]:
    ext = path.suffix.lower()
    if ext in (".jpg", ".jpeg"):
        return "image/jpeg", ".jpg"
    if ext == ".webp":
        return "image/webp", ".webp"
    if ext == ".png":
        return "image/png", ".png"
    guessed, _ = mimetypes.guess_type(str(path))
    if guessed and guessed.startswith("image/"):
        return guessed, ext or ".png"
    return "image/png", ".png"


def _load_builtin_books(static_dir: Path) -> Dict[str, Any]:
    books_js = static_dir / "js" / "books_data.js"
    if not books_js.is_file():
        return {}
    text = books_js.read_text(encoding="utf-8")
    marker = "window.CityTalesBooks ="
    idx = text.find(marker)
    if idx < 0:
        return {}
    body = text[idx + len(marker) :].lstrip()
    end_marker = "})();"
    end_idx = body.rfind(end_marker)
    if end_idx >= 0:
        body = body[:end_idx].rstrip()
    if body.endswith(";"):
        body = body[:-1].rstrip()
    parsed = json.loads(body)
    return parsed if isinstance(parsed, dict) else {}


def load_book_for_export(
    story_id: str,
    static_dir: Path = PROJECT_ROOT,
    custom_stories_dir: Path = CUSTOM_STORIES_DIR,
) -> Optional[Dict[str, Any]]:
    """Load a built-in or custom CityTales book dict safely by story_id."""
    sid = (story_id or "").strip()
    if not sid or not _SAFE_ID_RE.match(sid):
        raise ValueError("Invalid story_id.")

    custom_file = (custom_stories_dir / sid / "book.json").resolve()
    custom_root = custom_stories_dir.resolve()
    if _is_within(custom_file, custom_root) and custom_file.is_file():
        data = json.loads(custom_file.read_text(encoding="utf-8"))
        book = data.get("book") if isinstance(data, dict) else None
        if isinstance(book, dict):
            return book

    builtins = _load_builtin_books(static_dir)
    book = builtins.get(sid)
    return book if isinstance(book, dict) else None


def _get_variant(book: Dict[str, Any], age_band: str) -> Dict[str, Any]:
    variants = book.get("variants") if isinstance(book.get("variants"), dict) else {}
    if age_band in variants and isinstance(variants[age_band], dict):
        return variants[age_band]
    return {
        "pages": book.get("pages") or [],
        "quiz": book.get("quiz"),
    }


def _epub_stylesheet() -> str:
    return """@charset "utf-8";
body {
  margin: 0;
  padding: 18px 20px 28px;
  font-family: "PingFang TC", "Noto Sans TC", "PingFang SC", "Noto Sans SC", "Microsoft JhengHei", system-ui, -apple-system, sans-serif;
  background: #1b1033;
  color: #fff6e6;
  line-height: 1.65;
}
.cover-wrap, .page-wrap, .quiz-wrap {
  max-width: 680px;
  margin: 0 auto;
  text-align: center;
}
.badge-pill {
  display: inline-block;
  padding: 4px 12px;
  border-radius: 999px;
  font-size: 0.78em;
  font-weight: 700;
  letter-spacing: 0.08em;
  background: #3d2466;
  color: #ffd166;
  border: 1px solid #ffd166;
  margin-bottom: 10px;
}
h1.cover-title {
  margin: 12px 0 6px;
  font-size: 1.85em;
  color: #ffe8a3;
  line-height: 1.3;
}
.cover-sub {
  margin: 0 0 16px;
  color: #e6d8f5;
  font-size: 0.95em;
}
.cover-img, .page-img {
  width: 100%;
  max-width: 440px;
  height: auto;
  border-radius: 14px;
  border: 2px solid rgba(255, 214, 128, 0.35);
  box-shadow: 0 10px 26px rgba(0, 0, 0, 0.45);
  display: block;
  margin: 0 auto 14px;
}
.meta-row {
  margin: 8px 0;
  font-size: 0.85em;
  color: #ffd166;
  font-weight: 700;
}
.speaker-pill {
  display: inline-block;
  padding: 3px 11px;
  border-radius: 999px;
  background: #ffd166;
  color: #211033;
  font-size: 0.82em;
  font-weight: 800;
  margin-right: 6px;
}
.branch-pill {
  display: inline-block;
  padding: 3px 10px;
  border-radius: 999px;
  background: #4e2a70;
  color: #9bf0c4;
  font-size: 0.78em;
  font-weight: 700;
}
.story-text {
  text-align: left;
  font-size: 1.12em;
  line-height: 1.75;
  background: rgba(255, 255, 255, 0.06);
  border: 1px solid rgba(255, 224, 180, 0.22);
  border-radius: 14px;
  padding: 14px 16px;
  margin: 10px auto 14px;
}
.audio-wrap {
  margin: 10px auto 14px;
  text-align: center;
}
audio {
  width: 100%;
  max-width: 420px;
}
.fact-box {
  text-align: left;
  background: rgba(94, 214, 168, 0.14);
  border: 1px solid rgba(127, 240, 198, 0.45);
  border-radius: 12px;
  padding: 10px 14px;
  margin: 12px auto;
  font-size: 0.92em;
}
.fact-title {
  font-weight: 800;
  color: #9ff0c8;
  margin: 0 0 4px;
}
.fact-source {
  font-size: 0.8em;
  color: #c8ebd9;
  margin: 4px 0 0;
}
.choice-box {
  text-align: left;
  background: rgba(255, 165, 102, 0.14);
  border: 1px dashed rgba(255, 209, 102, 0.65);
  border-radius: 12px;
  padding: 10px 14px;
  margin: 12px auto;
  font-size: 0.92em;
}
.quiz-card {
  text-align: left;
  background: rgba(255, 255, 255, 0.06);
  border: 1px solid rgba(255, 224, 180, 0.24);
  border-radius: 14px;
  padding: 14px 16px;
  margin: 14px 0;
}
.quiz-card h2 {
  margin: 0 0 8px;
  font-size: 1.05em;
  color: #ffe8a3;
}
.quiz-card ol {
  margin: 0 0 10px 18px;
  padding: 0;
}
.quiz-card li {
  margin: 4px 0;
}
details.answer-reveal summary {
  cursor: pointer;
  color: #ffd166;
  font-weight: 700;
  padding: 4px 0;
}
.badge-footer {
  margin-top: 22px;
  padding: 16px;
  border-radius: 14px;
  background: linear-gradient(135deg, #3b215d, #622854);
  border: 1px solid #ffd166;
}
.colophon {
  margin-top: 20px;
  font-size: 0.78em;
  color: #c9b8dc;
}
"""


def _xhtml_doc(title: str, xml_lang: str, body_html: str) -> bytes:
    doc = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        "<!DOCTYPE html>\n"
        f'<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="{xml_lang}" lang="{xml_lang}">\n'
        "<head>\n"
        f"  <meta charset=\"utf-8\"/>\n"
        f"  <title>{xml_escape(title)}</title>\n"
        '  <link rel="stylesheet" type="text/css" href="style.css"/>\n'
        "</head>\n"
        "<body>\n"
        f"{body_html}\n"
        "</body>\n"
        "</html>\n"
    )
    return doc.encode("utf-8")


def build_epub3_bytes(
    book: Dict[str, Any],
    lang: str = "zh-TW",
    age_band: str = "3-6",
    static_dir: Path = PROJECT_ROOT,
    custom_stories_dir: Path = CUSTOM_STORIES_DIR,
) -> bytes:
    """Build a standards-compliant EPUB 3.0 package bytes for the specified language & age band."""
    if lang not in SUPPORTED_LANGS:
        lang = "zh-TW"
    if age_band not in SUPPORTED_AGE_BANDS:
        age_band = "3-6"

    labels = _LABELS[lang]
    xml_lang = _BCP47_MAP[lang]
    variant = _get_variant(book, age_band)
    pages: List[Dict[str, Any]] = list(variant.get("pages") or [])
    quiz = variant.get("quiz") if isinstance(variant.get("quiz"), dict) else None
    questions = list((quiz or {}).get("questions") or [])

    slug = _safe_slug(str(book.get("id") or book.get("story_id") or "story"))
    title = _pick_text(book.get("title"), lang) or slug
    theme = str(book.get("theme") or "").strip()
    age_label = labels["age_710"] if age_band == "7-10" else labels["age_36"]
    modified_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    book_uid = f"urn:citytales:{slug}:{lang}:{age_band}"

    manifest_items: List[str] = [
        '<item id="style" href="style.css" media-type="text/css"/>',
        '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
        '<item id="cover" href="cover.xhtml" media-type="application/xhtml+xml"/>',
    ]
    spine_items: List[str] = ['<itemref idref="cover"/>']
    toc_links: List[Tuple[str, str]] = [("cover.xhtml", labels["cover"])]

    extra_files: List[Tuple[str, bytes]] = []

    # Cover image from page 1
    story_id_key = str(book.get("id") or "")
    cover_href: Optional[str] = None
    if pages:
        p1_imgs = pages[0].get("images") if isinstance(pages[0].get("images"), dict) else {}
        p1_key = lang if p1_imgs.get(lang) else ("zh-TW" if p1_imgs.get("zh-TW") else "en")
        p1_rel = p1_imgs.get(p1_key)
        p1_path = _resolve_asset_path(
            p1_rel, static_dir, custom_stories_dir,
            story_id=story_id_key, asset_kind="image", sub_key=p1_key, age_band=age_band,
        )
        if p1_path:
            mime, ext = _guess_image_media_type(p1_path)
            cover_href = f"images/cover{ext}"
            extra_files.append((f"OEBPS/{cover_href}", p1_path.read_bytes()))
            manifest_items.append(
                f'<item id="cover-image" href="{cover_href}" media-type="{mime}" properties="cover-image"/>'
            )

    # Cover XHTML
    cover_img_tag = (
        f'<img class="cover-img" src="{cover_href}" alt={xml_quoteattr(title)}/>'
        if cover_href
        else ""
    )
    theme_line = f'<p class="cover-sub">{xml_escape(theme)}</p>' if theme and theme != title else ""
    cover_body = (
        '<section class="cover-wrap" epub:type="cover">\n'
        f'  <span class="badge-pill">{xml_escape(age_label)}</span>\n'
        f'  <h1 class="cover-title">{xml_escape(title)}</h1>\n'
        f"  {theme_line}\n"
        f"  {cover_img_tag}\n"
        f'  <p class="colophon">{xml_escape(labels["brand"])} · AC-EC-1107</p>\n'
        "</section>"
    )
    extra_files.append(("OEBPS/cover.xhtml", _xhtml_doc(title, xml_lang, cover_body)))

    # Story pages
    for idx, page in enumerate(pages, start=1):
        pid = f"page_{idx:02d}"
        href = f"{pid}.xhtml"
        manifest_items.append(f'<item id="{pid}" href="{href}" media-type="application/xhtml+xml"/>')
        spine_items.append(f'<itemref idref="{pid}"/>')

        page_label = labels["page"].format(n=idx)
        bid = page.get("branch_id")
        if bid:
            page_label = f"{page_label} · {labels['branch'].format(b=bid)}"
        toc_links.append((href, page_label))

        img_html = ""
        imgs = page.get("images") if isinstance(page.get("images"), dict) else {}
        img_key = lang if imgs.get(lang) else ("zh-TW" if imgs.get("zh-TW") else "en")
        img_rel = imgs.get(img_key)
        img_path = _resolve_asset_path(
            img_rel, static_dir, custom_stories_dir,
            story_id=story_id_key, asset_kind="image", sub_key=img_key, age_band=age_band,
        )
        if img_path:
            mime, ext = _guess_image_media_type(img_path)
            img_href = f"images/{pid}{ext}"
            extra_files.append((f"OEBPS/{img_href}", img_path.read_bytes()))
            manifest_items.append(f'<item id="img_{pid}" href="{img_href}" media-type="{mime}"/>')
            alt_text = _pick_text(page.get("image_text"), lang) or page_label
            img_html = f'<img class="page-img" src="{img_href}" alt={xml_quoteattr(alt_text)}/>'

        audio_html = ""
        audio_map = page.get("audio") if isinstance(page.get("audio"), dict) else {}
        audio_rel = _resolve_voice_audio_rel(audio_map, lang)
        audio_key = next((k for k, v in audio_map.items() if v == audio_rel), None)
        audio_path = _resolve_asset_path(
            audio_rel, static_dir, custom_stories_dir,
            story_id=story_id_key, asset_kind="audio", sub_key=audio_key, age_band=age_band,
        )
        if audio_path:
            audio_href = f"audio/{pid}.mp3"
            extra_files.append((f"OEBPS/{audio_href}", audio_path.read_bytes()))
            manifest_items.append(f'<item id="aud_{pid}" href="{audio_href}" media-type="audio/mpeg"/>')
            audio_html = (
                '<div class="audio-wrap">\n'
                '  <audio controls="controls" preload="none">\n'
                f'    <source src="{audio_href}" type="audio/mpeg"/>\n'
                "  </audio>\n"
                "</div>"
            )

        speaker = _speaker_label(str(page.get("speaker") or "narrator"), lang)
        branch_html = (
            f'<span class="branch-pill">{xml_escape(labels["branch"].format(b=bid))}</span>'
            if bid
            else ""
        )
        story_text = _pick_text(page.get("full_text"), lang)

        fact_html = ""
        fact = page.get("cultural_fact")
        if isinstance(fact, dict):
            fact_txt = _pick_strict_lang_text(fact.get("text"), lang)
            if fact_txt:
                fact_src = _pick_strict_lang_text(fact.get("source"), lang)
                src_tag = (
                    f'<p class="fact-source">{xml_escape(labels["source"])}: {xml_escape(fact_src)}</p>'
                    if fact_src
                    else ""
                )
                fact_html = (
                    '<aside class="fact-box">\n'
                    f'  <p class="fact-title">💡 {xml_escape(labels["fact"])}</p>\n'
                    f"  <p>{xml_escape(fact_txt)}</p>\n"
                    f"  {src_tag}\n"
                    "</aside>"
                )

        choice_html = ""
        choice = page.get("choice")
        if isinstance(choice, dict):
            c_prompt = _pick_text(choice.get("prompt"), lang)
            opts = choice.get("options") or []
            opts_li = "".join(
                f"<li><strong>{xml_escape(str(opt.get('target_branch_id') or opt.get('branch_id') or opt.get('id') or ''))}:</strong> {xml_escape(_pick_text(opt.get('label'), lang))}</li>"
                for opt in opts
                if isinstance(opt, dict)
            )
            choice_html = (
                '<div class="choice-box">\n'
                f'  <p class="fact-title">{xml_escape(labels["choice_note"])}</p>\n'
                f"  <p>{xml_escape(c_prompt)}</p>\n"
                f"  <ul>{opts_li}</ul>\n"
                "</div>"
            )

        meta_html = f'  <div class="meta-row">{branch_html}</div>\n' if branch_html else ""
        body = (
            '<section class="page-wrap">\n'
            f'  <p class="meta-row">{xml_escape(page_label)}</p>\n'
            f"  {img_html}\n"
            f"{meta_html}"
            f'  <p class="story-text">{xml_escape(story_text)}</p>\n'
            f"  {audio_html}\n"
            f"  {fact_html}\n"
            f"  {choice_html}\n"
            "</section>"
        )
        extra_files.append((f"OEBPS/{href}", _xhtml_doc(f"{title} — {page_label}", xml_lang, body)))

    # Quiz XHTML (pure HTML5 <details> reveal; no JS required in EPUB readers)
    if questions:
        q_href = "quiz.xhtml"
        manifest_items.append(f'<item id="quiz" href="{q_href}" media-type="application/xhtml+xml"/>')
        spine_items.append('<itemref idref="quiz"/>')
        toc_links.append((q_href, labels["quiz"]))

        cards: List[str] = []
        for qi, q in enumerate(questions, start=1):
            q_text = _pick_text(q.get("question"), lang)
            opts = q.get("options") or []
            opts_html = "".join(
                f"<li>{xml_escape(_quiz_option_text(opt, lang))}</li>"
                for opt in opts
            )
            ans_text = _quiz_correct_answer_text(q, lang)
            expl = _pick_text(q.get("explanation"), lang)
            cards.append(
                '<article class="quiz-card">\n'
                f"  <h2>{qi}. {xml_escape(q_text)}</h2>\n"
                f"  <ol>{opts_html}</ol>\n"
                '  <details class="answer-reveal">\n'
                f'    <summary>{xml_escape(labels["answer_toggle"])}</summary>\n'
                f'    <p><strong>{xml_escape(labels["correct_prefix"])}</strong>{xml_escape(ans_text)}</p>\n'
                f"    <p>{xml_escape(expl)}</p>\n"
                "  </details>\n"
                "</article>"
            )

        badge_title = _pick_text((quiz or {}).get("badge", {}).get("title"), lang)
        badge_block = (
            '<div class="badge-footer">\n'
            f'  <p class="meta-row">★ {xml_escape(labels["badge_label"])}</p>\n'
            f"  <h2>{xml_escape(badge_title)}</h2>\n"
            "</div>"
            if badge_title
            else ""
        )
        q_body = (
            '<section class="quiz-wrap">\n'
            f'  <span class="badge-pill">{xml_escape(labels["quiz"])}</span>\n'
            f'  <h1 class="cover-title">{xml_escape(title)}</h1>\n'
            + "\n".join(cards)
            + "\n"
            + badge_block
            + f'\n  <p class="colophon">{xml_escape(labels["brand"])} · AC-EC-1107</p>\n'
            "</section>"
        )
        extra_files.append((f"OEBPS/{q_href}", _xhtml_doc(f"{title} — {labels['quiz']}", xml_lang, q_body)))

    # EPUB 3 Navigation Document
    nav_lis = "\n".join(
        f'      <li><a href={xml_quoteattr(href)}>{xml_escape(lbl)}</a></li>'
        for href, lbl in toc_links
    )
    nav_body = (
        '<nav epub:type="toc" id="toc">\n'
        f"  <h1>{xml_escape(title)}</h1>\n"
        "  <ol>\n"
        f"{nav_lis}\n"
        "  </ol>\n"
        "</nav>"
    )
    extra_files.append(("OEBPS/nav.xhtml", _xhtml_doc(title, xml_lang, nav_body)))

    # Package Document (content.opf)
    manifest_xml = "\n    ".join(manifest_items)
    spine_xml = "\n    ".join(spine_items)
    content_opf = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="uid" xml:lang="'
        + xml_lang
        + '">\n'
        '  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">\n'
        f'    <dc:identifier id="uid">{xml_escape(book_uid)}</dc:identifier>\n'
        f"    <dc:title>{xml_escape(title)}</dc:title>\n"
        f"    <dc:language>{xml_lang}</dc:language>\n"
        f'    <dc:creator>{xml_escape(labels["brand"])}</dc:creator>\n'
        '    <dc:publisher>CityTales · Hong Kong AI Agent Challenge</dc:publisher>\n'
        f'    <meta property="dcterms:modified">{modified_iso}</meta>\n'
        "  </metadata>\n"
        "  <manifest>\n"
        f"    {manifest_xml}\n"
        "  </manifest>\n"
        "  <spine>\n"
        f"    {spine_xml}\n"
        "  </spine>\n"
        "</package>\n"
    ).encode("utf-8")

    container_xml = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">\n'
        "  <rootfiles>\n"
        '    <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>\n'
        "  </rootfiles>\n"
        "</container>\n"
    ).encode("utf-8")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        # EPUB spec: mimetype MUST be first and MUST be stored uncompressed
        zf.writestr("mimetype", b"application/epub+zip", compress_type=zipfile.ZIP_STORED)
        zf.writestr("META-INF/container.xml", container_xml, compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr("OEBPS/style.css", _epub_stylesheet().encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr("OEBPS/content.opf", content_opf, compress_type=zipfile.ZIP_DEFLATED)
        for arcname, payload in extra_files:
            zf.writestr(arcname, payload, compress_type=zipfile.ZIP_DEFLATED)
    return buf.getvalue()


def _build_flipbook_html(book_data: Dict[str, Any], default_lang: str, default_age_band: str) -> bytes:
    """Generate a completely self-contained, zero-CDN, file://-compatible HTML5 3D flipbook."""
    json_payload = json.dumps(
        {
            "book": book_data,
            "defaultLang": default_lang,
            "defaultAgeBand": default_age_band,
        },
        ensure_ascii=False,
    ).replace("</", "<\\/")

    title_text = _pick_text(book_data.get("title"), default_lang) or "CityTales Flipbook"
    safe_title = xml_escape(title_text)

    html = f"""<!DOCTYPE html>
<html lang="{_BCP47_MAP.get(default_lang, 'zh-Hant')}">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"/>
<title>{safe_title} · CityTales HTML5 Flipbook</title>
<style>
:root {{
  --bg-a:#160b2e; --bg-b:#2f1244; --bg-c:#0d1f30;
  --gold:#ffd166; --cream:#fff6e6; --cream-dim:#decce8;
  --card:rgba(28,14,54,.92); --line:rgba(255,224,180,.24);
  --font-ui:"PingFang TC","Noto Sans TC","PingFang SC","Noto Sans SC","Microsoft JhengHei",system-ui,-apple-system,sans-serif;
}}
*{{box-sizing:border-box}}
html,body{{margin:0;padding:0;min-height:100%;font-family:var(--font-ui);color:var(--cream);
  background:radial-gradient(circle at 18% 12%,var(--bg-b),var(--bg-a) 55%,var(--bg-c));}}
.app{{min-height:100dvh;display:flex;flex-direction:column;max-width:1160px;margin:0 auto;padding:14px 16px 18px;gap:12px}}
.topbar{{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px;
  padding:12px 16px;border-radius:18px;background:var(--card);border:1px solid var(--line);
  box-shadow:0 12px 34px rgba(0,0,0,.35)}}
.title-wrap{{min-width:0}}
.brand{{font-size:11px;letter-spacing:.18em;color:var(--gold);font-weight:800;margin-bottom:2px}}
.title{{margin:0;font-size:clamp(18px,2.2vw,24px);line-height:1.25;color:#ffeeb5}}
.controls{{display:flex;align-items:center;flex-wrap:wrap;gap:8px}}
.seg{{display:inline-flex;background:rgba(255,255,255,.07);border:1px solid var(--line);border-radius:999px;padding:3px;gap:2px}}
.seg button{{appearance:none;border:0;background:transparent;color:var(--cream-dim);cursor:pointer;
  padding:6px 11px;border-radius:999px;font:700 12px/1 var(--font-ui);transition:.16s}}
.seg button.active{{background:var(--gold);color:#200e30}}
.stage{{flex:1;display:grid;grid-template-columns:minmax(260px,430px) 1fr;gap:18px;align-items:center;
  padding:18px;border-radius:22px;background:var(--card);border:1px solid var(--line);
  box-shadow:0 18px 48px rgba(0,0,0,.42);perspective:1400px}}
.book-frame{{position:relative;width:100%;max-width:420px;margin:0 auto;aspect-ratio:0.65/1;
  border-radius:18px;overflow:hidden;border:2px solid rgba(255,214,128,.35);background:#120826;
  box-shadow:0 16px 38px rgba(0,0,0,.5);transform-style:preserve-3d}}
.book-frame img{{width:100%;height:100%;object-fit:cover;display:block}}
.book-frame.flip-next{{animation:flipNext .48s cubic-bezier(.22,.78,.28,1)}}
.book-frame.flip-prev{{animation:flipPrev .48s cubic-bezier(.22,.78,.28,1)}}
@keyframes flipNext{{0%{{transform:rotateY(0) scale(1);opacity:1}}42%{{transform:rotateY(-22deg) scale(.97);opacity:.65}}100%{{transform:rotateY(0) scale(1);opacity:1}}}}
@keyframes flipPrev{{0%{{transform:rotateY(0) scale(1);opacity:1}}42%{{transform:rotateY(22deg) scale(.97);opacity:.65}}100%{{transform:rotateY(0) scale(1);opacity:1}}}}
.panel{{display:flex;flex-direction:column;gap:14px;min-width:0}}
.meta-row{{display:flex;align-items:center;flex-wrap:wrap;gap:8px}}
.pill{{display:inline-flex;align-items:center;padding:5px 12px;border-radius:999px;font:800 12px/1 var(--font-ui)}}
.pill-speaker{{background:var(--gold);color:#200e30}}
.pill-branch{{background:rgba(127,240,198,.18);border:1px solid rgba(127,240,198,.5);color:#9ff0c8}}
.pill-page{{background:rgba(255,255,255,.1);color:var(--cream-dim)}}
.story-text{{margin:0;font-size:clamp(18px,2vw,24px);line-height:1.68;color:#fff8ee}}
.audio-bar{{display:flex;align-items:center;flex-wrap:wrap;gap:8px;padding:10px 12px;border-radius:14px;
  background:rgba(255,255,255,.06);border:1px solid var(--line)}}
.btn{{appearance:none;cursor:pointer;border:1px solid var(--line);background:rgba(255,255,255,.1);color:var(--cream);
  padding:9px 16px;border-radius:999px;font:700 13px/1 var(--font-ui);transition:.15s}}
.btn:hover:not(:disabled){{background:rgba(255,255,255,.18);transform:translateY(-1px)}}
.btn:disabled{{opacity:.38;cursor:not-allowed}}
.btn-primary{{border:0;color:#210f30;background:linear-gradient(115deg,#ffe28a,#ffb054 55%,#ff6d8d)}}
.btn-toggle.active{{background:rgba(255,209,102,.24);border-color:var(--gold);color:#ffeeb5}}
.countdown{{font-size:12px;color:var(--gold);font-weight:700}}
.fact-card{{background:rgba(94,214,168,.12);border:1px solid rgba(127,240,198,.42);border-radius:14px;padding:12px 14px}}
.fact-card strong{{display:block;color:#9ff0c8;margin-bottom:4px;font-size:13px}}
.fact-card p{{margin:0;font-size:14px;line-height:1.58}}
.fact-card small{{display:block;margin-top:6px;color:#bde6d2;font-size:12px}}
.choices{{background:rgba(255,165,102,.12);border:1px dashed rgba(255,209,102,.6);border-radius:14px;padding:12px 14px}}
.choices p{{margin:0 0 8px;font-weight:700;color:#ffe8a3}}
.choice-grid{{display:flex;flex-wrap:wrap;gap:8px}}
.quiz-opts{{display:flex;flex-direction:column;gap:8px}}
.quiz-opt{{text-align:left;padding:12px 14px;border-radius:14px;border:1px solid var(--line);
  background:rgba(255,255,255,.07);color:var(--cream);cursor:pointer;font:700 14px/1.35 var(--font-ui)}}
.quiz-opt.correct{{background:rgba(82,216,138,.26);border-color:#7ff0b2}}
.quiz-opt.wrong{{background:rgba(255,95,120,.24);border-color:#ff8fa3}}
.feedback{{padding:10px 12px;border-radius:12px;background:rgba(255,255,255,.08);font-size:14px;line-height:1.5}}
.badge-done{{text-align:center;display:flex;flex-direction:column;align-items:center;gap:10px}}
.badge-star{{width:78px;height:78px;border-radius:50%;display:grid;place-items:center;font-size:40px;
  color:#261030;background:radial-gradient(circle at 35% 30%,#fff6c4,#ffd166 55%,#ff8e53);box-shadow:0 0 34px rgba(255,209,102,.55)}}
.foot{{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:10px 14px;
  border-radius:18px;background:var(--card);border:1px solid var(--line)}}
.dots{{display:flex;align-items:center;gap:6px;flex-wrap:wrap;justify-content:center}}
.dot{{width:8px;height:8px;border-radius:50%;border:0;padding:0;background:rgba(255,232,200,.28);cursor:pointer}}
.dot.active{{width:20px;border-radius:999px;background:var(--gold)}}
.placeholder{{width:100%;height:100%;display:grid;place-items:center;padding:24px;text-align:center;color:var(--cream-dim)}}
@media (max-width:820px){{
  .stage{{grid-template-columns:1fr;padding:14px}}
  .book-frame{{max-width:min(340px,80vw)}}
}}
</style>
</head>
<body>
<div class="app">
  <header class="topbar">
    <div class="title-wrap">
      <div class="brand" id="uiBrand">童畫島 · 童畫香江 HarbourTales</div>
      <h1 class="title" id="uiTitle"></h1>
    </div>
    <div class="controls">
      <div class="seg" id="ageSeg" hidden>
        <button type="button" data-age="3-6">3–6</button>
        <button type="button" data-age="7-10">7–10</button>
      </div>
      <div class="seg" id="langSeg">
        <button type="button" data-lang="en">EN</button>
        <button type="button" data-lang="zh-TW">繁</button>
        <button type="button" data-lang="zh-CN">简</button>
        <button type="button" data-lang="pt">PT</button>
      </div>
    </div>
  </header>

  <main class="stage">
    <div class="book-frame" id="bookFrame">
      <img id="pageImg" alt="" hidden/>
      <div class="placeholder" id="pagePlaceholder" hidden></div>
    </div>
    <section class="panel" id="panel"></section>
  </main>

  <footer class="foot">
    <button type="button" class="btn" id="prevBtn"></button>
    <div class="dots" id="dots"></div>
    <button type="button" class="btn btn-primary" id="nextBtn"></button>
  </footer>
  <audio id="audioEl" preload="metadata"></audio>
</div>

<script>
window.CITYTALES_FLIPBOOK_DATA = {json_payload};
(function(){{
  const DATA = window.CITYTALES_FLIPBOOK_DATA;
  const BOOK = DATA.book;
  const UI = {{
    'zh-TW':{{brand:'童畫島 · 童畫香江 HarbourTales',age36:'3–6歲',age710:'7–10歲',prev:'上一頁',next:'下一頁',startQuiz:'開始小測驗',play:'播放朗讀',pause:'暫停朗讀',auto:'自動播放',yue:'粵語',cmn:'普通話',nextIn:'{{s}} 秒後自動翻頁…',quizIn:'{{s}} 秒後進入小測驗…',fact:'文化小百科',src:'資料來源',narrator:'旁白',ben:'小包',mom:'包媽媽',branch:'分支 ',quiz:'文化小測驗',correct:'答對了！',wrong:'再試一次！',nextQ:'下一題',seeBadge:'看徽章',done:'恭喜完成冒險！',score:'答對 {{s}} / {{n}} 題',replay:'再讀一次',pick:'請先選擇故事分支'}},
    'zh-CN':{{brand:'童画岛 · 童画香江 HarbourTales',age36:'3–6岁',age710:'7–10岁',prev:'上一页',next:'下一页',startQuiz:'开始小测验',play:'播放朗读',pause:'暂停朗读',auto:'自动播放',yue:'粤语',cmn:'普通话',nextIn:'{{s}} 秒后自动翻页…',quizIn:'{{s}} 秒后进入小测验…',fact:'文化小百科',src:'资料来源',narrator:'旁白',ben:'小包',mom:'包妈妈',branch:'分支 ',quiz:'文化小测验',correct:'答对了！',wrong:'再试一次！',nextQ:'下一题',seeBadge:'看徽章',done:'恭喜完成冒险！',score:'答对 {{s}} / {{n}} 题',replay:'再读一次',pick:'请先选择故事分支'}},
    'en':{{brand:'Story Isle · HarbourTales',age36:'3–6 yrs',age710:'7–10 yrs',prev:'Back',next:'Next',startQuiz:'Take Quiz',play:'Listen',pause:'Pause',auto:'Auto-play',yue:'Cantonese',cmn:'Mandarin',nextIn:'Next page in {{s}}s…',quizIn:'Quiz in {{s}}s…',fact:'Did You Know?',src:'Source',narrator:'Narrator',ben:'Ben',mom:'Mommy Bao',branch:'Branch ',quiz:'Story Quiz',correct:'Awesome!',wrong:'Try again!',nextQ:'Next Question',seeBadge:'See Badge',done:'Adventure Complete!',score:'Score: {{s}} / {{n}}',replay:'Read Again',pick:'Pick a path to continue'}},
    'pt':{{brand:'Ilha das Histórias · HarbourTales',age36:'3–6 anos',age710:'7–10 anos',prev:'Anterior',next:'Seguinte',startQuiz:'Fazer Quiz',play:'Ouvir',pause:'Pausa',auto:'Auto',yue:'Cantonês',cmn:'Mandarim',nextIn:'Próxima em {{s}}s…',quizIn:'Quiz em {{s}}s…',fact:'Sabias que…?',src:'Fonte',narrator:'Narrador',ben:'Ben',mom:'Mamã Bao',branch:'Ramo ',quiz:'Quiz Cultural',correct:'Muito bem!',wrong:'Tenta outra vez!',nextQ:'Próxima',seeBadge:'Ver Medalha',done:'Aventura Concluída!',score:'Pontuação: {{s}} / {{n}}',replay:'Ler Outra Vez',pick:'Escolhe um caminho'}}
  }};
  const st = {{
    lang: DATA.defaultLang || 'zh-TW',
    age: DATA.defaultAgeBand || '3-6',
    voice: 'yue',
    branch: null,
    idx: 0,
    view: 'story',
    auto: (DATA.defaultAgeBand || '3-6') === '3-6',
    qIdx: 0, qScore: 0, qAnswered: false, qFirst: true,
    timer: null, rem: 0
  }};
  const $ = (id) => document.getElementById(id);
  const audioEl = $('audioEl');
  function t(k){{ return (UI[st.lang]||UI['zh-TW'])[k] || k; }}
  function pick(o){{ if(!o) return ''; if(typeof o==='string') return o; return o[st.lang]||o['zh-TW']||o.en||o['zh-CN']||o.pt||''; }}
  function variant(){{ return (BOOK.variants && BOOK.variants[st.age]) ? BOOK.variants[st.age] : {{pages:BOOK.pages||[],quiz:BOOK.quiz||null}}; }}
  function seq(){{
    const pages = variant().pages || [];
    if(!st.branch){{
      const ci = pages.findIndex((p)=>Boolean(p.choice));
      if(ci>=0) return pages.filter((p,i)=>i===ci || (!p.branch_id && i<ci));
      return pages.filter((p)=>!p.branch_id);
    }}
    return pages.filter((p)=>!p.branch_id || p.branch_id===st.branch);
  }}
  function clearTimer(){{ if(st.timer){{ clearInterval(st.timer); st.timer=null; }} st.rem=0; }}
  function stopAudio(){{ clearTimer(); try{{ audioEl.pause(); audioEl.currentTime=0; }}catch(e){{}} }}
  function resolveAudio(p){{
    if(!p||!p.audio) return null;
    if(st.lang==='zh-TW') return p.audio[st.voice] || p.audio.yue || p.audio['zh-CN'] || null;
    return p.audio[st.lang] || null;
  }}
  function startCountdown(){{
    clearTimer();
    const list = seq(), p = list[st.idx];
    if(!st.auto || st.view!=='story' || (p && p.choice && !st.branch)) return;
    const isLast = st.idx >= list.length - 1;
    const tpl = isLast ? t('quizIn') : t('nextIn');
    st.rem = 5;
    const el = document.getElementById('cdTxt');
    if(el) el.textContent = tpl.replace('{{s}}', String(st.rem));
    st.timer = setInterval(()=>{{
      st.rem -= 1;
      const c = document.getElementById('cdTxt');
      if(st.rem > 0){{ if(c) c.textContent = tpl.replace('{{s}}', String(st.rem)); }}
      else {{ clearTimer(); goNext(); }}
    }}, 1000);
  }}
  function triggerFlip(dir){{
    const fr = $('bookFrame');
    fr.classList.remove('flip-next','flip-prev');
    void fr.offsetWidth;
    fr.classList.add(dir==='prev'?'flip-prev':'flip-next');
  }}
  function goPrev(){{
    stopAudio();
    if(st.view==='quiz'){{ st.view='story'; render(); return; }}
    if(st.idx>0){{ st.idx-=1; render(); triggerFlip('prev'); }}
  }}
  function goNext(){{
    stopAudio();
    if(st.view!=='story') return;
    const list = seq(), p = list[st.idx];
    if(p && p.choice && !st.branch){{ render(); return; }}
    if(st.idx+1 < list.length){{ st.idx+=1; render(); triggerFlip('next'); }}
    else {{ st.view='quiz'; st.qIdx=0; st.qScore=0; st.qAnswered=false; st.qFirst=true; render(); }}
  }}
  function render(){{
    $('uiBrand').textContent = t('brand');
    $('uiTitle').textContent = pick(BOOK.title);
    const vKeys = Object.keys(BOOK.variants || {{}});
    $('ageSeg').hidden = vKeys.length < 2;
    document.querySelectorAll('#ageSeg button').forEach((b)=>{{
      b.classList.toggle('active', b.dataset.age===st.age);
      b.textContent = b.dataset.age==='7-10' ? t('age710') : t('age36');
    }});
    document.querySelectorAll('#langSeg button').forEach((b)=>b.classList.toggle('active', b.dataset.lang===st.lang));
    $('prevBtn').textContent = t('prev');

    const list = seq();
    const p = list[Math.min(st.idx, Math.max(0, list.length-1))];
    const imgSrc = p && p.images ? (p.images[st.lang] || p.images['zh-TW'] || p.images.en || '') : '';
    if(imgSrc){{ $('pageImg').src = imgSrc; $('pageImg').hidden = false; $('pagePlaceholder').hidden = true; }}
    else {{ $('pageImg').hidden = true; $('pagePlaceholder').hidden = false; $('pagePlaceholder').textContent = pick(p && p.image_text) || pick(BOOK.title); }}

    const panel = $('panel');
    panel.innerHTML = '';
    if(st.view==='story' && p){{
      const meta = document.createElement('div'); meta.className='meta-row';
      meta.innerHTML = (p.branch_id?'<span class="pill pill-branch">'+t('branch')+p.branch_id+'</span>':'') +
        '<span class="pill pill-page">'+(st.idx+1)+' / '+list.length+'</span>';
      panel.appendChild(meta);

      const txt = document.createElement('p'); txt.className='story-text'; txt.textContent = pick(p.full_text);
      panel.appendChild(txt);

      const aSrc = resolveAudio(p);
      const aBar = document.createElement('div'); aBar.className='audio-bar';
      const playBtn = document.createElement('button'); playBtn.type='button'; playBtn.className='btn btn-primary';
      playBtn.textContent = '▶ ' + t('play'); playBtn.disabled = !aSrc;
      playBtn.onclick = ()=>{{
        if(!aSrc) return;
        if(audioEl.paused){{ audioEl.play().then(()=>{{playBtn.textContent='❚❚ '+t('pause');}}).catch(()=>{{}}); }}
        else {{ stopAudio(); playBtn.textContent='▶ '+t('play'); }}
      }};
      aBar.appendChild(playBtn);

      const autoBtn = document.createElement('button'); autoBtn.type='button';
      autoBtn.className = 'btn btn-toggle' + (st.auto?' active':'');
      autoBtn.textContent = t('auto');
      autoBtn.onclick = ()=>{{ st.auto=!st.auto; autoBtn.classList.toggle('active',st.auto); if(!st.auto) clearTimer(); }};
      aBar.appendChild(autoBtn);

      if(st.lang==='zh-TW'){{
        ['yue','zh-CN'].forEach((vk)=>{{
          const vb = document.createElement('button'); vb.type='button';
          vb.className='btn btn-toggle'+(st.voice===vk?' active':'');
          vb.textContent = vk==='yue'?t('yue'):t('cmn');
          vb.onclick = ()=>{{ stopAudio(); st.voice=vk; render(); }};
          aBar.appendChild(vb);
        }});
      }}
      const cd = document.createElement('span'); cd.className='countdown'; cd.id='cdTxt';
      aBar.appendChild(cd);
      panel.appendChild(aBar);

      if(aSrc){{
        if(audioEl.getAttribute('src') !== aSrc) audioEl.src = aSrc;
        if(st.auto){{
          audioEl.play().then(()=>{{playBtn.textContent='❚❚ '+t('pause');}}).catch(()=>{{}});
        }}
      }} else {{ audioEl.removeAttribute('src'); }}

      if(p.cultural_fact && p.cultural_fact.text && p.cultural_fact.text[st.lang]){{
        const fc = document.createElement('div'); fc.className='fact-card';
        const srcTxt = (p.cultural_fact.source && p.cultural_fact.source[st.lang]) || '';
        fc.innerHTML = '<strong>💡 '+t('fact')+'</strong><p>'+p.cultural_fact.text[st.lang]+'</p>' +
          (srcTxt?'<small>'+t('src')+': '+srcTxt+'</small>':'');
        panel.appendChild(fc);
      }}

      if(p.choice && p.choice.options){{
        const box = document.createElement('div'); box.className='choices';
        const cp = document.createElement('p'); cp.textContent = pick(p.choice.prompt) || t('pick');
        box.appendChild(cp);
        const grid = document.createElement('div'); grid.className='choice-grid';
        p.choice.options.forEach((opt)=>{{
          const cb = document.createElement('button'); cb.type='button'; cb.className='btn btn-primary';
          cb.textContent = pick(opt.label);
          cb.onclick = ()=>{{ stopAudio(); st.branch = opt.target_branch_id || opt.branch_id || 'A'; st.idx += 1; render(); triggerFlip('next'); }};
          grid.appendChild(cb);
        }});
        box.appendChild(grid);
        panel.appendChild(box);
      }}

      const isLast = st.idx >= list.length - 1;
      $('prevBtn').disabled = st.idx <= 0;
      $('nextBtn').disabled = Boolean(p.choice && !st.branch);
      $('nextBtn').textContent = isLast ? t('startQuiz') : t('next');
    }} else if(st.view==='quiz'){{
      const qz = variant().quiz || {{questions:[]}};
      const qs = qz.questions || [];
      if(!qs.length){{ st.view='done'; render(); return; }}
      const q = qs[st.qIdx];
      const meta = document.createElement('div'); meta.className='meta-row';
      meta.innerHTML = '<span class="pill pill-speaker">'+t('quiz')+'</span><span class="pill pill-page">'+(st.qIdx+1)+' / '+qs.length+'</span>';
      panel.appendChild(meta);
      const qh = document.createElement('h2'); qh.className='story-text'; qh.textContent = pick(q.question);
      panel.appendChild(qh);
      const optsWrap = document.createElement('div'); optsWrap.className='quiz-opts';
      const fb = document.createElement('div'); fb.className='feedback'; fb.hidden = true;
      const qNext = document.createElement('button'); qNext.type='button'; qNext.className='btn btn-primary'; qNext.hidden = true;
      qNext.textContent = (st.qIdx+1<qs.length)?t('nextQ'):t('seeBadge');
      qNext.onclick = ()=>{{ if(st.qIdx+1<qs.length){{ st.qIdx+=1; st.qAnswered=false; st.qFirst=true; render(); }} else {{ st.view='done'; render(); }} }};
      (q.options||[]).forEach((o,i)=>{{
        const ob = document.createElement('button'); ob.type='button'; ob.className='quiz-opt';
        ob.textContent = pick(o && o.label ? o.label : o);
        ob.onclick = ()=>{{
          if(st.qAnswered) return;
          const isCorrect = q.correct_option_id
            ? (String((o && o.id) || '').toLowerCase() === String(q.correct_option_id).toLowerCase())
            : (i === Number(q.answer_index||0));
          if(isCorrect){{
            st.qAnswered = true;
            if(st.qFirst) st.qScore += 1;
            ob.classList.add('correct');
            fb.hidden = false; fb.textContent = t('correct') + ' ' + pick(q.explanation);
            qNext.hidden = false;
          }} else {{
            st.qFirst = false;
            ob.classList.add('wrong');
            fb.hidden = false; fb.textContent = t('wrong');
          }}
        }};
        optsWrap.appendChild(ob);
      }});
      panel.appendChild(optsWrap); panel.appendChild(fb); panel.appendChild(qNext);
      $('prevBtn').disabled = false; $('nextBtn').disabled = true; $('nextBtn').textContent = t('next');
    }} else {{
      const qz = variant().quiz || {{questions:[]}};
      const bTitle = pick(qz.badge && qz.badge.title) || pick(BOOK.title);
      const wrap = document.createElement('div'); wrap.className='badge-done';
      wrap.innerHTML = '<div class="badge-star">★</div><div class="brand">'+t('done')+'</div><h2 class="title">'+bTitle+'</h2><p>'+t('score').replace('{{s}}',st.qScore).replace('{{n}}',(qz.questions||[]).length)+'</p>';
      const rb = document.createElement('button'); rb.type='button'; rb.className='btn btn-primary'; rb.textContent = t('replay');
      rb.onclick = ()=>{{ st.idx=0; st.branch=null; st.view='story'; render(); }};
      wrap.appendChild(rb);
      panel.appendChild(wrap);
      $('prevBtn').disabled = false; $('nextBtn').disabled = true;
    }}

    const dots = $('dots'); dots.innerHTML = '';
    list.forEach((_,i)=>{{
      const d = document.createElement('button'); d.type='button'; d.className='dot'+(st.view==='story'&&i===st.idx?' active':'');
      d.onclick = ()=>{{ stopAudio(); st.view='story'; st.idx=i; render(); }};
      dots.appendChild(d);
    }});
  }}

  audioEl.addEventListener('ended', ()=>{{ startCountdown(); }});
  $('prevBtn').addEventListener('click', goPrev);
  $('nextBtn').addEventListener('click', goNext);
  document.querySelectorAll('#langSeg button').forEach((b)=>b.addEventListener('click', ()=>{{ stopAudio(); st.lang=b.dataset.lang; render(); }}));
  document.querySelectorAll('#ageSeg button').forEach((b)=>b.addEventListener('click', ()=>{{ stopAudio(); st.age=b.dataset.age; st.auto=st.age==='3-6'; st.idx=0; st.branch=null; st.view='story'; render(); }}));
  document.addEventListener('keydown', (e)=>{{ if(e.key==='ArrowRight'&&st.view==='story') goNext(); else if(e.key==='ArrowLeft') goPrev(); }});
  let sx = 0;
  $('bookFrame').addEventListener('touchstart', (e)=>{{ sx = e.touches[0].clientX; }}, {{passive:true}});
  $('bookFrame').addEventListener('touchend', (e)=>{{ const dx = e.changedTouches[0].clientX - sx; if(dx<-50) goNext(); else if(dx>50) goPrev(); }}, {{passive:true}});
  render();
}})();
</script>
</body>
</html>
"""
    return html.encode("utf-8")


def _readme_bytes(title: str, slug: str, epub_names: Optional[List[str]]) -> bytes:
    lines = [
        f"CityTales (童畫島 · 童畫香江 HarbourTales) — {title}",
        "Application ID: AC-EC-1107",
        "=" * 56,
        "",
        "Contents:",
    ]
    idx = 1
    for ename in (epub_names or []):
        lines.append(
            f"  {idx}. {ename} — EPUB 3.0 interactive e-book (compatible with Apple Books, Calibre, Thorium, Google Play Books)."
        )
        idx += 1
    lines.extend(
        [
            f"  {idx}. html5_flipbook/index.html — Offline HTML5 3D flipbook (unzip first, then double-click index.html in any modern browser; zero internet required).",
            "",
            "Features included in HTML5 Flipbook:",
            "  - Live 4-language switcher (EN / 繁體中文 / 简体中文 / Português)",
            "  - Dual age bands (3–6 yrs / 7–10 yrs with 文化小百科)",
            "  - Synced MP3 voice narration (Cantonese / Mandarin / English / Portuguese) + 5s Auto-Play",
            "  - Interactive Branch A / Branch B choice routing",
            "  - Cultural Quiz & Badge unlock screen",
            "",
            f"Story ID: {slug}",
        ]
    )
    return ("\n".join(lines) + "\n").encode("utf-8")


def _validate_epub_xml_bytes(epub_bytes: bytes) -> Tuple[bool, List[str]]:
    """Verify EPUB 3.0 mimetype ordering and strict XML validity of all XML/OPF/XHTML entries."""
    errs: List[str] = []
    try:
        with zipfile.ZipFile(io.BytesIO(epub_bytes), "r") as zf:
            infos = zf.infolist()
            if not infos or infos[0].filename != "mimetype":
                errs.append("mimetype is not the first entry in EPUB archive.")
            elif infos[0].compress_type != zipfile.ZIP_STORED or zf.read("mimetype") != b"application/epub+zip":
                errs.append("mimetype must be uncompressed ZIP_STORED with value 'application/epub+zip'.")
            for name in zf.namelist():
                if name.endswith((".xml", ".opf", ".xhtml")):
                    try:
                        ET.fromstring(zf.read(name))
                    except ET.ParseError as exc:
                        errs.append(f"XML parse error in {name}: {exc}")
    except Exception as exc:
        errs.append(f"Invalid EPUB ZIP container: {exc}")
    return (len(errs) == 0), errs


def run_stage3_export_compliance(
    book: Dict[str, Any],
    lang: str = "zh-TW",
    age_band: str = "3-6",
    static_dir: Path = PROJECT_ROOT,
    custom_stories_dir: Path = CUSTOM_STORIES_DIR,
    epub_bytes_map: Optional[Dict[str, bytes]] = None,
) -> Dict[str, Any]:
    """Run full 3-Stage Values & Safety Compliance audit (Stage 1 + Stage 2 + Stage 3)."""
    from mcp_pre_illustration.schema import scan_panel_safety
    from mcp_story.schema import scan_story_values_safety

    if lang not in SUPPORTED_LANGS:
        lang = "zh-TW"
    if age_band not in SUPPORTED_AGE_BANDS:
        age_band = "3-6"

    story_id_key = str(book.get("id") or book.get("story_id") or "story")
    variants = book.get("variants") if isinstance(book.get("variants"), dict) and book.get("variants") else {
        age_band: {"pages": book.get("pages") or [], "quiz": book.get("quiz")}
    }

    # --- Stage 1: Post-story values & safety scan across ALL variants ---
    s1_flags: List[Dict[str, Any]] = []
    s1_warnings: List[str] = []
    s1_langs: set[str] = set()
    s1_rules: List[str] = []
    s1_takeaway_ok = False
    for vband, vobj in variants.items():
        if not isinstance(vobj, dict):
            continue
        pseudo_story = {
            "target_languages": book.get("target_languages") or list(SUPPORTED_LANGS),
            "title": book.get("title") or {},
            "outline": book.get("outline") or {},
            "pages": vobj.get("pages") or [],
            "quiz": vobj.get("quiz"),
        }
        rep = scan_story_values_safety(pseudo_story)
        s1_rules = rep["rules_checked"]
        s1_langs.update(rep["checked_languages"])
        s1_takeaway_ok = s1_takeaway_ok or bool(rep["has_positive_takeaway"])
        for f in rep["flags"]:
            entry = dict(f)
            entry["variant"] = vband
            s1_flags.append(entry)
        s1_warnings.extend(rep["warnings"])

    stage1_report = {
        "stage": 1,
        "name": "post_story_values_safety",
        "passed": len(s1_flags) == 0,
        "flags": s1_flags,
        "warnings": sorted(set(s1_warnings)),
        "has_positive_takeaway": s1_takeaway_ok,
        "rules_checked": s1_rules,
        "checked_languages": sorted(s1_langs),
    }

    # --- Stage 2: Pre-illustration safety check (reuse stored Stage-2 report if available) ---
    existing_s2 = (
        (book.get("compliance") or {}).get("stages", {}).get("stage_2_pre_illustration")
        if isinstance(book.get("compliance"), dict)
        else None
    )
    if isinstance(existing_s2, dict) and "passed" in existing_s2:
        stage2_report = copy.deepcopy(existing_s2)
    else:
        s2_flags: List[Dict[str, Any]] = []
        for vband, vobj in variants.items():
            if not isinstance(vobj, dict):
                continue
            for p in vobj.get("pages") or []:
                blob = " ".join([
                    json.dumps(p.get("full_text") or {}, ensure_ascii=False),
                    json.dumps(p.get("image_text") or {}, ensure_ascii=False),
                ])
                for sf in scan_panel_safety(blob, p.get("page_no", "?")):
                    sf_copy = dict(sf)
                    sf_copy["variant"] = vband
                    s2_flags.append(sf_copy)
        stage2_report = {
            "stage": 2,
            "name": "pre_illustration_safety",
            "passed": len(s2_flags) == 0,
            "flags": s2_flags,
            "rules_checked": ["unsafe_climbing", "fire_hazard", "sharp_weapon", "scary_content"],
        }

    # --- Stage 3: Pre-export final audit (assets, quizzes, EPUB XML, values) ---
    missing_assets: List[str] = []
    quiz_errors: List[str] = []
    total_pages_checked = 0
    total_quiz_qs = 0

    branch_errors: List[str] = []
    for vband, vobj in variants.items():
        if not isinstance(vobj, dict):
            continue
        v_pages = vobj.get("pages") or []
        for idx, p in enumerate(v_pages):
            ch = p.get("choice")
            if isinstance(ch, dict) and isinstance(ch.get("options"), list):
                after_bids = {
                    str(ap.get("branch_id"))
                    for ap in v_pages[idx + 1 :]
                    if isinstance(ap, dict) and ap.get("branch_id")
                }
                for opt in ch["options"]:
                    t_bid = str(opt.get("target_branch_id") or "").strip() if isinstance(opt, dict) else ""
                    if t_bid and t_bid not in after_bids:
                        branch_errors.append(f"{vband}:page_{idx+1:02d}: missing branch '{t_bid}'")
        for idx, p in enumerate(v_pages, start=1):
            total_pages_checked += 1
            imgs = p.get("images") if isinstance(p.get("images"), dict) else {}
            img_key = lang if imgs.get(lang) else ("zh-TW" if imgs.get("zh-TW") else "en")
            img_path = _resolve_asset_path(
                imgs.get(img_key), static_dir, custom_stories_dir,
                story_id=story_id_key, asset_kind="image", sub_key=img_key, age_band=str(vband),
            )
            if not img_path:
                missing_assets.append(f"{vband}:page_{idx:02d}:image({img_key})")

            auds = p.get("audio") if isinstance(p.get("audio"), dict) else {}
            aud_rel = _resolve_voice_audio_rel(auds, lang)
            aud_key = next((k for k, v in auds.items() if v == aud_rel), None)
            aud_path = _resolve_asset_path(
                aud_rel, static_dir, custom_stories_dir,
                story_id=story_id_key, asset_kind="audio", sub_key=aud_key, age_band=str(vband),
            )
            if not aud_path:
                missing_assets.append(f"{vband}:page_{idx:02d}:audio({aud_key or lang})")

        qz = vobj.get("quiz")
        if isinstance(qz, dict):
            for qi, q in enumerate(qz.get("questions") or [], start=1):
                total_quiz_qs += 1
                opts = q.get("options") or []
                if len(opts) < 2:
                    quiz_errors.append(f"{vband}:q{qi}: fewer than 2 options")
                for oi, opt in enumerate(opts, start=1):
                    if not _quiz_option_text(opt, lang).strip():
                        quiz_errors.append(f"{vband}:q{qi}:opt{oi} empty label for '{lang}'")
                if not _quiz_correct_answer_text(q, lang).strip():
                    quiz_errors.append(f"{vband}:q{qi}: missing correct answer for '{lang}'")

    epub_xml_valid = True
    epub_errors: List[str] = []
    if epub_bytes_map:
        for ename, ebytes in epub_bytes_map.items():
            ok, errs = _validate_epub_xml_bytes(ebytes)
            if not ok:
                epub_xml_valid = False
                epub_errors.extend(f"{ename}: {e}" for e in errs)

    checks = {
        "text_values_safe": stage1_report["passed"],
        "stage2_safety_safe": stage2_report["passed"],
        "assets_complete": len(missing_assets) == 0,
        "quiz_valid": len(quiz_errors) == 0,
        "branch_integrity_valid": len(branch_errors) == 0,
        "epub_xml_valid": epub_xml_valid,
    }
    stage3_report = {
        "stage": 3,
        "name": "pre_export_final_audit",
        "passed": all(checks.values()),
        "checks": checks,
        "missing_assets": missing_assets,
        "quiz_errors": quiz_errors,
        "branch_errors": branch_errors,
        "epub_errors": epub_errors,
        "stats": {
            "variants_checked": list(variants.keys()),
            "pages_checked": total_pages_checked,
            "quiz_questions_checked": total_quiz_qs,
            "epubs_xml_checked": len(epub_bytes_map or {}),
        },
    }

    overall_passed = bool(
        stage1_report["passed"] and stage2_report["passed"] and stage3_report["passed"]
    )
    return {
        "story_id": story_id_key,
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "overall_passed": overall_passed,
        "stages": {
            "stage_1_post_story": stage1_report,
            "stage_2_pre_illustration": stage2_report,
            "stage_3_pre_export": stage3_report,
        },
    }


def build_html5_flipbook_files(
    book: Dict[str, Any],
    default_lang: str = "zh-TW",
    default_age_band: str = "3-6",
    static_dir: Path = PROJECT_ROOT,
    custom_stories_dir: Path = CUSTOM_STORIES_DIR,
) -> Dict[str, bytes]:
    """Build relative-path file map for a completely offline HTML5 3D flipbook package."""
    if default_lang not in SUPPORTED_LANGS:
        default_lang = "zh-TW"
    if default_age_band not in SUPPORTED_AGE_BANDS:
        default_age_band = "3-6"

    book_copy = copy.deepcopy(book)
    files: Dict[str, bytes] = {}
    src_to_arc: Dict[Path, str] = {}

    story_id_key = str(book_copy.get("id") or "")

    def _bundle_pages(pages: List[Dict[str, Any]], band_tag: str) -> None:
        for idx, page in enumerate(pages, start=1):
            pno = int(page.get("page_no") or idx)
            # Images across all languages
            imgs = page.get("images")
            if isinstance(imgs, dict):
                new_imgs: Dict[str, str] = {}
                for lkey, rel in imgs.items():
                    resolved = _resolve_asset_path(
                        rel, static_dir, custom_stories_dir,
                        story_id=story_id_key, asset_kind="image", sub_key=str(lkey), age_band=band_tag,
                    )
                    if not resolved:
                        continue
                    if resolved not in src_to_arc:
                        _, ext = _guess_image_media_type(resolved)
                        arc = f"assets/images/{lkey}/page_{pno:02d}{ext}"
                        src_to_arc[resolved] = arc
                        files[arc] = resolved.read_bytes()
                    new_imgs[lkey] = f"./{src_to_arc[resolved]}"
                page["images"] = new_imgs

            # Audio across all voices
            auds = page.get("audio")
            if isinstance(auds, dict):
                new_auds: Dict[str, str] = {}
                for vkey, rel in auds.items():
                    resolved = _resolve_asset_path(
                        rel, static_dir, custom_stories_dir,
                        story_id=story_id_key, asset_kind="audio", sub_key=str(vkey), age_band=band_tag,
                    )
                    if not resolved:
                        continue
                    if resolved not in src_to_arc:
                        arc = f"assets/audio/{band_tag}/{vkey}/page_{pno:02d}.mp3"
                        src_to_arc[resolved] = arc
                        files[arc] = resolved.read_bytes()
                    new_auds[vkey] = f"./{src_to_arc[resolved]}"
                page["audio"] = new_auds

    variants = book_copy.get("variants")
    if isinstance(variants, dict) and variants:
        for band_key, var_obj in variants.items():
            if isinstance(var_obj, dict) and isinstance(var_obj.get("pages"), list):
                _bundle_pages(var_obj["pages"], _safe_slug(str(band_key)))
    if isinstance(book_copy.get("pages"), list):
        _bundle_pages(book_copy["pages"], "main")

    slug = _safe_slug(str(book_copy.get("id") or book_copy.get("story_id") or "story"))
    title = _pick_text(book_copy.get("title"), default_lang) or slug
    files["index.html"] = _build_flipbook_html(book_copy, default_lang, default_age_band)
    files["README.txt"] = _readme_bytes(title, slug, None)
    return files


def build_html5_flipbook_zip_bytes(
    book: Dict[str, Any],
    default_lang: str = "zh-TW",
    default_age_band: str = "3-6",
    static_dir: Path = PROJECT_ROOT,
    custom_stories_dir: Path = CUSTOM_STORIES_DIR,
) -> bytes:
    """Pack the offline HTML5 3D flipbook folder into a ZIP archive."""
    files = build_html5_flipbook_files(
        book,
        default_lang=default_lang,
        default_age_band=default_age_band,
        static_dir=static_dir,
        custom_stories_dir=custom_stories_dir,
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for arcname in sorted(files.keys()):
            ctype = zipfile.ZIP_STORED if arcname.endswith((".png", ".jpg", ".jpeg", ".mp3")) else zipfile.ZIP_DEFLATED
            zf.writestr(arcname, files[arcname], compress_type=ctype)
    return buf.getvalue()


def build_export_package(
    book: Dict[str, Any],
    fmt: str = "bundle",
    lang: str = "zh-TW",
    age_band: str = "3-6",
    static_dir: Path = PROJECT_ROOT,
    custom_stories_dir: Path = CUSTOM_STORIES_DIR,
) -> Tuple[bytes, str, str]:
    """Build export artifact and return (bytes, content_type, safe_ascii_filename)."""
    norm_fmt = (fmt or "bundle").strip().lower()
    if norm_fmt not in SUPPORTED_FORMATS:
        raise ValueError(f"Unsupported export format: {norm_fmt}")
    if lang not in SUPPORTED_LANGS:
        lang = "zh-TW"
    if age_band not in SUPPORTED_AGE_BANDS:
        age_band = "3-6"

    slug = _safe_slug(str(book.get("id") or book.get("story_id") or "story"))
    epub_name = f"citytales_{slug}_{lang}_{age_band}.epub"
    title = _pick_text(book.get("title"), lang) or slug

    if norm_fmt == "epub":
        data = build_epub3_bytes(book, lang=lang, age_band=age_band, static_dir=static_dir, custom_stories_dir=custom_stories_dir)
        return data, "application/epub+zip", epub_name

    if norm_fmt == "html5":
        files = build_html5_flipbook_files(
            book,
            default_lang=lang,
            default_age_band=age_band,
            static_dir=static_dir,
            custom_stories_dir=custom_stories_dir,
        )
        compliance = run_stage3_export_compliance(
            book, lang=lang, age_band=age_band,
            static_dir=static_dir, custom_stories_dir=custom_stories_dir,
        )
        files["compliance_report.json"] = json.dumps(compliance, ensure_ascii=False, indent=2).encode("utf-8")
        buf_h = io.BytesIO()
        with zipfile.ZipFile(buf_h, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for arcname in sorted(files.keys()):
                ctype = zipfile.ZIP_STORED if arcname.endswith((".png", ".jpg", ".jpeg", ".mp3")) else zipfile.ZIP_DEFLATED
                zf.writestr(arcname, files[arcname], compress_type=ctype)
        return buf_h.getvalue(), "application/zip", f"citytales_{slug}_html5_flipbook.zip"

    # Combined bundle: EPUB3 for EVERY available age band + offline HTML5 flipbook + compliance_report.json + README
    bands = _available_age_bands(book, age_band)
    epub_names: List[str] = []
    epub_entries: List[Tuple[str, bytes]] = []
    epub_bytes_map: Dict[str, bytes] = {}
    for band in bands:
        b_epub_name = f"citytales_{slug}_{lang}_{band}.epub"
        b_epub_bytes = build_epub3_bytes(
            book, lang=lang, age_band=band, static_dir=static_dir, custom_stories_dir=custom_stories_dir
        )
        epub_names.append(b_epub_name)
        epub_entries.append((b_epub_name, b_epub_bytes))
        epub_bytes_map[b_epub_name] = b_epub_bytes

    compliance = run_stage3_export_compliance(
        book, lang=lang, age_band=age_band,
        static_dir=static_dir, custom_stories_dir=custom_stories_dir,
        epub_bytes_map=epub_bytes_map,
    )

    flip_files = build_html5_flipbook_files(
        book,
        default_lang=lang,
        default_age_band=age_band,
        static_dir=static_dir,
        custom_stories_dir=custom_stories_dir,
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for b_epub_name, b_epub_bytes in epub_entries:
            zf.writestr(b_epub_name, b_epub_bytes, compress_type=zipfile.ZIP_STORED)
        zf.writestr("README.txt", _readme_bytes(title, slug, epub_names), compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr(
            "compliance_report.json",
            json.dumps(compliance, ensure_ascii=False, indent=2).encode("utf-8"),
            compress_type=zipfile.ZIP_DEFLATED,
        )
        for arcname in sorted(flip_files.keys()):
            if arcname == "README.txt":
                continue
            ctype = zipfile.ZIP_STORED if arcname.endswith((".png", ".jpg", ".jpeg", ".mp3")) else zipfile.ZIP_DEFLATED
            zf.writestr(f"html5_flipbook/{arcname}", flip_files[arcname], compress_type=ctype)
    return buf.getvalue(), "application/zip", f"citytales_{slug}_epub3_html5_bundle.zip"
