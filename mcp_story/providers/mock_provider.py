"""Offline deterministic MockStoryProvider for testing without any API key.

Every story consistently stars:
  • 小包 (Ben) — protagonist
  • 包媽媽 (Mommy Bao / Mamã Bao) — Ben's mom
with locked childish, colourful, cartoon image generation prompts.
"""

from __future__ import annotations

import copy
import hashlib
import re
from typing import Any, Dict, List

from ..config import (
    build_page_overlay_spec,
    build_visual_bible,
    compose_page_image_prompt,
    get_canonical_characters,
)
from ..quiz import build_offline_quiz
from ..schema import (
    compile_story_views,
    is_cjk_lang,
    measure_text,
    normalize_age_band,
    normalize_languages,
    truncate_overlay_text,
    validate_story,
)
from ..web_search import search_cultural_facts
from .base import StoryProvider, StoryRequest


def _slug_id(theme: str, age_band: str) -> str:
    digest = hashlib.sha1(f"{theme}:{age_band}".encode("utf-8")).hexdigest()[:8]
    ascii_part = re.sub(r"[^a-z0-9]+", "-", theme.lower()).strip("-")
    if ascii_part:
        return f"{ascii_part[:20]}-{age_band}-{digest}"
    return f"story-{age_band}-{digest}"


def _pick_langs(mapping: Dict[str, Any], langs: List[str]) -> Dict[str, Any]:
    return {lang: mapping.get(lang, mapping.get("zh-TW", "")) for lang in langs}


