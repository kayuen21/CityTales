"""Special cultural element reference image search for CityTales MCP: pre-illustration.

Finds real reference photos for distinctive landmarks, foods, costumes, vehicles,
and festival props mentioned in a story so downstream illustration models can
render them accurately (re-drawn into the locked childish colourful 2D cartoon style).

Providers:
  • MockElementImageSearchProvider — deterministic offline curated Wikimedia URLs
  • LiveElementImageSearchProvider — zero-key lookup via Wikipedia PageImages API
    (zh/en) with Wikimedia Commons ImageInfo fallback + optional verified download.
"""

from __future__ import annotations

import datetime as _dt
import html as _html
import io
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

USER_AGENT = "CityTales-PreIllustrationMCP/0.3 (educational-project; https://www.cyberport.hk/)"
DEFAULT_TIMEOUT = 15.0

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
_CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]+")
_BAD_IMAGE_SUBSTRS = (".svg", "flag_of_", "flag%20of", "commons-logo", "wiki-logo", "icon", "locator_map", "map_of_")
_VALID_MIMES = {"image/jpeg", "image/png", "image/webp"}
_EXT_BY_MIME = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}

_CURATED_ELEMENTS: List[Dict[str, Any]] = [
    {
        "aliases": ("長洲", "长洲", "太平清醮", "搶包山", "抢包山", "cheung chau", "bun festival"),
        "elements": [
            {
                "id": "elem_cheung_chau_ferry",
                "name": "Cheung Chau Ferry",
                "visual_focus": "traditional Hong Kong two-deck white-and-blue island passenger ferry approaching Cheung Chau pier",
                "search_queries": [("en", "Cheung Chau Ferry Pier"), ("zh", "長洲渡輪")],
                "keywords": ("ferry", "pier", "渡輪", "碼頭", "小船"),
                "mock_image": {
                    "title": "Cheung Chau Ferry Pier",
                    "image_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/1/18/New_World_First_Ferry_%22Xin_Guang%22_entering_Cheung_Chau_Pier.jpg/640px-New_World_First_Ferry_%22Xin_Guang%22_entering_Cheung_Chau_Pier.jpg",
                    "page_url": "https://en.wikipedia.org/wiki/Cheung_Chau_Ferry_Pier",
                    "width": 640,
                    "height": 480,
                    "summary": "Passenger ferry docking at Cheung Chau Ferry Pier in Hong Kong.",
                    "source": "curated_mock_wikipedia",
                },
            },
            {
                "id": "elem_bun_tower",
                "name": "Cheung Chau Bamboo Bun Tower (包山)",
                "visual_focus": "tall cylindrical bamboo lattice scaffolding towers densely covered in round white steamed buns",
                "search_queries": [("en", "Cheung Chau Bun Festival"), ("zh", "長洲搶包山")],
                "keywords": ("tower", "bamboo", "包山", "竹棚"),
                "mock_image": {
                    "title": "Cheung Chau Bun Festival",
                    "image_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/2/25/CheungChaubun_mountain.jpg/640px-CheungChaubun_mountain.jpg",
                    "page_url": "https://en.wikipedia.org/wiki/Cheung_Chau_Bun_Festival",
                    "width": 640,
                    "height": 428,
                    "summary": "Three tall bamboo lattice bun towers covered with round white steamed buns.",
                    "source": "curated_mock_wikipedia",
                },
            },
            {
                "id": "elem_ping_on_bun",
                "name": "Ping On Bun (平安包)",
                "visual_focus": "round fluffy white Chinese steamed buns with a red circular Peace stamp on top, arranged on woven bamboo steamer trays",
                "search_queries": [("en", "Ping on bun"), ("zh", "平安包")],
                "keywords": ("stamp", "bakery", "steamed bun", "ping on", "平安包", "印章", "紅印", "红印"),
                "mock_image": {
                    "title": "Ping on bun",
                    "image_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/f/fa/Cheung_Chau_Ping-on_buns.jpg/640px-Cheung_Chau_Ping-on_buns.jpg",
                    "page_url": "https://en.wikipedia.org/wiki/Ping_on_bun",
                    "width": 640,
                    "height": 480,
                    "summary": "Traditional white steamed buns stamped with red Chinese characters for peace.",
                    "source": "curated_mock_wikipedia",
                },
            },
            {
                "id": "elem_piu_sik_parade",
                "name": "Cheung Chau Piu Sik Parade (飄色巡遊)",
                "visual_focus": "festive colourful silk parade banners, ceremonial floats, and joyful Hong Kong lion dancers along a sunny island street",
                "search_queries": [("zh", "長洲飄色巡遊"), ("zh", "飄色"), ("en", "Cheung Chau Bun Festival")],
                "keywords": ("piu sik", "parade", "lion", "飄色", "飘色", "巡遊", "巡游", "舞獅", "彩旗"),
                "mock_image": {
                    "title": "長洲飄色巡遊",
                    "image_url": "https://upload.wikimedia.org/wikipedia/commons/6/64/Fluttercolour.jpg",
                    "page_url": "https://zh.wikipedia.org/wiki/%E9%95%B7%E6%B4%B2%E9%A3%84%E8%89%B2%E5%B7%A1%E9%81%8A",
                    "width": 333,
                    "height": 500,
                    "summary": "Children in traditional costume carried on Piu Sik floating colour parade frames.",
                    "source": "curated_mock_wikipedia",
                },
            },
        ],
    },
    {
        "aliases": ("大澳", "棚屋", "tai o", "stilt"),
        "elements": [
            {
                "id": "elem_tai_o_stilt_houses",
                "name": "Tai O Stilt Houses (大澳棚屋)",
                "visual_focus": "traditional wooden stilt houses (pang uk) standing on timber poles over calm tidal waterways",
                "search_queries": [("en", "Tai O"), ("zh", "大澳棚屋")],
                "keywords": ("stilt", "house", "waterway", "canal", "棚屋", "大澳", "水上"),
                "mock_image": {
                    "title": "Tai O",
                    "image_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/8/87/Tai_O_stilt_houses.jpg/640px-Tai_O_stilt_houses.jpg",
                    "page_url": "https://en.wikipedia.org/wiki/Tai_O",
                    "width": 640,
                    "height": 427,
                    "summary": "Historic Tai O stilt houses built on wooden poles over tidal creeks.",
                    "source": "curated_mock_wikipedia",
                },
            },
            {
                "id": "elem_tai_o_sampan",
                "name": "Tai O Sampan Boat",
                "visual_focus": "small colourful wooden fishing sampan boat gliding gently between stilt houses",
                "search_queries": [("en", "Sampan"), ("zh", "舢舨")],
                "keywords": ("boat", "sampan", "小船", "漁船", "舢舨"),
                "mock_image": {
                    "title": "Sampan",
                    "image_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/c/c8/Sampan_Hong_Kong.jpg/640px-Sampan_Hong_Kong.jpg",
                    "page_url": "https://en.wikipedia.org/wiki/Sampan",
                    "width": 640,
                    "height": 427,
                    "summary": "Traditional flat-bottomed wooden sampan boat used in Hong Kong fishing villages.",
                    "source": "curated_mock_wikipedia",
                },
            },
        ],
    },
    {
        "aliases": ("粵劇", "粤剧", "戲曲", "戏曲", "cantonese opera"),
        "elements": [
            {
                "id": "elem_cantonese_opera_costume",
                "name": "Cantonese Opera Costume and Headdress",
                "visual_focus": "ornate embroidered Cantonese opera silk robes, flowing white water sleeves, and sparkling beaded headdress",
                "search_queries": [("en", "Cantonese opera"), ("zh", "粵劇")],
                "keywords": ("costume", "headdress", "sleeve", "opera", "粵劇", "水袖", "頭飾", "臉譜"),
                "mock_image": {
                    "title": "Cantonese opera",
                    "image_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/3/3e/Cantonese_opera_performance.jpg/640px-Cantonese_opera_performance.jpg",
                    "page_url": "https://en.wikipedia.org/wiki/Cantonese_opera",
                    "width": 640,
                    "height": 427,
                    "summary": "Traditional Cantonese opera performers in embroidered silk costumes and headdresses.",
                    "source": "curated_mock_wikipedia",
                },
            },
            {
                "id": "elem_bamboo_theatre",
                "name": "Hong Kong Bamboo Theatre (戲棚)",
                "visual_focus": "traditional colourful temporary bamboo festival opera theatre adorned with red lanterns and patterned awnings",
                "search_queries": [("en", "Bamboo theatre"), ("zh", "戲棚")],
                "keywords": ("stage", "theatre", "bamboo", "戲棚", "舞台", "神功戲"),
                "mock_image": {
                    "title": "Bamboo theatre",
                    "image_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/a/a3/Bamboo_theatre_Hong_Kong.jpg/640px-Bamboo_theatre_Hong_Kong.jpg",
                    "page_url": "https://zh.wikipedia.org/wiki/%E6%88%B2%E6%A3%9A",
                    "width": 640,
                    "height": 480,
                    "summary": "Traditional bamboo scaffolding opera theatre built for Hong Kong festivals.",
                    "source": "curated_mock_wikipedia",
                },
            },
        ],
    },
    {
        "aliases": ("叮叮", "電車", "电车", "tram", "ding ding"),
        "elements": [
            {
                "id": "elem_hk_tram",
                "name": "Hong Kong Double-Decker Tram (叮叮)",
                "visual_focus": "classic slim green Hong Kong double-decker electric streetcar with overhead pantograph pole",
                "search_queries": [("en", "Hong Kong Tramways"), ("zh", "香港電車")],
                "keywords": ("tram", "double-decker", "streetcar", "電車", "叮叮", "雙層"),
                "mock_image": {
                    "title": "Hong Kong Tramways",
                    "image_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/1/12/Hong_Kong_Tramways_120.jpg/640px-Hong_Kong_Tramways_120.jpg",
                    "page_url": "https://en.wikipedia.org/wiki/Hong_Kong_Tramways",
                    "width": 640,
                    "height": 480,
                    "summary": "Iconic green double-decker electric tram running along Hong Kong Island.",
                    "source": "curated_mock_wikipedia",
                },
            },
        ],
    },
    {
        "aliases": ("天星小輪", "天星小轮", "star ferry"),
        "elements": [
            {
                "id": "elem_star_ferry",
                "name": "Star Ferry Hong Kong (天星小輪)",
                "visual_focus": "classic green-and-white double-ended Star Ferry passenger boat crossing Victoria Harbour",
                "search_queries": [("en", "Star Ferry"), ("zh", "天星小輪")],
                "keywords": ("ferry", "harbour", "pier", "天星小輪", "小輪", "維港"),
                "mock_image": {
                    "title": "Star Ferry",
                    "image_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/7/78/Star_Ferry_Hong_Kong.jpg/640px-Star_Ferry_Hong_Kong.jpg",
                    "page_url": "https://en.wikipedia.org/wiki/Star_Ferry",
                    "width": 640,
                    "height": 427,
                    "summary": "Green-and-white Star Ferry crossing Victoria Harbour.",
                    "source": "curated_mock_wikipedia",
                },
            },
        ],
    },
    {
        "aliases": ("大三巴", "st. paul", "saint paul", "ruins of st"),
        "elements": [
            {
                "id": "elem_ruins_st_paul",
                "name": "Ruins of St. Paul's Macau (大三巴牌坊)",
                "visual_focus": "historic ornate carved granite Baroque church facade atop wide stone steps in Macau",
                "search_queries": [("en", "Ruins of St. Paul's"), ("zh", "大三巴牌坊")],
                "keywords": ("st. paul", "saint paul", "facade", "steps", "ruins", "大三巴", "牌坊", "石階"),
                "mock_image": {
                    "title": "Ruins of Saint Paul's",
                    "image_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/f/fc/%E5%A4%A7%E4%B8%89%E5%B7%B4%E7%89%8C%E5%9D%8A.jpg/640px-%E5%A4%A7%E4%B8%89%E5%B7%B4%E7%89%8C%E5%9D%8A.jpg",
                    "page_url": "https://en.wikipedia.org/wiki/Ruins_of_Saint_Paul%27s",
                    "width": 640,
                    "height": 427,
                    "summary": "Historic 17th-century granite facade of the Ruins of Saint Paul's in Macau.",
                    "source": "curated_mock_wikipedia",
                },
            },
        ],
    },
    {
        "aliases": ("舞火龍", "火龍", "大坑", "tai hang", "fire dragon"),
        "elements": [
            {
                "id": "elem_tai_hang_fire_dragon",
                "name": "Tai Hang Fire Dragon (大坑舞火龍)",
                "visual_focus": "long woven pearl-straw festival dragon glowing with soft golden incense-stick dots along a lively village lane",
                "search_queries": [("en", "Tai Hang fire dragon dance"), ("zh", "大坑舞火龍")],
                "keywords": ("dragon", "incense", "parade", "火龍", "舞火龍", "大坑"),
                "mock_image": {
                    "title": "Tai Hang fire dragon dance",
                    "image_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/5/55/Tai_Hang_Fire_Dragon.jpg/640px-Tai_Hang_Fire_Dragon.jpg",
                    "page_url": "https://en.wikipedia.org/wiki/Tai_Hang_fire_dragon_dance",
                    "width": 640,
                    "height": 427,
                    "summary": "Traditional Tai Hang straw dragon studded with glowing incense sticks.",
                    "source": "curated_mock_wikipedia",
                },
            },
        ],
    },
]


