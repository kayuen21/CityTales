"""Multilingual child-friendly cultural quiz generator for CityTales MCP: story.

Generates 3 comprehension & cultural-appreciation questions + an explorer badge
for every story (curated HK heritage quizzes for the 4 core themes, plus a
dynamic template for any unseen city/cultural theme).
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple


def _norm_band(val: Optional[str]) -> str:
    s = str(val or "3-6").strip().replace("–", "-").replace("—", "-")
    return "7-10" if s == "7-10" else "3-6"


def _pick_langs(mapping: Dict[str, str], langs: List[str]) -> Dict[str, str]:
    return {lang: str(mapping.get(lang) or mapping.get("zh-TW") or mapping.get("en") or "") for lang in langs}


_CURATED_QUIZZES: List[Dict[str, Any]] = [
    {
        "aliases": ("長洲", "长洲", "太平清醮", "搶包山", "抢包山", "cheung chau", "bun festival"),
        "badge": {
            "id": "badge_bun_explorer",
            "title": {
                "zh-TW": "包山小勇士",
                "zh-CN": "包山小勇士",
                "en": "Bun Tower Explorer",
                "pt": "Explorador dos Pães",
            },
        },
        "questions": [
            {
                "id": "cc_q1",
                "question": {
                    "zh-TW": "長洲的平安包上面，會蓋上什麼顏色的「平安」印章？",
                    "zh-CN": "长洲的平安包上面，会盖上什么颜色的“平安”印章？",
                    "en": "What colour is the 'Peace' stamp on Cheung Chau's Ping On buns?",
                    "pt": "De que cor é o carimbo de 'Paz' nos pães de Cheung Chau?",
                },
                "options": [
                    {"id": "a", "label": {"zh-TW": "紅色", "zh-CN": "红色", "en": "Red", "pt": "Vermelho"}},
                    {"id": "b", "label": {"zh-TW": "藍色", "zh-CN": "蓝色", "en": "Blue", "pt": "Azul"}},
                    {"id": "c", "label": {"zh-TW": "黑色", "zh-CN": "黑色", "en": "Black", "pt": "Preto"}},
                ],
                "correct_option_id": "a",
                "explanation": {
                    "zh-TW": "答對了！紅色的「平安」印章代表把祝福和平安送給每一個人。",
                    "zh-CN": "答对了！红色的“平安”印章代表把祝福和平安送给每一个人。",
                    "en": "That's right! The red 'Peace' stamp shares warm wishes with everyone.",
                    "pt": "Certo! O carimbo vermelho de 'Paz' partilha bons desejos com todos.",
                },
            },
            {
                "id": "cc_q2",
                "question": {
                    "zh-TW": "長洲三座高高的包山，是用什麼材料搭起來的？",
                    "zh-CN": "长洲三座高高的包山，是用什么材料搭起来的？",
                    "en": "What are Cheung Chau's three tall bun towers built from?",
                    "pt": "De que são feitas as três altas torres de pães em Cheung Chau?",
                },
                "options": [
                    {"id": "a", "label": {"zh-TW": "竹子（竹棚）", "zh-CN": "竹子（竹棚）", "en": "Bamboo poles", "pt": "Postes de bambu"}},
                    {"id": "b", "label": {"zh-TW": "積木", "zh-CN": "积木", "en": "Toy blocks", "pt": "Blocos de brinquedo"}},
                    {"id": "c", "label": {"zh-TW": "紙箱", "zh-CN": "纸箱", "en": "Cardboard boxes", "pt": "Caixas de cartão"}},
                ],
                "correct_option_id": "a",
                "explanation": {
                    "zh-TW": "好棒！竹子又輕又堅韌，大家同心協力就能搭出高高穩穩的包山。",
                    "zh-CN": "好棒！竹子又轻又坚韧，大家同心协力就能搭出高高稳稳的包山。",
                    "en": "Great job! Bamboo is light yet strong, built together with teamwork.",
                    "pt": "Muito bem! O bambu é leve e forte, montado em equipa.",
                },
            },
            {
                "id": "cc_q3",
                "question": {
                    "zh-TW": "小朋友去長洲看包山和飄色巡遊時，怎樣做最安全？",
                    "zh-CN": "小朋友去长洲看包山和飘色巡游时，怎样做最安全？",
                    "en": "How should kids watch the bun towers and Piu Sik parade safely?",
                    "pt": "Como devem as crianças ver as torres e o desfile em segurança?",
                },
                "options": [
                    {"id": "a", "label": {"zh-TW": "牽著家人站在安全區欣賞", "zh-CN": "牵着家人站在安全区欣赏", "en": "Hold a parent's hand in the safe area", "pt": "Dar a mão aos pais na área segura"}},
                    {"id": "b", "label": {"zh-TW": "自己跑進馬路中間", "zh-CN": "自己跑进马路中间", "en": "Run into the street alone", "pt": "Correr para a estrada sozinho"}},
                    {"id": "c", "label": {"zh-TW": "爬上高高的竹棚", "zh-CN": "爬上高高的竹棚", "en": "Climb up the tall bamboo tower", "pt": "Subir à torre alta de bambu"}},
                ],
                "correct_option_id": "a",
                "explanation": {
                    "zh-TW": "沒錯！像小包和包媽媽一樣牽著手在安全區欣賞，最開心也最安全。",
                    "zh-CN": "没错！像小包和包妈妈一样牵着手在安全区欣赏，最开心也最安全。",
                    "en": "Spot on! Holding hands in the safe viewing area keeps everyone happy and safe.",
                    "pt": "Exato! De mãos dadas na área segura todos se divertem protegidos.",
                },
            },
        ],
    },
    {
        "aliases": ("大澳", "棚屋", "tai o", "stilt"),
        "badge": {
            "id": "badge_taio_sailor",
            "title": {
                "zh-TW": "水鄉小領航",
                "zh-CN": "水乡小领航",
                "en": "Tai O Waterway Guide",
                "pt": "Guia de Tai O",
            },
        },
        "questions": [
            {
                "id": "to_q1",
                "question": {
                    "zh-TW": "大澳的傳統棚屋，是建在哪裡上面的？",
                    "zh-CN": "大澳的传统棚屋，是建在哪里上面的？",
                    "en": "What are Tai O's traditional stilt houses built on?",
                    "pt": "Sobre o que são construídas as casas de palafita de Tai O?",
                },
                "options": [
                    {"id": "a", "label": {"zh-TW": "水面上的木柱", "zh-CN": "水面上的木柱", "en": "Wooden stilts over the water", "pt": "Estacas de madeira sobre a água"}},
                    {"id": "b", "label": {"zh-TW": "雲朵上面", "zh-CN": "云朵上面", "en": "On top of clouds", "pt": "Em cima das nuvens"}},
                    {"id": "c", "label": {"zh-TW": "沙漠沙丘", "zh-CN": "沙漠沙丘", "en": "Desert sand dunes", "pt": "Dunas do deserto"}},
                ],
                "correct_option_id": "a",
                "explanation": {
                    "zh-TW": "答對了！木柱讓棚屋能順應潮水漲退，展現漁村居民的智慧。",
                    "zh-CN": "答对了！木柱让棚屋能顺应潮水涨退，展现渔村居民的智慧。",
                    "en": "Right! Wooden stilts lift the homes safely above the rising and falling tides.",
                    "pt": "Certo! As estacas protegem as casas quando a maré sobe e desce.",
                },
            },
            {
                "id": "to_q2",
                "question": {
                    "zh-TW": "人們通常會稱大澳為什麼可愛的綽號？",
                    "zh-CN": "人们通常会称大澳为什么可爱的绰号？",
                    "en": "What famous nickname is often given to Tai O?",
                    "pt": "Qual é a famosa alcunha dada a Tai O?",
                },
                "options": [
                    {"id": "a", "label": {"zh-TW": "香港威尼斯", "zh-CN": "香港威尼斯", "en": "The Venice of Hong Kong", "pt": "A Veneza de Hong Kong"}},
                    {"id": "b", "label": {"zh-TW": "星星沙漠", "zh-CN": "星星沙漠", "en": "Starry Desert", "pt": "Deserto das Estrelas"}},
                    {"id": "c", "label": {"zh-TW": "雪山小鎮", "zh-CN": "雪山小镇", "en": "Snowy Mountain Town", "pt": "Vila da Neve"}},
                ],
                "correct_option_id": "a",
                "explanation": {
                    "zh-TW": "好聰明！大澳水道縱橫、小船穿梭，因此被稱為「香港威尼斯」。",
                    "zh-CN": "好聪明！大澳水道纵横、小船穿梭，因此被称为“香港威尼斯”。",
                    "en": "Yes! Its peaceful waterways and boats earned Tai O that nickname.",
                    "pt": "Sim! Os seus canais tranquilos e barcos deram-lhe esse nome.",
                },
            },
            {
                "id": "to_q3",
                "question": {
                    "zh-TW": "大澳鄰里之間，常靠什麼一起出入和打招呼？",
                    "zh-CN": "大澳邻里之间，常靠什么一起出入和打招呼？",
                    "en": "What often connects Tai O's stilt house neighbours?",
                    "pt": "O que costuma ligar os vizinhos das casas de Tai O?",
                },
                "options": [
                    {"id": "a", "label": {"zh-TW": "木橋和小通道", "zh-CN": "木桥和小通道", "en": "Wooden bridges and walkways", "pt": "Pontes e passadiços de madeira"}},
                    {"id": "b", "label": {"zh-TW": "熱氣球", "zh-CN": "热气球", "en": "Hot air balloons", "pt": "Balões de ar quente"}},
                    {"id": "c", "label": {"zh-TW": "雪橇", "zh-CN": "雪橇", "en": "Snow sleds", "pt": "Trenós de neve"}},
                ],
                "correct_option_id": "a",
                "explanation": {
                    "zh-TW": "答對了！木橋把家家戶戶連在一起，讓水鄉特別溫暖。",
                    "zh-CN": "答对了！木桥把家家户户连在一起，让水乡特别温暖。",
                    "en": "Great! Friendly wooden walkways link homes across the village.",
                    "pt": "Ótimo! Os passadiços de madeira unem toda a comunidade.",
                },
            },
        ],
    },
    {
        "aliases": ("粵劇", "粤剧", "戲曲", "戏曲", "cantonese opera"),
        "badge": {
            "id": "badge_opera_star",
            "title": {
                "zh-TW": "小戲曲達人",
                "zh-CN": "小戏曲达人",
                "en": "Little Opera Star",
                "pt": "Estrela da Ópera",
            },
        },
        "questions": [
            {
                "id": "op_q1",
                "question": {
                    "zh-TW": "粵劇演員會揮動長長的白布，表達情感，它叫什麼？",
                    "zh-CN": "粤剧演员会挥动长长的白布，表达情感，它叫什么？",
                    "en": "What are the long flowing silk sleeves used in Cantonese opera called?",
                    "pt": "Como se chamam as mangas longas de seda usadas na ópera cantonesa?",
                },
                "options": [
                    {"id": "a", "label": {"zh-TW": "水袖", "zh-CN": "水袖", "en": "Water sleeves", "pt": "Mangas de água"}},
                    {"id": "b", "label": {"zh-TW": "圍巾", "zh-CN": "围巾", "en": "Winter scarf", "pt": "Cachecol"}},
                    {"id": "c", "label": {"zh-TW": "雨傘", "zh-CN": "雨伞", "en": "Umbrella", "pt": "Guarda-chuva"}},
                ],
                "correct_option_id": "a",
                "explanation": {
                    "zh-TW": "答對了！輕柔的水袖像水流一樣，能畫出開心或驚訝的心情。",
                    "zh-CN": "答对了！轻柔的水袖像水流一样，能画出开心或惊讶的心情。",
                    "en": "Yes! Water sleeves flow gracefully to show joy, surprise, or grace.",
                    "pt": "Sim! As mangas de água fluem suavemente para mostrar emoções.",
                },
            },
            {
                "id": "op_q2",
                "question": {
                    "zh-TW": "傳統節慶搭起來演粵劇的竹製舞台叫什麼？",
                    "zh-CN": "传统节庆搭起来演粤剧的竹制舞台叫什么？",
                    "en": "What is the colourful temporary bamboo festival theatre called?",
                    "pt": "Como se chama o teatro tradicional feito de bambu?",
                },
                "options": [
                    {"id": "a", "label": {"zh-TW": "戲棚", "zh-CN": "戏棚", "en": "Bamboo theatre", "pt": "Teatro de bambu"}},
                    {"id": "b", "label": {"zh-TW": "帳篷營", "zh-CN": "帐篷营", "en": "Camping tent", "pt": "Tenda de campismo"}},
                    {"id": "c", "label": {"zh-TW": "樹屋", "zh-CN": "树屋", "en": "Treehouse", "pt": "Casa na árvore"}},
                ],
                "correct_option_id": "a",
                "explanation": {
                    "zh-TW": "好棒！戲棚掛滿彩旗和燈籠，是香港非常特別的傳統建築。",
                    "zh-CN": "好棒！戏棚挂满彩旗和灯笼，是香港非常特别的传统建筑。",
                    "en": "Awesome! Hong Kong's bamboo theatres glow with lanterns for festivals.",
                    "pt": "Excelente! Os teatros de bambu brilham com lanternas nas festas.",
                },
            },
            {
                "id": "op_q3",
                "question": {
                    "zh-TW": "粵劇在哪一年列入聯合國人類非物質文化遺產？",
                    "zh-CN": "粤剧在哪一年列入联合国人类非物质文化遗产？",
                    "en": "In which year was Cantonese opera added to UNESCO's heritage list?",
                    "pt": "Em que ano a ópera cantonesa entrou na lista da UNESCO?",
                },
                "options": [
                    {"id": "a", "label": {"zh-TW": "2009 年", "zh-CN": "2009 年", "en": "2009", "pt": "2009"}},
                    {"id": "b", "label": {"zh-TW": "2099 年", "zh-CN": "2099 年", "en": "2099", "pt": "2099"}},
                    {"id": "c", "label": {"zh-TW": "1800 年", "zh-CN": "1800 年", "en": "1800", "pt": "1800"}},
                ],
                "correct_option_id": "a",
                "explanation": {
                    "zh-TW": "答對了！2009 年粵劇成為珍貴的世界級非物質文化遺產！",
                    "zh-CN": "答对了！2009 年粤剧成为珍贵的世界级非物质文化遗产！",
                    "en": "Correct! UNESCO recognized Cantonese opera in 2009.",
                    "pt": "Correto! A UNESCO reconheceu a ópera cantonesa em 2009.",
                },
            },
        ],
    },
    {
        "aliases": ("叮叮", "電車", "电车", "tram", "ding ding"),
        "badge": {
            "id": "badge_tram_captain",
            "title": {
                "zh-TW": "叮叮小車長",
                "zh-CN": "叮叮小车长",
                "en": "Junior Tram Captain",
                "pt": "Capitão do Elétrico",
            },
        },
        "questions": [
            {
                "id": "tr_q1",
                "question": {
                    "zh-TW": "為什麼大家喜歡叫香港電車「叮叮」？",
                    "zh-CN": "为什么大家喜欢叫香港电车“叮叮”？",
                    "en": "Why is Hong Kong's tram nicknamed 'Ding Ding'?",
                    "pt": "Porque é que o elétrico de Hong Kong se chama 'Ding Ding'?",
                },
                "options": [
                    {"id": "a", "label": {"zh-TW": "車鈴會發出「叮叮」聲", "zh-CN": "车铃会发出“叮叮”声", "en": "Because of its double-bell sound", "pt": "Por causa do som da campainha"}},
                    {"id": "b", "label": {"zh-TW": "它會在水上漂浮", "zh-CN": "它会在水上漂浮", "en": "Because it floats on water", "pt": "Porque flutua na água"}},
                    {"id": "c", "label": {"zh-TW": "它只在晚上開", "zh-CN": "它只在晚上开", "en": "Because it only runs at night", "pt": "Porque só anda à noite"}},
                ],
                "correct_option_id": "a",
                "explanation": {
                    "zh-TW": "答對了！「叮叮」雙響車鈴提醒行人小心，已經響了一百多年！",
                    "zh-CN": "答对了！“叮叮”双响车铃提醒行人小心，已经响了一百多年！",
                    "en": "Yes! That cheerful double bell has echoed through Hong Kong since 1904.",
                    "pt": "Sim! A campainha alegre soa em Hong Kong desde 1904.",
                },
            },
            {
                "id": "tr_q2",
                "question": {
                    "zh-TW": "香港電車最大的特色是什麼？",
                    "zh-CN": "香港电车最大的特色是什么？",
                    "en": "What makes Hong Kong's tram fleet unique in the world?",
                    "pt": "O que torna os elétricos de Hong Kong únicos no mundo?",
                },
                "options": [
                    {"id": "a", "label": {"zh-TW": "全部都是雙層電車", "zh-CN": "全部都是双层电车", "en": "Every tram is a double-decker", "pt": "Todos têm dois andares"}},
                    {"id": "b", "label": {"zh-TW": "用魔法飛上天", "zh-CN": "用魔法飞上天", "en": "They fly with magic", "pt": "Voam com magia"}},
                    {"id": "c", "label": {"zh-TW": "沒有車輪", "zh-CN": "没有车轮", "en": "They have no wheels", "pt": "Não têm rodas"}},
                ],
                "correct_option_id": "a",
                "explanation": {
                    "zh-TW": "太厲害了！香港電車是全球唯一全隊都是雙層的電車車隊。",
                    "zh-CN": "太厉害了！香港电车是全球唯一全队都是双层的电车车队。",
                    "en": "Right! It's the world's only all-double-decker electric tram fleet.",
                    "pt": "Certo! É a única frota do mundo totalmente de dois andares.",
                },
            },
            {
                "id": "tr_q3",
                "question": {
                    "zh-TW": "香港電車從哪一年開始服務市民？",
                    "zh-CN": "香港电车从哪一年开始服务市民？",
                    "en": "When did Hong Kong Tramways begin running?",
                    "pt": "Em que ano começaram os elétricos a circular em Hong Kong?",
                },
                "options": [
                    {"id": "a", "label": {"zh-TW": "1904 年", "zh-CN": "1904 年", "en": "1904", "pt": "1904"}},
                    {"id": "b", "label": {"zh-TW": "2050 年", "zh-CN": "2050 年", "en": "2050", "pt": "2050"}},
                    {"id": "c", "label": {"zh-TW": "2025 年", "zh-CN": "2025 年", "en": "2025", "pt": "2025"}},
                ],
                "correct_option_id": "a",
                "explanation": {
                    "zh-TW": "答對了！叮叮電車從 1904 年陪伴香港一路走到今天。",
                    "zh-CN": "答对了！叮叮电车从 1904 年陪伴香港一路走到今天。",
                    "en": "Spot on! Over a century of gentle city journeys since 1904.",
                    "pt": "Exato! Mais de um século de viagens desde 1904.",
                },
            },
        ],
    },
]


def _format_quiz_entry(theme: str, entry: Dict[str, Any], langs: List[str], count: int, age_band: str) -> Dict[str, Any]:
    questions = []
    for q in entry["questions"][:count]:
        questions.append(
            {
                "id": q["id"],
                "question": _pick_langs(q["question"], langs),
                "options": [
                    {"id": opt["id"], "label": _pick_langs(opt["label"], langs)}
                    for opt in q["options"]
                ],
                "correct_option_id": q["correct_option_id"],
                "explanation": _pick_langs(q["explanation"], langs),
            }
        )
    return {
        "theme": theme,
        "age_band": age_band,
        "badge": {
            "id": entry["badge"]["id"],
            "title": _pick_langs(entry["badge"]["title"], langs),
        },
        "questions": questions,
    }


_CURATED_QUIZZES_7_10: List[Dict[str, Any]] = [
    {
        "aliases": ("長洲", "长洲", "太平清醮", "搶包山", "抢包山", "cheung chau", "bun festival"),
        "badge": {
            "id": "badge_bun_scholar_7_10",
            "title": {
                "zh-TW": "非遺包山小博士",
                "zh-CN": "非遗包山小博士",
                "en": "Bun Heritage Scholar",
                "pt": "Estudioso dos Pães",
            },
        },
        "questions": [
            {
                "id": "cc7_q1",
                "question": {
                    "zh-TW": "長洲太平清醮通常在農曆哪一個月份舉行？",
                    "zh-CN": "长洲太平清醮通常在农历哪一个月份举行？",
                    "en": "In which lunar month is the Cheung Chau Bun Festival usually held?",
                    "pt": "Em que mês lunar se celebra normalmente a Festa dos Pães?",
                },
                "options": [
                    {"id": "a", "label": {"zh-TW": "農曆四月初八前後", "zh-CN": "农历四月初八前后", "en": "Around the 8th day of the 4th lunar month", "pt": "Por volta do 8.º dia do 4.º mês lunar"}},
                    {"id": "b", "label": {"zh-TW": "農曆正月十五", "zh-CN": "农历正月十五", "en": "15th day of the 1st lunar month", "pt": "15.º dia do 1.º mês lunar"}},
                    {"id": "c", "label": {"zh-TW": "農曆八月十五", "zh-CN": "农历八月十五", "en": "15th day of the 8th lunar month", "pt": "15.º dia do 8.º mês lunar"}},
                    {"id": "d", "label": {"zh-TW": "農曆十二月三十", "zh-CN": "农历十二月三十", "en": "Last day of the 12th lunar month", "pt": "Último dia do 12.º mês lunar"}},
                ],
                "correct_option_id": "a",
                "explanation": {
                    "zh-TW": "答對了！太平清醮與佛誕日期相近，在每年農曆四月初八前後熱鬧舉行。",
                    "zh-CN": "答对了！太平清醮与佛诞日期相近，在每年农历四月初八前后热闹举行。",
                    "en": "Correct! It takes place around Buddha's Birthday in the 4th lunar month.",
                    "pt": "Correto! Realiza-se por volta do aniversário de Buda no 4.º mês lunar.",
                },
            },
            {
                "id": "cc7_q2",
                "question": {
                    "zh-TW": "為什麼長洲居民把白白圓圓的包子稱為「平安包」？",
                    "zh-CN": "为什么长洲居民把白白圆圆的包子称为“平安包”？",
                    "en": "Why are Cheung Chau's stamped white buns called 'Ping On' (Peace) buns?",
                    "pt": "Porque se chamam 'Pães da Paz' (Ping On) aos pães de Cheung Chau?",
                },
                "options": [
                    {"id": "a", "label": {"zh-TW": "祈求島民消災解難、健康平安", "zh-CN": "祈求岛民消灾解难、健康平安", "en": "To bless islanders with safety, health, and peace", "pt": "Para desejar saúde, proteção e paz"}},
                    {"id": "b", "label": {"zh-TW": "因為包子只在雨天才能吃", "zh-CN": "因为包子只在雨天才能吃", "en": "Because they can only be eaten in rain", "pt": "Porque só se comem à chuva"}},
                    {"id": "c", "label": {"zh-TW": "因為它是用竹子做成的", "zh-CN": "因为它是用竹子做成的", "en": "Because they are made of bamboo", "pt": "Porque são feitos de bambu"}},
                    {"id": "d", "label": {"zh-TW": "用來當作比賽獎盃保存十年", "zh-CN": "用来当作比赛奖杯保存十年", "en": "To keep as trophies for ten years", "pt": "Para guardar como troféus dez anos"}},
                ],
                "correct_option_id": "a",
                "explanation": {
                    "zh-TW": "好棒！蓋上紅字「平安」印章的包子，象徵分享祝福與凝聚社群。",
                    "zh-CN": "好棒！盖上红字“平安”印章的包子，象征分享祝福与凝聚社群。",
                    "en": "Well done! The red 'Peace' stamp represents community blessings and safety.",
                    "pt": "Muito bem! O carimbo vermelho simboliza bênçãos e união na ilha.",
                },
            },
            {
                "id": "cc7_q3",
                "question": {
                    "zh-TW": "「飄色會景巡遊」中的小朋友看起來像浮在半空，其實秘密是什麼？",
                    "zh-CN": "“飘色会景巡游”中的小朋友看起来像浮在半空，其实秘密是什么？",
                    "en": "What is the clever craft secret behind children appearing to 'float' in the Piu Sik parade?",
                    "pt": "Qual é o segredo que faz as crianças parecerem 'flutuar' no desfile Piu Sik?",
                },
                "options": [
                    {"id": "a", "label": {"zh-TW": "藏在戲服裡穩固的鋼鐵支架", "zh-CN": "藏在戏服里稳固的钢铁支架", "en": "Hidden sturdy steel frames inside the costumes", "pt": "Armações metálicas escondidas nos trajes"}},
                    {"id": "b", "label": {"zh-TW": "幾百隻白鴿一起拉起來", "zh-CN": "几百只白鸽一起拉起来", "en": "Hundreds of pigeons lifting them", "pt": "Centenas de pombas a segurar"}},
                    {"id": "c", "label": {"zh-TW": "透明的巨大氦氣球", "zh-CN": "透明的巨大氦气球", "en": "Giant invisible helium balloons", "pt": "Balões gigantes invisíveis"}},
                    {"id": "d", "label": {"zh-TW": "坐在透明飛毯上", "zh-CN": "坐在透明飞毯上", "en": "Sitting on a flying carpet", "pt": "Sentadas num tapete voador"}},
                ],
                "correct_option_id": "a",
                "explanation": {
                    "zh-TW": "太厲害了！師傅利用隱藏的鋼架與寬大戲服，營造出「飄浮」的驚奇視覺效果。",
                    "zh-CN": "太厉害了！师傅利用隐藏的钢架与宽大戏服，营造出“飘浮”的惊奇视觉效果。",
                    "en": "Spot on! Artisans conceal sturdy steel supports inside wide sleeves and props.",
                    "pt": "Exato! Os artesãos escondem suportes resistentes dentro das mangas e acessórios.",
                },
            },
            {
                "id": "cc7_q4",
                "question": {
                    "zh-TW": "長洲太平清醮在哪一年列入國家級非物質文化遺產名錄？",
                    "zh-CN": "长洲太平清醮在哪一年列入国家级非物质文化遗产名录？",
                    "en": "In which year was the Cheung Chau Jiao Festival inscribed on China's National ICH list?",
                    "pt": "Em que ano entrou a Festa de Cheung Chau na lista nacional de património imaterial?",
                },
                "options": [
                    {"id": "a", "label": {"zh-TW": "2011 年", "zh-CN": "2011 年", "en": "2011", "pt": "2011"}},
                    {"id": "b", "label": {"zh-TW": "1950 年", "zh-CN": "1950 年", "en": "1950", "pt": "1950"}},
                    {"id": "c", "label": {"zh-TW": "1990 年", "zh-CN": "1990 年", "en": "1990", "pt": "1990"}},
                    {"id": "d", "label": {"zh-TW": "2024 年", "zh-CN": "2024 年", "en": "2024", "pt": "2024"}},
                ],
                "correct_option_id": "a",
                "explanation": {
                    "zh-TW": "答對了！長洲太平清醮於 2011 年列入國家級非物質文化遺產，是香港珍貴的民俗慶典。",
                    "zh-CN": "答对了！长洲太平清醮于 2011 年列入国家级非物质文化遗产，是香港珍贵的民俗庆典。",
                    "en": "Right! It was inscribed on the national Intangible Cultural Heritage list in 2011.",
                    "pt": "Certo! Foi inscrita na lista nacional de património imaterial em 2011.",
                },
            },
        ],
    },
    {
        "aliases": ("大澳", "棚屋", "tai o", "stilt"),
        "badge": {
            "id": "badge_taio_scholar_7_10",
            "title": {
                "zh-TW": "水鄉文化小博士",
                "zh-CN": "水乡文化小博士",
                "en": "Tai O Heritage Scholar",
                "pt": "Estudioso de Tai O",
            },
        },
        "questions": [
            {
                "id": "to7_q1",
                "question": {
                    "zh-TW": "傳統棚屋使用哪一種耐水木材作為主要支撐木柱？",
                    "zh-CN": "传统棚屋使用哪一种耐水木材作为主要支撑木柱？",
                    "en": "Which water-resistant timber was traditionally used for stilt house pillars?",
                    "pt": "Que madeira resistente à água era usada tradicionalmente nas estacas?",
                },
                "options": [
                    {"id": "a", "label": {"zh-TW": "坤甸木（耐鹹水不易腐爛）", "zh-CN": "坤甸木（耐咸水不易腐烂）", "en": "Kun Dian hardwood (saltwater-resistant)", "pt": "Madeira dura resistente à água salgada"}},
                    {"id": "b", "label": {"zh-TW": "普通紙皮", "zh-CN": "普通纸皮", "en": "Plain cardboard", "pt": "Cartão simples"}},
                    {"id": "c", "label": {"zh-TW": "軟軟的棉線", "zh-CN": "软软的棉线", "en": "Soft cotton string", "pt": "Fio de algodão"}},
                    {"id": "d", "label": {"zh-TW": "乾燥稻草捆", "zh-CN": "干燥稻草捆", "en": "Dry straw bundles", "pt": "Molhos de palha seca"}},
                ],
                "correct_option_id": "a",
                "explanation": {
                    "zh-TW": "答對了！堅硬耐鹹水的坤甸木能承受潮汐長年沖刷，守護棚屋數十年。",
                    "zh-CN": "答对了！坚硬耐咸水的坤甸木能承受潮汐长年冲刷，守护棚屋数十年。",
                    "en": "Correct! Dense saltwater-resistant hardwood withstands daily tides for decades.",
                    "pt": "Correto! A madeira resistente à salinidade aguenta as marés durante décadas.",
                },
            },
            {
                "id": "to7_q2",
                "question": {
                    "zh-TW": "大澳的蜑家居民為什麼把屋子架高在水面上？",
                    "zh-CN": "大澳的蜑家居民为什么把屋子架高在水面上？",
                    "en": "Why did Tai O's Tanka fishing families build houses elevated on stilts?",
                    "pt": "Porque é que as famílias piscatórias Tanka elevaram as casas sobre estacas?",
                },
                "options": [
                    {"id": "a", "label": {"zh-TW": "漲潮防淹水，同時方便停靠漁船", "zh-CN": "涨潮防淹水，同时方便停靠渔船", "en": "To stay dry at high tide and moor fishing boats nearby", "pt": "Para evitar inundações e atracar barcos perto de casa"}},
                    {"id": "b", "label": {"zh-TW": "為了在屋頂上滑冰", "zh-CN": "为了在屋顶上滑冰", "en": "To ice-skate on the roof", "pt": "Para patinar no gelo no telhado"}},
                    {"id": "c", "label": {"zh-TW": "因為大澳完全沒有陸地", "zh-CN": "因为大澳完全没有陆地", "en": "Because Tai O has no land at all", "pt": "Porque Tai O não tem terra"}},
                    {"id": "d", "label": {"zh-TW": "為了避開太陽照射", "zh-CN": "为了避开太阳照射", "en": "To stay underground away from sunlight", "pt": "Para ficar debaixo da terra"}},
                ],
                "correct_option_id": "a",
                "explanation": {
                    "zh-TW": "真聰明！棚屋把住家與漁船緊密結合，是適應自然潮汐的建築智慧。",
                    "zh-CN": "真聪明！棚屋把住家与渔船紧密结合，是适应自然潮汐的建筑智慧。",
                    "en": "Well done! Stilts keep living spaces dry while boats dock right outside.",
                    "pt": "Muito bem! As estacas mantêm as casas secas junto aos barcos.",
                },
            },
            {
                "id": "to7_q3",
                "question": {
                    "zh-TW": "在大澳附近的海岸，有時能遠觀哪一種珍貴的海洋哺乳動物？",
                    "zh-CN": "在大澳附近的海岸，有时能远观哪一种珍贵的海洋哺乳动物？",
                    "en": "Which precious marine mammal can sometimes be spotted near Tai O's coast?",
                    "pt": "Que mamífero marinho raro pode ser avistado perto da costa de Tai O?",
                },
                "options": [
                    {"id": "a", "label": {"zh-TW": "中華白海豚（常呈淡粉紅色）", "zh-CN": "中华白海豚（常呈淡粉红色）", "en": "Chinese white dolphin (pinkish hue)", "pt": "Golfinho-branco-chinês (tom rosado)"}},
                    {"id": "b", "label": {"zh-TW": "北極熊", "zh-CN": "北极熊", "en": "Polar bear", "pt": "Urso polar"}},
                    {"id": "c", "label": {"zh-TW": "帝王企鵝", "zh-CN": "帝王企鹅", "en": "Emperor penguin", "pt": "Pinguim-imperador"}},
                    {"id": "d", "label": {"zh-TW": "河馬", "zh-CN": "河马", "en": "Hippopotamus", "pt": "Hipopótamo"}},
                ],
                "correct_option_id": "a",
                "explanation": {
                    "zh-TW": "答對了！中華白海豚喜歡在鹹淡水交界處活動，需要我們一起減少污染來守護牠們。",
                    "zh-CN": "答对了！中华白海豚喜欢在咸淡水交界处活动，需要我们一起减少污染来守护它们。",
                    "en": "Right! Chinese white dolphins love estuarine waters around Lantau and need clean seas.",
                    "pt": "Certo! Estes golfinhos vivem nas águas estuarinas e precisam de oceanos limpos.",
                },
            },
            {
                "id": "to7_q4",
                "question": {
                    "zh-TW": "大澳傳統的「曬鹹魚與製作蝦醬」主要靠哪一種自然力量完成？",
                    "zh-CN": "大澳传统的“晒咸鱼与制作虾酱”主要靠哪一种自然力量完成？",
                    "en": "What natural conditions help Tai O families dry salted fish and ferment shrimp paste?",
                    "pt": "Que elementos naturais ajudam a secar peixe salgado e pasta de camarão em Tai O?",
                },
                "options": [
                    {"id": "a", "label": {"zh-TW": "海邊陽光與海風", "zh-CN": "海边阳光与海风", "en": "Coastal sunlight and sea breezes", "pt": "Sol costeiro e brisa marinha"}},
                    {"id": "b", "label": {"zh-TW": "下雪與結冰", "zh-CN": "下雪与结冰", "en": "Snow and freezing ice", "pt": "Neve e gelo"}},
                    {"id": "c", "label": {"zh-TW": "火山蒸氣", "zh-CN": "火山蒸气", "en": "Volcanic steam", "pt": "Vapor vulcânico"}},
                    {"id": "d", "label": {"zh-TW": "冷氣機冰房", "zh-CN": "冷气机冰房", "en": "Indoor freezers only", "pt": "Apenas congeladores"}},
                ],
                "correct_option_id": "a",
                "explanation": {
                    "zh-TW": "太棒了！充足的日照與海風讓大澳的鹹鮮海產風味遠近馳名。",
                    "zh-CN": "太棒了！充足的日照与海风让大澳的咸鲜海产风味远近驰名。",
                    "en": "Awesome! Sunlight and coastal breezes naturally preserve traditional seafood.",
                    "pt": "Excelente! O sol e o vento do mar conservam os produtos tradicionais.",
                },
            },
        ],
    },
    {
        "aliases": ("粵劇", "粤剧", "戲曲", "戏曲", "cantonese opera"),
        "badge": {
            "id": "badge_opera_scholar_7_10",
            "title": {
                "zh-TW": "粵劇傳承小博士",
                "zh-CN": "粤剧传承小博士",
                "en": "Cantonese Opera Scholar",
                "pt": "Estudioso da Ópera",
            },
        },
        "questions": [
            {
                "id": "op7_q1",
                "question": {
                    "zh-TW": "傳統粵劇講究的「四功」基本技巧是指哪四項？",
                    "zh-CN": "传统粤剧讲究的“四功”基本技巧是指哪四项？",
                    "en": "What are the 'Four Skills' (四功) of traditional Cantonese opera performance?",
                    "pt": "Quais são as 'Quatro Artes' básicas da ópera cantonesa?",
                },
                "options": [
                    {"id": "a", "label": {"zh-TW": "唱、做、念、打", "zh-CN": "唱、做、念、打", "en": "Singing, acting, reciting, acrobatics", "pt": "Cantar, representar, recitar, acrobacia"}},
                    {"id": "b", "label": {"zh-TW": "跑、跳、游、爬", "zh-CN": "跑、跳、游、爬", "en": "Running, jumping, swimming, climbing", "pt": "Correr, saltar, nadar, trepar"}},
                    {"id": "c", "label": {"zh-TW": "畫、剪、折、貼", "zh-CN": "画、剪、折、贴", "en": "Drawing, cutting, folding, gluing", "pt": "Desenhar, cortar, dobrar, colar"}},
                    {"id": "d", "label": {"zh-TW": "煮、炒、蒸、烤", "zh-CN": "煮、炒、蒸、烤", "en": "Boiling, frying, steaming, baking", "pt": "Cozer, fritar, vapor, assar"}},
                ],
                "correct_option_id": "a",
                "explanation": {
                    "zh-TW": "答對了！「唱、做、念、打」結合音樂、戲劇與武術，展現豐富的表演藝術。",
                    "zh-CN": "答对了！“唱、做、念、打”结合音乐、戏剧与武术，展现丰富的表演艺术。",
                    "en": "Correct! Singing, acting, reciting, and martial acrobatics unite in every show.",
                    "pt": "Correto! Canto, interpretação, recitação e acrobacia unem-se no palco.",
                },
            },
            {
                "id": "op7_q2",
                "question": {
                    "zh-TW": "粵劇臉譜中的「紅色」和「金黃色」通常分別象徵什麼性格？",
                    "zh-CN": "粤剧脸谱中的“红色”和“金黄色”通常分别象征什么性格？",
                    "en": "In Cantonese opera face paint, what do red and gold usually symbolize?",
                    "pt": "Na pintura facial da ópera cantonesa, o que simbolizam o vermelho e o dourado?",
                },
                "options": [
                    {"id": "a", "label": {"zh-TW": "紅色代表忠勇熱誠，金色代表神仙或尊貴", "zh-CN": "红色代表忠勇热诚，金色代表神仙或尊贵", "en": "Red for loyalty/courage; gold for deities/nobility", "pt": "Vermelho: coragem/lealdade; dourado: nobreza/divindades"}},
                    {"id": "b", "label": {"zh-TW": "紅色代表愛睡覺，金色代表怕黑", "zh-CN": "红色代表爱睡觉，金色代表怕黑", "en": "Red for sleepiness; gold for fear of dark", "pt": "Vermelho: sono; dourado: medo do escuro"}},
                    {"id": "c", "label": {"zh-TW": "兩種顏色只是隨便塗上去的", "zh-CN": "两种颜色只是随便涂上去的", "en": "Purely random decoration", "pt": "Apenas decoração aleatória"}},
                    {"id": "d", "label": {"zh-TW": "代表觀眾最喜歡的水果", "zh-CN": "代表观众最喜欢的水果", "en": "Favourite fruits of the audience", "pt": "Frutas favoritas do público"}},
                ],
                "correct_option_id": "a",
                "explanation": {
                    "zh-TW": "好厲害！戲迷只要看一眼臉譜顏色與線條，就能讀出角色的個性。",
                    "zh-CN": "好厉害！戏迷只要看一眼脸谱颜色与线条，就能读出角色的个性。",
                    "en": "Well done! Audiences can read a character's virtues straight from the mask colours.",
                    "pt": "Muito bem! As cores revelam logo a personalidade da personagem.",
                },
            },
            {
                "id": "op7_q3",
                "question": {
                    "zh-TW": "粵劇為何被稱為「南國紅豆」？",
                    "zh-CN": "粤剧为何被称为“南国红豆”？",
                    "en": "Which poetic nickname honours Cantonese opera across southern China?",
                    "pt": "Que nome poético homenageia a ópera cantonesa no sul da China?",
                },
                "options": [
                    {"id": "a", "label": {"zh-TW": "源自嶺南文化與深情動人的故事，象徵珍貴相思", "zh-CN": "源自岭南文化与深情动人的故事，象征珍贵相思", "en": "From Lingnan heritage and heartfelt stories, like the treasured red bean", "pt": "Nasce da cultura Lingnan e histórias emocionantes, como o feijão vermelho"}},
                    {"id": "b", "label": {"zh-TW": "因為演出中場一定要賣紅豆冰", "zh-CN": "因为演出中场一定要卖红豆冰", "en": "Because red bean ice is mandatory on stage", "pt": "Porque só há gelado de feijão no palco"}},
                    {"id": "c", "label": {"zh-TW": "因為所有戲服都只能縫上豆子", "zh-CN": "因为所有戏服都只能缝上豆子", "en": "Because costumes are sewn with beans", "pt": "Porque os trajes são cozidos com feijões"}},
                    {"id": "d", "label": {"zh-TW": "因為舞台是圓形豆莢形狀", "zh-CN": "因为舞台是圆形豆荚形状", "en": "Because the stage is shaped like a pod", "pt": "Porque o palco tem forma de vagem"}},
                ],
                "correct_option_id": "a",
                "explanation": {
                    "zh-TW": "答對了！粵劇紮根廣東、香港與澳門，是嶺南最具代表性的戲曲藝術。",
                    "zh-CN": "答对了！粤剧扎根广东、香港与澳门，是岭南最具代表性的戏曲艺术。",
                    "en": "Right! Cantonese opera unites communities across Hong Kong, Macau, and Guangdong.",
                    "pt": "Certo! Liga comunidades em Hong Kong, Macau e Guangdong.",
                },
            },
            {
                "id": "op7_q4",
                "question": {
                    "zh-TW": "粵劇被聯合國教科文組織（UNESCO）列入人類非物質文化遺產名錄是在哪一年？",
                    "zh-CN": "粤剧被联合国教科文组织（UNESCO）列入人类非物质文化遗产名录是在哪一年？",
                    "en": "In which year did UNESCO inscribe Cantonese opera on the Representative List?",
                    "pt": "Em que ano a UNESCO inscreveu a ópera cantonesa como património da humanidade?",
                },
                "options": [
                    {"id": "a", "label": {"zh-TW": "2009 年", "zh-CN": "2009 年", "en": "2009", "pt": "2009"}},
                    {"id": "b", "label": {"zh-TW": "1997 年", "zh-CN": "1997 年", "en": "1997", "pt": "1997"}},
                    {"id": "c", "label": {"zh-TW": "2018 年", "zh-CN": "2018 年", "en": "2018", "pt": "2018"}},
                    {"id": "d", "label": {"zh-TW": "1904 年", "zh-CN": "1904 年", "en": "1904", "pt": "1904"}},
                ],
                "correct_option_id": "a",
                "explanation": {
                    "zh-TW": "滿分！2009 年粵劇由粵港澳三地聯合申報成功，成為世界級非遺。",
                    "zh-CN": "满分！2009 年粤剧由粤港澳三地联合申报成功，成为世界级非遗。",
                    "en": "Spot on! Guangdong, Hong Kong, and Macau jointly achieved UNESCO recognition in 2009.",
                    "pt": "Exato! Guangdong, Hong Kong e Macau obtiveram o reconhecimento em 2009.",
                },
            },
        ],
    },
    {
        "aliases": ("叮叮", "電車", "电车", "tram", "ding ding"),
        "badge": {
            "id": "badge_tram_scholar_7_10",
            "title": {
                "zh-TW": "百年電車小博士",
                "zh-CN": "百年电车小博士",
                "en": "Tram History Scholar",
                "pt": "Estudioso dos Elétricos",
            },
        },
        "questions": [
            {
                "id": "tr7_q1",
                "question": {
                    "zh-TW": "香港電車從哪一年開始通車服務市民？",
                    "zh-CN": "香港电车从哪一年开始通车服务市民？",
                    "en": "In which year did Hong Kong Tramways officially open for passenger service?",
                    "pt": "Em que ano começaram os elétricos de Hong Kong a transportar passageiros?",
                },
                "options": [
                    {"id": "a", "label": {"zh-TW": "1904 年", "zh-CN": "1904 年", "en": "1904", "pt": "1904"}},
                    {"id": "b", "label": {"zh-TW": "1945 年", "zh-CN": "1945 年", "en": "1945", "pt": "1945"}},
                    {"id": "c", "label": {"zh-TW": "1979 年", "zh-CN": "1979 年", "en": "1979", "pt": "1979"}},
                    {"id": "d", "label": {"zh-TW": "1997 年", "zh-CN": "1997 年", "en": "1997", "pt": "1997"}},
                ],
                "correct_option_id": "a",
                "explanation": {
                    "zh-TW": "答對了！香港電車於 1904 年啟用，是香港歷史最悠久的陸上公共交通之一。",
                    "zh-CN": "答对了！香港电车于 1904 年启用，是香港历史最悠久的陆上公共交通之一。",
                    "en": "Correct! Running since 1904, it's one of Hong Kong's oldest transport icons.",
                    "pt": "Correto! Circula desde 1904, sendo um dos transportes mais antigos da cidade.",
                },
            },
            {
                "id": "tr7_q2",
                "question": {
                    "zh-TW": "香港電車車身為什麼大多漆成經典的墨綠色？",
                    "zh-CN": "香港电车车身为什么大多漆成经典的墨绿色？",
                    "en": "Why are Hong Kong trams traditionally painted deep green?",
                    "pt": "Porque são os elétricos de Hong Kong tradicionalmente pintados de verde-escuro?",
                },
                "options": [
                    {"id": "a", "label": {"zh-TW": "二戰後沿用剩下的墨綠色油漆，漸漸成為城市標誌", "zh-CN": "二战后沿用剩下的墨绿色油漆，渐渐成为城市标志", "en": "Surplus green paint after WWII became a beloved city icon", "pt": "A tinta verde usada após a guerra tornou-se um ícone da cidade"}},
                    {"id": "b", "label": {"zh-TW": "因為綠色會讓電車飛起來", "zh-CN": "因为绿色会让电车飞起来", "en": "Because green makes trams fly", "pt": "Porque o verde faz o elétrico voar"}},
                    {"id": "c", "label": {"zh-TW": "因為其他顏色無法附著在金屬上", "zh-CN": "因为其他颜色无法附着在金属上", "en": "Because no other colour sticks to metal", "pt": "Porque outras cores não colam ao metal"}},
                    {"id": "d", "label": {"zh-TW": "為了躲進海裡看不見", "zh-CN": "为了躲进海里看不见", "en": "To hide underwater", "pt": "Para se esconder debaixo de água"}},
                ],
                "correct_option_id": "a",
                "explanation": {
                    "zh-TW": "真博學！戰後剩餘的墨綠油漆意外打造出香港最經典的「綠電車」印象。",
                    "zh-CN": "真博学！战后剩余的墨绿油漆意外打造出香港最经典的“绿电车”印象。",
                    "en": "Well done! Practical reuse of surplus green paint created a timeless symbol.",
                    "pt": "Muito bem! A tinta verde reutilizada criou um símbolo inesquecível.",
                },
            },
            {
                "id": "tr7_q3",
                "question": {
                    "zh-TW": "叮叮電車使用哪一種能源行駛，因此對街道空氣更友善？",
                    "zh-CN": "叮叮电车使用哪一种能源行驶，因此对街道空气更友善？",
                    "en": "What energy source powers Hong Kong trams with zero roadside exhaust?",
                    "pt": "Que energia move os elétricos de Hong Kong sem fumos de escape na rua?",
                },
                "options": [
                    {"id": "a", "label": {"zh-TW": "架空電纜供電的電力", "zh-CN": "架空电缆供电的电力", "en": "Electricity from overhead wires", "pt": "Eletricidade dos cabos aéreos"}},
                    {"id": "b", "label": {"zh-TW": "燃燒煤炭蒸汽", "zh-CN": "燃烧煤炭蒸汽", "en": "Burning coal steam", "pt": "Carvão a vapor"}},
                    {"id": "c", "label": {"zh-TW": "柴油引擎", "zh-CN": "柴油引擎", "en": "Diesel engines", "pt": "Motores a gasóleo"}},
                    {"id": "d", "label": {"zh-TW": "人工拉動繩索", "zh-CN": "人工拉动绳索", "en": "Hand-pulled ropes", "pt": "Cordas puxadas à mão"}},
                ],
                "correct_option_id": "a",
                "explanation": {
                    "zh-TW": "答對了！電車依靠架空電力行駛，路邊不會排出廢氣，安靜又環保。",
                    "zh-CN": "答对了！电车依靠架空电力行驶，路边不会排出废气，安静又环保。",
                    "en": "Right! Overhead electric wires let trams glide cleanly along Hong Kong Island.",
                    "pt": "Certo! Os fios elétricos permitem viagens limpas e silenciosas.",
                },
            },
            {
                "id": "tr7_q4",
                "question": {
                    "zh-TW": "電車軌道主要橫貫香港的哪一個區域？",
                    "zh-CN": "电车轨道主要横贯香港的哪一个区域？",
                    "en": "Along which corridor do Hong Kong's tram tracks run?",
                    "pt": "Por que zona de Hong Kong passam as linhas do elétrico?",
                },
                "options": [
                    {"id": "a", "label": {"zh-TW": "香港島北岸（堅尼地城至筲箕灣）", "zh-CN": "香港岛北岸（坚尼地城至筲箕湾）", "en": "North shore of Hong Kong Island (Kennedy Town to Shau Kei Wan)", "pt": "Costa norte da Ilha de Hong Kong (Kennedy Town a Shau Kei Wan)"}},
                    {"id": "b", "label": {"zh-TW": "大嶼山山頂步道", "zh-CN": "大屿山山顶步道", "en": "Lantau mountain trails", "pt": "Trilhos da montanha de Lantau"}},
                    {"id": "c", "label": {"zh-TW": "西貢海底隧道", "zh-CN": "西贡海底隧道", "en": "Sai Kung underwater tunnel", "pt": "Túnel submarino de Sai Kung"}},
                    {"id": "d", "label": {"zh-TW": "長洲碼頭環島", "zh-CN": "长洲码头环岛", "en": "Cheung Chau island loop", "pt": "Circuito da ilha de Cheung Chau"}},
                ],
                "correct_option_id": "a",
                "explanation": {
                    "zh-TW": "滿分！電車從西邊的堅尼地城一路慢慢駛到東邊的筲箕灣，沿途盡是歷史與生活風景。",
                    "zh-CN": "满分！电车从西边的坚尼地城一路慢慢驶到东边的筲箕湾，沿途尽是历史与生活风景。",
                    "en": "Spot on! The historic line connects Kennedy Town in the west to Shau Kei Wan in the east.",
                    "pt": "Exato! A linha liga Kennedy Town a Shau Kei Wan pela costa norte.",
                },
            },
        ],
    },
]


def build_offline_quiz(
    story: Dict[str, Any],
    num_questions: Optional[int] = None,
    age_band: Optional[str] = None,
) -> Dict[str, Any]:
    """Build a multilingual age-band-aware quiz + cultural explorer/scholar badge.

    - `3-6` (pre-school): 3 simple 3-option questions + Explorer badge.
    - `7-10` (primary): 4 deeper 4-option heritage questions + Scholar badge.
    """
    theme = str(story.get("theme") or "").strip()
    low = theme.lower()
    langs = list(story.get("target_languages") or ["zh-TW", "en"])
    band = _norm_band(age_band or story.get("age_band") or "3-6")
    default_n = 4 if band == "7-10" else 3
    count = max(1, min(5, int(num_questions if num_questions is not None else default_n)))

    bank = _CURATED_QUIZZES_7_10 if band == "7-10" else _CURATED_QUIZZES
    for entry in bank:
        if any(alias.lower() in low for alias in entry["aliases"]):
            return _format_quiz_entry(theme, entry, langs, count, band)

    # Dynamic fallback quiz for any unseen city/culture theme
    generic_questions = [
        {
            "id": "gen_q1",
            "question": {
                "zh-TW": f"這個故事裡，誰陪小包一起認識「{theme}」？",
                "zh-CN": f"这个故事里，谁陪小包一起认识“{theme}”？",
                "en": f"Who explored '{theme}' together with Ben in this story?",
                "pt": f"Quem explorou '{theme}' com o Ben nesta história?",
            },
            "options": [
                {"id": "a", "label": {"zh-TW": "包媽媽", "zh-CN": "包妈妈", "en": "Mommy Bao", "pt": "Mamã Bao"}},
                {"id": "b", "label": {"zh-TW": "外星小怪獸", "zh-CN": "外星小怪兽", "en": "A space monster", "pt": "Um monstro espacial"}},
                {"id": "c", "label": {"zh-TW": "機器人恐龍", "zh-CN": "机器人恐龙", "en": "A robot dinosaur", "pt": "Um dinossauro robô"}},
            ] + ([{"id": "d", "label": {"zh-TW": "會飛的沙發", "zh-CN": "会飞的沙发", "en": "A flying sofa", "pt": "Um sofá voador"}}] if band == "7-10" else []),
            "correct_option_id": "a",
            "explanation": {
                "zh-TW": "答對了！每一段文化小冒險，都有包媽媽溫暖陪伴小包。",
                "zh-CN": "答对了！每一段文化小冒险，都有包妈妈温暖陪伴小包。",
                "en": "That's right! Mommy Bao joins Ben on every Story Isle adventure.",
                "pt": "Certo! A Mamã Bao acompanha o Ben em todas as aventuras.",
            },
        },
        {
            "id": "gen_q2",
            "question": {
                "zh-TW": f"看完「{theme}」後，小包學到什麼好習慣？",
                "zh-CN": f"看完“{theme}”后，小包学到什么好习惯？",
                "en": f"What wonderful habit did Ben learn from '{theme}'?",
                "pt": f"Que bom hábito aprendeu o Ben com '{theme}'?",
            },
            "options": [
                {"id": "a", "label": {"zh-TW": "帶著好奇心與尊重欣賞文化", "zh-CN": "带着好奇心与尊重欣赏文化", "en": "Appreciate culture with curiosity and respect", "pt": "Respeitar a cultura com curiosidade"}},
                {"id": "b", "label": {"zh-TW": "隨手亂丟垃圾", "zh-CN": "随手乱丢垃圾", "en": "Drop litter everywhere", "pt": "Deitar lixo no chão"}},
                {"id": "c", "label": {"zh-TW": "對大家大聲生氣", "zh-CN": "对大家大声生气", "en": "Shout angrily at everyone", "pt": "Gritar com toda a gente"}},
            ] + ([{"id": "d", "label": {"zh-TW": "完全不觀察周圍環境", "zh-CN": "完全不观察周围环境", "en": "Ignore everything around him", "pt": "Ignorar tudo à volta"}}] if band == "7-10" else []),
            "correct_option_id": "a",
            "explanation": {
                "zh-TW": "好棒！好奇心和尊重能讓我們認識更多美麗的城市故事。",
                "zh-CN": "好棒！好奇心和尊重能让我们认识更多美丽的城市故事。",
                "en": "Well done! Curiosity and kindness open every cultural story.",
                "pt": "Muito bem! A curiosidade e o respeito abrem cada história.",
            },
        },
        {
            "id": "gen_q3",
            "question": {
                "zh-TW": "完成一個新故事後，童畫島會發生什麼魔法？",
                "zh-CN": "完成一个新故事后，童画岛会发生什么魔法？",
                "en": "What magical thing happens on Story Isle after finishing a story?",
                "pt": "O que acontece na ilha quando terminamos uma história?",
            },
            "options": [
                {"id": "a", "label": {"zh-TW": "長出一棵新的故事樹", "zh-CN": "长出一棵新的故事树", "en": "A new story tree grows", "pt": "Nasce uma nova árvore"}},
                {"id": "b", "label": {"zh-TW": "島嶼全部不見了", "zh-CN": "岛屿全部不见了", "en": "The island vanishes", "pt": "A ilha desaparece"}},
                {"id": "c", "label": {"zh-TW": "太陽睡著三天", "zh-CN": "太阳睡着三天", "en": "The sun sleeps for days", "pt": "O sol dorme três dias"}},
            ] + ([{"id": "d", "label": {"zh-TW": "海水變成汽水", "zh-CN": "海水变成汽水", "en": "The sea turns to soda", "pt": "O mar vira refrigerante"}}] if band == "7-10" else []),
            "correct_option_id": "a",
            "explanation": {
                "zh-TW": "答對了！每學會一個故事，你的童畫島森林就更茂密。",
                "zh-CN": "答对了！每学会一个故事，你的童画岛森林就更茂密。",
                "en": "Yes! Every learned story sprouts a brand-new tree in your forest!",
                "pt": "Sim! Cada história aprendida faz nascer uma nova árvore!",
            },
        },
        {
            "id": "gen_q4",
            "question": {
                "zh-TW": f"如果要把「{theme}」介紹給外地朋友，哪一種方法最棒？",
                "zh-CN": f"如果要把“{theme}”介绍给外地朋友，哪一种方法最棒？",
                "en": f"What is the best way to share '{theme}' with friends from afar?",
                "pt": f"Qual é a melhor forma de partilhar '{theme}' com amigos de longe?",
            },
            "options": [
                {"id": "a", "label": {"zh-TW": "分享查證過的歷史小知識與故事", "zh-CN": "分享查证过的历史小知识与故事", "en": "Share verified cultural facts and stories", "pt": "Partilhar factos e histórias verificadas"}},
                {"id": "b", "label": {"zh-TW": "隨意亂編假消息", "zh-CN": "随意乱编假消息", "en": "Make up random rumours", "pt": "Inventar boatos"}},
                {"id": "c", "label": {"zh-TW": "什麼都不告訴他們", "zh-CN": "什么都不告诉他们", "en": "Tell them nothing", "pt": "Não dizer nada"}},
                {"id": "d", "label": {"zh-TW": "忘記背後的人情味", "zh-CN": "忘记背后的人情味", "en": "Forget the people behind it", "pt": "Esquecer as pessoas"}},
            ],
            "correct_option_id": "a",
            "explanation": {
                "zh-TW": "答對了！真實的故事和背後的文化精神，最值得傳承與分享。",
                "zh-CN": "答对了！真实的故事和背后的文化精神，最值得传承与分享。",
                "en": "Well done! True heritage stories connect people across cultures.",
                "pt": "Muito bem! Histórias verdadeiras aproximam culturas diferentes.",
            },
        },
    ]
    return {
        "theme": theme,
        "age_band": band,
        "badge": {
            "id": "badge_story_scholar_7_10" if band == "7-10" else "badge_story_explorer",
            "title": _pick_langs(
                {
                    "zh-TW": "文化小博士",
                    "zh-CN": "文化小博士",
                    "en": "Culture Scholar",
                    "pt": "Estudioso Cultural",
                } if band == "7-10" else {
                    "zh-TW": "文化小探索家",
                    "zh-CN": "文化小探索家",
                    "en": "Culture Explorer",
                    "pt": "Explorador Cultural",
                },
                langs,
            ),
        },
        "questions": [
            {
                "id": q["id"],
                "question": _pick_langs(q["question"], langs),
                "options": [{"id": o["id"], "label": _pick_langs(o["label"], langs)} for o in q["options"]],
                "correct_option_id": q["correct_option_id"],
                "explanation": _pick_langs(q["explanation"], langs),
            }
            for q in generic_questions[:count]
        ],
    }


def validate_quiz(quiz: Dict[str, Any], langs: List[str]) -> Tuple[List[str], Dict[str, Any]]:
    errors: List[str] = []
    if not isinstance(quiz, dict):
        return ["quiz must be a JSON object."], {"quiz_questions": 0}
    questions = quiz.get("questions") or []
    if not isinstance(questions, list) or not questions:
        return ["quiz.questions must be a non-empty list."], {"quiz_questions": 0}

    for idx, q in enumerate(questions, start=1):
        opts = q.get("options") or []
        opt_ids = {o.get("id") for o in opts if isinstance(o, dict)}
        if len(opts) < 2:
            errors.append(f"Quiz Q{idx} must have at least 2 options.")
        if q.get("correct_option_id") not in opt_ids:
            errors.append(f"Quiz Q{idx} correct_option_id '{q.get('correct_option_id')}' not in options.")
        for lang in langs:
            if not str((q.get("question") or {}).get(lang) or "").strip():
                errors.append(f"Quiz Q{idx} missing question text for '{lang}'.")

    return errors, {"quiz_questions": len(questions), "has_badge": bool((quiz.get("badge") or {}).get("title"))}
