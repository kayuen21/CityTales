"""Web search & cultural fact-grounding module for CityTales MCP: story.

Provides:
  • MockWebSearchProvider — curated HK heritage facts with authoritative URLs (100% offline)
  • LiveWebSearchProvider — free zero-key live lookup via Wikimedia (zh/en) API
    with DuckDuckGo HTML fallback, plus optional Tavily if TAVILY_API_KEY is set.
  • Pure parsing helpers for deterministic unit testing without network calls.
"""

from __future__ import annotations

import datetime as _dt
import html as _html
import os
import re
from typing import Any, Dict, List
from urllib.parse import parse_qs, unquote, urlparse

USER_AGENT = "CityTales-StoryMCP/0.2 (educational-project; https://www.cyberport.hk/)"
DEFAULT_TIMEOUT = 12.0

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")

_CURATED_FACTS: List[Dict[str, Any]] = [
    {
        "aliases": ("長洲", "长洲", "太平清醮", "搶包山", "抢包山", "cheung chau", "bun festival"),
        "zh_queries": ("長洲太平清醮", "長洲平安包"),
        "en_queries": ("Cheung Chau Bun Festival",),
        "terminology": {
            "preferred_terms": ["平安包", "平安包山", "飄色巡遊", "太平清醮", "Ping On bun"],
            "avoid_terms": ["麵包", "面包", "小麵包", "小面包"],
        },
        "sources": [
            {
                "title": "長洲太平清醮 — 香港非物質文化遺產資料庫",
                "snippet": (
                    "長洲太平清醮（又稱包山節）是香港長洲每年農曆四月初八佛誕前後舉行的傳統節慶，"
                    "以三座大型平安包山、飄色會景巡遊、神功戲及派發蓋有「平安」紅印的平安包聞名，"
                    "2011年列入國家級非物質文化遺產代表性項目名錄。"
                ),
                "url": "https://www.hkichdb.gov.hk/zht/item.html?00c64069-b2e2-4a29-a52f-2068c74b9272",
                "source": "curated_hk_ich",
            },
            {
                "title": "Cheung Chau Bun Festival — Wikipedia",
                "snippet": (
                    "The Cheung Chau Bun Festival (Jiao Festival) is a traditional Taoist festival on Cheung Chau island, "
                    "Hong Kong, featuring bamboo bun towers, the Piu Sik floating colours parade, Cantonese opera, "
                    "and vegetarian steamed buns stamped with 'Peace' (平安)."
                ),
                "url": "https://en.wikipedia.org/wiki/Cheung_Chau_Bun_Festival",
                "source": "curated_wikipedia",
            },
        ],
    },
    {
        "aliases": ("大澳", "棚屋", "tai o", "stilt"),
        "zh_queries": ("大澳棚屋", "大澳"),
        "en_queries": ("Tai O",),
        "terminology": {
            "preferred_terms": ["棚屋", "木柱", "水道", "大澳", "stilt house"],
            "avoid_terms": [],
        },
        "sources": [
            {
                "title": "大澳棚屋 — 維基百科",
                "snippet": (
                    "大澳位於香港大嶼山西部，被譽為「香港威尼斯」，以建於潮間帶水面木柱之上的傳統棚屋聞名。"
                    "棚屋順應潮汐升降而建，鄰里間常以木橋或通道相連，展現蜑家漁村社群生活智慧。"
                ),
                "url": "https://zh.wikipedia.org/wiki/%E5%A4%A7%E6%BE%B3%E6%A3%9A%E5%B1%8B",
                "source": "curated_wikipedia",
            },
            {
                "title": "Tai O — Wikipedia",
                "snippet": (
                    "Tai O is a historic fishing town on western Lantau Island, Hong Kong, famous for stilt houses "
                    "(pang uk) built on wooden stilts over tidal waterways, mangrove habitats, and traditional dried seafood."
                ),
                "url": "https://en.wikipedia.org/wiki/Tai_O",
                "source": "curated_wikipedia",
            },
        ],
    },
    {
        "aliases": ("粵劇", "粤剧", "戲曲", "戏曲", "cantonese opera", "opera"),
        "zh_queries": ("粵劇", "香港神功戲"),
        "en_queries": ("Cantonese opera",),
        "terminology": {
            "preferred_terms": ["粵劇", "戲棚", "水袖", "臉譜", "鑼鼓", "Cantonese opera"],
            "avoid_terms": [],
        },
        "sources": [
            {
                "title": "粵劇 — 香港非物質文化遺產資料庫",
                "snippet": (
                    "粵劇融合唱、做、念、打及鑼鼓音樂，2009年獲列入聯合國教科文組織《人類非物質文化遺產代表作名錄》。"
                    "演員透過水袖、臉譜色彩、頭飾及身段傳遞人物性格與情感。"
                ),
                "url": "https://www.hkichdb.gov.hk/zht/item.html?f233688f-68f6-4c36-ae7e-5b11632c900c",
                "source": "curated_hk_ich",
            },
            {
                "title": "Cantonese opera — Wikipedia",
                "snippet": (
                    "Cantonese opera is a major form of Chinese opera originating in southern China and flourishing in Hong Kong "
                    "and Macau. Inscribed on UNESCO's Intangible Cultural Heritage list in 2009, it combines music, acrobatics, "
                    "expressive water sleeves, and symbolic face-paint colours."
                ),
                "url": "https://en.wikipedia.org/wiki/Cantonese_opera",
                "source": "curated_wikipedia",
            },
        ],
    },
    {
        "aliases": ("叮叮", "電車", "电车", "tram", "ding ding"),
        "zh_queries": ("香港電車", "香港電車文化館"),
        "en_queries": ("Hong Kong Tramways",),
        "terminology": {
            "preferred_terms": ["叮叮電車", "雙層電車", "香港電車", "電車站", "Ding Ding tram"],
            "avoid_terms": [],
        },
        "sources": [
            {
                "title": "香港電車 — 維基百科",
                "snippet": (
                    "香港電車（俗稱「叮叮」）自1904年起在香港島投入服務，是全球唯一全部採用雙層電車的車隊，"
                    "以架空電力驅動，車鈴發出「叮叮」聲響，見證香港逾百年的城市發展。"
                ),
                "url": "https://zh.wikipedia.org/wiki/%E9%A6%99%E6%B8%AF%E9%9B%BB%E8%BB%8A",
                "source": "curated_wikipedia",
            },
            {
                "title": "Hong Kong Tramways — Wikipedia",
                "snippet": (
                    "Hong Kong Tramways has operated along Hong Kong Island since 1904. Known affectionately as 'Ding Ding' "
                    "for its double-bell warning sound, it is the world's only fleet composed entirely of double-decker electric trams."
                ),
                "url": "https://en.wikipedia.org/wiki/Hong_Kong_Tramways",
                "source": "curated_wikipedia",
            },
        ],
    },
]