def _utc_now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _clean_text(raw: str, max_chars: int = 260) -> str:
    text = _html.unescape(_TAG_RE.sub(" ", raw or ""))
    text = _WS_RE.sub(" ", text).strip()
    if len(text) > max_chars:
        text = text[: max_chars - 1].rstrip(" ,;，；") + "…"
    return text


def _sanitize_ascii_note(text: str) -> str:
    """Strip CJK characters so image-generation prompts never trigger stray Chinese glyphs."""
    cleaned = _CJK_RE.sub("", text or "")
    cleaned = re.sub(r"\(\s*\)", "", cleaned)
    return _WS_RE.sub(" ", cleaned).strip(" ,;:-")


def _is_usable_image_url(url: str, title: str = "", width: int = 0, height: int = 0, mime: str = "") -> bool:
    u = (url or "").strip()
    if not u.startswith(("http://", "https://")):
        return False
    low = (u + " " + (title or "")).lower()
    if any(bad in low for bad in _BAD_IMAGE_SUBSTRS):
        return False
    if mime and mime.lower() not in _VALID_MIMES:
        return False
    if width and height and (width < 240 or height < 180):
        return False
    return True


def _slugify_id(raw: str, fallback: str = "element") -> str:
    ascii_only = re.sub(r"[^a-z0-9]+", "_", (raw or "").lower()).strip("_")
    return ascii_only[:36] if ascii_only else fallback