def _curated_blueprints() -> List[Dict[str, Any]]:
    """Four Hong Kong cultural heritage picture-book templates starring 小包 (Ben) & 包媽媽."""
    return [
        # 1. 長洲太平清醮
        {
            "key": "cheungchau",
            "aliases": ("長洲", "长洲", "太平清醮", "搶包山", "抢包山", "cheung chau", "bun festival"),
            "title": {
                "zh-TW": "小包與包媽媽的包山奇遇",
                "zh-CN": "小包与包妈妈的包山奇遇",
                "en": "Ben and Mommy Bao at the Bun Festival",
                "pt": "Ben e Mamã Bao na Festa dos Pães",
            },
            "outline": {
                "hook": {
                    "zh-TW": "小包牽著包媽媽的手搭小船來到長洲，聽見咚咚咚的鼓聲。",
                    "zh-CN": "小包牵着包妈妈的手坐小船来到长洲，听见咚咚咚的鼓声。",
                    "en": "Ben holds Mommy Bao's hand on the ferry to Cheung Chau and hears cheerful drums.",
                    "pt": "Ben dá a mão à Mamã Bao no barco para Cheung Chau e ouve tambores.",
                },
                "setting": {
                    "zh-TW": "陽光照亮海邊廣場，三座高高的平安包山像白雲一樣可愛。",
                    "zh-CN": "阳光照亮海边广场，三座高高的平安包山像白云一样可爱。",
                    "en": "Sunlight fills the square with three tall towers of fluffy white buns.",
                    "pt": "O sol ilumina a praça com três torres altas de pães brancos.",
                },
                "journey": {
                    "zh-TW": "包媽媽帶小包認識「平安」紅印，又一起看熱鬧的飄色巡遊。",
                    "zh-CN": "包妈妈带小包认识“平安”红印，又一起看热闹的飘色巡游。",
                    "en": "Mommy Bao shows Ben the red peace stamp and the colourful Piu Sik parade.",
                    "pt": "A Mamã Bao mostra o carimbo da paz e o desfile colorido.",
                },
                "choice_moment": {
                    "zh-TW": "小包想先陪包媽媽去體驗蓋平安印，還是在安全區看飄色？",
                    "zh-CN": "小包想先陪包妈妈去体验盖平安印，还是在安全区看飘色？",
                    "en": "Should Ben stamp peace buns with Mommy Bao, or watch the parade?",
                    "pt": "Deve Ben carimbar pães com a mãe ou ver o desfile?",
                },
                "takeaway": {
                    "zh-TW": "平安包暖暖的，和家人一起分享祝福最開心。",
                    "zh-CN": "平安包暖暖的，和家人一起分享祝福最开心。",
                    "en": "Sharing warm peace buns spreads joy across the island.",
                    "pt": "Partilhar pães traz paz e sorrisos a toda a ilha.",
                },
            },
            "pages": [
                {
                    "scene_id": "cc_01",
                    "speaker": "narrator",
                    "illustration_brief": "Sunny cartoon ferry arriving at Cheung Chau pier with colourful flags; Ben waving excitedly while holding Mommy Bao's hand.",
                    "full_text": {
                        "zh-TW": "早安！小包牽著包媽媽的手搭小船來到長洲。海風輕輕吹過，碼頭傳來咚咚咚的鼓聲。今天是大熱鬧的太平清醮！",
                        "zh-CN": "早安！小包牵着包妈妈的手坐小船来到长洲。海风轻轻吹过，码头传来咚咚咚的鼓声。今天是大热闹的太平清醮！",
                        "en": "Good morning! Ben holds Mommy Bao's hand on the ferry to Cheung Chau. A soft breeze blows, and cheerful drums echo. Today is the Bun Festival!",
                        "pt": "Bom dia! Ben segura a mão da Mamã Bao rumo a Cheung Chau. Os tambores soam alegres. Hoje é a Festa dos Pães!",
                    },
                    "image_text": {
                        "zh-TW": "咚咚鼓聲，歡迎來到長洲！",
                        "zh-CN": "咚咚鼓声，欢迎来到长洲！",
                        "en": "Drums echo—welcome to Cheung Chau!",
                        "pt": "Tambores soam em Cheung Chau!",
                    },
                },
                {
                    "scene_id": "cc_02",
                    "speaker": "narrator",
                    "illustration_brief": "Cheerful courtyard with three tall bamboo towers covered in smiling-soft round white steamed buns; Ben points up in wonder beside Mommy Bao.",
                    "full_text": {
                        "zh-TW": "走進廣場，小包抬頭一看，哇！三座高高的竹棚包山直直指著藍天。白白圓圓的包子，好像疊起來的小雲朵！",
                        "zh-CN": "走进广场，小包抬头一看，哇！三座高高的竹棚包山直直指着蓝天。白白圆圆的包子，好像叠起来的小云朵！",
                        "en": "In the square, Ben looks up and gasps! Three tall bamboo bun towers reach the blue sky. The round white buns look like fluffy clouds.",
                        "pt": "Na praça, Ben olha para o céu azul! Três torres altas cheias de pães brancos parecem nuvens fofas.",
                    },
                    "image_text": {
                        "zh-TW": "高高包山，像白色小雲朵。",
                        "zh-CN": "高高包山，像白色小云朵。",
                        "en": "Tall bun towers like white clouds.",
                        "pt": "Torres altas parecem nuvens brancas.",
                    },
                },
                {
                    "scene_id": "cc_03",
                    "speaker": "char_mom",
                    "illustration_brief": "Cozy sunny bakery table with bamboo trays of white steamed buns; Mommy Bao smilingly showing Ben a red wooden stamp.",
                    "full_text": {
                        "zh-TW": "包媽媽笑著指給小包看紅木印章。「每個包子都蓋上『平安』。」她溫柔說：「大家吃到的不只是甜味，還有暖暖祝福。」",
                        "zh-CN": "包妈妈笑着指给小包看红木印章。“每个包子都盖上‘平安’。”她温柔说：“大家吃到的不只是甜味，还有暖暖祝福。”",
                        "en": "Mommy Bao shows Ben a red wooden stamp. 'Every bun says Peace,' she smiles. 'So every bite shares a warm wish with everyone.'",
                        "pt": "A Mamã Bao mostra um carimbo vermelho. 'Cada pão diz Paz', sorri ela. 'Assim partilhamos bons desejos com todos.'",
                    },
                    "image_text": {
                        "zh-TW": "紅紅「平安」印，暖暖祝福心。",
                        "zh-CN": "红红“平安”印，暖暖祝福心。",
                        "en": "A red peace stamp on every bun.",
                        "pt": "Carimbo vermelho traz paz a todos.",
                    },
                },
                {
                    "scene_id": "cc_04",
                    "speaker": "char_ben",
                    "illustration_brief": "Bright sunny festival fork: left shows a friendly bun-stamping booth; right shows colourful Piu Sik parade flags viewed safely from behind a rope barrier.",
                    "full_text": {
                        "zh-TW": "廣場上好熱鬧！左邊是可愛的蓋印小攤。右邊有彩旗飄色和鑼鼓隊。小包問包媽媽，我們先去哪一邊呢？",
                        "zh-CN": "广场上好热闹！左边是可爱的盖印小摊。右边有彩旗飘色和锣鼓队。小包问包妈妈，我们先去哪一边呢？",
                        "en": "The square is full of joy! Left is the bun-stamping booth. Right is the colourful parade. Where should Ben and Mommy Bao go first?",
                        "pt": "A praça está alegre! À esquerda há pães quentinhos. À direita passa o desfile colorido. Para onde vamos primeiro?",
                    },
                    "image_text": {
                        "zh-TW": "先蓋平安包，還是看飄色？",
                        "zh-CN": "先盖平安包，还是看飘色？",
                        "en": "Stamp buns or watch the parade?",
                        "pt": "Carimbar pães ou ver o desfile?",
                    },
                    "choice": {
                        "prompt": {
                            "zh-TW": "小包和包媽媽要選哪一條路？",
                            "zh-CN": "小包和包妈妈要选哪一条路？",
                            "en": "Which path should Ben and Mommy Bao pick?",
                            "pt": "Qual caminho escolhem Ben e a Mamã Bao?",
                        },
                        "options": [
                            {
                                "id": "opt_a",
                                "label": {"zh-TW": "去蓋平安印", "zh-CN": "去盖平安印", "en": "Stamp peace buns", "pt": "Carimbar pães"},
                                "target_branch_id": "A",
                            },
                            {
                                "id": "opt_b",
                                "label": {"zh-TW": "去看飄色隊", "zh-CN": "去看飘色队", "en": "Watch the parade", "pt": "Ver o desfile"},
                                "target_branch_id": "B",
                            },
                        ],
                    },
                },
                {
                    "scene_id": "cc_05a",
                    "branch_id": "A",
                    "speaker": "char_ben",
                    "illustration_brief": "Ben giggling as he presses a neat red circle stamp onto a fluffy white bun on a low table while Mommy Bao claps beside him.",
                    "full_text": {
                        "zh-TW": "「咚！」小包在包媽媽幫忙下，蓋上一個圓圓紅印。大家都拍手讚他棒！小小的用心，變成送給鄰居的快樂。",
                        "zh-CN": "“咚！”小包在包妈妈帮忙下，盖上一个圆圆红印。大家都拍手赞他棒！小小的用心，变成送给邻居的快乐。",
                        "en": "Thump! With Mommy Bao's help, Ben stamps a neat red circle on a bun. Everyone claps! One careful act brings joy to the island.",
                        "pt": "Plim! Com ajuda da Mamã Bao, Ben carimba um círculo vermelho bem bonito. Todos aplaudem com alegria!",
                    },
                    "image_text": {
                        "zh-TW": "蓋上紅印，把快樂送給大家！",
                        "zh-CN": "盖上红印，把快乐送给大家！",
                        "en": "One neat stamp spreads island joy!",
                        "pt": "Um carimbo leva alegria à ilha!",
                    },
                },
                {
                    "scene_id": "cc_05b",
                    "branch_id": "B",
                    "speaker": "char_ben",
                    "illustration_brief": "Ben and Mommy Bao waving happily from the safe viewing area as colourful Piu Sik parade costumes float past under confetti ribbons.",
                    "full_text": {
                        "zh-TW": "小包和包媽媽站在安全的地方看飄色！小朋友穿著亮晶晶的戲服微笑揮手。咚咚鼓聲裡，整條街都在一起歡笑。",
                        "zh-CN": "小包和包妈妈站在安全的地方看飘色！小朋友穿着亮晶晶的戏服微笑挥手。咚咚鼓声里，整条街都在一起欢笑。",
                        "en": "Ben and Mommy Bao watch safely as the Piu Sik parade glides by! Kids in sparkling costumes wave happily to the joyful drumbeat.",
                        "pt": "Ben e a Mamã Bao veem o desfile em segurança! Crianças acenam felizes ao ritmo dos tambores.",
                    },
                    "image_text": {
                        "zh-TW": "彩旗飄揚，大家一起笑哈哈！",
                        "zh-CN": "彩旗飘扬，大家一起笑哈哈！",
                        "en": "Flags wave, everyone smiles together!",
                        "pt": "Bandeiras voam e todos sorriem!",
                    },
                },
                {
                    "scene_id": "cc_06",
                    "speaker": "narrator",
                    "illustration_brief": "Golden cartoon sunset over Cheung Chau bay; Mommy Bao and Ben sitting happily on a seaside bench sharing warm white peace buns under glowing lanterns.",
                    "full_text": {
                        "zh-TW": "夕陽把海面染成金黃色。小包和包媽媽坐在海邊，一起分享暖暖平安包。懂得分享和感恩，每天都像節日一樣甜。",
                        "zh-CN": "夕阳把海面染成金黄色。小包和包妈妈坐在海边，一起分享暖暖平安包。懂得分享和感恩，每天都像节日一样甜。",
                        "en": "Sunset paints the sea gold. Ben and Mommy Bao sit together and share warm peace buns. Sharing makes every day feel bright.",
                        "pt": "O sol pinta o mar de ouro. Ben e a Mamã Bao partilham pães quentes junto ao mar. Partilhar torna cada dia feliz.",
                    },
                    "image_text": {
                        "zh-TW": "分享平安，海邊夕陽真溫暖。",
                        "zh-CN": "分享平安，海边夕阳真温暖。",
                        "en": "Share peace under the golden sunset.",
                        "pt": "Partilhar paz ao pôr do sol.",
                    },
                },
            ],
            "extra_pages_7_10": [
                {
                    "scene_id": "cc_07",
                    "speaker": "char_mom",
                    "illustration_brief": "Ben and Mommy Bao admiring tied bamboo poles at the base of the bun tower from behind a safe fence, smiling curiously.",
                    "full_text": {
                        "zh-TW": "包媽媽帶小包遠遠欣賞竹棚的構造。「竹子又輕又堅韌，」她說：「大家同心協力，才能把包山搭得又高又穩。」",
                        "zh-CN": "包妈妈带小包远远欣赏竹棚的构造。“竹子又轻又坚韧，”她说：“大家同心协力，才能把包山搭得又高又稳。”",
                        "en": "Mommy Bao shows Ben the bamboo poles from behind the safety fence. 'Bamboo is light yet strong. Teamwork builds the tower tall and steady.'",
                        "pt": "A Mamã Bao mostra os postes de bambu em segurança. 'O bambu é leve e forte. Trabalhar em equipa faz a torre firme.'",
                    },
                    "image_text": {
                        "zh-TW": "同心搭竹棚，包山穩穩站高。",
                        "zh-CN": "同心搭竹棚，包山稳稳站高。",
                        "en": "Teamwork builds towers tall and steady.",
                        "pt": "União faz a torre ficar firme.",
                    },
                },
                {
                    "scene_id": "cc_08",
                    "speaker": "narrator",
                    "illustration_brief": "Evening ferry deck with warm glowing island lights behind; Ben happily sketching a smiling bun tower beside proud Mommy Bao.",
                    "full_text": {
                        "zh-TW": "回程的船燈亮起來了。小包靠著包媽媽畫下微笑包山，寫下心願：要把長洲的善良和文化故事分享給朋友。",
                        "zh-CN": "回程的船灯亮起来了。小包靠着包妈妈画下微笑包山，写下心愿：要把长洲的善良和文化故事分享给朋友。",
                        "en": "Evening lights glow on the ferry home. Beside Mommy Bao, Ben sketches the bun tower and promises to share Cheung Chau's kindness with friends.",
                        "pt": "As luzes brilham no barco. Ao lado da Mamã Bao, Ben desenha a torre e promete contar esta história aos amigos.",
                    },
                    "image_text": {
                        "zh-TW": "畫下包山，把故事傳下去。",
                        "zh-CN": "画下包山，把故事传下去。",
                        "en": "Sketch the tower, pass stories on.",
                        "pt": "Desenha a torre e partilha a história.",
                    },
                },
            ],
        },
        # 2. 大澳棚屋
        {
            "key": "taio",
            "aliases": ("大澳", "棚屋", "tai o", "stilt"),
            "title": {
                "zh-TW": "小包與包媽媽的水上家園",
                "zh-CN": "小包与包妈妈的水上家园",
                "en": "Ben and Mommy Bao at Tai O Stilt Houses",
                "pt": "Ben e Mamã Bao nas Casas de Tai O",
            },
            "outline": {
                "hook": {
                    "zh-TW": "小包和包媽媽看見一排排站在水上的可愛木屋。",
                    "zh-CN": "小包和包妈妈看见一排排站在水上的可爱木屋。",
                    "en": "Ben and Mommy Bao discover wooden houses standing gently over water.",
                    "pt": "Ben e a Mamã Bao descobrem casas de madeira sobre a água.",
                },
                "setting": {
                    "zh-TW": "大澳河道閃著金光，小船慢慢從棚屋旁邊滑過。",
                    "zh-CN": "大澳河道闪着金光，小船慢慢从棚屋旁边滑过。",
                    "en": "Golden sunlight shimmers across Tai O's peaceful waterways.",
                    "pt": "A luz dourada brilha nos canais calmos de Tai O.",
                },
                "journey": {
                    "zh-TW": "包媽媽解釋木柱怎麼保護家園，也帶小包愛護海洋生態。",
                    "zh-CN": "包妈妈解释木柱怎么保护家园，也带小包爱护海洋生态。",
                    "en": "Mommy Bao explains how stilts protect homes and teaches sea care.",
                    "pt": "A Mamã Bao explica como os pilares protegem as casas.",
                },
                "choice_moment": {
                    "zh-TW": "想坐小船找粉紅海豚，還是在岸邊畫棚屋日落？",
                    "zh-CN": "想坐小船找粉红海豚，还是在岸边画棚屋日落？",
                    "en": "Take a boat ride for dolphins, or paint sunset together?",
                    "pt": "Ir de barco ou pintar o pôr do sol?",
                },
                "takeaway": {
                    "zh-TW": "順著海潮一起生活，家就在彼此的關愛裡。",
                    "zh-CN": "顺着海潮一起生活，家就在彼此的关爱里。",
                    "en": "Living with the sea builds warm, caring communities.",
                    "pt": "Viver com o mar cria uma comunidade amiga.",
                },
            },
            "pages": [
                {
                    "scene_id": "to_01",
                    "speaker": "narrator",
                    "illustration_brief": "Calm emerald Tai O creek lined with colourful wooden stilt houses; Ben peeking safely beside Mommy Bao on a footbridge.",
                    "full_text": {
                        "zh-TW": "大澳的房子好特別！它們踩著高高的木柱，穩穩站在閃亮的水面上。小包牽著包媽媽的手，看見小魚開心地游過。",
                        "zh-CN": "大澳的房子好特别！它们踩着高高的木柱，稳稳站在闪亮的水面上。小包牵着包妈妈的手，看见小鱼开心地游过。",
                        "en": "Tai O's houses are amazing! They stand on tall wooden stilts above sparkling water. Holding Mommy Bao's hand, Ben spots little fish swimming below.",
                        "pt": "As casas de Tai O ficam sobre a água! De mão dada à Mamã Bao, Ben vê peixinhos a nadar por baixo.",
                    },
                    "image_text": {
                        "zh-TW": "踩著木柱的水上小屋！",
                        "zh-CN": "踩着木柱的水上小屋！",
                        "en": "Wooden homes standing above water!",
                        "pt": "Casas de madeira sobre a água!",
                    },
                },
                {
                    "scene_id": "to_02",
                    "speaker": "char_mom",
                    "illustration_brief": "Mommy Bao pointing playfully at wooden stilt pillars and linked flower-filled walkways while Ben nods curiously.",
                    "full_text": {
                        "zh-TW": "包媽媽笑著說：「漲潮時海水會變高。木柱讓屋子保持乾爽喔！」鄰居的木橋連在一起，大家每天都熱情打招呼。",
                        "zh-CN": "包妈妈笑着说：“涨潮时海水会变高。木柱让屋子保持干爽喔！”邻居的木桥连在一起，大家每天都热情打招呼。",
                        "en": "Mommy Bao smiles. 'When tides rise, strong stilts keep floors dry!' Wooden walkways link every porch so neighbors greet each other daily.",
                        "pt": "A Mamã Bao sorri: 'Os pilares mantêm a casa seca na maré alta!' Passadiços ligam todos os vizinhos amigos.",
                    },
                    "image_text": {
                        "zh-TW": "木柱擋海潮，鄰居連一起。",
                        "zh-CN": "木柱挡海潮，邻居连一起。",
                        "en": "Stilts keep dry; bridges link neighbors.",
                        "pt": "Pilares secam; pontes unem vizinhos.",
                    },
                },
                {
                    "scene_id": "to_03",
                    "speaker": "narrator",
                    "illustration_brief": "Breezy sunlit walkway with bright bamboo baskets and blooming flower pots; Ben and Mommy Bao smiling toward lush green mangroves.",
                    "full_text": {
                        "zh-TW": "陽光照在竹籃上，海風帶來淡淡的鹹香味。大家懂得跟大海做朋友。他們愛護紅樹林，也照顧岸邊小動物。",
                        "zh-CN": "阳光照在竹篮上，海风带来淡淡的咸香味。大家懂得跟大海做朋友。他们爱护红树林，也照顾岸边小动物。",
                        "en": "Sunlight fills the bamboo baskets with breezy sea air. People here are friends with the ocean and care for the green mangroves.",
                        "pt": "O sol aquece os cestos à beira-mar. Aqui todos protegem o oceano e os pequenos animais no mangal.",
                    },
                    "image_text": {
                        "zh-TW": "跟大海做朋友，愛護水鄉。",
                        "zh-CN": "跟大海做朋友，爱护水乡。",
                        "en": "Friends with the sea and tides.",
                        "pt": "Amigos do mar e das marés.",
                    },
                },
                {
                    "scene_id": "to_04",
                    "speaker": "char_ben",
                    "illustration_brief": "Sunny dock with a cheerful sightseeing boat on the left and a bright sketching bench overlooking stilt houses on the right.",
                    "full_text": {
                        "zh-TW": "下午的光線好溫柔！小包想陪包媽媽搭船看海灣嗎？還是留在木橋邊，一起畫下金色的棚屋倒影呢？",
                        "zh-CN": "下午的光线好温柔！小包想陪包妈妈搭船看海湾吗？还是留在木桥边，一起画下金色的棚屋倒影呢？",
                        "en": "Afternoon light glows warmly! Should Ben and Mommy Bao take a boat ride? Or stay beside the bridge to paint golden reflections?",
                        "pt": "A tarde está calma! Querem ir de barco pela baía ou ficar a pintar o reflexo dourado na água?",
                    },
                    "image_text": {
                        "zh-TW": "坐船看海，還是畫下日落？",
                        "zh-CN": "坐船看海，还是画下日落？",
                        "en": "Ride the boat or paint sunset?",
                        "pt": "Ir de barco ou pintar?",
                    },
                    "choice": {
                        "prompt": {
                            "zh-TW": "小包和包媽媽下一站去哪裡？",
                            "zh-CN": "小包和包妈妈下一站去哪里？",
                            "en": "Where should Ben and Mommy Bao go next?",
                            "pt": "Para onde vão a seguir?",
                        },
                        "options": [
                            {
                                "id": "opt_a",
                                "label": {"zh-TW": "搭小船出海", "zh-CN": "搭小船出海", "en": "Boat ride", "pt": "Passeio de barco"},
                                "target_branch_id": "A",
                            },
                            {
                                "id": "opt_b",
                                "label": {"zh-TW": "畫下好日落", "zh-CN": "画下好日落", "en": "Paint sunset", "pt": "Pintar pôr do sol"},
                                "target_branch_id": "B",
                            },
                        ],
                    },
                },
                {
                    "scene_id": "to_05a",
                    "branch_id": "A",
                    "speaker": "char_ben",
                    "illustration_brief": "Ben and Mommy Bao wearing cute yellow life vests on a calm cartoon boat waving softly at a smiling pink dolphin arcing in the distance.",
                    "full_text": {
                        "zh-TW": "小船輕輕滑開水波。遠處跳出一個可愛的粉紅背影！小包和包媽媽安靜揮手：「我們會好好愛護海洋喔。」",
                        "zh-CN": "小船轻轻滑开水波。远处跳出一个可爱的粉红背影！小包和包妈妈安静挥手：“我们会好好爱护海洋喔。”",
                        "en": "The boat glides softly over calm waves. A cute pink dolphin arcs ahead! Ben and Mommy Bao wave gently and promise to keep seas clean.",
                        "pt": "O barco desliza devagar. Um golfinho cor-de-rosa salta ao longe! Ben e a mãe acenam felizes ao mar limpo.",
                    },
                    "image_text": {
                        "zh-TW": "守護海洋，再見粉紅海豚！",
                        "zh-CN": "守护海洋，再见粉红海豚！",
                        "en": "Protect the sea for pink dolphins!",
                        "pt": "Cuidar do mar pelos golfinhos!",
                    },
                },
                {
                    "scene_id": "to_05b",
                    "branch_id": "B",
                    "speaker": "char_ben",
                    "illustration_brief": "Ben painting colourful orange and teal stilt houses on a big sketchpad while Mommy Bao hugs his shoulder smiling proudly.",
                    "full_text": {
                        "zh-TW": "小包調出橘紅和藍綠顏料，畫下會閃光的棚屋。包媽媽開心地抱抱他：「你把水鄉最溫暖的顏色留住了！」",
                        "zh-CN": "小包调出橘红和蓝绿颜料，画下会闪光的棚屋。包妈妈开心地抱抱他：“你把水乡最温暖的颜色留住了！”",
                        "en": "Ben mixes bright orange and teal paint for the glowing houses. Mommy Bao smiles warmly, 'You painted the cosiest colours of Tai O!'",
                        "pt": "Ben pinta as casas com laranja e azul brilhantes. A Mamã Bao sorri: 'Guardaste as cores mais quentes de Tai O!'",
                    },
                    "image_text": {
                        "zh-TW": "橘紅藍綠，畫下水鄉溫度。",
                        "zh-CN": "橘红蓝绿，画下水乡温度。",
                        "en": "Orange and teal capture village warmth.",
                        "pt": "Cores quentes pintam a aldeia.",
                    },
                },
                {
                    "scene_id": "to_06",
                    "speaker": "narrator",
                    "illustration_brief": "Warm lantern-lit Tai O creek at twilight; glowing house windows reflecting in calm teal water as Ben and Mommy Bao walk hand in hand.",
                    "full_text": {
                        "zh-TW": "天色慢慢變紫，棚屋一盞盞亮起暖黃燈。小包牽緊包媽媽的手，學會了：最好的家，是充滿關愛的地方。",
                        "zh-CN": "天色慢慢变紫，棚屋一盏盏亮起暖黄灯。小包牵紧包妈妈的手，学会了：最好的家，是充满关爱的地方。",
                        "en": "Twilight glows violet as warm lights shine in every window. Holding Mommy Bao's hand, Ben learns home is full of love and care.",
                        "pt": "A noite pinta o céu de roxo e as janelas acendem. Ben sente: casa é onde há carinho e união.",
                    },
                    "image_text": {
                        "zh-TW": "燈光倒影，水鄉裡滿滿是愛。",
                        "zh-CN": "灯光倒影，水乡里满满是爱。",
                        "en": "Warm lights glow across the creek.",
                        "pt": "Luzes quentes brilham sobre a água.",
                    },
                },
            ],
            "extra_pages_7_10": [
                {
                    "scene_id": "to_07",
                    "speaker": "char_mom",
                    "illustration_brief": "Cartoon mangrove roots sheltering cute tiny crabs and smiling mudskippers while Ben and Mommy Bao point gently from the boardwalk.",
                    "full_text": {
                        "zh-TW": "包媽媽指著紅樹林根部：「它們是水鄉的小衛士。它們幫海岸擋風浪，也是小蟹和彈塗魚的快樂樂園喔。」",
                        "zh-CN": "包妈妈指着红树林根部：“它们是水乡的小卫士。它们帮海岸挡风浪，也是小蟹和弹涂鱼的快乐乐园喔。”",
                        "en": "Mommy Bao points to the mangrove roots. 'These guardians soften waves and shelter tiny crabs and happy mudskippers near the village.'",
                        "pt": "A Mamã Bao mostra o mangal: 'Estas raízes protegem a costa das ondas e abrigam caranguejos pequenos.'",
                    },
                    "image_text": {
                        "zh-TW": "紅樹林小衛士，守護小動物。",
                        "zh-CN": "红树林小卫士，守护小动物。",
                        "en": "Mangroves shelter tiny seaside creatures.",
                        "pt": "Mangais protegem pequenos animais marinhos.",
                    },
                },
                {
                    "scene_id": "to_08",
                    "speaker": "narrator",
                    "illustration_brief": "Ben waving goodbye beside Mommy Bao on the sunny wooden footbridge, holding up a colourful seashell drawing.",
                    "full_text": {
                        "zh-TW": "微風吹過木橋，輕輕晃動倒影。小包和包媽媽記住了大澳的堅韌。只要大家彼此守望，海潮再大也不怕。",
                        "zh-CN": "微风吹过木桥，轻轻晃动倒影。小包和包妈妈记住了大澳的坚韧。只要大家彼此守望，海潮再大也不怕。",
                        "en": "A breeze ripples the bridge reflections. Ben and Mommy Bao carry home Tai O's strength: together, we weather every tide.",
                        "pt": "A brisa move os reflexos na ponte. Ben e a mãe levam a força de Tai O: juntos vencemos qualquer maré.",
                    },
                    "image_text": {
                        "zh-TW": "彼此守望，海潮再大也不怕。",
                        "zh-CN": "彼此守望，海潮再大也不怕。",
                        "en": "Together, we weather every tide.",
                        "pt": "Juntos vencemos qualquer maré.",
                    },
                },
            ],
        },
        # 3. 粵劇
        {
            "key": "opera",
            "aliases": ("粵劇", "粤剧", "戲曲", "戏曲", "cantonese opera", "opera"),
            "title": {
                "zh-TW": "小包與包媽媽看粵劇",
                "zh-CN": "小包与包妈妈看粤剧",
                "en": "Ben and Mommy Bao at Cantonese Opera",
                "pt": "Ben e Mamã Bao na Ópera Cantonesa",
            },
            "outline": {
                "hook": {
                    "zh-TW": "紅燈籠亮起，小包和包媽媽聽見響亮的粵劇鑼鼓。",
                    "zh-CN": "红灯笼亮起，小包和包妈妈听见响亮的粤剧锣鼓。",
                    "en": "Red lanterns glow as lively gongs open the show for Ben and Mommy Bao.",
                    "pt": "Lanternas vermelhas brilham quando o gongo abre o teatro.",
                },
                "setting": {
                    "zh-TW": "閃亮戲服和彩色臉譜，把古老故事變得好生動。",
                    "zh-CN": "闪亮戏服和彩色脸谱，把古老故事变得好生动。",
                    "en": "Sparkling silk costumes and bright face colours tell magical stories.",
                    "pt": "Trajes brilhantes e cores vivas contam histórias mágicas.",
                },
                "journey": {
                    "zh-TW": "包媽媽帶小包認識長長水袖和代表勇敢的色彩。",
                    "zh-CN": "包妈妈带小包认识长长水袖和代表勇敢的色彩。",
                    "en": "Mommy Bao explains flowing water sleeves and symbolic colours.",
                    "pt": "A Mamã Bao explica as mangas longas e as cores alegres.",
                },
                "choice_moment": {
                    "zh-TW": "想先玩彩色紙水袖，還是先去認識臉譜顏色？",
                    "zh-CN": "想先玩彩色纸水袖，还是先去认识脸谱颜色？",
                    "en": "Try waving ribbon sleeves, or explore painted face colours?",
                    "pt": "Rodar mangas ou explorar as cores?",
                },
                "takeaway": {
                    "zh-TW": "音樂和動作把心意唱出來，文化就在掌聲裡傳承。",
                    "zh-CN": "音乐和动作把心意唱出来，文化就在掌声里传承。",
                    "en": "Music and gestures pass joyful traditions from heart to heart.",
                    "pt": "Música e gestos levam tradições de coração em coração.",
                },
            },
            "pages": [
                {
                    "scene_id": "op_01",
                    "speaker": "narrator",
                    "illustration_brief": "Festive red-lantern bamboo Cantonese opera stage; Ben bouncing happily in front-row seats beside smiling Mommy Bao.",
                    "full_text": {
                        "zh-TW": "「鏘！」大鑼一響，竹戲棚亮起暖暖紅燈。小包靠著包媽媽坐，眼睛亮晶晶的。彩色帷幕慢慢拉開囉！",
                        "zh-CN": "“锵！”大锣一响，竹戏棚亮起暖暖红灯。小包靠着包妈妈坐，眼睛亮晶晶的。彩色帷幕慢慢拉开啰！",
                        "en": "Clang! A bright gong rings under warm red lanterns. Ben sits right beside Mommy Bao as colourful stage curtains sweep open!",
                        "pt": "Bum! O gongo soa sob lanternas vermelhas. Ben senta-se ao lado da Mamã Bao quando a cortina abre!",
                    },
                    "image_text": {
                        "zh-TW": "大鑼一響，粵劇開場囉！",
                        "zh-CN": "大锣一响，粤剧开场啰！",
                        "en": "The gong rings—curtains rise!",
                        "pt": "O gongo soa, o teatro abre!",
                    },
                },
                {
                    "scene_id": "op_02",
                    "speaker": "char_mom",
                    "illustration_brief": "Colourful cartoon opera performer swirling long white silk sleeves on stage while Mommy Bao whispers happily to amazed Ben.",
                    "full_text": {
                        "zh-TW": "舞台上的白水袖像雲浪一樣飛舞！包媽媽輕聲說：「眼睛和手勢都會說話。」長長水袖也能講好聽的故事喔。",
                        "zh-CN": "舞台上的白水袖像云浪一样飞舞！包妈妈轻声说：“眼睛和手势都会说话。”长长水袖也能讲好听的故事喔。",
                        "en": "Long white silk sleeves float like clouds across the stage! Mommy Bao whispers, 'Eyes, hands, and sleeves tell stories without many words.'",
                        "pt": "As mangas brancas flutuam como nuvens! A Mamã Bao segreda: 'Olhos, mãos e mangas contam belas histórias.'",
                    },
                    "image_text": {
                        "zh-TW": "長長水袖，會飛也會說話。",
                        "zh-CN": "长长水袖，会飞也会说话。",
                        "en": "Flowing silk sleeves tell the story.",
                        "pt": "Mangas longas contam a história.",
                    },
                },
                {
                    "scene_id": "op_03",
                    "speaker": "narrator",
                    "illustration_brief": "Bright kids' opera exhibition table displaying red, gold, and teal face masks and sparkling beaded crowns beside smiling Ben and Mommy Bao.",
                    "full_text": {
                        "zh-TW": "展示桌上有閃閃發亮的鳳冠和臉譜！紅色代表勇敢熱心，金黃色像溫暖太陽。小包覺得每件戲服都像彩虹。",
                        "zh-CN": "展示桌上有闪闪发光的凤冠和脸谱！红色代表勇敢热心，金黄色像温暖太阳。小包觉得每件戏服都像彩虹。",
                        "en": "Sparkling crowns and masks shine on the display table! Red stands for brave hearts and gold glows like warm sunshine.",
                        "pt": "Coroas e máscaras brilham na mesa! O vermelho mostra coragem e o dourado brilha como o sol.",
                    },
                    "image_text": {
                        "zh-TW": "亮麗臉譜，藏著性格秘密。",
                        "zh-CN": "亮丽脸谱，藏着性格秘密。",
                        "en": "Colors show brave and kind hearts.",
                        "pt": "Cores mostram coragem e bondade.",
                    },
                },
                {
                    "scene_id": "op_04",
                    "speaker": "char_ben",
                    "illustration_brief": "Playful children's workshop corner: left has soft silk ribbon sleeves, right has colourful cartoon face-paint stickers.",
                    "full_text": {
                        "zh-TW": "戲棚旁有小小體驗角！小包想先陪包媽媽揮揮彩袖嗎？還是先去認識神奇的臉譜顏色呢？",
                        "zh-CN": "戏棚旁有小小体验角！小包想先陪包妈妈挥挥彩袖吗？还是先去认识神奇的脸谱颜色呢？",
                        "en": "A fun kids' corner awaits! Should Ben try waving silk sleeves with Mommy Bao? Or explore the bright face-paint colours?",
                        "pt": "Um cantinho divertido espera por nós! Rodamos mangas coloridas ou exploramos as cores das máscaras?",
                    },
                    "image_text": {
                        "zh-TW": "先甩水袖，還是學畫臉譜？",
                        "zh-CN": "先甩水袖，还是学画脸谱？",
                        "en": "Twirl sleeves or explore face colors?",
                        "pt": "Rodar mangas ou ver cores?",
                    },
                    "choice": {
                        "prompt": {
                            "zh-TW": "小包想先體驗什麼？",
                            "zh-CN": "小包想先体验什么？",
                            "en": "What should Ben try first?",
                            "pt": "O que Ben experimenta primeiro?",
                        },
                        "options": [
                            {
                                "id": "opt_a",
                                "label": {"zh-TW": "揮長長水袖", "zh-CN": "挥长长水袖", "en": "Try silk sleeves", "pt": "Rodar mangas"},
                                "target_branch_id": "A",
                            },
                            {
                                "id": "opt_b",
                                "label": {"zh-TW": "認識臉譜色", "zh-CN": "认识脸谱色", "en": "Face colors", "pt": "Ver as cores"},
                                "target_branch_id": "B",
                            },
                        ],
                    },
                },
                {
                    "scene_id": "op_05a",
                    "branch_id": "A",
                    "speaker": "char_ben",
                    "illustration_brief": "Ben laughing joyfully as his toy white silk ribbon sleeve loops in the air while Mommy Bao claps and laughs with him.",
                    "full_text": {
                        "zh-TW": "小包舉起小手輕輕一抖，「呼！」白袖子像蝴蝶飛起來。包媽媽笑得好開心，原來優雅的動作真有趣！",
                        "zh-CN": "小包举起小手轻轻一抖，“呼！”白袖子像蝴蝶飞起来。包妈妈笑得好开心，原来优雅的动作真有趣！",
                        "en": "Ben lifts his arm with a gentle flick—whoosh! The sleeve floats like a butterfly. Mommy Bao laughs happily beside him!",
                        "pt": "Ben levanta o braço e a manga voa como uma borboleta! A Mamã Bao ri toda feliz ao lado dele.",
                    },
                    "image_text": {
                        "zh-TW": "袖子飛起來，像快樂蝴蝶！",
                        "zh-CN": "袖子飞起来，像快乐蝴蝶！",
                        "en": "Sleeves flutter like a bright butterfly!",
                        "pt": "A manga voa como borboleta!",
                    },
                },
                {
                    "scene_id": "op_05b",
                    "branch_id": "B",
                    "speaker": "char_ben",
                    "illustration_brief": "Mirror glowing warmly as Mommy Bao places a cute tiny red star sticker on Ben's rosy cheek; both grin widely.",
                    "full_text": {
                        "zh-TW": "包媽媽幫小包在臉頰貼上一顆小紅星。「紅色代表勇敢喔。」小包照著鏡子，露出大大的笑容。",
                        "zh-CN": "包妈妈帮小包在脸颊贴上一颗小红星。“红色代表勇敢喔。”小包照着镜子，露出大大的笑容。",
                        "en": "Mommy Bao sticks a tiny red star on Ben's cheek. 'Red means brave!' Ben grins proudly at his reflection.",
                        "pt": "A Mamã Bao cola uma estrela vermelha na face do Ben. 'Vermelho é coragem!' Ele sorri feliz ao espelho.",
                    },
                    "image_text": {
                        "zh-TW": "小小紅星，勇敢又真誠。",
                        "zh-CN": "小小红星，勇敢又真诚。",
                        "en": "A tiny red star for courage.",
                        "pt": "Uma estrela vermelha de coragem.",
                    },
                },
                {
                    "scene_id": "op_06",
                    "speaker": "narrator",
                    "illustration_brief": "Cheering audience clapping warmly under golden theatre lights; Ben clapping happily while Mommy Bao smiles lovingly.",
                    "full_text": {
                        "zh-TW": "音樂響起，大家一起拍拍手！粵劇就像閃亮的絲帶。它把長輩的回憶和小朋友的笑聲，緊緊牽在一起。",
                        "zh-CN": "音乐响起，大家一起拍拍手！粤剧就像闪亮的丝带。它把长辈的回忆和小朋友的笑声，紧紧牵在一起。",
                        "en": "The music swells and everyone claps! Cantonese opera shines like a ribbon linking grandparents' memories with children's laughter.",
                        "pt": "A música toca e todos aplaudem! A ópera liga as memórias dos avós ao riso das crianças de hoje.",
                    },
                    "image_text": {
                        "zh-TW": "掌聲響起，故事代代傳承。",
                        "zh-CN": "掌声响起，故事代代传承。",
                        "en": "Applause links past stories to today.",
                        "pt": "Aplausos unem o passado e hoje.",
                    },
                },
            ],
            "extra_pages_7_10": [
                {
                    "scene_id": "op_07",
                    "speaker": "char_mom",
                    "illustration_brief": "Smiling cartoon musicians beside the stage playing cymbals, bamboo clappers, and huqin while Ben taps the rhythm beside Mommy Bao.",
                    "full_text": {
                        "zh-TW": "樂師拉起胡琴、敲著竹板。「音樂跟著角色的心跳走，」包媽媽說：「開心時快快跳，思念時慢慢唱。」",
                        "zh-CN": "乐师拉起胡琴、敲着竹板。“音乐跟着角色的心跳走，”包妈妈说：“开心时快快跳，思念时慢慢唱。”",
                        "en": "Musicians play bamboo clappers and singing strings. 'Music follows every heartbeat,' Mommy Bao explains—'quick for joy, soft for longing.'",
                        "pt": "Os músicos tocam com alegria. 'A música segue o coração', diz a Mamã Bao—'rápida na festa, suave no carinho.'",
                    },
                    "image_text": {
                        "zh-TW": "樂聲跟著心跳，喜怒都動聽。",
                        "zh-CN": "乐声跟着心跳，喜怒都动听。",
                        "en": "Music follows every feeling on stage.",
                        "pt": "A música segue cada emoção.",
                    },
                },
                {
                    "scene_id": "op_08",
                    "speaker": "narrator",
                    "illustration_brief": "Lantern-lit evening street outside the bamboo theatre; Ben humming cheerfully with a cute painted paper fan beside Mommy Bao.",
                    "full_text": {
                        "zh-TW": "走出戲棚，晚風好舒服。小包拿著紙扇哼著「叮噹鏘」，牽著包媽媽期待下次再來看會說話的彩袖。",
                        "zh-CN": "走出戏棚，晚风好舒服。小包拿着纸扇哼着“叮当锵”，牵着包妈妈期待下次再来看会说话的彩袖。",
                        "en": "Cool night air greets them outside. Holding a little paper fan, Ben hums beside Mommy Bao, eager to visit the stage again.",
                        "pt": "A brisa fresca sopra lá fora. Com um leque de papel, Ben cantarola feliz ao lado da Mamã Bao.",
                    },
                    "image_text": {
                        "zh-TW": "叮噹鏘！下次再一起看戲。",
                        "zh-CN": "叮当锵！下次再一起看戏。",
                        "en": "Humming home, ready to return soon.",
                        "pt": "Cantarolando alegre até à próxima.",
                    },
                },
            ],
        },
        # 4. 叮叮電車
        {
            "key": "tram",
            "aliases": ("叮叮", "電車", "电车", "tram", "ding ding"),
            "title": {
                "zh-TW": "叮叮！小包與包媽媽搭電車",
                "zh-CN": "叮叮！小包与包妈妈搭电车",
                "en": "Ding Ding! Ben and Mommy Bao on the Tram",
                "pt": "Ding Ding! Ben e Mamã Bao no Eléctrico",
            },
            "outline": {
                "hook": {
                    "zh-TW": "「叮叮！」綠色雙層電車慢慢駛來，小包和包媽媽揮手。",
                    "zh-CN": "“叮叮！”绿色双层电车慢慢驶来，小包和包妈妈挥手。",
                    "en": "'Ding ding!' A green double-decker tram glides toward Ben and Mommy Bao.",
                    "pt": "'Ding ding!' O eléctrico verde chega até Ben e a Mamã Bao.",
                },
                "setting": {
                    "zh-TW": "坐上二樓靠窗位，整座香港島在陽光下閃閃發光。",
                    "zh-CN": "坐上二楼靠窗位，整座香港岛在阳光下闪闪发光。",
                    "en": "From the sunny top deck, colourful Hong Kong streets unfold outside.",
                    "pt": "Do andar de cima vê-se toda a cidade cheia de cor.",
                },
                "journey": {
                    "zh-TW": "包媽媽說慢慢走才能看見最美的城市小驚喜。",
                    "zh-CN": "包妈妈说慢慢走才能看见最美的城市小惊喜。",
                    "en": "Mommy Bao teaches Ben why riding slowly reveals little city wonders.",
                    "pt": "A Mamã Bao mostra como ir devagar revela surpresas.",
                },
                "choice_moment": {
                    "zh-TW": "想去看海邊大公園，還是穿過熱鬧的老街市？",
                    "zh-CN": "想去看海边大公园，还是穿过热闹的老街市？",
                    "en": "Head to the breezy park, or pass the lively old market?",
                    "pt": "Ir ao parque ou ao mercado antigo?",
                },
                "takeaway": {
                    "zh-TW": "放慢腳步，用好奇眼睛看城市，處處都是驚喜。",
                    "zh-CN": "放慢脚步，用好奇眼睛看城市，处处都是惊喜。",
                    "en": "Slow down with curious eyes, and our city smiles back.",
                    "pt": "Vai devagar e a cidade sorri com surpresas.",
                },
            },
            "pages": [
                {
                    "scene_id": "tr_01",
                    "speaker": "narrator",
                    "illustration_brief": "Classic bright green Hong Kong double-decker tram ringing its bell along a sunny tree-lined street; Ben and Mommy Bao waiting happily at the tram stop.",
                    "full_text": {
                        "zh-TW": "「叮叮！叮叮！」一輛綠油油的雙層電車慢慢開來。它陪著香港超過一百年囉，小包和包媽媽開心地上車。",
                        "zh-CN": "“叮叮！叮叮！”一辆绿油油的双层电车慢慢开来。它陪着香港超过一百年啰，小包和包妈妈开心地上车。",
                        "en": "'Ding ding!' A bright green double-decker tram rolls up gently. It has run in Hong Kong for over a hundred years!",
                        "pt": "'Ding ding!' Um eléctrico verde desliza devagarinho. Já percorre Hong Kong há mais de cem anos!",
                    },
                    "image_text": {
                        "zh-TW": "叮叮！百歲綠色電車來了！",
                        "zh-CN": "叮叮！百岁绿色电车来了！",
                        "en": "Ding ding! Here comes the tram!",
                        "pt": "Ding ding! Chega o eléctrico verde!",
                    },
                },
                {
                    "scene_id": "tr_02",
                    "speaker": "char_mom",
                    "illustration_brief": "Sunny upper deck of the green tram; Mommy Bao sitting warmly beside excited Ben looking out the big bright window.",
                    "full_text": {
                        "zh-TW": "包媽媽笑著說：「小包，快坐二樓吧！那裡吹得到涼涼的風，還能看見大廈、大樹和海港排成一排呢。」",
                        "zh-CN": "包妈妈笑着说：“小包，快坐二楼吧！那里吹得到凉凉的风，还能看见大厦、大树和海港排成一排呢。”",
                        "en": "Mommy Bao smiles. 'Come sit on the top deck, Ben! Feel the breeze and spot tall towers, trees, and the sea together.'",
                        "pt": "A Mamã Bao sorri: 'Vamos para o segundo andar! Sentimos a brisa e vemos prédios, árvores e o mar.'",
                    },
                    "image_text": {
                        "zh-TW": "二樓吹海風，城市排排站。",
                        "zh-CN": "二楼吹海风，城市排排站。",
                        "en": "Upper deck views with cool breezes.",
                        "pt": "Brisa fresca no andar de cima.",
                    },
                },
                {
                    "scene_id": "tr_03",
                    "speaker": "narrator",
                    "illustration_brief": "View beside Ben and Mommy Bao looking down from tram windows at colourful shops, big green banyan trees, and waving cartoon neighbours.",
                    "full_text": {
                        "zh-TW": "電車走得不快，剛剛好！小包在窗邊數著五彩招牌、綠綠榕樹和微笑的行人。慢下來就能發現小驚喜。",
                        "zh-CN": "电车走得不快，刚刚好！小包在窗边数着五彩招牌、绿绿榕树和微笑的行人。慢下来就能发现小惊喜。",
                        "en": "The tram rides just slow enough! Ben counts colourful signs, leafy trees, and smiling faces. Going slow reveals tiny wonders.",
                        "pt": "O eléctrico vai bem devagarinho! Ben conta lojas coloridas, árvores verdes e pessoas sorridentes.",
                    },
                    "image_text": {
                        "zh-TW": "慢慢走，看見城市小驚喜。",
                        "zh-CN": "慢慢走，看见城市小惊喜。",
                        "en": "Go slow to spot little wonders.",
                        "pt": "Devagar vemos pequenas maravilhas.",
                    },
                },
                {
                    "scene_id": "tr_04",
                    "speaker": "char_ben",
                    "illustration_brief": "Bright forked street view from tram front deck: lush sunny park ahead on left, vibrant fruit & flower market stalls on right.",
                    "full_text": {
                        "zh-TW": "電車停在路口啦！小包問包媽媽，先去看海邊大公園嗎？還是穿過香噴噴的老街市呢？",
                        "zh-CN": "电车停在路口啦！小包问包妈妈，先去看海边大公园吗？还是穿过香喷喷的老街市呢？",
                        "en": "The tram pauses at a sunny corner! Should Ben and Mommy Bao visit the breezy park? Or pass the lively old market?",
                        "pt": "O eléctrico pára na esquina! Vamos ao parque junto ao mar ou ao mercado antigo cheio de cores?",
                    },
                    "image_text": {
                        "zh-TW": "去海邊公園，還是老街市？",
                        "zh-CN": "去海边公园，还是老街市？",
                        "en": "Seaside park or lively market?",
                        "pt": "Parque do mar ou mercado?",
                    },
                    "choice": {
                        "prompt": {
                            "zh-TW": "小包和包媽媽搭去哪裡？",
                            "zh-CN": "小包和包妈妈搭去哪里？",
                            "en": "Where should the tram head next?",
                            "pt": "Para onde vai o eléctrico?",
                        },
                        "options": [
                            {
                                "id": "opt_a",
                                "label": {"zh-TW": "海邊大公園", "zh-CN": "海边大公园", "en": "Seaside park", "pt": "Parque do mar"},
                                "target_branch_id": "A",
                            },
                            {
                                "id": "opt_b",
                                "label": {"zh-TW": "熱鬧老街市", "zh-CN": "热闹老街市", "en": "Old market", "pt": "Mercado antigo"},
                                "target_branch_id": "B",
                            },
                        ],
                    },
                },
                {
                    "scene_id": "tr_05a",
                    "branch_id": "A",
                    "speaker": "char_ben",
                    "illustration_brief": "Tram gliding past a bright green park full of flying kites and laughing kids while Ben waves happily next to Mommy Bao.",
                    "full_text": {
                        "zh-TW": "草地清香吹進車窗！公園裡有人放風箏，也有人在樹下乘涼。小包拍手笑：「城市的綠色角落真舒服！」",
                        "zh-CN": "草地清香吹进车窗！公园里有人放风筝，也有人在树下乘凉。小包拍手笑：“城市的绿色角落真舒服！”",
                        "en": "Fresh green scents drift inside! Families fly kites beneath shady trees. Ben claps happily beside Mommy Bao!",
                        "pt": "O ar fresco entra pela janela! Famílias lançam papagaios no parque verde. Ben bate palmas feliz!",
                    },
                    "image_text": {
                        "zh-TW": "綠色公園，讓城市深呼吸。",
                        "zh-CN": "绿色公园，让城市深呼吸。",
                        "en": "Green parks help the city breathe.",
                        "pt": "Parques verdes alegram a cidade.",
                    },
                },
                {
                    "scene_id": "tr_05b",
                    "branch_id": "B",
                    "speaker": "char_ben",
                    "illustration_brief": "Tram gliding beside joyful cartoon fruit stalls piled with red apples, golden oranges, and blooming flowers; vendors wave up at Ben and Mommy Bao.",
                    "full_text": {
                        "zh-TW": "街市裡紅蘋果和金黃橙子排得整整齊齊。攤主笑著朝小包和包媽媽揮手，整條街都是暖暖人情味。",
                        "zh-CN": "街市里红苹果和金黄橙子排得整整齐齐。摊主笑着朝小包和包妈妈挥手，整条街都是暖暖人情味。",
                        "en": "Bright apples and oranges line the stalls. Friendly vendors wave up at Ben and Mommy Bao with warm smiles!",
                        "pt": "Maçãs e laranjas brilham nas bancas. Todos acenam a Ben e à Mamã Bao com um sorriso!",
                    },
                    "image_text": {
                        "zh-TW": "繽紛街市，暖暖香港人情味。",
                        "zh-CN": "缤纷街市，暖暖香港人情味。",
                        "en": "Bright stalls and warm smiles.",
                        "pt": "Mercado colorido cheio de sorrisos.",
                    },
                },
                {
                    "scene_id": "tr_06",
                    "speaker": "narrator",
                    "illustration_brief": "Golden cartoon sunset glowing along tram rails; Ben resting happily beside Mommy Bao looking out at twinkling city lights.",
                    "full_text": {
                        "zh-TW": "夕陽亮起來了，電車搖著鈴聲回家去。小包靠著包媽媽想：每天住的城市，就像讀不完的魔法繪本！",
                        "zh-CN": "夕阳亮起来了，电车摇着铃声回家去。小包靠着包妈妈想：每天住的城市，就像读不完的魔法绘本！",
                        "en": "Sunset lights the rails as the tram rings home. Beside Mommy Bao, Ben realizes his city is a magical storybook!",
                        "pt": "O sol dourado brilha no regresso. Ben descobre que a sua cidade é um livro mágico de histórias!",
                    },
                    "image_text": {
                        "zh-TW": "城市像一本讀不完的繪本！",
                        "zh-CN": "城市像一本读不完的绘本！",
                        "en": "Our city is a living storybook!",
                        "pt": "A cidade é um livro mágico!",
                    },
                },
            ],
            "extra_pages_7_10": [
                {
                    "scene_id": "tr_07",
                    "speaker": "char_mom",
                    "illustration_brief": "Mommy Bao pointing cheerfully at the overhead electric tram wire against a crisp blue sky while Ben smiles holding his tram ticket.",
                    "full_text": {
                        "zh-TW": "包媽媽指著車頂的小辮子：「電車吃的是電，不會吐黑煙喔！愛護藍天的時候，搭電車最環保啦。」",
                        "zh-CN": "包妈妈指着车顶的小辫子：“电车吃的是电，不会吐黑烟喔！爱护蓝天的时候，搭电车最环保啦。”",
                        "en": "Mommy Bao points overhead. 'Trams run on electricity with no black smoke! Riding together helps keep Hong Kong's sky blue.'",
                        "pt": "A Mamã Bao aponta para o cabo elétrico: 'O eléctrico não faz fumo preto e mantém o céu bem azul!'",
                    },
                    "image_text": {
                        "zh-TW": "搭環保電車，守護藍天白雲。",
                        "zh-CN": "搭环保电车，守护蓝天白云。",
                        "en": "Clean electric rides keep skies blue.",
                        "pt": "Eléctrico limpo mantém céu azul.",
                    },
                },
                {
                    "scene_id": "tr_08",
                    "speaker": "narrator",
                    "illustration_brief": "Ben waving happily at the green tram with Mommy Bao at a glowing evening stop under warm streetlights.",
                    "full_text": {
                        "zh-TW": "下車時，小包跟電車揮揮手。耳邊還響著「叮叮！」明天他要再牽著包媽媽，去發現新的城市故事。",
                        "zh-CN": "下车时，小包跟电车挥挥手。耳边还响着“叮叮！”明天他要再牵着包妈妈，去发现新的城市故事。",
                        "en": "At the stop, Ben waves goodbye to the tram. Ready with Mommy Bao to discover tomorrow's next city story!",
                        "pt": "Na paragem, Ben acena ao eléctrico. Pronto para mais uma aventura com a Mamã Bao amanhã!",
                    },
                    "image_text": {
                        "zh-TW": "叮叮！明天繼續發現新故事。",
                        "zh-CN": "叮叮！明天继续发现新故事。",
                        "en": "Ding ding—more stories tomorrow!",
                        "pt": "Ding ding—mais histórias amanhã!",
                    },
                },
            ],
        },
    ]