def _utc_now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _clean_text(raw: str, max_chars: int = 380) -> str:
    text = _html.unescape(_TAG_RE.sub(" ", raw or ""))
    text = _WS_RE.sub(" ", text).strip()
    if len(text) > max_chars:
        text = text[: max_chars - 1].rstrip(" ,;，；") + "…"
    return text


def _unwrap_ddg_url(href: str) -> str:
    """Clean DuckDuckGo redirect links like '//duckduckgo.com/l/?uddg=https%3A%2F%2F...'."""
    raw = _html.unescape((href or "").strip())
    if not raw:
        return ""
    if raw.startswith("//"):
        raw = "https:" + raw
    parsed = urlparse(raw)
    if "duckduckgo.com" in parsed.netloc and parsed.path.startswith("/l/"):
        qs = parse_qs(parsed.query)
        uddg = qs.get("uddg")
        if uddg and uddg[0]:
            return unquote(uddg[0])
    return raw


def parse_wikipedia_query_response(data: Dict[str, Any], source_label: str = "wikipedia") -> List[Dict[str, str]]:
    """Pure parser for Wikimedia MediaWiki generator=search JSON responses."""
    pages_obj = ((data or {}).get("query") or {}).get("pages") or {}
    if isinstance(pages_obj, dict):
        pages = sorted(pages_obj.values(), key=lambda p: p.get("index", 999))
    elif isinstance(pages_obj, list):
        pages = sorted(pages_obj, key=lambda p: p.get("index", 999))
    else:
        return []

    results: List[Dict[str, str]] = []
    for p in pages:
        title = _clean_text(str(p.get("title") or ""), max_chars=140)
        snippet = _clean_text(str(p.get("extract") or ""), max_chars=380)
        url = str(p.get("fullurl") or "").strip()
        if title and snippet and url:
            results.append(
                {
                    "title": title,
                    "snippet": snippet,
                    "url": url,
                    "source": source_label,
                }
            )
    return results


_DDG_LINK_RE = re.compile(
    r'<a[^>]*class="[^"]*result__a[^"]*"[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
    re.IGNORECASE | re.DOTALL,
)
_DDG_SNIPPET_RE = re.compile(
    r'class="[^"]*result__snippet[^"]*"[^>]*>(.*?)</(?:a|div|span)>',
    re.IGNORECASE | re.DOTALL,
)