def parse_wikipedia_pageimages_response(data: Dict[str, Any], lang: str = "en") -> List[Dict[str, Any]]:
    """Pure parser for MediaWiki generator=search + prop=pageimages|extracts|info JSON."""
    if not isinstance(data, dict) or data.get("error"):
        return []
    pages_obj = (data.get("query") or {}).get("pages") or {}
    if isinstance(pages_obj, dict):
        pages = sorted(pages_obj.values(), key=lambda p: p.get("index", 999))
    elif isinstance(pages_obj, list):
        pages = sorted(pages_obj, key=lambda p: p.get("index", 999))
    else:
        return []

    results: List[Dict[str, Any]] = []
    for p in pages:
        thumb = p.get("thumbnail") or {}
        img_url = str(thumb.get("source") or "").strip()
        w = int(thumb.get("width") or 0)
        h = int(thumb.get("height") or 0)
        title = _clean_text(str(p.get("title") or ""), max_chars=140)
        if not _is_usable_image_url(img_url, title=title, width=w, height=h):
            continue
        results.append(
            {
                "title": title,
                "image_url": img_url,
                "page_url": str(p.get("fullurl") or "").strip(),
                "width": w,
                "height": h,
                "summary": _clean_text(str(p.get("extract") or ""), max_chars=240),
                "source": f"wikipedia_pageimages_{lang}",
            }
        )
    return results