def _match_blueprint(theme: str) -> Dict[str, Any] | None:
    low = (theme or "").strip().lower()
    for bp in _curated_blueprints():
        if any(alias.lower() in low for alias in bp["aliases"]):
            return bp
    return None


def _build_dynamic_story_dict(req: StoryRequest, langs: List[str], age_band: str) -> Dict[str, Any]:
    """Generate a warm, easy-to-understand story for ANY unseen theme starring 小包 (Ben) & 包媽媽."""
    theme = req.theme.strip()
    title = _pick_langs(
        {
            "zh-TW": f"小包與包媽媽探訪：{theme}",
            "zh-CN": f"小包与包妈妈探访：{theme}",
            "en": f"Ben and Mommy Bao Explore: {theme}",
            "pt": f"Ben e Mamã Bao Descobrem: {theme}",
        },
        langs,
    )

    outline = {
        "hook": _pick_langs(
            {
                "zh-TW": f"小包牽著包媽媽的手，出發去探索「{theme}」。",
                "zh-CN": f"小包牵着包妈妈的手，出发去探索“{theme}”。",
                "en": f"Ben and Mommy Bao set out happily to explore {theme}.",
                "pt": f"Ben e a Mamã Bao partem juntos para descobrir {theme}.",
            },
            langs,
        ),
        "setting": _pick_langs(
            {
                "zh-TW": f"陽光灑在熱鬧的城市角落，處處都藏著{theme}的故事。",
                "zh-CN": f"阳光洒在热闹的城市角落，处处都藏着{theme}的故事。",
                "en": f"Bright sunlight warms the corner where {theme} comes alive.",
                "pt": f"A luz do sol ilumina o lugar onde {theme} ganha vida.",
            },
            langs,
        ),
        "journey": _pick_langs(
            {
                "zh-TW": f"他們一起觀察色彩與細節，認識{theme}的智慧與人情味。",
                "zh-CN": f"他们一起观察色彩与细节，认识{theme}的智慧与人情味。",
                "en": f"Together they discover the colours, craft, and warmth behind {theme}.",
                "pt": f"Juntos descobrem as cores e o carinho por trás de {theme}.",
            },
            langs,
        ),
        "choice_moment": _pick_langs(
            {
                "zh-TW": f"想先聽老街坊講回憶，還是跟包媽媽畫下{theme}？",
                "zh-CN": f"想先听老街坊讲回忆，还是跟包妈妈画下{theme}？",
                "en": f"Listen to a neighbour's story, or sketch {theme} with Mommy Bao?",
                "pt": "Ouvir uma história local ou desenhar com a Mamã Bao?",
            },
            langs,
        ),
        "takeaway": _pick_langs(
            {
                "zh-TW": "保持好奇心和愛心，就能把城市文化一直傳下去。",
                "zh-CN": "保持好奇心和爱心，就能把城市文化一直传下去。",
                "en": "Curiosity and kindness keep local culture shining for everyone.",
                "pt": "Curiosidade e carinho mantêm a cultura viva para todos.",
            },
            langs,
        ),
    }

    short_theme_zh = theme[:6] + ("…" if len(theme) > 6 else "")
    short_theme_lat = " ".join(theme.split()[:3])

    raw_pages: List[Dict[str, Any]] = [
        {
            "scene_id": "dyn_01",
            "speaker": "narrator",
            "illustration_brief": f"Bright morning sunshine introducing {theme}; Ben holding Mommy Bao's hand with excited smiles.",
            "full_text": {
                "zh-TW": f"今天天氣真好！小包背上薄荷色小書包，牽著包媽媽出發啦。他們要去認識特別的地方：{theme}！",
                "zh-CN": f"今天天气真好！小包背上薄荷色小书包，牵着包妈妈出发啦。他们要去认识特别的地方：{theme}！",
                "en": f"What a bright morning! Ben wears his teal backpack and holds Mommy Bao's hand. Today they explore {theme}!",
                "pt": f"Que manhã linda! Ben segura a mão da Mamã Bao com alegria. Hoje vão explorar {theme}!",
            },
            "image_text": {
                "zh-TW": f"出發囉！一起看{short_theme_zh}！",
                "zh-CN": f"出发啰！一起看{short_theme_zh}！",
                "en": f"Let's go explore {short_theme_lat}!",
                "pt": f"Vamos explorar {short_theme_lat}!",
            },
        },
        {
            "scene_id": "dyn_02",
            "speaker": "char_mom",
            "illustration_brief": f"Colourful establishing view of {theme} full of playful details; Mommy Bao crouching beside Ben pointing warmly.",
            "full_text": {
                "zh-TW": f"走到近處一看，哇！{theme}充滿漂亮的顏色和聲音。包媽媽笑著說：「放慢腳步細心看，處處都有故事。」",
                "zh-CN": f"走到近处一看，哇！{theme}充满漂亮的颜色和声音。包妈妈笑着说：“放慢脚步细心看，处处都有故事。”",
                "en": f"Up close, {theme} sparkles with bright colours! Mommy Bao smiles, 'Slow down and look closely—every corner tells a story.'",
                "pt": f"De perto, {theme} brilha com cores lindas! A Mamã Bao sorri: 'Olha devagar—cada canto conta uma história.'",
            },
            "image_text": {
                "zh-TW": "放慢腳步，發現繽紛故事！",
                "zh-CN": "放慢脚步，发现缤纷故事！",
                "en": "Look closely—every corner speaks.",
                "pt": "Olha de perto—tudo conta histórias.",
            },
        },
        {
            "scene_id": "dyn_03",
            "speaker": "narrator",
            "illustration_brief": f"Warm close-up of local details and cheerful community scenes connected to {theme} with Ben and Mommy Bao admiring.",
            "full_text": {
                "zh-TW": f"在這裡，小包看見大家用心守護著{theme}。每個小細節，都藏著一代又一代人的智慧和笑聲。",
                "zh-CN": f"在这里，小包看见大家用心守护着{theme}。每个小细节，都藏着一代又一代人的智慧和笑声。",
                "en": f"Here, Ben sees how kindly people care for {theme}. Every detail holds wisdom and happy memories across generations.",
                "pt": f"Aqui, Ben vê como todos cuidam bem de {theme}. Cada detalhe guarda sabedoria e memórias felizes.",
            },
            "image_text": {
                "zh-TW": "用心守護，傳承溫暖智慧。",
                "zh-CN": "用心守护，传承温暖智慧。",
                "en": "Care keeps local wisdom shining.",
                "pt": "O carinho mantém a cultura viva.",
            },
        },
    ]

    if req.include_branch:
        raw_pages.extend(
            [
                {
                    "scene_id": "dyn_04",
                    "speaker": "char_ben",
                    "illustration_brief": f"Sunny crossroads at {theme}: smiling elder ready to chat on left, colourful sketching bench for Ben and Mommy Bao on right.",
                    "full_text": {
                        "zh-TW": f"前面有兩個好玩的主意！先聽老街坊講{theme}的故事嗎？還是陪包媽媽畫下喜歡的畫面呢？",
                        "zh-CN": f"前面有两个好玩的主意！先听老街坊讲{theme}的故事吗？还是陪包妈妈画下喜欢的画面呢？",
                        "en": f"Two fun ideas wait ahead! Should Ben hear a neighbour's story about {theme}, or draw it with Mommy Bao?",
                        "pt": f"Há duas ideias divertidas! Querem ouvir uma história sobre {theme} ou desenhar com a Mamã Bao?",
                    },
                    "image_text": {
                        "zh-TW": "先聽故事，還是先畫畫呢？",
                        "zh-CN": "先听故事，还是先画画呢？",
                        "en": "Hear a story or draw it?",
                        "pt": "Ouvir a história ou desenhar?",
                    },
                    "choice": {
                        "prompt": {
                            "zh-TW": "小包和包媽媽選哪一個？",
                            "zh-CN": "小包和包妈妈选哪一个？",
                            "en": "Which adventure should Ben pick?",
                            "pt": "Qual aventura escolhem?",
                        },
                        "options": [
                            {
                                "id": "opt_a",
                                "label": {"zh-TW": "聽街坊故事", "zh-CN": "听街坊故事", "en": "Hear a story", "pt": "Ouvir história"},
                                "target_branch_id": "A",
                            },
                            {
                                "id": "opt_b",
                                "label": {"zh-TW": "畫下好風景", "zh-CN": "画下好风景", "en": "Sketch the view", "pt": "Desenhar vista"},
                                "target_branch_id": "B",
                            },
                        ],
                    },
                },
                {
                    "scene_id": "dyn_05a",
                    "branch_id": "A",
                    "speaker": "char_ben",
                    "illustration_brief": f"Friendly smiling elder chatting warmly about {theme} while Ben listens intently beside Mommy Bao.",
                    "full_text": {
                        "zh-TW": f"老街坊笑著分享童年回憶。「以前我們常在這裡笑成一片呢！」小包聽得點點頭，覺得{theme}更親切了。",
                        "zh-CN": f"老街坊笑着分享童年回忆。“以前我们常在这里笑成一片呢！”小包听得点点头，觉得{theme}更亲切了。",
                        "en": f"A kind neighbour shares childhood memories. 'We used to laugh right here!' Ben smiles—now {theme} feels like a friend.",
                        "pt": f"Um vizinho partilha memórias alegres. Ben sorri—agora {theme} parece um velho amigo.",
                    },
                    "image_text": {
                        "zh-TW": "暖暖回憶，讓故事更親切。",
                        "zh-CN": "暖暖回忆，让故事更亲切。",
                        "en": "Warm memories bring stories closer.",
                        "pt": "Memórias aproximam o passado.",
                    },
                },
                {
                    "scene_id": "dyn_05b",
                    "branch_id": "B",
                    "speaker": "char_ben",
                    "illustration_brief": f"Ben holding up a bright crayon drawing of {theme} while Mommy Bao cheers warmly.",
                    "full_text": {
                        "zh-TW": f"小包拿出蠟筆，把{theme}最亮麗的顏色畫在紙上。包媽媽拍手讚美：「好可愛！我們帶回家珍藏吧。」",
                        "zh-CN": f"小包拿出蜡笔，把{theme}最亮丽的颜色画在纸上。包妈妈拍手赞美：“好可爱！我们带回家珍藏吧。”",
                        "en": f"Ben draws {theme} with bright crayons! Mommy Bao cheers, 'So lovely! Let's bring this picture home to treasure.'",
                        "pt": f"Ben desenha {theme} com cores vivas! A Mamã Bao aplaude: 'Que lindo! Vamos guardar em casa!'",
                    },
                    "image_text": {
                        "zh-TW": "畫下色彩，與家人一起分享！",
                        "zh-CN": "画下色彩，与家人一起分享！",
                        "en": "Paint the colors, share with family!",
                        "pt": "Pinta as cores e partilha!",
                    },
                },
            ]
        )

    raw_pages.append(
        {
            "scene_id": "dyn_06",
            "speaker": "narrator",
            "illustration_brief": f"Golden cartoon sunset over {theme}; Ben and Mommy Bao waving happily toward home under warm lanterns.",
            "full_text": {
                "zh-TW": f"夕陽把天空染成金黃色。小包和包媽媽跟{theme}揮手道別。常保好奇心，每座城市都能長出動人故事樹！",
                "zh-CN": f"夕阳把天空染成金黄色。小包和包妈妈跟{theme}挥手道别。常保好奇心，每座城市都能长出动人故事树！",
                "en": f"Sunset paints the sky gold. Ben and Mommy Bao wave goodbye to {theme}. Curiosity grows a forest of bright stories!",
                "pt": f"O sol pinta o céu de ouro. Ben e a Mamã Bao despedem-se felizes de {theme}.",
            },
            "image_text": {
                "zh-TW": "好奇心讓城市長出故事樹！",
                "zh-CN": "好奇心让城市长出故事树！",
                "en": "Curiosity grows a forest of stories!",
                "pt": "Curiosidade faz crescer novas histórias!",
            },
        }
    )

    if age_band == "7-10":
        raw_pages.extend(
            [
                {
                    "scene_id": "dyn_07",
                    "speaker": "char_mom",
                    "illustration_brief": f"Mommy Bao and Ben looking at a cute colourful city map showing how {theme} links schools, markets, and parks.",
                    "full_text": {
                        "zh-TW": f"包媽媽翻開城市小地圖。「{theme}不只是一個景點。它還連起了附近的學校、市集和好多幸福家庭。」",
                        "zh-CN": f"包妈妈翻开城市小地图。“{theme}不只是一个景点。它还连起了附近的学校、市集和好多幸福家庭。”",
                        "en": f"Mommy Bao opens a tiny map. '{theme} is more than one place. It connects schools, markets, and everyday family life.'",
                        "pt": f"A Mamã Bao abre um mapa: '{theme} liga escolas, mercados e o dia a dia das famílias.'",
                    },
                    "image_text": {
                        "zh-TW": "文化連起社區與大家的日常。",
                        "zh-CN": "文化连起社区与大家的日常。",
                        "en": "Culture connects neighbors every day.",
                        "pt": "A cultura une toda a comunidade.",
                    },
                },
                {
                    "scene_id": "dyn_08",
                    "speaker": "narrator",
                    "illustration_brief": f"Ben putting a glowing green leaf sticker for {theme} into his Story Isle notebook beside proud Mommy Bao.",
                    "full_text": {
                        "zh-TW": f"回家路上，小包在童畫島筆記本貼上新葉子。認識{theme}，讓他和包媽媽更加珍惜這座美麗城市。",
                        "zh-CN": f"回家路上，小包在童画岛笔记本贴上新叶子。认识{theme}，让他和包妈妈更加珍惜这座美丽城市。",
                        "en": f"Heading home, Ben sticks a bright leaf in his Story Isle journal. Exploring {theme} helps them treasure home even more.",
                        "pt": f"No regresso, Ben cola uma folha nova no caderno. Conhecer {theme} faz-nos amar ainda mais a cidade.",
                    },
                    "image_text": {
                        "zh-TW": "新葉子發芽，珍惜美麗家園。",
                        "zh-CN": "新叶子发芽，珍惜美丽家园。",
                        "en": "A new leaf sprouts—treasure home.",
                        "pt": "Nova folha nasce—cuida da cidade.",
                    },
                },
            ]
        )

    pages = []
    for idx, p in enumerate(raw_pages, start=1):
        img_map = {
            lang: truncate_overlay_text(p["image_text"].get(lang, p["image_text"]["zh-TW"]), lang, age_band)
            for lang in langs
        }
        entry: Dict[str, Any] = {
            "page_no": idx,
            "scene_id": p["scene_id"],
            "speaker": p["speaker"],
            "illustration_brief": p["illustration_brief"],
            "image_prompt": compose_page_image_prompt(p["illustration_brief"], speaker=p["speaker"], include_mom=True),
            "overlay_layout": build_page_overlay_spec(p["speaker"]),
            "full_text": _pick_langs(p["full_text"], langs),
            "image_text": img_map,
        }
        if p.get("branch_id"):
            entry["branch_id"] = p["branch_id"]
        if p.get("choice"):
            entry["choice"] = {
                "prompt": _pick_langs(p["choice"]["prompt"], langs),
                "options": [
                    {
                        "id": opt["id"],
                        "label": _pick_langs(opt["label"], langs),
                        "target_branch_id": opt["target_branch_id"],
                    }
                    for opt in p["choice"]["options"]
                ],
            }
        pages.append(entry)

    return {
        "story_id": _slug_id(theme, age_band),
        "provider": "mock",
        "source_mode": "offline_dynamic_template",
        "theme": theme,
        "age_band": age_band,
        "target_languages": langs,
        "include_branch": req.include_branch,
        "tone": req.tone,
        "title": title,
        "characters": get_canonical_characters(langs),
        "visual_bible": build_visual_bible(langs),
        "outline": outline,
        "pages": pages,
    }