def parse_duckduckgo_html(html_text: str, max_results: int = 5) -> List[Dict[str, str]]:
    """Pure parser for DuckDuckGo HTML search results."""
    links = list(_DDG_LINK_RE.finditer(html_text or ""))
    snippets = [_clean_text(m.group(1), max_chars=340) for m in _DDG_SNIPPET_RE.finditer(html_text or "")]

    results: List[Dict[str, str]] = []
    for idx, match in enumerate(links):
        if len(results) >= max_results:
            break
        url = _unwrap_ddg_url(match.group(1))
        title = _clean_text(match.group(2), max_chars=160)
        snippet = snippets[idx] if idx < len(snippets) else ""
        if url.startswith(("http://", "https://")) and title:
            results.append(
                {
                    "title": title,
                    "snippet": snippet,
                    "url": url,
                    "source": "duckduckgo",
                }
            )
    return results


def _dedupe_sources(items: List[Dict[str, str]], limit: int) -> List[Dict[str, str]]:
    seen = set()
    out: List[Dict[str, str]] = []
    for item in items:
        url = (item.get("url") or "").strip()
        key = url.rstrip("/").lower() if url else (item.get("title") or "").strip().lower()
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(item)
        if len(out) >= limit:
            break
    return out


class MockWebSearchProvider:
    """Offline deterministic heritage fact provider for tests & no-network environments."""

    name = "mock_web"

    def search(self, theme: str, max_results: int = 5) -> Dict[str, Any]:
        clean = (theme or "").strip()
        low = clean.lower()
        for entry in _CURATED_FACTS:
            if any(alias.lower() in low for alias in entry["aliases"]):
                return {
                    "theme": clean,
                    "provider": self.name,
                    "search_used": True,
                    "queries": [clean],
                    "sources": list(entry["sources"])[:max_results],
                    "terminology": dict(entry.get("terminology") or {"preferred_terms": [], "avoid_terms": []}),
                    "fetched_at": _utc_now_iso(),
                    "warnings": [],
                }

        return {
            "theme": clean,
            "provider": self.name,
            "search_used": True,
            "queries": [clean],
            "sources": [
                {
                    "title": f"{clean} — Offline Placeholder",
                    "snippet": (
                        f"Offline mock mode has no pre-cached facts for '{clean}'. "
                        "Use search_provider='live' to verify facts against Wikipedia/Web."
                    ),
                    "url": "",
                    "source": "offline_unverified",
                }
            ],
            "terminology": {"preferred_terms": [], "avoid_terms": []},
            "fetched_at": _utc_now_iso(),
            "warnings": [f"No curated offline facts cached for '{clean}'; run with search_provider='live' for web verification."],
        }


def _match_curated_entry(theme: str) -> Dict[str, Any] | None:
    low = (theme or "").strip().lower()
    for entry in _CURATED_FACTS:
        if any(alias.lower() in low for alias in entry["aliases"]):
            return entry
    return None