def parse_commons_imageinfo_response(data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Pure parser for Wikimedia Commons namespace-6 imageinfo search responses."""
    if not isinstance(data, dict) or data.get("error"):
        return []
    pages_obj = (data.get("query") or {}).get("pages") or {}
    if isinstance(pages_obj, dict):
        pages = sorted(pages_obj.values(), key=lambda p: p.get("index", 999))
    elif isinstance(pages_obj, list):
        pages = sorted(pages_obj, key=lambda p: p.get("index", 999))
    else:
        return []

    results: List[Dict[str, Any]] = []
    for p in pages:
        ii = (p.get("imageinfo") or [{}])[0]
        mime = str(ii.get("mime") or "").lower()
        img_url = str(ii.get("thumburl") or ii.get("url") or "").strip()
        w = int(ii.get("thumbwidth") or ii.get("width") or 0)
        h = int(ii.get("thumbheight") or ii.get("height") or 0)
        title = _clean_text(str(p.get("title") or ""), max_chars=140)
        if not _is_usable_image_url(img_url, title=title, width=w, height=h, mime=mime):
            continue
        meta = ii.get("extmetadata") or {}
        desc = _clean_text(str((meta.get("ImageDescription") or {}).get("value") or ""), max_chars=240)
        results.append(
            {
                "title": title,
                "image_url": img_url,
                "page_url": str(ii.get("descriptionurl") or "").strip(),
                "width": w,
                "height": h,
                "summary": desc,
                "license": _clean_text(str((meta.get("LicenseShortName") or {}).get("value") or ""), max_chars=60),
                "source": "wikimedia_commons",
            }
        )
    return results


def _page_searchable_text(page: Dict[str, Any]) -> str:
    parts = [
        str((page.get("upper_panel") or {}).get("action") or ""),
        str((page.get("lower_panel") or {}).get("action") or ""),
        str(page.get("illustration_brief") or ""),
    ]
    for bucket_name in ("narration_snippet", "overlay_text", "full_text", "image_text"):
        bucket = page.get(bucket_name)
        if isinstance(bucket, dict):
            parts.extend(str(v or "") for v in bucket.values())
    return " ".join(parts).lower()


def extract_special_elements(
    theme: str,
    pages: Optional[List[Dict[str, Any]]] = None,
    facts_used: Optional[List[Dict[str, Any]]] = None,
    max_elements: int = 4,
) -> List[Dict[str, Any]]:
    """Identify the distinctive cultural landmarks, foods, and props needing visual reference images."""
    clean_theme = (theme or "").strip()
    low_theme = clean_theme.lower()
    page_list = list(pages or [])
    max_elements = max(1, min(8, int(max_elements or 4)))

    # 1) Curated high-precision match for core HK/GBA heritage themes
    for entry in _CURATED_ELEMENTS:
        if any(alias.lower() in low_theme for alias in entry["aliases"]):
            matched: List[Dict[str, Any]] = []
            for elem in entry["elements"]:
                page_nos: List[int] = []
                if page_list:
                    kws = tuple(k.lower() for k in elem.get("keywords") or ())
                    for p in page_list:
                        txt = _page_searchable_text(p)
                        if any(k in txt for k in kws):
                            page_nos.append(int(p.get("page_no") or 0))
                if page_list and not page_nos:
                    continue
                matched.append(
                    {
                        "id": elem["id"],
                        "name": elem["name"],
                        "visual_focus": elem["visual_focus"],
                        "search_queries": list(elem["search_queries"]),
                        "page_numbers": sorted(set(n for n in page_nos if n > 0)),
                        "mock_image": dict(elem["mock_image"]),
                    }
                )
            if matched:
                return matched[:max_elements]
            # Fallback if pages didn't contain specific keywords: return top theme elements
            return [
                {
                    "id": elem["id"],
                    "name": elem["name"],
                    "visual_focus": elem["visual_focus"],
                    "search_queries": list(elem["search_queries"]),
                    "page_numbers": [1, 2] if page_list else [],
                    "mock_image": dict(elem["mock_image"]),
                }
                for elem in entry["elements"][:max_elements]
            ]

    # 2) Generic automatic fallback for ANY unseen city / heritage theme
    default_pages = [int(p.get("page_no") or idx + 1) for idx, p in enumerate(page_list[:2])] if page_list else []
    slug = _slugify_id(clean_theme, fallback="heritage_subject")
    elements: List[Dict[str, Any]] = [
        {
            "id": f"elem_{slug}",
            "name": clean_theme or "Cultural Landmark",
            "visual_focus": f"authentic real-world architecture, colours, and details of {_sanitize_ascii_note(clean_theme) or 'the featured cultural landmark'}",
            "search_queries": [("zh", clean_theme), ("en", clean_theme)],
            "page_numbers": default_pages or [],
            "mock_image": {
                "title": f"{clean_theme} — Offline Placeholder",
                "image_url": "",
                "page_url": "",
                "width": 0,
                "height": 0,
                "summary": f"Offline mock mode has no cached reference photo for '{clean_theme}'. Run with image_search='live' to fetch Wikimedia references.",
                "source": "offline_unverified",
            },
        }
    ]
    # Add an extra element from facts_used titles if present and distinct
    for fact in facts_used or []:
        if len(elements) >= max_elements:
            break
        ft = str(fact.get("title") or "").split("—")[0].split("-")[0].strip()
        if not ft or ft.lower() == low_theme:
            continue
        f_slug = _slugify_id(ft, fallback=f"detail_{len(elements)+1}")
        elements.append(
            {
                "id": f"elem_{f_slug}",
                "name": ft,
                "visual_focus": f"authentic cultural details of {_sanitize_ascii_note(ft) or 'this heritage detail'}",
                "search_queries": [("zh", ft), ("en", ft)],
                "page_numbers": [int(page_list[min(2, len(page_list) - 1)].get("page_no") or 3)] if page_list else [],
                "mock_image": {
                    "title": f"{ft} — Offline Placeholder",
                    "image_url": "",
                    "page_url": "",
                    "width": 0,
                    "height": 0,
                    "summary": f"Offline mock mode placeholder for '{ft}'.",
                    "source": "offline_unverified",
                },
            }
        )
    return elements


def _dedupe_images(items: List[Dict[str, Any]], limit: int) -> List[Dict[str, Any]]:
    seen = set()
    out: List[Dict[str, Any]] = []
    for item in items:
        url = (item.get("image_url") or "").strip()
        key = url.split("?")[0].lower() if url else (item.get("title") or "").strip().lower()
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(item)
        if len(out) >= limit:
            break
    return out


def _download_verified_image(client: Any, url: str, dest_base: Path) -> Tuple[Optional[str], Optional[str]]:
    """Download an image URL, verify it opens cleanly with Pillow, and save to disk."""
    try:
        resp = client.get(url, headers={"User-Agent": USER_AGENT})
        resp.raise_for_status()
        ctype = (resp.headers.get("content-type") or "").split(";")[0].strip().lower()
        if ctype not in _VALID_MIMES:
            # Allow image bytes even if CDN sends octet-stream; Pillow verifies format below
            ext = ".jpg"
        else:
            ext = _EXT_BY_MIME.get(ctype, ".jpg")
        content = resp.content
        if len(content) < 512:
            return None, f"Downloaded file too small ({len(content)} bytes) for {url}"

        from PIL import Image

        with Image.open(io.BytesIO(content)) as im:
            fmt = (im.format or "").upper()
            im.verify()
        if fmt == "PNG":
            ext = ".png"
        elif fmt == "WEBP":
            ext = ".webp"
        elif fmt in ("JPEG", "MPO"):
            ext = ".jpg"

        dest = dest_base.with_suffix(ext)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content)
        return str(dest), None
    except Exception as exc:
        return None, f"Download failed for {url}: {exc}"


class MockElementImageSearchProvider:
    """Offline deterministic special-element image search provider."""

    name = "mock_image_search"

    def search(
        self,
        theme: str,
        elements: Optional[List[Dict[str, Any]]] = None,
        pages: Optional[List[Dict[str, Any]]] = None,
        max_results_per_element: int = 2,
        download_dir: Optional[str] = None,
        max_elements: int = 4,
    ) -> Dict[str, Any]:
        target_elems = elements if elements is not None else extract_special_elements(theme, pages=pages, max_elements=max_elements)
        results: List[Dict[str, Any]] = []
        warnings: List[str] = []
        for elem in target_elems:
            mock_img = elem.get("mock_image")
            imgs = [dict(mock_img)] if isinstance(mock_img, dict) and mock_img.get("image_url") else []
            if not imgs and isinstance(mock_img, dict):
                warnings.append(f"No curated offline reference photo cached for '{elem.get('name', '')}'.")
            results.append(
                {
                    "id": elem.get("id") or _slugify_id(str(elem.get("name") or "")),
                    "name": elem.get("name") or "",
                    "visual_focus": elem.get("visual_focus") or "",
                    "page_numbers": list(elem.get("page_numbers") or []),
                    "search_queries": [f"{lang}:{q}" for lang, q in (elem.get("search_queries") or [])],
                    "images": imgs[:max_results_per_element],
                    "selected_image": imgs[0] if imgs else None,
                    "local_path": None,
                }
            )
        return {
            "theme": (theme or "").strip(),
            "provider": self.name,
            "search_used": True,
            "download_dir": download_dir,
            "fetched_at": _utc_now_iso(),
            "elements": results,
            "warnings": warnings,
        }


class LiveElementImageSearchProvider:
    """Zero-key live reference photo lookup via Wikipedia PageImages (zh/en) + Commons fallback."""

    name = "live_image_search"

    def __init__(self, timeout: float = DEFAULT_TIMEOUT) -> None:
        self.timeout = timeout

    def _search_wikipedia_pageimages(self, client: Any, lang: str, query: str, limit: int) -> List[Dict[str, Any]]:
        url = f"https://{lang}.wikipedia.org/w/api.php"
        params = {
            "action": "query",
            "generator": "search",
            "gsrsearch": query,
            "gsrlimit": str(max(limit, 3)),
            "prop": "pageimages|extracts|info",
            "pithumbsize": "640",
            "exintro": "1",
            "explaintext": "1",
            "exchars": "220",
            "inprop": "url",
            "format": "json",
            "utf8": "1",
        }
        resp = client.get(url, params=params, headers={"User-Agent": USER_AGENT})
        resp.raise_for_status()
        return parse_wikipedia_pageimages_response(resp.json(), lang=lang)

    def _search_commons(self, client: Any, query: str, limit: int) -> List[Dict[str, Any]]:
        resp = client.get(
            "https://commons.wikimedia.org/w/api.php",
            params={
                "action": "query",
                "generator": "search",
                "gsrsearch": query,
                "gsrnamespace": "6",
                "gsrlimit": str(max(limit, 3)),
                "prop": "imageinfo",
                "iiprop": "url|size|mime|extmetadata",
                "iiurlwidth": "640",
                "format": "json",
            },
            headers={"User-Agent": USER_AGENT},
        )
        resp.raise_for_status()
        return parse_commons_imageinfo_response(resp.json())

    def search(
        self,
        theme: str,
        elements: Optional[List[Dict[str, Any]]] = None,
        pages: Optional[List[Dict[str, Any]]] = None,
        max_results_per_element: int = 2,
        download_dir: Optional[str] = None,
        max_elements: int = 4,
    ) -> Dict[str, Any]:
        clean_theme = (theme or "").strip()
        target_elems = elements if elements is not None else extract_special_elements(clean_theme, pages=pages, max_elements=max_elements)
        max_results_per_element = max(1, min(5, int(max_results_per_element or 2)))
        warnings: List[str] = []
        results: List[Dict[str, Any]] = []

        try:
            import httpx
        except ImportError:
            return {
                "theme": clean_theme,
                "provider": self.name,
                "search_used": False,
                "download_dir": download_dir,
                "fetched_at": _utc_now_iso(),
                "elements": [],
                "warnings": ["httpx is not installed; live element image search unavailable."],
            }

        dl_root = Path(download_dir) if download_dir else None
        if dl_root:
            dl_root.mkdir(parents=True, exist_ok=True)

        with httpx.Client(timeout=self.timeout, follow_redirects=True) as client:
            for elem in target_elems:
                eid = str(elem.get("id") or _slugify_id(str(elem.get("name") or "")))
                name = str(elem.get("name") or "")
                queries = list(elem.get("search_queries") or [("zh", name), ("en", name)])
                collected: List[Dict[str, Any]] = []
                used_queries: List[str] = []

                for q_item in queries:
                    if isinstance(q_item, (list, tuple)) and len(q_item) == 2:
                        lang, q_text = str(q_item[0]), str(q_item[1]).strip()
                    else:
                        lang, q_text = "en", str(q_item).strip()
                    if not q_text:
                        continue
                    used_queries.append(f"{lang}:{q_text}")
                    try:
                        collected.extend(self._search_wikipedia_pageimages(client, lang, q_text, max_results_per_element))
                    except Exception as exc:
                        warnings.append(f"Wikipedia PageImages ({lang}:{q_text}) failed: {exc}")
                    if len(_dedupe_images(collected, max_results_per_element)) >= max_results_per_element:
                        break

                # Fallback to Wikimedia Commons file search when Wikipedia returned nothing
                if not collected:
                    fallback_q = _sanitize_ascii_note(name) or name
                    used_queries.append(f"commons:{fallback_q}")
                    try:
                        collected.extend(self._search_commons(client, fallback_q, max_results_per_element))
                    except Exception as exc:
                        warnings.append(f"Wikimedia Commons ({fallback_q}) failed: {exc}")

                imgs = _dedupe_images(collected, max_results_per_element)
                selected = imgs[0] if imgs else None
                local_path: Optional[str] = None
                if dl_root and selected and selected.get("image_url"):
                    # Try top candidates in order until one downloads & passes Pillow verify
                    for cand in imgs:
                        lp, err = _download_verified_image(client, cand["image_url"], dl_root / eid)
                        if lp:
                            selected = cand
                            local_path = lp
                            cand["local_path"] = lp
                            break
                        if err:
                            warnings.append(err)

                results.append(
                    {
                        "id": eid,
                        "name": name,
                        "visual_focus": elem.get("visual_focus") or "",
                        "page_numbers": list(elem.get("page_numbers") or []),
                        "search_queries": used_queries,
                        "images": imgs,
                        "selected_image": selected,
                        "local_path": local_path,
                    }
                )

        return {
            "theme": clean_theme,
            "provider": self.name,
            "search_used": True,
            "download_dir": str(dl_root) if dl_root else None,
            "fetched_at": _utc_now_iso(),
            "elements": results,
            "warnings": warnings,
        }


def _normalize_custom_elements(raw_elements: List[Any], theme: str) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for idx, item in enumerate(raw_elements, start=1):
        if isinstance(item, str):
            name = item.strip()
            if not name:
                continue
            has_cjk = bool(_CJK_RE.search(name))
            out.append(
                {
                    "id": f"elem_{_slugify_id(name, fallback=f'custom_{idx}')}",
                    "name": name,
                    "visual_focus": f"authentic real-world appearance of {_sanitize_ascii_note(name) or 'the cultural subject'}",
                    "search_queries": [("zh", name), ("en", name)] if has_cjk else [("en", name), ("zh", name)],
                    "page_numbers": [],
                    "mock_image": {
                        "title": f"{name} — Offline Placeholder",
                        "image_url": "",
                        "page_url": "",
                        "width": 0,
                        "height": 0,
                        "summary": f"Offline mock placeholder for '{name}' ({theme}).",
                        "source": "offline_unverified",
                    },
                }
            )
        elif isinstance(item, dict) and str(item.get("name") or "").strip():
            out.append(dict(item))
    return out


def search_element_reference_images(
    theme: str,
    elements: Optional[List[Any]] = None,
    pages: Optional[List[Dict[str, Any]]] = None,
    max_results_per_element: int = 2,
    provider: str = "auto",
    default_mode: str = "mock",
    download_dir: Optional[str] = None,
    max_elements: int = 4,
) -> Dict[str, Any]:
    """Search verified reference photos for special cultural elements in a story theme."""
    choice = (provider or "auto").strip().lower()
    if choice == "auto":
        env_mode = os.getenv("PRE_ILLUSTRATION_IMAGE_SEARCH", "").strip().lower()
        choice = env_mode if env_mode in ("live", "mock", "none") else default_mode

    if choice == "none":
        return {
            "theme": (theme or "").strip(),
            "provider": "none",
            "search_used": False,
            "download_dir": download_dir,
            "fetched_at": _utc_now_iso(),
            "elements": [],
            "warnings": [],
        }

    norm_elems = _normalize_custom_elements(elements, theme) if elements else None
    if choice == "live":
        return LiveElementImageSearchProvider().search(
            theme=theme,
            elements=norm_elems,
            pages=pages,
            max_results_per_element=max_results_per_element,
            download_dir=download_dir,
            max_elements=max_elements,
        )
    return MockElementImageSearchProvider().search(
        theme=theme,
        elements=norm_elems,
        pages=pages,
        max_results_per_element=max_results_per_element,
        download_dir=download_dir,
        max_elements=max_elements,
    )


def enrich_storyboard_with_element_images(
    storyboard: Dict[str, Any],
    provider: str = "auto",
    default_mode: str = "mock",
    download_dir: Optional[str] = None,
    max_elements: int = 4,
) -> Dict[str, Any]:
    """Attach verified cultural-element reference images & English visual cues to a storyboard."""
    theme = str(storyboard.get("theme") or "")
    pages = list(storyboard.get("pages") or [])
    res = search_element_reference_images(
        theme=theme,
        elements=None,
        pages=pages,
        max_results_per_element=2,
        provider=provider,
        default_mode=default_mode,
        download_dir=download_dir,
        max_elements=max_elements,
    )

    elem_refs = res.get("elements") or []
    storyboard["element_references"] = elem_refs
    storyboard["element_image_search"] = {
        "provider": res.get("provider"),
        "search_used": bool(res.get("search_used")),
        "download_dir": res.get("download_dir"),
        "fetched_at": res.get("fetched_at"),
        "warnings": list(res.get("warnings") or []),
    }

    # Index elements by page number
    by_page: Dict[int, List[Dict[str, Any]]] = {}
    for elem in elem_refs:
        for pno in elem.get("page_numbers") or []:
            by_page.setdefault(int(pno), []).append(elem)

    for page in pages:
        pno = int(page.get("page_no") or 0)
        matched = by_page.get(pno) or []
        if not matched:
            page["element_reference_ids"] = []
            page["element_references"] = []
            continue

        compact: List[Dict[str, Any]] = []
        cue_parts: List[str] = []
        for elem in matched:
            sel = elem.get("selected_image") or {}
            compact.append(
                {
                    "id": elem.get("id"),
                    "name": elem.get("name"),
                    "visual_focus": elem.get("visual_focus"),
                    "image_url": sel.get("image_url") or "",
                    "page_url": sel.get("page_url") or "",
                    "local_path": elem.get("local_path"),
                }
            )
            clean_focus = _sanitize_ascii_note(str(elem.get("visual_focus") or ""))
            if clean_focus:
                cue_parts.append(clean_focus)

        page["element_reference_ids"] = [c["id"] for c in compact]
        page["element_references"] = compact

        # Append concise English grounding cue directly to prompt (idempotent check)
        if cue_parts:
            marker = "Cultural visual accuracy cue:"
            prompt = str(page.get("image_prompt") or "")
            if marker not in prompt:
                joined = "; ".join(cue_parts)
                page["image_prompt"] = (
                    f"{prompt.rstrip()} {marker} depict authentic {joined}, "
                    "re-drawn in the same childish colourful 2D cartoon picture-book style."
                ).strip()

    storyboard["pages"] = pages
    return storyboard