class MockStoryProvider(StoryProvider):
    """Deterministic offline provider requiring zero API keys or network access."""

    name = "mock"

    def generate_story(self, req: StoryRequest) -> Dict[str, Any]:
        langs = normalize_languages(req.target_languages)
        age_band = normalize_age_band(req.age_band)
        theme = (req.theme or "香港文化").strip()

        bp = _match_blueprint(theme)
        if bp is None:
            raw_story = _build_dynamic_story_dict(
                StoryRequest(
                    theme=theme,
                    target_languages=langs,
                    age_band=age_band,
                    include_branch=req.include_branch,
                    tone=req.tone,
                    use_web_search=req.use_web_search,
                    search_provider=req.search_provider,
                    cultural_sources=req.cultural_sources,
                ),
                langs,
                age_band,
            )
        else:
            raw_pages_src = list(bp["pages"])
            if not req.include_branch:
                raw_pages_src = [p for p in raw_pages_src if p.get("branch_id") not in ("B",)]
            if age_band == "7-10":
                raw_pages_src = raw_pages_src + list(bp.get("extra_pages_7_10", []))

            pages: List[Dict[str, Any]] = []
            for idx, src in enumerate(raw_pages_src, start=1):
                img_map = {
                    lang: truncate_overlay_text(
                        src["image_text"].get(lang, src["image_text"]["zh-TW"]),
                        lang,
                        age_band,
                    )
                    for lang in langs
                }
                page_entry: Dict[str, Any] = {
                    "page_no": idx,
                    "scene_id": src["scene_id"],
                    "speaker": src["speaker"],
                    "illustration_brief": src["illustration_brief"],
                    "image_prompt": compose_page_image_prompt(
                        src["illustration_brief"],
                        speaker=src["speaker"],
                        include_mom=True,
                    ),
                    "overlay_layout": build_page_overlay_spec(src["speaker"]),
                    "full_text": _pick_langs(src["full_text"], langs),
                    "image_text": img_map,
                }
                if req.include_branch and src.get("branch_id"):
                    page_entry["branch_id"] = src["branch_id"]
                if req.include_branch and src.get("choice"):
                    page_entry["choice"] = {
                        "prompt": _pick_langs(src["choice"]["prompt"], langs),
                        "options": [
                            {
                                "id": opt["id"],
                                "label": _pick_langs(opt["label"], langs),
                                "target_branch_id": opt["target_branch_id"],
                            }
                            for opt in src["choice"]["options"]
                        ],
                    }
                pages.append(page_entry)

            raw_story = {
                "story_id": _slug_id(bp["key"], age_band),
                "provider": self.name,
                "source_mode": f"offline_curated:{bp['key']}",
                "theme": theme,
                "age_band": age_band,
                "target_languages": langs,
                "include_branch": req.include_branch,
                "tone": req.tone,
                "title": _pick_langs(bp["title"], langs),
                "characters": get_canonical_characters(langs),
                "visual_bible": build_visual_bible(langs),
                "outline": {k: _pick_langs(v, langs) for k, v in bp["outline"].items()},
                "pages": pages,
            }

        compiled = compile_story_views(raw_story)
        if req.cultural_sources is not None:
            compiled["cultural_sources"] = req.cultural_sources
        elif req.use_web_search:
            compiled["cultural_sources"] = search_cultural_facts(
                theme=theme,
                provider=req.search_provider,
                default_mode="mock",
            )
        else:
            compiled["cultural_sources"] = search_cultural_facts(theme=theme, provider="none")
        compiled["quiz"] = build_offline_quiz(
            compiled,
            num_questions=(4 if age_band == "7-10" else 3),
            age_band=age_band,
        )
        compiled["validation"] = validate_story(compiled)
        return compiled

    def generate_quiz(
        self,
        story: Dict[str, Any],
        num_questions: int | None = None,
        age_band: str | None = None,
    ) -> Dict[str, Any]:
        return build_offline_quiz(story, num_questions=num_questions, age_band=age_band)

    def revise_page(self, story: Dict[str, Any], page_no: int, instruction: str) -> Dict[str, Any]:
        updated = copy.deepcopy(story)
        langs = list(updated.get("target_languages") or ["zh-TW"])
        age_band = normalize_age_band(updated.get("age_band"))
        pages = list(updated.get("pages") or [])
        target = next((p for p in pages if int(p.get("page_no", -1)) == int(page_no)), None)
        if target is None:
            raise ValueError(f"Page {page_no} not found in story (1..{len(pages)}).")

        low = (instruction or "").strip().lower()
        want_shorter = any(k in low for k in ("short", "simpler", "simple", "短", "簡", "简", "易"))
        want_warm = any(k in low for k in ("warm", "happy", "smile", "暖", "開心", "开心", "笑"))

        for lang in langs:
            full_t = (target.get("full_text") or {}).get(lang, "").strip()
            img_t = (target.get("image_text") or {}).get(lang, "").strip()

            if want_shorter:
                if is_cjk_lang(lang):
                    parts = [s.strip() for s in re.split(r"[。！？]", full_t) if s.strip()]
                    new_full = "。".join(parts[:2]) + "。" if parts else full_t
                    new_img = parts[0][:10] + "！" if parts else img_t
                else:
                    parts = [s.strip() for s in re.split(r"[.!?]", full_t) if s.strip()]
                    new_full = ". ".join(parts[:2]) + "." if parts else full_t
                    words = parts[0].split()[:6] if parts else img_t.split()
                    new_img = " ".join(words).rstrip(",;") + "!"
            elif want_warm:
                if lang in ("zh-TW", "zh-CN"):
                    new_full = full_t + " 大家都露出了甜甜的微笑。"
                    new_img = img_t.rstrip("。！!") + "，真暖心！"
                elif lang == "pt":
                    new_full = full_t + " Todos sorriram com carinho."
                    new_img = img_t.rstrip(".!") + " — que alegria!"
                else:
                    new_full = full_t + " Everyone shared a warm smile."
                    new_img = img_t.rstrip(".!") + "—so warm!"
            else:
                if lang in ("zh-TW", "zh-CN"):
                    new_full = full_t + " 這個小發現讓人好開心！" if lang == "zh-TW" else full_t + " 这个小发现让人好开心！"
                    new_img = img_t.rstrip("。！!") + "！"
                elif lang == "pt":
                    new_full = full_t + " Que descoberta feliz!"
                    new_img = img_t.rstrip(".!") + "!"
                else:
                    new_full = full_t + " What a happy little discovery!"
                    new_img = img_t.rstrip(".!") + "!"

            new_img = truncate_overlay_text(new_img, lang, age_band)
            if measure_text(new_img, lang)["count"] >= measure_text(new_full, lang)["count"]:
                if is_cjk_lang(lang):
                    new_img = new_full[:6].rstrip("，。！") + "！"
                else:
                    new_img = " ".join(new_full.split()[:4]).rstrip(",.;!") + "!"

            target.setdefault("full_text", {})[lang] = new_full
            target.setdefault("image_text", {})[lang] = new_img

        target["revision_note"] = instruction.strip()
        updated["pages"] = pages
        compiled = compile_story_views(updated)
        compiled["validation"] = validate_story(compiled)
        return compiled

    def adapt_pages_to_age_band(
        self,
        base_pages: List[Dict[str, Any]],
        theme: str,
        target_languages: List[str],
        target_age_band: str = "7-10",
        cultural_sources: List[Dict[str, Any]] | None = None,
        terminology: Dict[str, Any] | None = None,
    ) -> List[Dict[str, Any]]:
        """Offline 7–10 adapter preserving exact choice page, options, and branch_id layout."""
        _ = (theme, target_age_band, cultural_sources)
        out: List[Dict[str, Any]] = []
        for idx, base in enumerate(base_pages, start=1):
            pno = int(base.get("page_no") or idx)
            full_map = dict(base.get("full_text") or {})
            for l in target_languages:
                t = str(full_map.get(l) or "").strip()
                if not t:
                    continue
                if l == "zh-TW":
                    full_map[l] = t + " 這背後其實藏著有趣的城市歷史喔。"
                elif l == "zh-CN":
                    full_map[l] = t + " 这背后其实藏着有趣的城市历史哦。"
                elif l == "pt":
                    full_map[l] = t + " Por trás desta cena há uma história cultural fascinante."
                else:
                    full_map[l] = t + " Behind this moment lies a fascinating piece of local heritage."
            out.append(
                {
                    "page_no": pno,
                    "scene_id": str(base.get("scene_id") or f"p_{pno:02d}"),
                    "branch_id": None if isinstance(base.get("choice"), dict) else base.get("branch_id"),
                    "speaker": "narrator",
                    "full_text": full_map,
                    "image_text": dict(base.get("image_text") or {}),
                    "choice": copy.deepcopy(base.get("choice")),
                    "model_cultural_fact": None,
                }
            )
        return out
