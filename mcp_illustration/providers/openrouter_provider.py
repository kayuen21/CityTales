"""OpenRouter Unified Image API provider (default: `bytedance-seed/seedream-5-5`).

Reads API key strictly from environment:
  OPENROUTER_API_KEY=sk-or-v1-...
Optional overrides:
  OPENROUTER_IMAGE_URL=https://openrouter.ai/api/v1/images
  OPENROUTER_IMAGE_MODEL=bytedance-seed/seedream-5-5
"""

from __future__ import annotations

import base64
import io
import mimetypes
import os
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

from .base import IllustrationProvider, IllustrationRequest

DEFAULT_IMAGE_URL = "https://openrouter.ai/api/v1/images"
DEFAULT_MODEL = "bytedance-seed/seedream-5-5"


def _is_text_only_image_model(model_id: str) -> bool:
    """True for text-to-image-only models (e.g. `recraft/recraft-v4.1-flash-v2`)."""
    mid = (model_id or "").strip().lower()
    return mid.startswith("recraft/") and "remove-background" not in mid

_CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]+")


def _extract_single_pose_bytes(image_path: Path) -> Tuple[bytes, str]:
    """Crop a wide multi-pose white-background turnaround sheet to its leftmost single pose in memory.

    Leaves the source file on disk completely untouched. Single-pose images or non-white
    backgrounds are returned unmodified.
    """
    mime, _ = mimetypes.guess_type(str(image_path))
    if not mime or not mime.startswith("image/"):
        mime = "image/jpeg" if image_path.suffix.lower() in (".jpg", ".jpeg") else "image/png"

    try:
        from PIL import Image

        with Image.open(image_path) as im:
            rgb = im.convert("RGB")
            w, h = rgb.size
            if w / max(1, h) < 1.4:
                return image_path.read_bytes(), mime

            min_span = max(20, int(w * 0.12))
            spans = []
            in_span = False
            start = 0
            for x in range(w):
                has_ink = any(
                    (px[0] < 245 or px[1] < 245 or px[2] < 245)
                    for px in (rgb.getpixel((x, y)) for y in range(0, h, 3))
                )
                if has_ink and not in_span:
                    in_span = True
                    start = x
                elif not has_ink and in_span:
                    in_span = False
                    if x - start >= min_span:
                        spans.append((start, x))
            if in_span and (w - start) >= min_span:
                spans.append((start, w))

            if len(spans) >= 2:
                x0, x1 = spans[0]
                gap = max(0, spans[1][0] - x1)
                gap_mid = (x1 + spans[1][0]) // 2
                pad = min(24, max(4, gap // 2))
                left = max(0, x0 - pad)
                right = min(gap_mid if gap > 0 else x1, x1 + pad)
                if right > left:
                    cropped = rgb.crop((left, 0, right, h))
                    buf = io.BytesIO()
                    cropped.save(buf, format="PNG")
                    return buf.getvalue(), "image/png"
    except Exception:
        pass

    return image_path.read_bytes(), mime


def _encode_image_data_url(image_path: str | Path, auto_crop_turnaround: bool = True) -> str:
    p = Path(image_path)
    if not p.exists():
        raise FileNotFoundError(f"Reference image not found: {p}")
    if auto_crop_turnaround:
        raw_bytes, mime = _extract_single_pose_bytes(p)
    else:
        mime, _ = mimetypes.guess_type(str(p))
        if not mime or not mime.startswith("image/"):
            mime = "image/jpeg" if p.suffix.lower() in (".jpg", ".jpeg") else "image/png"
        raw_bytes = p.read_bytes()
    b64 = base64.b64encode(raw_bytes).decode("ascii")
    return f"data:{mime};base64,{b64}"


_SIGN_PHRASE_RE = re.compile(
    r"\b(shop\s+signboards?|restaurant\s+signs?|store\s+signs?|neon\s+signs?|street\s+signs?|"
    r"menu\s+boards?|wall\s+menus?|calligraphy\s+banners?|wooden\s+plaques?|signboards?|signage|shop\s+plaques?)\b",
    re.IGNORECASE,
)

_ZERO_TEXT_RULE = (
    "STRICT ZERO TEXT RULE: Generate ZERO text, ZERO Chinese characters, ZERO English letters, "
    "ZERO numbers, ZERO shop signboards, ZERO wall menus, ZERO posters, ZERO plaques, ZERO logos, "
    "ZERO speech bubbles anywhere inside the image. Leave every storefront awning, wall, plaque, "
    "cup, and banner completely blank without any writing."
)

_GROUNDING_ANATOMY_RULE = (
    "STRICT PHYSICAL GROUNDING & ANATOMY RULE: ZERO floating or levitating objects, "
    "utensils, strainers, teapots, cups, food, or props in mid-air — every object MUST "
    "rest solidly on a table, counter, tray, or ground, or be held directly by a clearly "
    "visible person's attached hand. ZERO disembodied hands, floating hands, severed forearms, "
    "or arms entering from the panel edge without a visible body — every hand and arm MUST "
    "attach visibly to a full character's shoulders, torso, and head inside the frame. "
    "ZERO thought bubbles or detached floating food icons."
)

_HAND_CLOSEUP_RE = re.compile(
    r"\b(?:close-up\s+of\s+(?:a\s+|the\s+)?(?:[\w'-]+\s+)?hands?|"
    r"disembodied\s+(?:hands?|arms?|forearms?)|"
    r"floating\s+(?:hands?|arms?)|"
    r"(?:a|one)\s+(?:cropped\s+)?hand\s+(?:holding|pouring|lifting|reaching|pointing))\b",
    re.IGNORECASE,
)
_FLOATING_LANTERN_RE = re.compile(r"\bfloating\s+lanterns?\b", re.IGNORECASE)
_FLOATING_PROP_RE = re.compile(
    r"\b(?:floating|levitating)\s+(?:cups?|teacups?|teapots?|strainers?|tea\s+strainers?|tea\s+bags?|food|buns?|toast|plates?|utensils?|props?|objects?|icons?)\b",
    re.IGNORECASE,
)
_THOUGHT_BUBBLE_RE = re.compile(r"\bthought\s+bubbles?\b", re.IGNORECASE)


def _sanitize_prompt_for_image_model(prompt: str) -> str:
    """Replace stray Chinese festival names & sign/disembodied-hand triggers so image models never draw text or floating parts."""
    text = (prompt or "").replace("長洲太平清醮", "Cheung Chau Bun Festival")
    text = text.replace("长洲太平清醮", "Cheung Chau Bun Festival")
    text = text.replace("小包", "Ben").replace("包媽媽", "Mommy Bao").replace("包妈妈", "Mommy Bao")
    text = _SIGN_PHRASE_RE.sub("blank colourful awning", text)
    text = _HAND_CLOSEUP_RE.sub(
        "medium waist-up view of a visible person with full head, shoulders, and attached arms",
        text,
    )
    text = _FLOATING_LANTERN_RE.sub("lanterns strung overhead on cords", text)
    text = _FLOATING_PROP_RE.sub("grounded item resting on the counter", text)
    text = _THOUGHT_BUBBLE_RE.sub("cheerful smiling expression", text)
    text = _CJK_RE.sub("", text)
    return re.sub(r"\s{2,}", " ", text).strip()


class OpenRouterIllustrationProvider(IllustrationProvider):
    """Generates reference-conditioned cartoon pages via OpenRouter (default: `bytedance-seed/seedream-5-0-flash`)."""

    name = "openrouter"

    def __init__(
        self,
        api_key: str | None = None,
        endpoint: str | None = None,
        model: str | None = None,
        timeout: float = 120.0,
        max_retries: int = 5,
    ) -> None:
        self.api_key = (api_key if api_key is not None else os.getenv("OPENROUTER_API_KEY", "")).strip()
        self.endpoint = (endpoint or os.getenv("OPENROUTER_IMAGE_URL", DEFAULT_IMAGE_URL)).strip()
        self.model = (model or os.getenv("OPENROUTER_IMAGE_MODEL", DEFAULT_MODEL)).strip()
        self.timeout = timeout
        self.max_retries = max_retries

    def _require_key(self) -> None:
        if not self.api_key:
            raise RuntimeError(
                "OPENROUTER_API_KEY is not set. Export OPENROUTER_API_KEY and pass provider='openrouter', "
                "or pass provider='mock' to run offline without an API key."
            )

    def _prepare_payload(self, req: IllustrationRequest) -> Tuple[Dict[str, Any], List[str]]:
        model_id = (req.model or self.model or DEFAULT_MODEL).strip()
        clean_prompt = _sanitize_prompt_for_image_model(req.prompt)

        # Text-to-image-only branch (Recraft V4.1 Flash V2: no input_references, no @Image tokens)
        if _is_text_only_image_model(model_id):
            detail_parts: List[str] = []
            used_extras: List[str] = []
            for item in (req.extra_references or [])[:2]:
                elem_name = _sanitize_prompt_for_image_model(str(item.get("name") or "").strip())
                elem_focus = _sanitize_prompt_for_image_model(str(item.get("visual_focus") or "").strip())
                if elem_name or elem_focus:
                    detail_parts.append(f"{elem_name}: {elem_focus}".strip(": "))
                    used_extras.append(elem_name or "cultural detail")

            char_anchor = (
                "Childish colourful 2D cartoon children's picture book comic page with bold clean outlines, "
                "flat cel shading, warm joyful palette, NO text, NO letters, NO speech bubbles. "
                "EXACTLY 2 main characters — ONE boy (Ben: 5yo HK boy, round cheeks, messy chestnut hair, "
                "tiny white steamed-bun pin, golden-yellow tee with bun icon, coral shorts, mint backpack, red sneakers) "
                "and ONE mother (Mommy Bao: warm 30s HK mother, dark-brown ponytail with coral scrunchie, "
                "soft mint cardigan over cream blouse, mustard knee-length skirt, comfy flats). "
                "Maintain natural scale (Mommy Bao ~1.6x Ben's height, grounded on same solid surface). "
                "At most 1 Ben and 1 Mommy Bao per panel (never duplicate them); any supporting shopkeeper holding a prop must show full head, shoulders, torso, and attached arms. "
            )
            detail_clause = (
                "Authentic heritage details: " + "; ".join(detail_parts) + ". "
                if detail_parts
                else ""
            )
            tail_rules = f"{_GROUNDING_ANATOMY_RULE} {_ZERO_TEXT_RULE}"
            full_prompt = (char_anchor + detail_clause + clean_prompt + " " + tail_rules).strip()
            if len(full_prompt) > 2800:
                max_body = 2800 - len(tail_rules) - 1
                full_prompt = (char_anchor + detail_clause + clean_prompt)[:max_body].rstrip() + " " + tail_rules

            payload: Dict[str, Any] = {
                "model": model_id,
                "prompt": full_prompt,
                "aspect_ratio": req.aspect_ratio or "2:3",
                "n": 1,
            }
            return payload, used_extras

        input_refs = []
        extra_clauses = []
        used_extras = []

        if req.reference_image_path:
            data_url = _encode_image_data_url(req.reference_image_path)
            input_refs.append(
                {
                    "type": "image_url",
                    "image_url": {"url": data_url},
                }
            )

        # Attach up to 2 verified cultural-element reference photos as @Image2 / @Image3
        for item in (req.extra_references or [])[:2]:
            ref_path = item.get("path") or item.get("local_path") or ""
            if not ref_path or not Path(ref_path).exists():
                continue
            ref_idx = len(input_refs) + 1
            data_url = _encode_image_data_url(ref_path, auto_crop_turnaround=False)
            input_refs.append(
                {
                    "type": "image_url",
                    "image_url": {"url": data_url},
                }
            )
            elem_name = _sanitize_prompt_for_image_model(str(item.get("name") or "cultural element"))
            elem_focus = _sanitize_prompt_for_image_model(str(item.get("visual_focus") or ""))
            label = f"{elem_name}: {elem_focus}".strip(": ")
            extra_clauses.append(
                f"Visual accuracy reference (@Image{ref_idx} = {label}): use @Image{ref_idx} ONLY for "
                "the authentic architectural/prop shape and cultural details, re-drawn seamlessly into "
                "the same childish colourful 2D cartoon picture-book style. ALWAYS adapt sky colour and lighting "
                f"to match the prompt's exact time of day (NEVER copy daytime blue sky brightness from @Image{ref_idx} "
                "into a sunset or starry night scene). Keep ONLY the solo pair Ben and Mommy Bao from @Image1 as the "
                f"2 characters; do NOT copy photorealism or real people from @Image{ref_idx}. "
                f"STRICTLY OMIT/ERASE any text, Chinese characters, shop signboards, menus, posters, or street signs visible in @Image{ref_idx} — "
                "render all awnings, storefronts, and walls completely text-free."
            )
            used_extras.append(elem_name or Path(ref_path).name)

        if req.reference_image_path:
            prefix = (
                "Keep the EXACT solo pair of 2 characters from @Image1 — ONE boy (Ben) and ONE mother (Mommy Bao) — "
                "with identical faces, hairstyles, outfits, tiny white bun pin, coral ribbon scrunchie, mint cardigan, "
                "mustard skirt, coral shorts, mint backpack, red sneakers, and childish colourful 2D cartoon "
                "picture-book style. Maintain natural, consistent scale (Mommy Bao ~1.6x Ben's height; never giant "
                "relative to bridges, railings, buildings, boats, or vehicles; both grounded on the same solid surface). "
                "Draw at most 1 Ben and 1 Mommy Bao in each panel (NEVER duplicate Ben or Mommy Bao); "
                "if a supporting shopkeeper, tea master, or artisan holds or pours an object, draw that person's FULL visible "
                "head, shoulders, torso, and attached arms inside the panel. "
                f"{_ZERO_TEXT_RULE} {_GROUNDING_ANATOMY_RULE} "
            )
            if extra_clauses:
                prefix += " ".join(extra_clauses) + " "
            full_prompt = (prefix + clean_prompt + " " + _GROUNDING_ANATOMY_RULE + " " + _ZERO_TEXT_RULE).strip()
        else:
            full_prompt = (
                _GROUNDING_ANATOMY_RULE + " " + _ZERO_TEXT_RULE + " "
                + " ".join(extra_clauses) + " " + clean_prompt + " "
                + _GROUNDING_ANATOMY_RULE + " " + _ZERO_TEXT_RULE
            ).strip()

        payload: Dict[str, Any] = {
            "model": model_id,
            "prompt": full_prompt,
            "aspect_ratio": req.aspect_ratio or "2:3",
            "resolution": req.resolution or "1K",
            "output_format": req.output_format or "png",
            "response_format": "b64_json",
            "n": 1,
        }

        if input_refs:
            payload["input_references"] = input_refs

        return payload, used_extras

    def build_payload(self, req: IllustrationRequest) -> Dict[str, Any]:
        payload, _ = self._prepare_payload(req)
        return payload

    def extract_image_bytes(self, resp_json: Dict[str, Any], client: Any = None) -> bytes:
        """Flexibly extract raw image bytes from OpenRouter image API responses."""
        # Standard unified shape: {"data": [{"b64_json": "..."}]} or [{"url": "..."}]
        data_list = resp_json.get("data")
        if isinstance(data_list, list) and data_list:
            first = data_list[0]
            if isinstance(first, dict):
                if first.get("b64_json"):
                    raw_b64 = first["b64_json"]
                    if raw_b64.startswith("data:") and "," in raw_b64:
                        raw_b64 = raw_b64.split(",", 1)[1]
                    return base64.b64decode(raw_b64)
                if first.get("url"):
                    url = str(first["url"])
                    if url.startswith("data:") and "," in url:
                        return base64.b64decode(url.split(",", 1)[1])
                    if client is None:
                        import httpx

                        r = httpx.get(url, timeout=60.0, follow_redirects=True)
                        r.raise_for_status()
                        return r.content
                    r = client.get(url, follow_redirects=True)
                    r.raise_for_status()
                    return r.content

        # Fallback chat-completions shape: choices[0].message.images[0].image_url.url
        choices = resp_json.get("choices")
        if isinstance(choices, list) and choices:
            msg = choices[0].get("message") or {}
            images = msg.get("images") or []
            if images and isinstance(images[0], dict):
                url = ((images[0].get("image_url") or {}).get("url")) or ""
                if url.startswith("data:") and "," in url:
                    return base64.b64decode(url.split(",", 1)[1])

        raise ValueError(f"Could not extract image bytes from OpenRouter response keys: {list(resp_json.keys())}")

    def generate_image(self, req: IllustrationRequest) -> Tuple[bytes, Dict[str, Any]]:
        self._require_key()
        import httpx

        payload, used_extras = self._prepare_payload(req)
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://www.cyberport.hk/",
            "X-Title": "CityTales MCP Illustration",
        }

        last_err: Exception | None = None
        with httpx.Client(timeout=self.timeout, follow_redirects=True) as client:
            for attempt in range(self.max_retries + 1):
                try:
                    resp = client.post(self.endpoint, headers=headers, json=payload)
                    is_in_flight_402 = (
                        resp.status_code == 402
                        and "in_flight_budget_exhausted" in (resp.text or "")
                    )
                    if is_in_flight_402 and attempt < self.max_retries:
                        time.sleep(min(15.0, 4.0 * (attempt + 1)))
                        continue
                    if resp.status_code in (429, 500, 502, 503, 504) and attempt < self.max_retries:
                        time.sleep(2.5 * (attempt + 1))
                        continue
                    if resp.status_code >= 400:
                        detail = resp.text[:400]
                        raise RuntimeError(f"OpenRouter HTTP {resp.status_code}: {detail}")
                    body = resp.json()
                    img_bytes = self.extract_image_bytes(body, client=client)
                    return img_bytes, {
                        "provider": self.name,
                        "model": payload["model"],
                        "aspect_ratio": payload.get("aspect_ratio"),
                        "resolution": payload.get("resolution"),
                        "reference_used": bool(req.reference_image_path),
                        "extra_references_used": list(used_extras),
                        "usage": body.get("usage"),
                        "attempts": attempt + 1,
                    }
                except RuntimeError:
                    raise
                except Exception as exc:
                    last_err = exc
                    if attempt < self.max_retries:
                        time.sleep(2.0 * (attempt + 1))
                        continue
                    raise
        raise RuntimeError(f"OpenRouter image generation failed: {last_err}")
