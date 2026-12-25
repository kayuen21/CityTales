"""Curated 7–10 age-band (小學低段) multilingual story texts & Cultural Fact Cards
for the 4 built-in CityTales books (長洲太平清醮, 大澳棚屋, 粵劇, 叮叮電車).

Reuses the exact 8 illustrated 0.65:1 comic pages per book (`*_seedream5`),
paired with richer primary-school prose, verified 「文化小百科 / Did You Know?」
notes, and source attributions across `zh-TW`, `zh-CN`, `en`, and `pt`.
"""

from __future__ import annotations

from typing import Any, Dict, List

AGE_7_10_BOOKS: Dict[str, List[Dict[str, Any]]] = {
    "cheungchau": [
        {
            "page_no": 1,
            "full_text": {
                "zh-TW": "清晨，小包跟著包媽媽搭渡輪抵達長洲碼頭。海風送來清脆的鼓點，整座小島正迎接每年農曆四月初八前後最盛大的「太平清醮」。這項傳統節慶已傳承超過一百年，展現了居民祈求平安的信念。",
                "zh-CN": "清晨，小包跟着包妈妈搭渡轮抵达长洲码头。海风送来清脆的鼓点，整座小岛正迎接每年农历四月初八前后最盛大的“太平清醮”。这项传统节庆已传承超过一百年，展现了居民祈求平安的信念。",
                "en": "Early in the morning, Ben and Mommy Bao stepped off the ferry at Cheung Chau Pier. Drumbeats rolled over the sea breeze as the island welcomed its century-old Jiao Festival, held around the 4th lunar month to pray for peace and safety.",
                "pt": "Logo pela manhã, o Ben e a Mamã Bao saíram do ferry em Cheung Chau. Os tambores ecoavam na brisa marinha celebrando a Festa dos Pães, uma tradição centenária realizada no 4.º mês lunar para pedir paz e proteção.",
            },
            "cultural_fact": {
                "text": {
                    "zh-TW": "長洲太平清醮源於清代居民為消災解難舉辦的醮會，2011 年正式列入國家級非物質文化遺產名錄。",
                    "zh-CN": "长洲太平清醮源于清代居民为消灾解难举办的醮会，2011 年正式列入国家级非物质文化遗产名录。",
                    "en": "Dating back to the Qing dynasty, the Cheung Chau Jiao Festival was inscribed on China's National Intangible Cultural Heritage list in 2011.",
                    "pt": "Nascida na dinastia Qing, esta festa foi inscrita na lista nacional de património cultural imaterial em 2011.",
                },
                "source": {"zh-TW": "香港非物質文化遺產辦事處", "zh-CN": "香港非物质文化遗产办事处", "en": "ICH Office, Hong Kong", "pt": "ICH Office, Hong Kong"},
            },
        },
        {
            "page_no": 2,
            "full_text": {
                "zh-TW": "走進北帝廟前廣場，三座高約十四米的大包山巍然矗立。師傅先以竹子紮成堅固圓錐棚架，再一排排掛滿蒸熟的白色平安包。遠遠望去，像三座守護小島的雲朵寶塔。",
                "zh-CN": "走进北帝庙前广场，三座高约十四米的大包山巍然矗立。师傅先以竹子扎成坚固圆锥棚架，再一排排挂满蒸熟的白色平安包。远远望去，像三座守护小岛的云朵宝塔。",
                "en": "Outside Pak Tai Temple, three bamboo bun towers rose nearly 14 metres high. Skilled craftsmen lashed flexible bamboo poles into sturdy cones and covered them with thousands of soft white buns like towering clouds.",
                "pt": "Em frente ao Templo Pak Tai erguiam-se três torres de bambu com cerca de 14 metros. Mestres artesãos ataram bambus em cones firmes cobertos por milhares de pães brancos como nuvens.",
            },
            "cultural_fact": {
                "text": {
                    "zh-TW": "每座傳統包山約需數千個平安包；現代「搶包山」比賽則改用特製塑膠仿真包，更衛生也更安全。",
                    "zh-CN": "每座传统包山约需数千个平安包；现代“抢包山”比赛则改用特制塑胶仿真包，更卫生也更安全。",
                    "en": "Each tower holds thousands of buns; today's midnight bun-scrambling competition uses durable plastic replicas for hygiene and safety.",
                    "pt": "Cada torre leva milhares de pães; hoje a competição usa pães réplica de plástico por segurança e higiene.",
                },
                "source": {"zh-TW": "香港旅遊發展局", "zh-CN": "香港旅游发展局", "en": "Hong Kong Tourism Board", "pt": "Turismo de Hong Kong"},
            },
        },
        {
            "page_no": 3,
            "full_text": {
                "zh-TW": "包媽媽指著木桌上的印章，向小包解釋平安包的由來。師傅把紅食用色素沾在刻有「平安」字樣的木印上，穩穩蓋在每個蓮蓉或豆沙包頂端，讓大家把健康與祝福一起吃進心裡。",
                "zh-CN": "包妈妈指着木桌上的印章，向小包解释平安包的由来。师傅把红食用色素沾在刻有“平安”字样的木印上，稳稳盖在每个莲蓉或豆沙包顶端，让大家把健康与祝福一起吃进心里。",
                "en": "Mommy Bao pointed to the carved wooden stamp on the table. Bakers press red food-safe ink spelling 'Ping On' (Peace) onto every lotus-seed or red-bean bun, turning a simple treat into a shared wish for good health.",
                "pt": "A Mamã Bao explicou o carimbo de madeira na mesa. Os padeiros imprimem 'Ping On' (Paz) em vermelho sobre cada pão de pasta de lótus ou feijão doce, transformando-o num desejo partilhado de saúde.",
            },
            "cultural_fact": {
                "text": {
                    "zh-TW": "太平清醮期間全島傳統上「齋戒」三天，當地小食店甚至會特別推出全素平安包與素食小吃。",
                    "zh-CN": "太平清醮期间全岛传统上“斋戒”三天，当地小吃店甚至会特别推出全素平安包与素食小吃。",
                    "en": "During the festival, islanders traditionally observe three days of vegetarian meals, and local bakeries craft vegetarian buns for everyone.",
                    "pt": "Durante a festa, os moradores praticam três dias de refeições vegetarianas, e as padarias fazem pães sem produtos animais.",
                },
                "source": {"zh-TW": "香港非物質文化遺產辦事處", "zh-CN": "香港非物质文化遗产办事处", "en": "ICH Office, Hong Kong", "pt": "ICH Office, Hong Kong"},
            },
        },
        {
            "page_no": 4,
            "full_text": {
                "zh-TW": "廣場兩側熱鬧非凡！左邊的製包體驗攤散發麵團清香，右邊的彩旗與「飄色會景巡遊」正準備登場。小包好奇地拉拉包媽媽：「我們先體驗蓋平安印，還是去看會『飄浮』的巡遊隊呢？」",
                "zh-CN": "广场两侧热闹非凡！左边的制包体验摊散发面团清香，右边的彩旗与“飘色会景巡游”正准备登场。小包好奇地拉拉包妈妈：“我们先体验盖平安印，还是去看会‘飘浮’的巡游队呢？”",
                "en": "Both sides of the square buzzed with life! On the left, a bun-stamping stall smelled sweet and warm. On the right, banners fluttered for the Piu Sik floating parade. Ben asked: which tradition should we explore first?",
                "pt": "Os dois lados da praça fervilhavam de alegria! À esquerda, a banca de carimbos; à direita, as bandeiras do desfile Piu Sik. O Ben perguntou qual tradição deviam descobrir primeiro.",
            },
            "cultural_fact": {
                "text": {
                    "zh-TW": "「飄色」巧妙結合戲曲造型與力學結構，讓扮成歷史或現代人物的小朋友彷彿凌空飄行。",
                    "zh-CN": "“飘色”巧妙结合戏曲造型与力学结构，让扮成历史或现代人物的小朋友仿佛凌空飘行。",
                    "en": "Piu Sik blends Cantonese storytelling with clever engineering so costumed children appear to glide gracefully above the crowd.",
                    "pt": "O Piu Sik junta teatro cantonês e engenharia engenhosa para fazer as crianças parecerem flutuar sobre a multidão.",
                },
                "source": {"zh-TW": "香港旅遊發展局", "zh-CN": "香港旅游发展局", "en": "Hong Kong Tourism Board", "pt": "Turismo de Hong Kong"},
            },
        },
        {
            "page_no": 5,
            "full_text": {
                "zh-TW": "小包深吸一口氣，雙手扶穩木印，「咚！」在熱騰騰的包子上蓋出端正又清晰的紅色「平安」。攤主笑著稱讚他的專注，這份小小的工藝正承載著鄰里互相祝福的心意。",
                "zh-CN": "小包深吸一口气，双手扶稳木印，“咚！”在热腾腾的包子上盖出端正又清晰的红色“平安”。摊主笑着称赞他的专注，这份小小的工艺正承载着邻里互相祝福的心意。",
                "en": "Ben took a steady breath and pressed the wooden stamp cleanly onto a warm bun. A crisp red 'Peace' mark appeared! The baker praised his care—every small gesture of craftsmanship keeps the island's goodwill alive.",
                "pt": "O Ben respirou fundo e pressionou o carimbo com firmeza. Apareceu um nítido sinal vermelho de 'Paz'! O padeiro elogiou o cuidado que mantém viva a boa vontade da ilha.",
            },
            "cultural_fact": {
                "text": {
                    "zh-TW": "長洲老字號餅店每天在節慶期間製作數以萬計的平安包，最受歡迎的口味是蓮蓉、豆沙和麻蓉。",
                    "zh-CN": "长洲老字号饼店每天在节庆期间制作数以万计的平安包，最受欢迎的口味是莲蓉、豆沙和麻蓉。",
                    "en": "Historic Cheung Chau bakeries bake tens of thousands of buns each festival, filled with lotus seed, red bean, or black sesame paste.",
                    "pt": "Padarias históricas preparam dezenas de milhares de pães com pasta de lótus, feijão vermelho ou sésamo preto.",
                },
                "source": {"zh-TW": "長洲節慶資料館", "zh-CN": "长洲节庆资料馆", "en": "Cheung Chau Festival Records", "pt": "Registos da Festa de Cheung Chau"},
            },
        },
        {
            "page_no": 6,
            "full_text": {
                "zh-TW": "小包和包媽媽站在安全護欄後欣賞「飄色」和醒獅隊。彩衣小朋友站在隱藏的鋼鐵支架上揮手微笑，鼓聲與歡呼聲在窄窄老街迴盪，讓整個社區凝聚成一片歡樂海洋。",
                "zh-CN": "小包和包妈妈站在安全护栏后欣赏“飘色”和醒狮队。彩衣小朋友站在隐藏的钢铁支架上挥手微笑，鼓声与欢呼声在窄窄老街回荡，让整个社区凝聚成一片欢乐海洋。",
                "en": "Behind the safe barrier, Ben and Mommy Bao watched Piu Sik performers and vibrant lions pass by. Hidden steel frames inside wide sleeves made young performers appear to float while drums echoed down the narrow lanes.",
                "pt": "Atrás da barreira segura, o Ben e a Mamã Bao viram o desfile e os leões coloridos. Armações metálicas escondidas nas mangas faziam as crianças parecerem flutuar ao som dos tambores.",
            },
            "cultural_fact": {
                "text": {
                    "zh-TW": "飄色巡遊中會看到「色芯」小朋友站在高處扮演古裝角色，每年更常結合時事創意造型吸引遊客。",
                    "zh-CN": "飘色巡游中会看到“色芯”小朋友站在高处扮演古装角色，每年更常结合时事创意造型吸引游客。",
                    "en": "The costumed child perched atop each float is called a 'sik sum'—designs often blend classic legends with witty modern themes.",
                    "pt": "As crianças vestidas a rigor no topo do desfile chamam-se 'sik sum' e combinam lendas antigas com temas modernos.",
                },
                "source": {"zh-TW": "香港非物質文化遺產辦事處", "zh-CN": "香港非物质文化遗产办事处", "en": "ICH Office, Hong Kong", "pt": "ICH Office, Hong Kong"},
            },
        },
        {
            "page_no": 7,
            "full_text": {
                "zh-TW": "黃昏時分，金橘色夕陽映照海灣。小包與包媽媽坐在海濱長椅上，細細品嚐溫熱的平安包。他明白了：節慶真正的價值，不只是熱鬧的風景，而是人們彼此祝福、代代傳承的團結力量。",
                "zh-CN": "黄昏时分，金橘色夕阳映照海湾。小包与包妈妈坐在海滨长椅上，细细品尝温热的平安包。他明白了：节庆真正的价值，不只是热闹的风景，而是人们彼此祝福、代代传承的团结力量。",
                "en": "As golden-orange sunset settled over the harbour, Ben and Mommy Bao shared warm Ping On buns on a seaside bench. Ben realized the festival's real magic isn't just the spectacle—it's gratitude and community spirit passed down through generations.",
                "pt": "Ao pôr do sol dourado, o Ben e a Mamã Bao partilharam pães quentes junto ao mar. Ele percebeu que a verdadeira magia da festa é a gratidão e a união passadas de geração em geração.",
            },
            "cultural_fact": {
                "text": {
                    "zh-TW": "平安包派發活動讓不同背景的旅客與島民共享祝福，展現香港多元包容的社區人情味。",
                    "zh-CN": "平安包派发活动让不同背景的旅客与岛民共享祝福，展现香港多元包容的社区人情味。",
                    "en": "Sharing Peace buns brings islanders and visitors together, highlighting Hong Kong's warm, inclusive community traditions.",
                    "pt": "Partilhar Pães da Paz aproxima moradores e visitantes, mostrando a hospitalidade de Hong Kong.",
                },
                "source": {"zh-TW": "香港旅遊發展局", "zh-CN": "香港旅游发展局", "en": "Hong Kong Tourism Board", "pt": "Turismo de Hong Kong"},
            },
        },
        {
            "page_no": 8,
            "full_text": {
                "zh-TW": "夜幕降臨，燈火溫柔亮起。帶著今天的筆記與回憶，小包把長洲太平清醮的故事種進童畫島。懂得珍惜傳統文化，我們就能把這份溫暖繼續傳給未來！",
                "zh-CN": "夜幕降临，灯火温柔亮起。带着今天的笔记与回忆，小包把长洲太平清醮的故事种进童画岛。懂得珍惜传统文化，我们就能把这份温暖继续传给未来！",
                "en": "Under the starry evening lanterns, Ben carried his festival sketches home and planted a new story tree on Story Isle. By remembering living heritage, we keep its warmth growing for future generations.",
                "pt": "Sob as lanternas da noite estrelada, o Ben levou os seus desenhos e plantou uma nova árvore na ilha. Recordar as tradições ajuda a mantê-las vivas para o futuro.",
            },
            "cultural_fact": {
                "text": {
                    "zh-TW": "現在就挑戰「7–10 歲文化小測驗」，答對 4 題即可解鎖「非遺包山小博士」榮譽徽章！",
                    "zh-CN": "现在就挑战“7–10 岁文化小测验”，答对 4 题即可解锁“非遗包山小博士”荣誉徽章！",
                    "en": "Take the 4-question Heritage Scholar quiz next to unlock your 'Bun Heritage Scholar' badge!",
                    "pt": "Faz o quiz de 4 perguntas a seguir para desbloqueares a medalha 'Estudioso dos Pães'!",
                },
                "source": {"zh-TW": "童畫島學習檔案", "zh-CN": "童画岛学习档案", "en": "Story Isle Learning Guide", "pt": "Guia da Ilha das Histórias"},
            },
        },
    ],
    "taio": [
        {
            "page_no": 1,
            "full_text": {
                "zh-TW": "早晨的陽光灑在大澳河涌上，一排排木造棚屋高高架在水面。這座位於大嶼山西南端的水鄉，因水道縱橫、漁船穿梭，被譽為「香港威尼斯」。",
                "zh-CN": "早晨的阳光洒在大澳河涌上，一排排木造棚屋高高架在水面。这座位于大屿山西南端的水乡，因水道纵横、渔船穿梭，被誉为“香港威尼斯”。",
                "en": "Morning sunlight sparkled across Tai O Creek as rows of timber stilt houses stood above the water. Nestled on western Lantau Island, this historic fishing village is affectionately nicknamed the 'Venice of Hong Kong'.",
                "pt": "O sol matinal brilhava no canal de Tai O sobre as casas de madeira em estacas. Situada a oeste da Ilha de Lantau, esta aldeia piscatória é chamada a 'Veneza de Hong Kong'.",
            },
            "cultural_fact": {
                "text": {
                    "zh-TW": "大澳是大嶼山最古老的漁村之一，由昔日蜑家水上居民沿河岸逐步發展而成。",
                    "zh-CN": "大澳是大屿山最古老的渔村之一，由昔日蜑家水上居民沿河岸逐步发展而成。",
                    "en": "Tai O is one of Hong Kong's oldest fishing villages, shaped over centuries by Tanka boat-dwelling families.",
                    "pt": "Tai O é uma das mais antigas aldeias piscatórias de Hong Kong, fundada por famílias marítimas Tanka.",
                },
                "source": {"zh-TW": "香港旅遊發展局", "zh-CN": "香港旅游发展局", "en": "Hong Kong Tourism Board", "pt": "Turismo de Hong Kong"},
            },
        },
        {
            "page_no": 2,
            "full_text": {
                "zh-TW": "包媽媽解釋，棚屋下方插在河床裡的支柱大多採用堅韌耐鹹水的「坤甸木」。這樣即使每天漲潮退潮，屋內依然乾爽安全，漁船也能直接停泊在門前通道旁。",
                "zh-CN": "包妈妈解释，棚屋下方插在河床里的支柱大多采用坚韧耐咸水的“坤甸木”。这样即使每天涨潮退潮，屋内依然干爽安全，渔船也能直接停泊在门前通道旁。",
                "en": "Mommy Bao explained that the stilts are traditionally made of durable saltwater-resistant hardwood. They keep living spaces dry through rising tides while wooden bridges connect neighbours and moor fishing boats right outside.",
                "pt": "A Mamã Bao explicou que as estacas usam madeira dura resistente à água salgada. Mantêm as casas secas durante a maré cheia e ligam os vizinhos por passadiços.",
            },
            "cultural_fact": {
                "text": {
                    "zh-TW": "大澳棚屋常被視為香港獨特的水上建築遺產，充分體現先民順應潮汐的永續智慧。",
                    "zh-CN": "大澳棚屋常被视为香港独特的水上建筑遗产，充分体现先民顺应潮汐的永续智慧。",
                    "en": "Elevated stilt architecture reflects practical coastal adaptation to daily tides and seasonal winds.",
                    "pt": "A arquitetura sobre estacas demonstra uma sábia adaptação às marés e ventos costeiros.",
                },
                "source": {"zh-TW": "香港古物古蹟辦事處", "zh-CN": "香港古物古迹办事处", "en": "Antiquities & Monuments Office", "pt": "AMO Hong Kong"},
            },
        },
        {
            "page_no": 3,
            "full_text": {
                "zh-TW": "陽光曬暖了竹籃與海味架，空氣裡飄著海風與鹹鮮氣息。大澳居民世代依靠海邊日照與季風曬製鹹魚與蝦醬，同時懂得保護紅樹林濕地，與海岸生態和諧共處。",
                "zh-CN": "阳光晒暖了竹篮与海味架，空气里飘着海风与咸鲜气息。大澳居民世代依靠海边日照与季风晒制咸鱼与虾酱，同时懂得保护红树林湿地，与海岸生态和谐共处。",
                "en": "Sunlight warmed woven baskets along the path. For generations, Tai O families have relied on coastal sun and breeze to dry salted fish and ferment shrimp paste, while protecting nearby mangrove wetlands.",
                "pt": "O sol aquecia os cestos de bambu. Há gerações as famílias secam peixe salgado e pasta de camarão com o sol e a brisa, protegendo também os manguezais.",
            },
            "cultural_fact": {
                "text": {
                    "zh-TW": "紅樹林能穩固泥灘、過濾海水，並為彈塗魚與招潮蟹提供重要的棲息家園。",
                    "zh-CN": "红树林能稳固泥滩、过滤海水，并为弹涂鱼与招潮蟹提供重要的栖息家园。",
                    "en": "Mangroves stabilize shorelines, filter water, and shelter mudskippers, fiddler crabs, and coastal birds.",
                    "pt": "Os manguezais protegem a costa, filtram a água e abrigam caranguejos e aves marinhas.",
                },
                "source": {"zh-TW": "香港漁農自然護理署", "zh-CN": "香港渔农自然护理署", "en": "AFCD Hong Kong", "pt": "AFCD Hong Kong"},
            },
        },
        {
            "page_no": 4,
            "full_text": {
                "zh-TW": "午後光線柔和，河口水面閃閃發亮。包媽媽讓小包決定下一站：要搭傳統小艇出海尋找中華白海豚的蹤影，還是留在木橋邊用顏料記錄棚屋的倒影呢？",
                "zh-CN": "午后光线柔和，河口水面闪闪发亮。包妈妈让小包决定下一站：要搭传统小艇出海寻找中华白海豚的踪影，还是留在木桥边用颜料记录棚屋的倒影呢？",
                "en": "In gentle afternoon light, the estuary shimmered. Mommy Bao asked Ben: should they ride a small wooden boat toward the bay to spot Chinese white dolphins, or stay to paint the stilt-house reflections?",
                "pt": "À luz suave da tarde, a Mamã Bao deixou o Ben escolher: ir de barco à baía procurar golfinhos-brancos-chineses ou pintar o reflexo das casas de palafita.",
            },
            "cultural_fact": {
                "text": {
                    "zh-TW": "大澳河口屬於珠江口鹹淡水交匯區，孕育了香港獨特的河口生態與漁業文化。",
                    "zh-CN": "大澳河口属于珠江口咸淡水交汇区，孕育了香港独特的河口生态与渔业文化。",
                    "en": "Tai O sits where fresh river water meets the Pearl River Estuary, supporting rich biodiversity and fishing traditions.",
                    "pt": "O estuário de Tai O junta água doce e salgada, criando grande biodiversidade costeira.",
                },
                "source": {"zh-TW": "香港漁農自然護理署", "zh-CN": "香港渔农自然护理署", "en": "AFCD Hong Kong", "pt": "AFCD Hong Kong"},
            },
        },
        {
            "page_no": 5,
            "full_text": {
                "zh-TW": "小船緩緩駛向開闊海面。遠處忽然躍出一道淡粉紅的弧線！包媽媽輕聲告訴小包，那是珍貴的中華白海豚。牠們需要安靜清潔的海域，所以賞豚時一定要保持安全距離。",
                "zh-CN": "小船缓缓驶向开阔海面。远处忽然跃出一道淡粉红的弧线！包妈妈轻声告诉小包，那是珍贵的中华白海豚。它们需要安静清洁的海域，所以赏豚时一定要保持安全距离。",
                "en": "As the boat glided into open bay water, a pale pink arc breached ahead! Mommy Bao whispered that it was a Chinese white dolphin. Responsible dolphin-watching keeps engines slow and distance respectful.",
                "pt": "No mar calmo, um arco cor-de-rosa saltou à distância! Era um golfinho-branco-chinês. Observar com respeito exige manter velocidade lenta e boa distância.",
            },
            "cultural_fact": {
                "text": {
                    "zh-TW": "中華白海豚剛出生時呈深灰色，長大後血管靠近皮膚表層，所以常呈現可愛的粉紅色。",
                    "zh-CN": "中华白海豚刚出生时呈深灰色，长大后血管靠近皮肤表层，所以常呈现可爱的粉红色。",
                    "en": "Chinese white dolphins are born dark grey and develop their signature rosy-pink colour as blood vessels show through pale skin in adulthood.",
                    "pt": "Estes golfinhos nascem cinzentos e ganham o tom rosado em adultos devido à circulação sob a pele clara.",
                },
                "source": {"zh-TW": "香港漁農自然護理署", "zh-CN": "香港渔农自然护理署", "en": "AFCD Hong Kong", "pt": "AFCD Hong Kong"},
            },
        },
        {
            "page_no": 6,
            "full_text": {
                "zh-TW": "小包拿起畫筆，仔細觀察棚屋的木柱角度、鐵皮屋頂與水面倒影，調出橘紅與青藍色彩。畫畫原來不只是塗顏色，更是一種細心紀錄社區歷史的方式！",
                "zh-CN": "小包拿起画笔，仔细观察棚屋的木柱角度、铁皮屋顶与水面倒影，调出橘红与青蓝色彩。画画原来不只是涂颜色，更是一种细心纪录社区历史的方式！",
                "en": "Ben painted carefully, studying how timber stilts, tin roofs, and shimmering reflections lined up. Mixing warm orange and teal hues, he discovered art can preserve a village's living history.",
                "pt": "O Ben pintou observando com atenção as estacas, os telhados e os reflexos na água, descobrindo que a arte também guarda a história viva da aldeia.",
            },
            "cultural_fact": {
                "text": {
                    "zh-TW": "不少大澳居民仍保留手工編織、修補漁網與木工技能，並透過導賞活動讓年輕一代認識水鄉。",
                    "zh-CN": "不少大澳居民仍保留手工编织、修补渔网与木工技能，并通过导赏活动让年轻一代认识水乡。",
                    "en": "Local elders keep net-mending and carpentry skills alive, sharing Tai O's story with visiting students.",
                    "pt": "Muitos idosos locais preservam a reparação de redes e carpintaria, partilhando saberes com os jovens.",
                },
                "source": {"zh-TW": "大澳文化工作室", "zh-CN": "大澳文化工作室", "en": "Tai O Cultural Notes", "pt": "Notas Culturais de Tai O"},
            },
        },
        {
            "page_no": 7,
            "full_text": {
                "zh-TW": "入夜後，靛藍星空下亮起一盞盞暖黃燈籠，窗光映在平靜河涌上。小包懂了：大澳最動人的風景，是人與大海互相尊重、鄰里守望相助的深厚情誼。",
                "zh-CN": "入夜后，靛蓝星空下亮起一盏盏暖黄灯笼，窗光映在平静河涌上。小包懂了：大澳最动人的风景，是人与大海互相尊重、邻里守望相助的深厚情谊。",
                "en": "Under indigo skies, warm yellow lanterns reflected softly across the creek. Ben realized Tai O's truest beauty lies in harmony between people and nature—and neighbours looking out for one another.",
                "pt": "Sob o céu índigo, as lanternas quentes refletiam-se no canal. O Ben percebeu que a beleza de Tai O está na harmonia com o mar e na entreajuda entre vizinhos.",
            },
            "cultural_fact": {
                "text": {
                    "zh-TW": "大澳近年亦舉辦節慶花燈與端午龍舟遊涌等社區活動，凝聚海內外大澳人的歸屬感。",
                    "zh-CN": "大澳近年亦举办节庆花灯与端午龙舟游涌等社区活动，凝聚海内外大澳人的归属感。",
                    "en": "Tai O also hosts the Dragon Boat Water Parade—a UNESCO-recognized local ritual—and warm community lantern walks.",
                    "pt": "Tai O celebra também o Desfile de Barcos-Dragão na água e passeios comunitários com lanternas.",
                },
                "source": {"zh-TW": "香港非物質文化遺產辦事處", "zh-CN": "香港非物质文化遗产办事处", "en": "ICH Office, Hong Kong", "pt": "ICH Office, Hong Kong"},
            },
        },
        {
            "page_no": 8,
            "full_text": {
                "zh-TW": "星光閃爍，小包牽著包媽媽走過木棧道回家，把水鄉智慧種成童畫島上茂盛的細葉榕。守護海洋與文化，就是守護我們共同的家園。",
                "zh-CN": "星光闪烁，小包牵着包妈妈走过木栈道回家，把水乡智慧种成童画岛上茂盛的细叶榕。守护海洋与文化，就是守护我们共同的家园。",
                "en": "Walking hand-in-hand beneath starry lanterns, Ben planted Tai O's story as a lush banyan tree on Story Isle. Protecting both ocean habitats and heritage helps communities thrive.",
                "pt": "De mãos dadas sob as estrelas, o Ben plantou a história de Tai O como uma figueira frondosa na ilha. Cuidar do mar e do património protege o lar de todos.",
            },
            "cultural_fact": {
                "text": {
                    "zh-TW": "準備好挑戰「7–10 歲水鄉文化小測驗」嗎？答對 4 題就能贏得「水鄉文化小博士」徽章！",
                    "zh-CN": "准备好挑战“7–10 岁水乡文化小测验”吗？答对 4 题就能赢得“水乡文化小博士”徽章！",
                    "en": "Ready for the 4-question Tai O Heritage Scholar quiz? Answer all 4 to earn your badge!",
                    "pt": "Pronto para o quiz de 4 perguntas? Acerta todas para ganhares a medalha 'Estudioso de Tai O'!",
                },
                "source": {"zh-TW": "童畫島學習檔案", "zh-CN": "童画岛学习档案", "en": "Story Isle Learning Guide", "pt": "Guia da Ilha das Histórias"},
            },
        },
    ],
    "opera": [
        {
            "page_no": 1,
            "full_text": {
                "zh-TW": "「鏘！」鑼鼓敲響，彩色竹戲棚亮起暖紅燈光。包媽媽帶小包認識這項紮根廣東、香港與澳門的經典表演藝術——粵劇，它因歷史悠久又充滿情感，被美譽為「南國紅豆」。",
                "zh-CN": "“锵！”锣鼓敲响，彩色竹戏棚亮起暖红灯光。包妈妈带小包认识这项扎根广东、香港与澳门的经典表演艺术——粤剧，它因历史悠久又充满情感，被美誉为“南国红豆”。",
                "en": "Clang! Gongs echoed beneath the glowing red lanterns of a bamboo theatre. Mommy Bao introduced Ben to Cantonese opera—poetically nicknamed the 'Red Bean of the South'—cherished across Guangdong, Hong Kong, and Macau.",
                "pt": "Os gongos ecoaram sob as lanternas do teatro de bambu. A Mamã Bao apresentou ao Ben a ópera cantonesa, conhecida poeticamente como o 'Feijão Vermelho do Sul'.",
            },
            "cultural_fact": {
                "text": {
                    "zh-TW": "2009 年，粵港澳三地聯合申報成功，讓粵劇列入聯合國教科文組織《人類非物質文化遺產代表作名錄》。",
                    "zh-CN": "2009 年，粤港澳三地联合申报成功，让粤剧列入联合国教科文组织《人类非物质文化遗产代表作名录》。",
                    "en": "In 2009, Guangdong, Hong Kong, and Macau jointly secured UNESCO Intangible Cultural Heritage status for Cantonese opera.",
                    "pt": "Em 2009, Guangdong, Hong Kong e Macau uniram-se para inscrever a ópera cantonesa na lista da UNESCO.",
                },
                "source": {"zh-TW": "聯合國教科文組織 / 非遺辦", "zh-CN": "联合国教科文组织 / 非遗办", "en": "UNESCO / HK ICH Office", "pt": "UNESCO / HK ICH Office"},
            },
        },
        {
            "page_no": 2,
            "full_text": {
                "zh-TW": "舞台上，花旦輕抖長長的白水袖，像雲浪一樣翻飛。包媽媽介紹粵劇講究「唱、做、念、打」四功，一個眼神加上水袖動作，就能在沒有真實道具下演出風雨與心情。",
                "zh-CN": "舞台上，花旦轻抖长长的白水袖，像云浪一样翻飞。包妈妈介绍粤剧讲究“唱、做、念、打”四功，一个眼神加上水袖动作，就能在没有真实道具下演出风雨与心情。",
                "en": "On stage, silk 'water sleeves' swept like ocean clouds. Mommy Bao explained the Four Skills—singing, acting, reciting, and acrobatics—where expressive eyes and sleeves conjure storms, joy, or sorrow without real props.",
                "pt": "No palco, as 'mangas de água' voavam como ondas. A Mamã Bao explicou as Quatro Artes: cantar, representar, recitar e acrobacia para mostrar emoções sem cenários complexos.",
            },
            "cultural_fact": {
                "text": {
                    "zh-TW": "粵劇「一桌兩椅」就能幻化出宮殿、山嶺與書房，觀眾靠演員的身段與想像力就能走進劇情。",
                    "zh-CN": "粤剧“一桌两椅”就能幻化出宫殿、山岭与书房，观众靠演员的身段与想象力就能走进剧情。",
                    "en": "With just 'one table and two chairs', performers transform an empty stage into palaces, mountains, or sailing boats.",
                    "pt": "Com apenas 'uma mesa e duas cadeiras', os atores transformam o palco em palácios, montanhas ou barcos.",
                },
                "source": {"zh-TW": "西九文化區戲曲中心", "zh-CN": "西九文化区戏曲中心", "en": "Xiqu Centre, West Kowloon", "pt": "Xiqu Centre, West Kowloon"},
            },
        },
        {
            "page_no": 3,
            "full_text": {
                "zh-TW": "後台展示桌上排滿華麗的鳳冠與精緻臉譜。紅色代表忠勇熱誠，金黃色象徵尊貴或神仙，白與青色則各有不同性格。看懂顏色密碼，就能立刻認識台上每個角色！",
                "zh-CN": "后台展示桌上排满华丽的凤冠与精致脸谱。红色代表忠勇热诚，金黄色象征尊贵或神仙，白与青色则各有不同性格。看懂颜色密码，就能立刻认识台上每个角色！",
                "en": "Phoenix crowns and painted face masks sparkled backstage. Red signals courage and loyalty, gold represents nobility or deities, and every line acts as a visual code helping audiences read each character instantly.",
                "pt": "Coroas de fénix e máscaras pintadas brilhavam nos bastidores. O vermelho simboliza coragem e lealdade, e o dourado representa nobreza ou divindades.",
            },
            "cultural_fact": {
                "text": {
                    "zh-TW": "傳統粵劇戲服常採用珠片、金線與手工刺繡，一件華麗的「大靠」往往耗費工匠數月心血。",
                    "zh-CN": "传统粤剧戏服常采用珠片、金线与手工刺绣，一件华丽的“大靠”往往耗费工匠数月心血。",
                    "en": "Ornate opera armour and silk robes are hand-embroidered with sequins and metallic threads, taking artisans months to complete.",
                    "pt": "Os trajes bordados à mão com lantejoulas e fios dourados podem levar meses a concluir.",
                },
                "source": {"zh-TW": "香港文化博物館", "zh-CN": "香港文化博物馆", "en": "Hong Kong Heritage Museum", "pt": "Museu do Património de HK"},
            },
        },
        {
            "page_no": 4,
            "full_text": {
                "zh-TW": "戲棚旁設有文化體驗區。包媽媽問小包：「我們要先練習優雅的水袖身段，還是先認識臉譜的顏色密碼與性格象徵呢？」",
                "zh-CN": "戏棚旁设有文化体验区。包妈妈问小包：“我们要先练习优雅的水袖身段，还是先认识脸谱的颜色密码与性格象征呢？”",
                "en": "Beside the theatre stood a hands-on cultural corner. Mommy Bao asked: would Ben like to try sweeping water sleeves first, or explore the hidden colour language of opera face paint?",
                "pt": "Ao lado do teatro havia uma oficina cultural. O Ben preferia experimentar as mangas de água ou aprender os significados das cores faciais?",
            },
            "cultural_fact": {
                "text": {
                    "zh-TW": "傳統「神功戲」常在社區節慶時搭建臨時竹棚演出，不需要一顆鐵釘，只用竹竿與膠帶綁紮而成。",
                    "zh-CN": "传统“神功戏”常在社区节庆时搭建临时竹棚演出，不需要一颗铁钉，只用竹竿与胶带绑扎而成。",
                    "en": "Traditional bamboo festival theatres are assembled rapidly using lashed bamboo poles without permanent concrete foundations.",
                    "pt": "Os teatros festivos de bambu são montados rapidamente com varas atadas, sem cimento nem fundações permanentes.",
                },
                "source": {"zh-TW": "香港非物質文化遺產辦事處", "zh-CN": "香港非物质文化遗产办事处", "en": "ICH Office, Hong Kong", "pt": "ICH Office, Hong Kong"},
            },
        },
        {
            "page_no": 5,
            "full_text": {
                "zh-TW": "小包手腕輕轉一抖，長長水袖在空中畫出一道優雅弧線！包媽媽笑著說，專業演員每天都要反覆練習基本功，才能讓動作看起來像蝴蝶一樣輕盈自然。",
                "zh-CN": "小包手腕轻转一抖，长长水袖在空中画出一道优雅弧线！包妈妈笑着说，专业演员每天都要反复练习基本功，才能让动作看起来像蝴蝶一样轻盈自然。",
                "en": "With a gentle flick of his wrist, Ben sent the silk sleeves curving like butterfly wings. Mommy Bao smiled: real performers practice daily for years so difficult motions look effortless.",
                "pt": "Com um giro suave do pulso, o Ben fez as mangas desenharem curvas no ar. A Mamã Bao explicou que os artistas treinam todos os dias para parecerem leves.",
            },
            "cultural_fact": {
                "text": {
                    "zh-TW": "粵劇樂隊分「文場」（弦樂管樂如二胡、高胡）與「武場」（鑼鼓鈸），緊密配合唱腔與動作節奏。",
                    "zh-CN": "粤剧乐队分“文场”（弦乐管乐如二胡、高胡）与“武场”（锣鼓钹），紧密配合唱腔与动作节奏。",
                    "en": "The orchestra splits into melodic strings/winds (wenchang) and dramatic percussion gongs/drums (wuchang) guiding every step.",
                    "pt": "A orquestra divide-se em cordas/sopros melódicos e percussão dramática que acompanha cada gesto.",
                },
                "source": {"zh-TW": "香港文化博物館", "zh-CN": "香港文化博物馆", "en": "Hong Kong Heritage Museum", "pt": "Museu do Património de HK"},
            },
        },
        {
            "page_no": 6,
            "full_text": {
                "zh-TW": "包媽媽在小包臉頰貼上一顆紅星，講解紅色象徵勇氣與真誠。照著鏡子，小包發現傳統戲曲的化妝並不是「戴面具」，而是幫演員把內心故事傳遞給最後一排觀眾。",
                "zh-CN": "包妈妈在小包脸颊贴上一颗红星，讲解红色象征勇气与真诚。照着镜子，小包发现传统戏曲的化妆并不是“戴面具”，而是帮演员把内心故事传递给最后一排观众。",
                "en": "Mommy Bao placed a tiny red star on Ben's cheek to symbolize bravery and sincerity. Looking in the mirror, Ben realized stage makeup helps carry a hero's feelings all the way to the back row.",
                "pt": "A Mamã Bao colocou uma pequena estrela vermelha na face do Ben, símbolo de coragem. Ele percebeu que a maquilhagem ajuda a mostrar emoções até à última fila.",
            },
            "cultural_fact": {
                "text": {
                    "zh-TW": "傳統演員通常自己親手勾畫臉譜與上妝，開演前這個安靜的儀式也是走入角色的重要時刻。",
                    "zh-CN": "传统演员通常自己亲手勾画脸谱与上妆，开演前这个安静的仪式也是走入角色的重要时刻。",
                    "en": "Many opera performers paint their own faces before shows—a quiet ritual that helps them step into character.",
                    "pt": "Muitos atores pintam o próprio rosto antes do espetáculo, num ritual que os prepara para a personagem.",
                },
                "source": {"zh-TW": "西九文化區戲曲中心", "zh-CN": "西九文化区戏曲中心", "en": "Xiqu Centre, West Kowloon", "pt": "Xiqu Centre, West Kowloon"},
            },
        },
        {
            "page_no": 7,
            "full_text": {
                "zh-TW": "演出尾聲掌聲如潮。小包看見白髮長輩和小朋友一起笑著拍手。原來粵劇像一條溫暖的絲帶，用熟悉的粵語音律把不同世代的回憶緊緊相連。",
                "zh-CN": "演出尾声掌声如潮。小包看见白发长辈和小朋友一起笑着拍手。原来粤剧像一条温暖的丝带，用熟悉的粤语音律把不同世代的回忆紧紧相连。",
                "en": "Thunderous applause filled the theatre. Watching grandparents and children cheer together, Ben saw how Cantonese opera acts as a bright ribbon linking generations through shared language and music.",
                "pt": "Os aplausos encheram o teatro. Vendo avós e crianças sorrirem juntos, o Ben percebeu como a ópera cantonesa une gerações pela língua e pela música.",
            },
            "cultural_fact": {
                "text": {
                    "zh-TW": "香港近年積極推動校園粵劇教育與青年劇團，讓古老的唱腔在新世代舞台上繼續發光。",
                    "zh-CN": "香港近年积极推动校园粤剧教育与青年剧团，让古老的唱腔在新世代舞台上继续发光。",
                    "en": "School workshops and youth troupes across Hong Kong keep Cantonese opera vibrant for young audiences today.",
                    "pt": "Oficinas escolares e companhias juvenis mantêm a ópera cantonesa viva para os jovens de hoje.",
                },
                "source": {"zh-TW": "香港藝術發展局", "zh-CN": "香港艺术发展局", "en": "HK Arts Development Council", "pt": "HK Arts Development Council"},
            },
        },
        {
            "page_no": 8,
            "full_text": {
                "zh-TW": "夕陽化作滿天星斗，小包拿著親手畫的戲台回家，童畫島上綻放出一棵優雅的紫藍色藍花楹。傳統藝術只要有人欣賞與傳承，就永遠不會褪色。",
                "zh-CN": "夕阳化作满天星斗，小包拿着亲手画的戏台回家，童画岛上绽放出一棵优雅的紫蓝色蓝花楹。传统艺术只要有人欣赏与传承，就永远不会褪色。",
                "en": "As dusk melted into starlight, Ben brought his opera drawing home and a violet jacaranda tree blossomed on Story Isle. Living art stays bright whenever new generations learn and care.",
                "pt": "Sob as estrelas, o Ben levou o seu desenho e uma árvore jacarandá floresceu na ilha. A arte tradicional permanece viva enquanto for apreciada.",
            },
            "cultural_fact": {
                "text": {
                    "zh-TW": "準備好挑戰「7–10 歲粵劇小測驗」嗎？答對 4 題就能獲得「粵劇傳承小博士」徽章！",
                    "zh-CN": "准备好挑战“7–10 岁粤剧小测验”吗？答对 4 题就能获得“粤剧传承小博士”徽章！",
                    "en": "Try the 4-question Cantonese Opera Scholar quiz next to unlock your badge!",
                    "pt": "Experimenta o quiz de 4 perguntas para ganhares a medalha 'Estudioso da Ópera'!",
                },
                "source": {"zh-TW": "童畫島學習檔案", "zh-CN": "童画岛学习档案", "en": "Story Isle Learning Guide", "pt": "Guia da Ilha das Histórias"},
            },
        },
    ],
    "tram": [
        {
            "page_no": 1,
            "full_text": {
                "zh-TW": "「叮叮！叮叮！」一輛墨綠色雙層電車沿著鋼軌緩緩靠站。香港電車自 1904 年通車以來已超過一百二十年，清脆的雙響車鈴成為香港島北岸最熟悉的城市聲音。",
                "zh-CN": "“叮叮！叮叮！”一辆墨绿色双层电车沿着钢轨缓缓靠站。香港电车自 1904 年通车以来已超过一百二十年，清脆的双响车铃成为香港岛北岸最熟悉的城市声音。",
                "en": "'Ding ding!' A classic green double-decker tram rolled smoothly to the stop. Running since 1904, Hong Kong Tramways has rung its unmistakable double bell across Hong Kong Island for over a century.",
                "pt": "'Ding ding!' Um elétrico verde de dois andares parou suavemente. Em circulação desde 1904, o seu toque duplo é um dos sons mais icónicos de Hong Kong.",
            },
            "cultural_fact": {
                "text": {
                    "zh-TW": "香港電車由西邊的堅尼地城橫貫至東邊的筲箕灣，是全球唯一整支車隊均為雙層電車的系統。",
                    "zh-CN": "香港电车由西边的坚尼地城横贯至东边的筲箕湾，是全球唯一整支车队均为双层电车的系统。",
                    "en": "Running from Kennedy Town to Shau Kei Wan, it is the world's only all-double-decker electric tram fleet.",
                    "pt": "Ligando Kennedy Town a Shau Kei Wan, é a única frota do mundo inteiramente de dois andares.",
                },
                "source": {"zh-TW": "香港電車歷史檔案", "zh-CN": "香港电车历史档案", "en": "Hong Kong Tramways Archive", "pt": "Arquivo Hong Kong Tramways"},
            },
        },
        {
            "page_no": 2,
            "full_text": {
                "zh-TW": "包媽媽帶小包登上二樓前排。她解釋，早年車身大多漆成墨綠色，是因為二戰後沿用了剩餘的軍用綠漆，想不到竟成為深受全球旅客喜愛的經典標誌！",
                "zh-CN": "包妈妈带小包登上二楼前排。她解释，早年车身大多漆成墨绿色，是因为二战后沿用了剩余的军用绿漆，想不到竟成为深受全球旅客喜爱的经典标志！",
                "en": "Mommy Bao led Ben to the breezy upper deck. She shared a fun secret: the classic deep green paint began after WWII using surplus paint—and unexpectedly became one of Hong Kong's most beloved symbols.",
                "pt": "A Mamã Bao levou o Ben ao andar de cima. Contou-lhe que o verde clássico começou após a guerra, reaproveitando tinta sobrante até se tornar um símbolo adorado.",
            },
            "cultural_fact": {
                "text": {
                    "zh-TW": "叮叮電車完全依靠頂部集電桿連接架空電纜供電行駛，在路邊不會排出廢氣，是低碳環保的交通工具。",
                    "zh-CN": "叮叮电车完全依靠顶部集电杆连接架空电缆供电行驶，在路边不会排出废气，是低碳环保的交通工具。",
                    "en": "Powered cleanly by electricity through overhead wires, trams produce zero roadside exhaust emissions.",
                    "pt": "Movidos a eletricidade por cabos aéreos, os elétricos não emitem gases de escape nas ruas.",
                },
                "source": {"zh-TW": "香港電車歷史檔案", "zh-CN": "香港电车历史档案", "en": "Hong Kong Tramways Archive", "pt": "Arquivo Hong Kong Tramways"},
            },
        },
        {
            "page_no": 3,
            "full_text": {
                "zh-TW": "電車以悠閒的節奏穿行在舊式唐樓與現代摩天大廈之間。小包透過木窗框數著五彩招牌、老榕樹與熱鬧街景，發現只要放慢腳步，城市處處都藏著歷史痕跡。",
                "zh-CN": "电车以悠闲的节奏穿行在旧式唐楼与现代摩天大厦之间。小包通过木窗框数着五彩招牌、老榕树与热闹街景，发现只要放慢脚步，城市处处都藏着历史痕迹。",
                "en": "The tram cruised calmly between heritage tenements and gleaming skyscrapers. Peeking through the wooden window frame, Ben noticed how slowing down reveals layers of history tucked between shops and banyan trees.",
                "pt": "O elétrico avançava calmamente entre edifícios antigos e arranha-céus. Pela janela de madeira, o Ben descobriu que abrandar revela a história escondida em cada esquina.",
            },
            "cultural_fact": {
                "text": {
                    "zh-TW": "香港電車「從後門上車、前門下車並付費」，獨特的乘車順序已有悠久傳統，方便乘客有序流動。",
                    "zh-CN": "香港电车“从后门上车、前门下车并付费”，独特的乘车顺序已有悠久传统，方便乘客有序流动。",
                    "en": "Passengers traditionally board at the rear and exit at the front to pay—a smooth, century-old boarding rhythm.",
                    "pt": "Os passageiros entram atrás e saem à frente para pagar — um método prático com mais de um século.",
                },
                "source": {"zh-TW": "香港旅遊發展局", "zh-CN": "香港旅游发展局", "en": "Hong Kong Tourism Board", "pt": "Turismo de Hong Kong"},
            },
        },
        {
            "page_no": 4,
            "full_text": {
                "zh-TW": "電車停在十字路口，眼前出現兩道風景：一邊是能俯瞰維港的海邊大公園，另一邊是充滿社區人情味的老街市。小包興致勃勃地問：「包媽媽，我們先去探索哪一站？」",
                "zh-CN": "电车停在十字路口，眼前出现两道风景：一边是能俯瞰维港的海边大公园，另一边是充满社区人情味的老街市。小包兴致勃勃地问：“包妈妈，我们先去探索哪一站？”",
                "en": "Paused at a crossing, two vibrant worlds waited nearby: a breezy harbourfront park with kites, or a bustling heritage street market. Ben grinned: which stop should we explore next?",
                "pt": "Num cruzamento, duas opções vibrantes esperavam por eles: um parque junto ao porto ou um mercado tradicional cheio de cor.",
            },
            "cultural_fact": {
                "text": {
                    "zh-TW": "電車票價長年維持親民水平，讓香港市民與旅客能用低成本輕鬆感受沿線社區風情。",
                    "zh-CN": "电车票价长期维持亲民水平，让香港市民与旅客能用低成本轻松感受沿线社区风情。",
                    "en": "Affordable flat fares make the tram an everyday link connecting diverse neighbourhoods from east to west.",
                    "pt": "O preço acessível mantém o elétrico como uma ligação diária entre bairros muito distintos.",
                },
                "source": {"zh-TW": "香港電車歷史檔案", "zh-CN": "香港电车历史档案", "en": "Hong Kong Tramways Archive", "pt": "Arquivo Hong Kong Tramways"},
            },
        },
        {
            "page_no": 5,
            "full_text": {
                "zh-TW": "海風帶著青草香吹進公園。高樓林立的城市裡，保留綠色休憩空間非常重要，既能讓居民散步放鬆，也能替繁忙的街道調節氣溫、留下藍天與樹蔭。",
                "zh-CN": "海风带着青草香吹进公园。高楼林立的城市里，保留绿色休憩空间非常重要，既能让居民散步放松，也能替繁忙的街道调节气温、留下蓝天与树荫。",
                "en": "Fresh grass scent drifted into the open windows. In a dense skyline like Hong Kong's, green parks offer shade, cooler air, and joyful breathing room for families and kites alike.",
                "pt": "O aroma da relva entrou pelas janelas. Numa cidade cheia de arranha-céus, os parques oferecem sombra, ar fresco e espaço para as famílias.",
            },
            "cultural_fact": {
                "text": {
                    "zh-TW": "維多利亞公園位於銅鑼灣，是香港島面積最大的公共公園之一，旁邊就設有便利的電車站。",
                    "zh-CN": "维多利亚公园位于铜锣湾，是香港岛面积最大的公共公园之一，旁边就设有便利的电车站。",
                    "en": "Victoria Park in Causeway Bay is one of Hong Kong Island's largest public parks, sitting steps from the tramline.",
                    "pt": "O Parque Vitória em Causeway Bay é um dos maiores parques públicos da ilha, mesmo junto à linha do elétrico.",
                },
                "source": {"zh-TW": "康樂及文化事務署", "zh-CN": "康乐及文化事务署", "en": "LCSD Hong Kong", "pt": "LCSD Hong Kong"},
            },
        },
        {
            "page_no": 6,
            "full_text": {
                "zh-TW": "穿過老街市，紅蘋果、金黃橙子與翠綠蔬菜整齊排列。許多攤檔已傳承好幾代，熟客與檔主熱絡寒暄，這正是香港最珍貴的鄰里人情味。",
                "zh-CN": "穿过老街市，红苹果、金黄橙子与翠绿蔬菜整齐排列。许多摊档已传承好几代，熟客与档主热络寒暄，这正是香港最珍贵的邻里人情味。",
                "en": "Through the heritage street market, neat pyramids of apples and oranges shone under warm canopies. Many stalls have served neighbours for generations—where friendly chats matter as much as fresh fruit.",
                "pt": "No mercado antigo, frutas frescas alinhavam-se sob toldos coloridos. Muitas bancas servem vizinhos há várias gerações com sorrisos calorosos.",
            },
            "cultural_fact": {
                "text": {
                    "zh-TW": "電車軌道貫穿北角「春秧街」街市，電車慢駛過兩旁攤檔的景象，是世界罕見的城市奇景。",
                    "zh-CN": "电车轨道贯穿北角“春秧街”街市，电车慢驶过两旁摊档的景象，是世界罕见的城市奇景。",
                    "en": "In North Point's Chun Yeung Street, tram tracks glide right through an open-air wet market—a remarkable sight unique to Hong Kong.",
                    "pt": "Na Rua Chun Yeung em North Point, o elétrico passa diretamente pelo meio do mercado ao ar livre.",
                },
                "source": {"zh-TW": "香港旅遊發展局", "zh-CN": "香港旅游发展局", "en": "Hong Kong Tourism Board", "pt": "Turismo de Hong Kong"},
            },
        },
        {
            "page_no": 7,
            "full_text": {
                "zh-TW": "金橘色夕陽照亮鋼軌，電車叮叮作響駛向歸途。小包靠在包媽媽肩上微笑：「原來只要用心觀察，每一座城市都像一本翻不完的立體歷史繪本！」",
                "zh-CN": "金橘色夕阳照亮钢轨，电车叮叮作响驶向归途。小包靠在包妈妈肩上微笑：“原来只要用心观察，每一座城市都像一本翻不完的立体历史绘本！”",
                "en": "Golden sunset glowed along the rails as the tram chimed homeward. Leaning gently against Mommy Bao, Ben smiled: when we look closely, our whole city reads like a living storybook.",
                "pt": "O pôr do sol dourado iluminava os carris no regresso a casa. O Ben sorriu: quando observamos com atenção, a cidade inteira parece um livro vivo.",
            },
            "cultural_fact": {
                "text": {
                    "zh-TW": "香港電車目前仍保留部分復古敞篷觀光電車，讓市民與旅客體驗百年前乘風賞景的滋味。",
                    "zh-CN": "香港电车目前仍保留部分复古敞篷观光电车，让市民与旅客体验百年前乘风赏景的滋味。",
                    "en": "Heritage open-top sightseeing trams still operate today, letting riders experience breezes just like passengers a century ago.",
                    "pt": "Elétricos históricos de topo aberto ainda circulam hoje, permitindo sentir a brisa como há cem anos.",
                },
                "source": {"zh-TW": "香港電車歷史檔案", "zh-CN": "香港电车历史档案", "en": "Hong Kong Tramways Archive", "pt": "Arquivo Hong Kong Tramways"},
            },
        },
        {
            "page_no": 8,
            "full_text": {
                "zh-TW": "星光點亮街道，小包和包媽媽帶著滿滿城市見聞回家。童畫島上長出一棵閃耀金黃的黃花風鈴木，記錄下這趟橫跨百年的叮叮之旅。",
                "zh-CN": "星光点亮街道，小包和包妈妈带着满满城市见闻回家。童画岛上长出一棵闪耀金黄的黄花风铃木，记录下这趟横跨百年的叮叮之旅。",
                "en": "As streetlamps twinkled under indigo skies, Ben and Mommy Bao walked home with drawings of their journey. A golden trumpet tree bloomed on Story Isle, celebrating a century of Ding Ding memories.",
                "pt": "Sob os candeeiros da noite estrelada, um ipê-amarelo floresceu na ilha, celebrando mais de um século de memórias do elétrico Ding Ding.",
            },
            "cultural_fact": {
                "text": {
                    "zh-TW": "快來挑戰「7–10 歲百年電車小測驗」，答對 4 題就能贏得「百年電車小博士」徽章！",
                    "zh-CN": "快来挑战“7–10 岁百年电车小测验”，答对 4 题就能赢得“百年电车小博士”徽章！",
                    "en": "Take the 4-question Tram History Scholar quiz next to earn your badge!",
                    "pt": "Faz o quiz de 4 perguntas sobre o elétrico para desbloqueares a tua medalha!",
                },
                "source": {"zh-TW": "童畫島學習檔案", "zh-CN": "童画岛学习档案", "en": "Story Isle Learning Guide", "pt": "Guia da Ilha das Histórias"},
            },
        },
    ],
}
