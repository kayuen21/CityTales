"""TTS-only pronunciation lexicon & rare-character risk auditor for Hong Kong,
Macau, and GBA cultural-heritage stories.

Replaces hard-to-read characters (like 醮 in 太平清醮, 蜑 in 蜑家, 涌 in 東涌/鰂魚涌,
埗 in 深水埗, 氹 in 氹仔, 糍 in 糯米糍, 粿 in 茶粿, etc.) with exact-tone
homophones strictly for the TTS input sent to OpenRouter, while keeping the
displayed and stored story text 100% authentic.

Why homophone respelling instead of SSML `<phoneme>`:
OpenRouter's `/api/v1/audio/speech` schema for `qwen/qwen-audio-3.1-tts-flash`
does not expose DashScope's `enable_ssml` flag, so raw SSML tags would be read
aloud literally. A TTS-only lexicon works reliably across all OpenRouter TTS
models and languages.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from .voices import normalize_lang

# Ordered longest-phrase-first inside each language so compound place names
# and festival terms always match before single characters.
PRONUNCIATION_LEXICON: Dict[str, List[Tuple[str, str]]] = {
    "yue": [
        # Festivals & rituals
        ("太平清醮", "太平清照"),  # 醮 ziu3 ≈ 照 ziu3
        ("打醮", "打照"),
        ("醮", "照"),
        ("盂蘭勝會", "余蘭勝會"),  # 盂 jyu4 ≈ 余 jyu4
        ("盂兰胜会", "余兰胜会"),
        ("盂蘭", "余蘭"),
        ("盂兰", "余兰"),
        ("貔貅", "皮休"),          # 貔貅 pei4 jau1 ≈ 皮休
        # Fishing & village heritage
        ("蜑家", "蛋家"),          # 蜑 daan6 ≈ 蛋 daan6
        ("蜑民", "蛋民"),
        ("舢舨", "舢板"),          # 舨 baan2 ≈ 板 baan2
        # Hong Kong place names (compound-only to avoid corrupting unrelated words)
        ("鰂魚涌", "則魚沖"),      # zak1 jyu4 cung1
        ("鲗鱼涌", "则鱼冲"),
        ("東涌", "東沖"),          # cung1 (not jung2)
        ("东涌", "东冲"),
        ("蠔涌", "豪沖"),          # hou4 cung1
        ("蚝涌", "豪冲"),
        ("深水埗", "深水寶"),      # bou2
        ("大埔", "大布"),          # bou3
        ("大嶼山", "大余山"),      # jyu4
        ("大屿山", "大余山"),
        ("鴨脷洲", "鴨利洲"),      # lei6
        ("鸭脷洲", "鸭利洲"),
        ("筲箕灣", "梢基灣"),      # saau1 gei1
        ("筲箕湾", "梢基湾"),
        ("滘西洲", "教西洲"),      # gaau3
        # Traditional foods & heritage arts
        ("糯米糍", "糯米慈"),      # ci4
        ("茶粿", "茶果"),          # gwo2
        ("楹聯", "盈聯"),          # jing4
        ("楹联", "盈联"),
        # Easily mispronounced storybook terms
        ("包媽媽", "包麻媽"),        # HK Cantonese maa4 maa1 (low-high) — avoids flat maa4 maa4
        ("包妈妈", "包麻妈"),
        ("媽媽", "麻媽"),
        ("妈妈", "麻妈"),
        ("繪本", "潰本"),          # 繪 kui2 ≈ 潰 kui2 (NOT wui6)
        ("绘本", "溃本"),
        ("繪畫", "潰畫"),
        ("绘画", "溃画"),
        ("描繪", "描潰"),
        ("描绘", "描溃"),
        ("繪", "潰"),
        ("绘", "溃"),
        # 駛 / 驶 (HK Cantonese sai2 ≈ 洗 sai2, NOT si2)
        ("行駛", "行洗"),
        ("行驶", "行洗"),
        ("駛來", "洗來"),
        ("驶来", "洗来"),
        ("駛過", "洗過"),
        ("驶过", "洗过"),
        ("駛入", "洗入"),
        ("驶入", "洗入"),
        ("駛向", "洗向"),
        ("驶向", "洗向"),
        ("駛", "洗"),
        ("驶", "洗"),
        # 胖 (HK Cantonese: bun6 for 肥胖/白白胖胖; pun4 for classical 心廣體胖)
        ("心廣體胖", "心廣體盤"),
        ("心广体胖", "心广体盘"),
        ("白白胖胖", "白白伴伴"),
        ("肥胖", "肥伴"),
        ("胖胖", "伴伴"),
        ("胖", "伴"),
        # 甩 (Cantonese colloquial lat1 is often misread by TTS in literary compounds like 甩著/甩水袖)
        ("甩水袖", "揮水袖"),
        ("甩了甩", "揮了揮"),
        ("甩著", "揮著"),
        ("甩着", "挥着"),
        ("甩動", "揮動"),
        ("甩动", "挥动"),
    ],
    "zh-TW": [
        # Festivals & rituals
        ("太平清醮", "太平清叫"),  # 醮 jiào ≈ 叫 jiào
        ("打醮", "打叫"),
        ("醮", "叫"),
        ("盂蘭勝會", "余蘭勝會"),  # 盂 yú ≈ 余 yú
        ("盂兰胜会", "余兰胜会"),
        ("盂蘭", "余蘭"),
        ("盂兰", "余兰"),
        ("貔貅", "皮休"),          # pí xiū
        # Fishing & village heritage
        ("蜑家", "蛋家"),          # 蜑 dàn ≈ 蛋 dàn
        ("蜑民", "蛋民"),
        ("舢舨", "舢板"),          # 舨 bǎn ≈ 板 bǎn
        # Hong Kong & Macau place names (compound-only)
        ("鰂魚涌", "則魚沖"),      # zé yú chōng
        ("鲗鱼涌", "则鱼冲"),
        ("東涌", "東沖"),          # chōng (not yǒng)
        ("东涌", "东冲"),
        ("蠔涌", "豪沖"),          # háo chōng
        ("蚝涌", "豪冲"),
        ("深水埗", "深水步"),      # bù
        ("紅磡", "紅看"),          # kàn
        ("红磡", "红看"),
        ("大埔", "大布"),          # bù
        ("鴨脷洲", "鴨利洲"),      # lì
        ("鸭脷洲", "鸭利洲"),
        ("筲箕灣", "梢基灣"),      # shāo jī
        ("筲箕湾", "梢基湾"),
        ("滘西洲", "叫西洲"),      # jiào
        ("氹仔", "蕩仔"),          # dàng zǎi
        # Traditional foods & heritage arts
        ("糯米糍", "糯米慈"),      # cí
        ("茶粿", "茶果"),          # guǒ
        ("缽仔糕", "波仔糕"),      # bō
        ("钵仔糕", "波仔糕"),
        ("廿四味", "念四味"),      # niàn
        ("楹聯", "盈聯"),          # yíng
        ("楹联", "盈联"),
    ],
    "zh-CN": [
        # Festivals & rituals
        ("太平清醮", "太平清叫"),  # 醮 jiào ≈ 叫 jiào
        ("打醮", "打叫"),
        ("醮", "叫"),
        ("盂蘭勝會", "余蘭勝會"),
        ("盂兰胜会", "余兰胜会"),
        ("盂蘭", "余蘭"),
        ("盂兰", "余兰"),
        ("貔貅", "皮休"),
        # Fishing & village heritage
        ("蜑家", "蛋家"),
        ("蜑民", "蛋民"),
        ("舢舨", "舢板"),
        # Hong Kong & Macau place names (compound-only)
        ("鰂魚涌", "則魚沖"),
        ("鲗鱼涌", "则鱼冲"),
        ("東涌", "東沖"),
        ("东涌", "东冲"),
        ("蠔涌", "豪沖"),
        ("蚝涌", "豪冲"),
        ("深水埗", "深水步"),
        ("紅磡", "紅看"),
        ("红磡", "红看"),
        ("大埔", "大布"),
        ("鴨脷洲", "鴨利洲"),
        ("鸭脷洲", "鸭利洲"),
        ("筲箕灣", "梢基灣"),
        ("筲箕湾", "梢基湾"),
        ("滘西洲", "叫西洲"),
        ("氹仔", "荡仔"),
        # Traditional foods & heritage arts
        ("糯米糍", "糯米慈"),
        ("茶粿", "茶果"),
        ("缽仔糕", "波仔糕"),
        ("钵仔糕", "波仔糕"),
        ("廿四味", "念四味"),
        ("楹聯", "盈聯"),
        ("楹联", "盈联"),
    ],
}

# Watchlist of rare / dialect / easily mispronounced HK-Macau-GBA characters
# that should be reviewed if they appear unmapped outside known compounds.
RARE_PRONUNCIATION_WATCHLIST: Dict[str, str] = {
    "醮": "ziu3 (yue) / jiào (mandarin) — festival ritual",
    "蜑": "daan6 (yue) / dàn (mandarin) — Tanka fishing community",
    "磡": "ham3 (yue) / kàn (mandarin) — Hung Hom (紅磡)",
    "氹": "tam5 (yue) / dàng (mandarin) — Taipa (氹仔)",
    "滘": "gaau3 (yue) / jiào (mandarin) — Kau Sai Chau (滘西洲)",
    "埗": "bou2 (yue) / bù (mandarin) — Sham Shui Po (深水埗)",
    "鰂": "zak1 (yue) / zé (mandarin) — Quarry Bay (鰂魚涌)",
    "鲗": "zak1 (yue) / zé (mandarin) — Quarry Bay simplified",
    "盂": "jyu4 (yue) / yú (mandarin) — Yu Lan festival (盂蘭)",
    "貔": "pei4 (yue) / pí (mandarin) — Pixiu (貔貅)",
    "貅": "jau1 (yue) / xiū (mandarin) — Pixiu (貔貅)",
    "粿": "gwo2 (yue) / guǒ (mandarin) — Cha Kwo (茶粿)",
    "糍": "ci4 (yue) / cí (mandarin) — Lo Mai Chi (糯米糍)",
    "缽": "but3 (yue) / bō (mandarin) — Put Chai Ko (缽仔糕)",
    "钵": "but3 (yue) / bō (mandarin) — Put Chai Ko simplified",
    "筲": "saau1 (yue) / shāo (mandarin) — Shau Kei Wan (筲箕灣)",
    "脷": "lei6 (yue) / lì (mandarin) — Ap Lei Chau (鴨脷洲)",
    "廿": "jaa6 (yue) / niàn (mandarin) — twenty (廿四味)",
    "楹": "jing4 (yue) / yíng (mandarin) — couplets (楹聯)",
    "糉": "zung2 (yue) / zòng (mandarin) — zongzi variant",
    "粽": "zung2 (yue) / zòng (mandarin) — zongzi",
    "祠": "ci4 (yue) / cí (mandarin) — ancestral hall",
    "繪": "kui2 (yue, HK standard — NOT wui6) / huì (mandarin) — picture book / drawing (繪本)",
    "绘": "kui2 (yue, HK standard — NOT wui6) / huì (mandarin) — picture book / drawing simplified",
    "駛": "sai2 (yue, HK standard — NOT si2) / shǐ (mandarin) — drive / travel (行駛 / 駛來)",
    "驶": "sai2 (yue, HK standard — NOT si2) / shǐ (mandarin) — drive / travel simplified",
    "胖": "bun6 (yue, HK standard — 肥胖/白白胖胖) / pun4 (心廣體胖) / pàng (mandarin)",
    "甩": "lat1 (yue) — TTS frequently misreads in 甩著/甩水袖; prefer 揮動/揮著",
}


def list_pronunciation_lexicon(lang: Optional[str] = None) -> Dict[str, List[Dict[str, str]]]:
    """Return built-in pronunciation mappings as JSON-serializable dicts."""
    if lang:
        norm = normalize_lang(lang)
        return {norm: [{"from": s, "to": d} for s, d in PRONUNCIATION_LEXICON.get(norm, ())]}
    return {
        k: [{"from": s, "to": d} for s, d in rules]
        for k, rules in PRONUNCIATION_LEXICON.items()
    }


def apply_pronunciation_lexicon(
    text: str,
    lang: str = "zh-TW",
    custom_overrides: Optional[Dict[str, str]] = None,
) -> Tuple[str, List[Dict[str, str]]]:
    """Return `(tts_text, applied_replacements)` without altering authentic display text."""
    working = text or ""
    applied: List[Dict[str, str]] = []
    if not working:
        return working, applied

    # 1) Apply caller-supplied overrides first (longest key first)
    if custom_overrides:
        for src in sorted(custom_overrides.keys(), key=len, reverse=True):
            dst = str(custom_overrides[src])
            if src and src in working and src != dst:
                working = working.replace(src, dst)
                applied.append({"from": src, "to": dst, "source": "custom"})

    # 2) Apply built-in cultural lexicon for the normalized language
    norm_lang = normalize_lang(lang)
    for src, dst in PRONUNCIATION_LEXICON.get(norm_lang, ()):
        if src in working:
            working = working.replace(src, dst)
            applied.append({"from": src, "to": dst, "source": "lexicon"})

    # 3) Cantonese TTS-only quotation normalization: prevents Qwen-Audio-3.1-TTS Flash
    # from resetting dialect from Cantonese to Mandarin right after `：「` / `：“`.
    if norm_lang == "yue":
        quote_rules = [
            ("：「", "，"),
            ("：“", "，"),
            ('："', "，"),
            ("：'", "，"),
            ("「", ""),
            ("」", ""),
            ("『", ""),
            ("』", ""),
            ("“", ""),
            ("”", ""),
        ]
        for src, dst in quote_rules:
            if src in working:
                working = working.replace(src, dst)
                applied.append({"from": src, "to": dst, "source": "yue_quote_norm"})

    return working, applied


def audit_pronunciation_risks(
    text: str,
    lang: str = "zh-TW",
    custom_overrides: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Apply lexicon fixes and flag any remaining rare / CJK-Ext-A/B characters."""
    norm_lang = normalize_lang(lang)
    tts_input, applied_fixes = apply_pronunciation_lexicon(text or "", norm_lang, custom_overrides)

    remaining: List[Dict[str, str]] = []
    seen = set()
    if norm_lang in ("zh-TW", "zh-CN", "yue"):
        for ch in tts_input:
            if ch in seen:
                continue
            code = ord(ch)
            if ch in RARE_PRONUNCIATION_WATCHLIST:
                seen.add(ch)
                remaining.append(
                    {
                        "char": ch,
                        "codepoint": f"U+{code:04X}",
                        "reason": "watchlist",
                        "hint": RARE_PRONUNCIATION_WATCHLIST[ch],
                    }
                )
            elif (0x3400 <= code <= 0x4DBF) or (code >= 0x20000):
                seen.add(ch)
                remaining.append(
                    {
                        "char": ch,
                        "codepoint": f"U+{code:04X}",
                        "reason": "cjk_ext_rare",
                        "hint": "Rare CJK Extension A/B character — verify TTS pronunciation manually.",
                    }
                )

    return {
        "lang": norm_lang,
        "original_text": text or "",
        "tts_input": tts_input,
        "applied_fixes": applied_fixes,
        "remaining_risks": remaining,
        "clean": len(remaining) == 0,
    }