class LiveWebSearchProvider:
    """Zero-key live search via Wikimedia (zh/en) API + DuckDuckGo HTML fallback.

    If TAVILY_API_KEY is set in environment, queries Tavily Search first.
    """

    name = "live_web"

    def __init__(self, timeout: float = DEFAULT_TIMEOUT) -> None:
        self.timeout = timeout
        self.tavily_key = os.getenv("TAVILY_API_KEY", "").strip()

    def _search_tavily(self, client: Any, query: str, max_results: int) -> List[Dict[str, str]]:
        resp = client.post(
            "https://api.tavily.com/search",
            json={
                "api_key": self.tavily_key,
                "query": query,
                "max_results": max_results,
                "search_depth": "basic",
            },
        )
        resp.raise_for_status()
        data = resp.json()
        out: List[Dict[str, str]] = []
        for item in data.get("results") or []:
            title = _clean_text(str(item.get("title") or ""), max_chars=160)
            snippet = _clean_text(str(item.get("content") or ""), max_chars=380)
            url = str(item.get("url") or "").strip()
            if title and url:
                out.append({"title": title, "snippet": snippet, "url": url, "source": "tavily"})
        return out

    def _search_wikipedia(self, client: Any, lang_sub: str, query: str, limit: int) -> List[Dict[str, str]]:
        url = f"https://{lang_sub}.wikipedia.org/w/api.php"
        params = {
            "action": "query",
            "generator": "search",
            "gsrsearch": query,
            "gsrlimit": str(limit),
            "prop": "extracts|info",
            "exintro": "1",
            "explaintext": "1",
            "exchars": "420",
            "inprop": "url",
            "format": "json",
            "utf8": "1",
        }
        resp = client.get(url, params=params, headers={"User-Agent": USER_AGENT})
        resp.raise_for_status()
        return parse_wikipedia_query_response(resp.json(), source_label=f"wikipedia_{lang_sub}")

    def _search_duckduckgo(self, client: Any, query: str, limit: int) -> List[Dict[str, str]]:
        resp = client.get(
            "https://html.duckduckgo.com/html/",
            params={"q": query},
            headers={"User-Agent": USER_AGENT},
        )
        resp.raise_for_status()
        return parse_duckduckgo_html(resp.text, max_results=limit)

    def search(self, theme: str, max_results: int = 5) -> Dict[str, Any]:
        clean = (theme or "").strip()
        max_results = max(1, min(10, int(max_results or 5)))
        warnings: List[str] = []
        queries: List[str] = []
        collected: List[Dict[str, str]] = []
        curated = _match_curated_entry(clean)
        if curated:
            collected.extend(list(curated.get("sources") or []))

        try:
            import httpx
        except ImportError:
            return {
                "theme": clean,
                "provider": self.name,
                "search_used": bool(collected),
                "queries": [],
                "sources": collected[:max_results],
                "terminology": dict((curated or {}).get("terminology") or {"preferred_terms": [], "avoid_terms": []}),
                "fetched_at": _utc_now_iso(),
                "warnings": ["httpx is not installed; live web search unavailable."],
            }

        zh_queries = list((curated or {}).get("zh_queries") or (clean,))
        en_queries = list((curated or {}).get("en_queries") or (clean,))

        with httpx.Client(timeout=self.timeout, follow_redirects=True) as client:
            # 1) Optional Tavily Search if user supplied TAVILY_API_KEY
            if self.tavily_key:
                q_tav = f"{zh_queries[0]} 香港 文化 歷史"
                queries.append(q_tav)
                try:
                    collected.extend(self._search_tavily(client, q_tav, max_results))
                except Exception as exc:
                    warnings.append(f"Tavily search failed: {exc}")

            # 2) Wikimedia API (targeted Chinese then English queries — avoids noisy matches like 哆啦A夢 for 叮叮)
            for zq in zh_queries:
                if len(collected) >= max_results:
                    break
                queries.append(f"zh.wikipedia:{zq}")
                try:
                    collected.extend(self._search_wikipedia(client, "zh", zq, min(3, max_results)))
                except Exception as exc:
                    warnings.append(f"zh.wikipedia search failed: {exc}")

            for eq in en_queries:
                if len(collected) >= max_results:
                    break
                queries.append(f"en.wikipedia:{eq}")
                try:
                    collected.extend(self._search_wikipedia(client, "en", eq, min(2, max_results)))
                except Exception as exc:
                    warnings.append(f"en.wikipedia search failed: {exc}")

            # 3) DuckDuckGo HTML fallback when Wikimedia yielded too few hits
            if len(collected) < 2:
                q_ddg = f"{clean} culture history"
                queries.append(f"ddg:{q_ddg}")
                try:
                    collected.extend(self._search_duckduckgo(client, q_ddg, max_results))
                except Exception as exc:
                    warnings.append(f"DuckDuckGo search failed: {exc}")

        sources = _dedupe_sources(collected, max_results)
        if curated and curated.get("terminology"):
            terminology = dict(curated["terminology"])
        else:
            # Extract clean verified titles as preferred terminology hints for unseen themes
            pref = [
                str(s.get("title") or "").split(" — ")[0].strip()
                for s in sources
                if str(s.get("title") or "").strip()
            ][:6]
            terminology = {"preferred_terms": pref, "avoid_terms": []}

        return {
            "theme": clean,
            "provider": self.name,
            "search_used": True,
            "queries": queries,
            "sources": sources,
            "terminology": terminology,
            "fetched_at": _utc_now_iso(),
            "warnings": warnings,
        }


def search_cultural_facts(
    theme: str,
    max_results: int = 5,
    provider: str = "auto",
    default_mode: str = "mock",
) -> Dict[str, Any]:
    """Search verified cultural facts for a city culture theme.

    provider:
      - 'none' -> disabled (returns empty sources)
      - 'mock' -> MockWebSearchProvider (100% offline)
      - 'live' -> LiveWebSearchProvider (Wikimedia zh/en + DDG fallback + optional Tavily)
      - 'auto' -> uses STORY_WEB_SEARCH env var ('live'/'mock'/'none') or `default_mode`.
    """
    choice = (provider or "auto").strip().lower()
    if choice == "auto":
        env_mode = os.getenv("STORY_WEB_SEARCH", "").strip().lower()
        choice = env_mode if env_mode in ("live", "mock", "none") else default_mode

    if choice == "none":
        return {
            "theme": (theme or "").strip(),
            "provider": "none",
            "search_used": False,
            "queries": [],
            "sources": [],
            "fetched_at": _utc_now_iso(),
            "warnings": [],
        }

    if choice == "live":
        return LiveWebSearchProvider().search(theme, max_results=max_results)

    return MockWebSearchProvider().search(theme, max_results=max_results)
