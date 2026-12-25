"""Generate 7–10 age-band narration storyboard JSONs from `mcp_story.age_7_10_content`
so `mcp_voice/cli.py` can synthesize 0.98x unified-narrator MP3 tracks for all 4 books."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mcp_story.age_7_10_content import AGE_7_10_BOOKS  # noqa: E402

THEME_NAMES = {
    "cheungchau": "長洲太平清醮",
    "taio": "大澳棚屋",
    "opera": "粵劇",
    "tram": "叮叮電車",
}


def main() -> None:
    out_dir = ROOT / "mcp_pre_illustration"
    for key, pages_7_10 in AGE_7_10_BOOKS.items():
        base_sb = json.loads((out_dir / f"sample_8pages_{key}.json").read_text(encoding="utf-8"))
        out_pages = []
        for idx, p7 in enumerate(pages_7_10):
            base_p = base_sb["pages"][idx]
            full = p7["full_text"]
            narration = {
                "yue": full["zh-TW"],
                "zh-TW": full["zh-TW"],
                "zh-CN": full["zh-CN"],
                "en": full["en"],
                "pt": full["pt"],
            }
            out_pages.append(
                {
                    "page_no": int(p7["page_no"]),
                    "source_scene_id": base_p.get("source_scene_id"),
                    "branch_id": base_p.get("branch_id"),
                    "speaker": "narrator",
                    "narration_snippet": narration,
                    "full_text": narration,
                    "overlay_text": base_p.get("overlay_text") or {},
                }
            )
        sb7 = {
            "story_id": f"{key}-7-10",
            "theme": THEME_NAMES[key],
            "age_band": "7-10",
            "target_languages": ["yue", "zh-CN", "en", "pt"],
            "pages": out_pages,
        }
        out_path = out_dir / f"voice_7_10_{key}.json"
        out_path.write_text(json.dumps(sb7, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Wrote {out_path} ({len(out_pages)} pages, age_band=7-10)")


if __name__ == "__main__":
    main()
