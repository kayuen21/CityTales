"""Verified OpenRouter `qwen/qwen-audio-3.1-tts-flash` character voice presets."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

VOICE_PRESETS: Dict[str, Dict[str, Dict[str, Any]]] = {
    "zh-TW": {
        "narrator": {
            "voice": "longanhuan_v3.1",
            "role": "Warm children's picture-book storyteller (旁白)",
            "instructions": (
                "Speak in a warm, gentle, joyful children's picture-book storyteller tone "
                "for young kids aged 3 to 6, with clear articulation and light wonder."
            ),
        },
        "char_mom": {
            "voice": "longanhuan_v3.1",
            "role": "Warm children's picture-book storyteller (旁白)",
            "instructions": (
                "Speak in a warm, gentle, joyful children's picture-book storyteller tone "
                "for young kids aged 3 to 6, with clear articulation and light wonder."
            ),
        },
        "char_ben": {
            "voice": "longanhuan_v3.1",
            "role": "Warm children's picture-book storyteller (旁白)",
            "instructions": (
                "Speak in a warm, gentle, joyful children's picture-book storyteller tone "
                "for young kids aged 3 to 6, with clear articulation and light wonder."
            ),
        },
    },
    "zh-CN": {
        "narrator": {
            "voice": "longanhuan_v3.1",
            "role": "Warm children's picture-book storyteller (旁白)",
            "instructions": (
                "Speak in a warm, gentle, joyful children's picture-book storyteller tone "
                "for young kids aged 3 to 6, with clear articulation and light wonder."
            ),
        },
        "char_mom": {
            "voice": "longanhuan_v3.1",
            "role": "Warm children's picture-book storyteller (旁白)",
            "instructions": (
                "Speak in a warm, gentle, joyful children's picture-book storyteller tone "
                "for young kids aged 3 to 6, with clear articulation and light wonder."
            ),
        },
        "char_ben": {
            "voice": "longanhuan_v3.1",
            "role": "Warm children's picture-book storyteller (旁白)",
            "instructions": (
                "Speak in a warm, gentle, joyful children's picture-book storyteller tone "
                "for young kids aged 3 to 6, with clear articulation and light wonder."
            ),
        },
    },
    "yue": {
        "narrator": {
            "voice": "longanhuan_v3.1",
            "role": "Cantonese children's picture-book storyteller (廣東話旁白)",
            "instructions": "请用广东话表达。全程只用香港粤语朗读，不可切换普通话。",
        },
        "char_mom": {
            "voice": "longanhuan_v3.1",
            "role": "Cantonese children's picture-book storyteller (廣東話旁白)",
            "instructions": "请用广东话表达。全程只用香港粤语朗读，不可切换普通话。",
        },
        "char_ben": {
            "voice": "longanhuan_v3.1",
            "role": "Cantonese children's picture-book storyteller (廣東話旁白)",
            "instructions": "请用广东话表达。全程只用香港粤语朗读，不可切换普通话。",
        },
    },
    "en": {
        "narrator": {
            "voice": "Emily_v3.1",
            "role": "Warm children's picture-book storyteller (Narrator)",
            "instructions": (
                "Read aloud in a warm, cheerful children's storybook narrator voice for young kids, "
                "clear, expressive, and inviting."
            ),
        },
        "char_mom": {
            "voice": "Emily_v3.1",
            "role": "Warm children's picture-book storyteller (Narrator)",
            "instructions": (
                "Read aloud in a warm, cheerful children's storybook narrator voice for young kids, "
                "clear, expressive, and inviting."
            ),
        },
        "char_ben": {
            "voice": "Emily_v3.1",
            "role": "Warm children's picture-book storyteller (Narrator)",
            "instructions": (
                "Read aloud in a warm, cheerful children's storybook narrator voice for young kids, "
                "clear, expressive, and inviting."
            ),
        },
    },
    "pt": {
        "narrator": {
            "voice": "qwen-audio-3.1-tts-flash-farol_pt",
            "role": "Storyteller (European Portuguese)",
            "instructions": (
                "Read aloud in clear, warm European Portuguese (pt-PT) like a cheerful children's "
                "picture-book narrator."
            ),
        },
        "char_mom": {
            "voice": "qwen-audio-3.1-tts-flash-farol_pt",
            "role": "Storyteller (European Portuguese)",
            "instructions": (
                "Read aloud in clear, warm European Portuguese (pt-PT) like a cheerful children's "
                "picture-book narrator."
            ),
        },
        "char_ben": {
            "voice": "qwen-audio-3.1-tts-flash-farol_pt",
            "role": "Storyteller (European Portuguese)",
            "instructions": (
                "Read aloud in clear, warm European Portuguese (pt-PT) like a cheerful children's "
                "picture-book narrator."
            ),
        },
    },
}

_LANG_ALIASES = {
    "zh": "zh-TW",
    "zh-hant": "zh-TW",
    "zh-tw": "zh-TW",
    "zh-hans": "zh-CN",
    "zh-cn": "zh-CN",
    "yue": "yue",
    "zh-hk": "yue",
    "cantonese": "yue",
    "廣東話": "yue",
    "广东话": "yue",
    "粵語": "yue",
    "粤语": "yue",
    "en-us": "en",
    "en-gb": "en",
    "en": "en",
    "pt-pt": "pt",
    "pt-br": "pt",
    "pt": "pt",
}


def normalize_lang(lang: str | None) -> str:
    key = (lang or "zh-TW").strip().lower().replace("_", "-")
    return _LANG_ALIASES.get(key, "zh-TW")


def resolve_voice_preset(
    lang: str = "zh-TW",
    speaker: str = "narrator",
    voice_override: Optional[str] = None,
    speed_override: Optional[float] = None,
    instructions_override: Optional[str] = None,
    age_band: str = "3-6",
) -> Dict[str, Any]:
    norm_lang = normalize_lang(lang)
    norm_speaker = (speaker or "narrator").strip()
    lang_map = VOICE_PRESETS.get(norm_lang, VOICE_PRESETS["zh-TW"])
    preset = lang_map.get(norm_speaker) or lang_map["narrator"]

    default_speed = 0.92
    raw_speed = default_speed if speed_override is None else float(speed_override)
    clamped_speed = max(0.5, min(2.0, round(raw_speed, 2)))

    return {
        "lang": norm_lang,
        "speaker": norm_speaker,
        "voice": (voice_override or preset["voice"]).strip(),
        "speed": clamped_speed,
        "instructions": (instructions_override if instructions_override is not None else preset["instructions"]).strip(),
        "role": preset["role"],
    }


def list_voice_presets(lang: Optional[str] = None) -> Dict[str, Any]:
    if lang:
        norm = normalize_lang(lang)
        return {norm: VOICE_PRESETS[norm]}
    return {k: dict(v) for k, v in VOICE_PRESETS.items()}
