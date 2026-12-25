"""Polish all 4 built-in CityTales stories to natural, human-written children's prose
(no empty metaphors, no AI clichés, no 甩, no 麵包, distinct p7/p8), re-render
cheungchau p5/p6 text overlays from raw/, and regenerate all 256 narration MP3s.
"""

from __future__ import annotations

import copy
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mcp_illustration.overlay import render_text_overlay  # noqa: E402
from mcp_story.schema import scan_story_values_safety  # noqa: E402
from mcp_voice.server import tool_synthesize_story_narration  # noqa: E402
from orchestrator.exporter import build_epub3_bytes, run_stage3_export_compliance  # noqa: E402
from orchestrator.pipeline import DEFAULT_LANGUAGES, _voice_langs_for, load_local_env  # noqa: E402

FORBIDDEN_SUBSTRINGS = (
    "像小星星",
    "像彩虹",
    "像一幅會動的畫",
    "像一幅会动的画",
    "像一幅會動的圖畫",
    "像一幅会动的图画",
    "好像會跳舞",
    "好像会跳舞",
    "像站在水上的小鄰居",
    "像站在水上的小邻居",
    "眼睛亮晶晶",
    "眼睛亮亮的",
    "空氣裡充滿了期待",
    "空气里充满了期待",
    "心裡暖暖的",
    "心里暖暖的",
    "心裏暖暖的",
    "最喜歡的回憶",
    "最喜欢的回忆",
    "文化寶藏",
    "文化宝藏",
    "甩",
    "麵包",
    "面包",
    "like stars",
    "like a rainbow",
    "moving painting",
    "like dancing",
    "full of excitement",
    "warm inside",
    "favourite memory",
    "favorite memory",
    "cultural treasure",
    "little neighbours on the water",
    "little neighbors on the water",
    "como estrelas",
    "como um arco-íris",
    "quadro em movimento",
    "tesouro cultural",
    "memória favorita",
)

# Natural, concrete, human-written children's stories — aligned 1:1 with all 32 Seedream 5.5 illustrations.
POLISHED_TEXT: Dict[str, Dict[str, List[Dict[str, str]]]] = {
    "cheungchau": {
        "3-6": [
            {
                "zh-TW": "今天早上，小包和包媽媽搭渡輪來到長洲。剛走上碼頭，就聞到街上剛出爐的平安包香味。",
                "zh-CN": "今天早上，小包和包妈妈搭渡轮来到长洲。刚走上码头，就闻到街上刚出炉的平安包香味。",
                "en": "This morning, Ben and Mommy Bao took the ferry to Cheung Chau. As they stepped onto the pier, they smelled freshly steamed Ping On buns from the street.",
                "pt": "Esta manhã, o Ben e a Mamã Bao foram de ferry até Cheung Chau. Assim que chegaram ao cais, sentiram o cheiro dos pães da paz acabados de fazer.",
            },
            {
                "zh-TW": "廣場上立著三座高高的竹棚包山，上面掛滿了白白的平安包。很多人停下來拍照，非常熱鬧。",
                "zh-CN": "广场上立着三座高高的竹棚包山，上面挂满了白白的平安包。很多人停下来拍照，非常热闹。",
                "en": "Three tall bamboo bun towers stood in the square, covered in white Ping On buns. Many visitors stopped to look and take photos.",
                "pt": "Três torres altas de bambu erguiam-se na praça, cobertas de pães da paz brancos. Muitos visitantes pararam para olhar e tirar fotografias.",
            },
            {
                "zh-TW": "咚咚鏘！飄色巡遊開始了。小朋友穿著古裝衣服，站在花車上慢慢經過，向大家揮手。",
                "zh-CN": "咚咚锵！飘色巡游开始了。小朋友穿着古装衣服，站在花车上慢慢经过，向大家挥手。",
                "en": "Boom, boom, clash! The Piu Sik parade began. Children in traditional costumes rode slowly past on floats and waved to the crowd.",
                "pt": "Bum, bum, tim! Começou o desfile Piu Sik. Crianças com trajes tradicionais passaram devagar nos carros alegóricos a acenar ao público.",
            },
            {
                "zh-TW": "小包聞到平安包香，又聽見前面傳來鼓聲。他轉頭問包媽媽：「媽媽，我們先去哪一邊？」",
                "zh-CN": "小包闻到平安包香，又听见前面传来鼓声。他转头问包妈妈：“妈妈，我们先去哪一边？”",
                "en": "Ben smelled the Ping On buns and heard the drums ahead. He turned to Mommy Bao and asked, 'Mommy, which way should we go first?'",
                "pt": "O Ben sentiu o cheiro dos pães da paz e ouviu os tambores à frente. Virou-se para a Mamã Bao e perguntou: «Mamã, vamos primeiro para onde?»",
            },
            {
                "zh-TW": "小包選了看飄色巡遊。他站在欄杆外面，一邊拍手，一邊數著經過的花車和醒獅。",
                "zh-CN": "小包选了看飘色巡游。他站在栏杆外面，一边拍手，一边数着经过的花车和醒狮。",
                "en": "Ben chose to watch the Piu Sik parade. Standing behind the barrier, he clapped and counted each float and lion dance passing by.",
                "pt": "O Ben escolheu ver o desfile Piu Sik. Atrás da grade, bateu palmas e contou cada carro alegórico e cada dança do leão que passava.",
            },
            {
                "zh-TW": "小包選了做平安包。他在餅店學著揉麵糰，再小心蓋上紅色的「平安」印章。",
                "zh-CN": "小包选了做平安包。他在饼店学着揉面团，再小心盖上红色的“平安”印章。",
                "en": "Ben chose to make Ping On buns. At the bakery table, he shaped the soft dough and carefully pressed a red 'Peace' stamp on top.",
                "pt": "O Ben escolheu fazer pães da paz. Na pastelaria, moldou a massa macia e carimbou com cuidado um selo vermelho de «Paz».",
            },
            {
                "zh-TW": "傍晚的時候，街燈亮起來了。包媽媽買了兩個熱騰騰的平安包，和小包一人一個邊走邊吃。",
                "zh-CN": "傍晚的时候，街灯亮起来了。包妈妈买了两个热腾腾的平安包，和小包一人一个边走边吃。",
                "en": "In the early evening, the street lamps switched on. Mommy Bao bought two warm Ping On buns, and they each ate one as they walked.",
                "pt": "Ao entardecer, acenderam-se os candeeiros da rua. A Mamã Bao comprou dois pães da paz quentinhos e comeram um cada um enquanto passeavam.",
            },
            {
                "zh-TW": "該回家了。小包牽著包媽媽走回碼頭，說：「長洲太平清醮真好玩，明年我們再來！」",
                "zh-CN": "该回家了。小包牵着包妈妈走回码头，说：“长洲太平清醮真好玩，明年我们再来！”",
                "en": "Time to head home. Holding Mommy Bao's hand on the way back to the pier, Ben said, 'The Bun Festival was so fun—let's come again next year!'",
                "pt": "Chegou a hora de voltar para casa. De mão dada com a Mamã Bao a caminho do cais, o Ben disse: «A festa foi muito divertida, voltemos para o ano!»",
            },
        ],
        "7-10": [
            {
                "zh-TW": "星期天早上，小包和包媽媽搭渡輪來到長洲。船剛靠岸，碼頭上已經站滿了來參加太平清醮的遊客。走在小街上，空氣中傳來陣陣蒸平安包的熱氣和甜香。",
                "zh-CN": "星期天早上，小包和包妈妈搭渡轮来到长洲。船刚靠岸，码头上已经站满了来参加太平清醮的游客。走在小街上，空气中传来阵阵蒸平安包的热气和甜香。",
                "en": "On Sunday morning, Ben and Mommy Bao rode the ferry to Cheung Chau. The pier was already busy with visitors arriving for the Bun Festival. Walking down the narrow lane, they caught the warm, sweet scent of freshly steamed Ping On buns.",
                "pt": "Numa manhã de domingo, o Ben e a Mamã Bao foram de ferry para Cheung Chau. O cais já estava cheio de visitantes para a Festa dos Pães. Ao caminharem pela rua estreita, sentiram o aroma doce dos pães da paz acabados de cozer a vapor.",
            },
            {
                "zh-TW": "北帝廟前的廣場上，搭起了三座高大的竹棚包山，上面密密麻麻掛著白色的平安包。包媽媽指著竹棚告訴小包，這些包山是太平清醮最具代表性的景象，所以這個節日又叫「包山節」。",
                "zh-CN": "北帝庙前的广场上，搭起了三座高高的竹棚包山，上面密密麻麻挂着白色的平安包。包妈妈指着竹棚告诉小包，这些包山是太平清醮最具代表性的景象，所以这个节日又叫“包山节”。",
                "en": "In front of the Pak Tai Temple stood three tall bamboo towers packed from top to bottom with white Ping On buns. Mommy Bao pointed out that these towers are the best-known sight of the festival, which is why people also call it the Bun Festival.",
                "pt": "Em frente ao Templo Pak Tai erguiam-se três torres altas de bambu cobertas de pães da paz brancos. A Mamã Bao explicou que estas torres são o símbolo mais conhecido da celebração.",
            },
            {
                "zh-TW": "不久，街上傳來鑼鼓聲，飄色巡遊開始了。小朋友穿上傳統戲服或現代裝扮，站在精心設計的支架上慢慢前進。他們一邊保持平衡，一邊笑著向兩旁的觀眾揮手。",
                "zh-CN": "不久，街上传来锣鼓声，飘色巡游开始了。小朋友穿上传统戏服或现代装扮，站在精心设计的支架上慢慢前进。他们一边保持平衡，一边笑着向两旁的观众挥手。",
                "en": "Soon, gongs and drums echoed down the street as the Piu Sik parade began. Dressed in traditional or modern outfits, children stood on carefully hidden steel frames and waved to spectators along both sides of the road.",
                "pt": "Logo a seguir, o som de gongos e tambores anunciou o desfile Piu Sik. Vestidas com trajes tradicionais ou modernos, as crianças avançavam sobre suportes bem construídos enquanto acenavam ao público dos dois lados da rua.",
            },
            {
                "zh-TW": "走到街角，小包一邊聞到餅店傳來的平安包香，一邊聽見巡遊隊伍的鼓聲。包媽媽笑著停下來問他：「時間剛好，你想先去看飄色巡遊，還是先去學做平安包？」",
                "zh-CN": "走到街角，小包一边闻到饼店传来的平安包香，一边听见巡游队伍的鼓声。包妈妈笑着停下来问他：“时间刚好，你想先去看飘色巡游，还是先去学做平安包？”",
                "en": "At the street corner, Ben caught the smell of warm Ping On buns from a bakery while the parade drums beat nearby. Mommy Bao paused and asked, 'We have time for either—would you like to watch the parade first, or try making Ping On buns?'",
                "pt": "Na esquina, o Ben sentiu o cheiro dos pães da paz vindos da pastelaria ao mesmo tempo que ouvia os tambores do desfile. A Mamã Bao parou e perguntou: «Temos tempo—queres ver primeiro o desfile ou aprender a fazer pães da paz?»",
            },
            {
                "zh-TW": "小包決定先看飄色巡遊。他和包媽媽乖乖站在安全線後，看著花車、彩旗和醒獅一隊接一隊經過。每當鑼鼓敲響，整條街的觀眾都會一起鼓掌喝采。",
                "zh-CN": "小包决定先看飘色巡游。他和包妈妈乖乖站在安全线后，看着花车、彩旗和醒狮一队接一队经过。每当锣鼓敲响，整条街的观众都会一起鼓掌喝彩。",
                "en": "Ben decided to watch the parade first. Standing safely behind the barrier with Mommy Bao, he watched floats, banners, and a lively lion dance pass one after another while the crowd clapped to the drums.",
                "pt": "O Ben decidiu ver primeiro o desfile. Atrás da grade de segurança com a Mamã Bao, observou os carros alegóricos, as bandeiras e a dança do leão enquanto todos batiam palmas ao ritmo dos tambores.",
            },
            {
                "zh-TW": "小包決定先去學做平安包。他把麵糰搓圓、壓平，再拿起木印章，把紅色的「平安」兩個字印在包子上。包媽媽說，長洲居民會把平安包分給親友，希望大家健康平安。",
                "zh-CN": "小包决定先去学做平安包。他把面团搓圆、压平，再拿起木印章，把红色的“平安”两个字印在包子上。包妈妈说，长洲居民会把平安包分给亲友，希望大家健康平安。",
                "en": "Ben chose to make Ping On buns first. He rolled the dough round, then stamped the two red characters for 'Peace' on top with a wooden stamp. Mommy Bao explained that island families share these buns with friends and relatives to wish everyone good health.",
                "pt": "O Ben escolheu fazer pães da paz primeiro. Moldou a massa e carimbou a vermelho as letras de «Paz». A Mamã Bao explicou que os moradores partilham estes pães com família e amigos para desejar saúde e tranquilidade.",
            },
            {
                "zh-TW": "太陽漸漸西沉，島上的燈籠亮了起來。小包和包媽媽坐在碼頭邊歇息，一起分吃買來的平安包，回想下午看到的熱鬧巡遊和竹棚包山。",
                "zh-CN": "太阳渐渐西沉，岛上的灯笼亮了起来。小包和包妈妈坐在码头边歇息，一起分吃买来的平安包，回想下午看到的热闹巡游和竹棚包山。",
                "en": "As the sun dipped low, lanterns lit up along the waterfront. Ben and Mommy Bao rested near the pier, sharing their warm Ping On buns and talking about the bamboo towers and parade they had seen.",
                "pt": "Quando o sol baixou, acenderam-se as lanternas junto ao mar. O Ben e a Mamã Bao descansaram perto do cais a partilhar os pães da paz e a conversar sobre as torres de bambu e o desfile.",
            },
            {
                "zh-TW": "渡輪慢慢駛回港島。小包把裝著平安包的小紙袋抱在懷裡，對包媽媽說：「明年太平清醮，我還想再來長洲，看看大家怎麼搭包山。」",
                "zh-CN": "渡轮慢慢驶回港岛。小包把装着平安包的小纸袋抱在怀里，对包妈妈说：“明年太平清醮，我还想再来长洲，看看大家怎么搭包山。”",
                "en": "The ferry headed back across the harbour. Holding the paper bag of Ping On buns carefully, Ben said, 'Next year I want to come back to Cheung Chau and see how the bamboo towers are built.'",
                "pt": "O ferry regressou devagar à ilha de Hong Kong. Segurando o saco de papel com os pães da paz, o Ben disse: «Para o ano quero voltar a Cheung Chau para ver como constroem as torres de bambu.»",
            },
        ],
    },
    "taio": {
        "3-6": [
            {
                "zh-TW": "今天，小包和包媽媽搭小船來到大澳。水道兩旁有一排排木柱撐起的房子，那就是大澳的棚屋。",
                "zh-CN": "今天，小包和包妈妈搭小船来到大澳。水道两旁有一排排木柱撑起的房子，那就是大澳的棚屋。",
                "en": "Today, Ben and Mommy Bao took a small boat into Tai O. Rows of houses stood on wooden poles along the water—those are Tai O's stilt houses.",
                "pt": "Hoje, o Ben e a Mamã Bao foram de barco até Tai O. Ao longo da água havia fileiras de casas assentes em postes de madeira: são as casas de palafita.",
            },
            {
                "zh-TW": "包媽媽說：「水上人家以前靠捕魚生活，就住在這些棚屋裡。」小包向岸邊的婆婆揮了揮手。",
                "zh-CN": "包妈妈说：“水上人家以前靠捕鱼生活，就住在这些棚屋里。”小包向岸边的婆婆挥了挥手。",
                "en": "Mommy Bao said, 'Fishing families built these homes right over the water.' Ben gave a gentle wave to a grandmother on the porch.",
                "pt": "A Mamã Bao explicou: «Famílias de pescadores construíram estas casas sobre a água.» O Ben acenou com calma a uma senhora na varanda.",
            },
            {
                "zh-TW": "船慢慢經過，小包看見棚屋底下粗粗的木柱、門外的小木梯，還有停在旁邊的小漁船。",
                "zh-CN": "船慢慢经过，小包看见棚屋底下粗粗的木柱、门外的小木梯，还有停在旁边的小渔船。",
                "en": "As the boat glided by, Ben spotted sturdy wooden stilts underneath, little ladders by the doors, and small fishing boats tied alongside.",
                "pt": "Enquanto o barco passava devagar, o Ben viu os postes grossos por baixo das casas, escadinhas de madeira junto às portas e pequenos barcos atracados ao lado.",
            },
            {
                "zh-TW": "走到木碼頭，桌上放著畫紙和蠟筆。包媽媽問小包：「你要先看小船，還是先畫棚屋呢？」",
                "zh-CN": "走到木码头，桌上放着画纸和蜡笔。包妈妈问小包：“你要先看小船，还是先画棚屋呢？”",
                "en": "On the wooden pier sat a pad of paper and crayons. Mommy Bao asked, 'Do you want to watch the boats first, or draw the stilt houses?'",
                "pt": "No cais de madeira havia papel e lápis de cera. A Mamã Bao perguntou: «Queres ver primeiro os barcos ou desenhar as casas de palafita?»",
            },
            {
                "zh-TW": "小包選了先看小船。一艘小船慢慢開過來，船上的叔叔笑著向他點點頭。",
                "zh-CN": "小包选了先看小船。一艘小船慢慢开过来，船上的叔叔笑着向他点点头。",
                "en": "Ben chose to watch the boats first. A wooden boat drifted past slowly, and the boatman smiled and nodded to him.",
                "pt": "O Ben escolheu ver primeiro os barcos. Um barco passou devagar e o barqueiro sorriu e cumprimentou-o.",
            },
            {
                "zh-TW": "看完小船，小包坐在桌旁畫了一座棚屋和兩隻小船。包媽媽說：「我們輕輕說話，別打擾居民。」",
                "zh-CN": "看完小船，小包坐在桌旁画了一座棚屋和两只小船。包妈妈说：“我们轻轻说话，别打扰居民。”",
                "en": "After watching the boats, Ben sat at the table and drew a stilt house with two little boats. Mommy Bao reminded him, 'Let's keep our voices soft for the neighbours.'",
                "pt": "Depois de ver os barcos, o Ben sentou-se à mesa e desenhou uma casa de palafita e dois barquinhos. A Mamã Bao disse: «Vamos falar baixinho para não incomodar os moradores.»",
            },
            {
                "zh-TW": "小包選了先畫棚屋。他拿起蠟筆，認真畫出木柱、小窗戶和藍藍的水道。",
                "zh-CN": "小包选了先画棚屋。他拿起蜡笔，认真画出木柱、小窗户和蓝蓝的水道。",
                "en": "Ben chose to draw first. Picking up his crayons, he carefully drew wooden stilts, tiny windows, and the calm blue waterway.",
                "pt": "O Ben escolheu desenhar primeiro. Com os lápis de cera, desenhou com cuidado os postes, as janelinhas e o canal azul.",
            },
            {
                "zh-TW": "畫完棚屋，小包又站在碼頭邊看了一會兒小船，把畫紙小心收進書包裡帶回家。",
                "zh-CN": "画完棚屋，小包又站在码头边看了一会儿小船，把画纸小心收进书包里带回家。",
                "en": "Once his drawing was done, Ben watched the passing boats for a few more minutes, then tucked his picture safely into his backpack.",
                "pt": "Quando acabou o desenho, observou mais um pouco os barcos a passar e guardou a folha com cuidado na mochila.",
            },
        ],
        "7-10": [
            {
                "zh-TW": "星期六上午，小包和包媽媽搭小船駛進大澳的水道。兩旁整齊排列著由木柱架高的鐵皮屋和木屋，這就是大澳最出名的傳統建築——棚屋。",
                "zh-CN": "星期六上午，小包和包妈妈搭小船驶进大澳的水道。两旁整齐排列着由木柱架高的铁皮屋和木屋，这就是大澳最出名的传统建筑——棚屋。",
                "en": "On Saturday morning, Ben and Mommy Bao rode a small boat into Tai O's waterway. On both banks stood rows of timber-and-tin homes lifted high on wooden posts—Tai O's famous stilt houses.",
                "pt": "Numa manhã de sábado, o Ben e a Mamã Bao entraram de barco pelo canal de Tai O. Nas duas margens viam-se casas de madeira e metal erguidas sobre postes: as famosas casas de palafita.",
            },
            {
                "zh-TW": "包媽媽解釋，大澳過去是繁榮的漁村，不少蜑家居民把屋子建在潮間帶上。木柱能把屋身墊高，就算海水漲潮，水也不容易淹進家裡。",
                "zh-CN": "包妈妈解释，大澳过去是繁荣的渔村，不少蛋家居民把屋子建在潮间带上。木柱能把屋身垫高，就算海水涨潮，水也不容易淹进家里。",
                "en": "Mommy Bao explained that Tai O grew up as a busy fishing village where Tanka families built homes over the tidal water. The sturdy stilts keep the living floor dry when the tide rises.",
                "pt": "A Mamã Bao explicou que Tai O começou como uma aldeia piscatória onde as famílias Tanka construíam sobre a maré. Os postes altos protegem a casa quando a água sobe.",
            },
            {
                "zh-TW": "小船慢慢穿過木橋底下。小包看見不少棚屋都有向著水面的露台和木梯，門前停著小漁船，有的屋簷下還掛著曬乾的鹹魚和蝦醬罎。",
                "zh-CN": "小船慢慢穿过木桥底下。小包看见不少棚屋都有向着水面的露台和木梯，门前停着小渔船，有的屋檐下还挂着晒干的咸鱼和虾酱坛。",
                "en": "The boat passed under a wooden footbridge. Ben noticed porches and ladders opening straight onto the water, small boats moored out front, and salted fish drying in the sea breeze.",
                "pt": "O barco passou por baixo de uma ponte de madeira. O Ben reparou nas varandas e escadas viradas para o canal, nos barquinhos atracados à porta e no peixe a secar ao sol.",
            },
            {
                "zh-TW": "上岸走到木碼頭時，旁邊的木桌上放著畫紙和蠟筆。包媽媽微笑問他：「現在才十點多，你想先留在碼頭看往來的小船，還是先坐下來畫棚屋？」",
                "zh-CN": "上岸走到木码头时，旁边的木桌上放着画纸和蜡笔。包妈妈微笑问他：“现在才十点多，你想先留在码头看往来的小船，还是先坐下来画棚屋？”",
                "en": "Stepping onto the wooden pier, they noticed drawing paper and crayons on a small table. Mommy Bao smiled and asked, 'Would you like to watch the boats go by first, or sit down and sketch the stilt houses?'",
                "pt": "Ao chegarem ao cais de madeira, viram papel e lápis de cera numa mesa. A Mamã Bao perguntou: «Queres ver primeiro os barcos a passar ou sentar-te a desenhar as casas?»",
            },
            {
                "zh-TW": "小包決定先看小船。他數著從水道開過去的觀光小艇和木船，船夫告訴他們，早年大澳居民幾乎家家都有船，買菜和探親都要靠水路。",
                "zh-CN": "小包决定先看小船。他数着从水道开过去的观光小艇和木船，船夫告诉他们，早年大澳居民几乎家家都有船，买菜和探亲都要靠水路。",
                "en": "Ben chose to watch the boats first. He counted wooden sampans and sightseeing boats moving along the channel. A boatman told him that in the old days, almost every family used a boat to visit relatives or go to the market.",
                "pt": "O Ben escolheu ver primeiro os barcos. Contou os pequenos barcos que cruzavam o canal, e o barqueiro contou-lhe que antigamente quase todas as famílias usavam o barco para ir ao mercado e visitar vizinhos.",
            },
            {
                "zh-TW": "接著，小包坐到桌邊畫下兩座棚屋和門前停泊的小船，還把木柱畫得又直又粗。包媽媽提醒他，參觀漁村時要放低音量，尊重當地人的日常生活。",
                "zh-CN": "接着，小包坐到桌边画下两座棚屋和门前停泊的小船，还把木柱画得又直又粗。包妈妈提醒他，参观渔村时要放低音量，尊重当地人的日常生活。",
                "en": "Next, Ben sat down and sketched two stilt houses with boats tied out front, giving the wooden posts strong, straight lines. Mommy Bao reminded him to stay quiet and respectful while visiting a working village.",
                "pt": "Depois, o Ben sentou-se e desenhou duas casas de palafita com barcos à porta, traçando os postes bem firmes. A Mamã Bao lembrou-o de falar baixo e respeitar a vida dos moradores.",
            },
            {
                "zh-TW": "小包決定先坐下來畫棚屋。他先用淺藍色畫出水道，再仔細添上交錯的木柱、小窗戶和掛著花盆的鐵皮屋簷，畫完很有滿足感。",
                "zh-CN": "小包决定先坐下来画棚屋。他先用浅蓝色画出水道，再仔细添上交错的木柱、小窗户和挂着花盆的铁皮屋檐，画完很有满足感。",
                "en": "Ben chose to draw first. He coloured the calm blue waterway, then carefully added the criss-crossing stilts, small windows, and potted plants along the porch railing.",
                "pt": "O Ben escolheu desenhar primeiro. Pintou o canal de azul claro e acrescentou os postes cruzados, as janelas pequenas e os vasos de flores na varanda.",
            },
            {
                "zh-TW": "收拾好畫筆後，小包牽著包媽媽走到欄杆邊再看一會兒水道。他說：「原來大澳的房子和海水的關係這麼密切，下次我要帶爸爸一起來看。」",
                "zh-CN": "收拾好画笔后，小包牵着包妈妈走到栏杆边再看一会儿水道。他说：“原来大澳的房子和海水的关系这么密切，下次我要带爸爸一起来看。”",
                "en": "After packing up his crayons, Ben stood by the railing with Mommy Bao for one last look at the waterway. 'People here really know how to live with the tides,' he said. 'Let's bring Dad next time!'",
                "pt": "Depois de arrumar os lápis, o Ben ficou mais um pouco junto à grade com a Mamã Bao a olhar o canal. «Quero trazer o papá da próxima vez!» disse ele.",
            },
        ],
    },
    "opera": {
        "3-6": [
            {
                "zh-TW": "今天，小包和包媽媽來到一座用竹枝搭成的大戲棚。裡面傳來響亮的鑼鼓聲，好多街坊都坐好準備看戲。",
                "zh-CN": "今天，小包和包妈妈来到一座用竹枝搭成的大戏棚。里面传来响亮的锣鼓声，好多街坊都坐好准备看戏。",
                "en": "Today, Ben and Mommy Bao visited a big bamboo opera theatre. Loud gongs and drums sounded inside as neighbours took their seats for the show.",
                "pt": "Hoje, o Ben e a Mamã Bao visitaram um grande teatro de bambu. Lá dentro ouviam-se gongos e tambores enquanto os vizinhos se sentavam para o espetáculo.",
            },
            {
                "zh-TW": "台上，演員穿著繡花戲服，輕輕揮動長長的水袖，又唱又做動作。小包看得非常入神。",
                "zh-CN": "台上，演员穿着绣花戏服，轻轻挥动长长的水袖，又唱又做动作。小包看得非常入神。",
                "en": "On stage, performers wore embroidered costumes, sweeping their long white water sleeves gracefully as they sang and acted. Ben watched closely.",
                "pt": "No palco, os artistas vestiam trajes bordados, movendo as longas mangas de água enquanto cantavam e representavam. O Ben olhava com muita atenção.",
            },
            {
                "zh-TW": "台邊的樂師正在敲小鑼、打大鼓，還拉起二胡。不同樂器的聲音合在一起，特別精神。",
                "zh-CN": "台边的乐师正在敲小锣、打大鼓，还拉起二胡。不同乐器的声音合在一起，特别精神。",
                "en": "Beside the stage, musicians played small gongs, a big drum, and the erhu. All the instruments blended into lively music.",
                "pt": "Ao lado do palco, os músicos tocavam gongos pequenos, um tambor grande e o erhu. Todos os sons juntos formavam uma música animada.",
            },
            {
                "zh-TW": "中場休息時，包媽媽問小包：「你想先去看閃亮的戲服，還是先去聽樂師介紹樂器？」",
                "zh-CN": "中场休息时，包妈妈问小包：“你想先去看闪亮的戏服，还是先去听乐师介绍乐器？”",
                "en": "During the break, Mommy Bao asked, 'Would you like to look at the sparkling costumes first, or hear about the musical instruments?'",
                "pt": "No intervalo, a Mamã Bao perguntou: «Queres ver primeiro os trajes brilhantes ou conhecer os instrumentos musicais?»",
            },
            {
                "zh-TW": "小包選了看戲服。架子上掛滿紅紅綠綠的刺繡戲服，旁邊還有閃亮的頭飾，每一件都很精緻。",
                "zh-CN": "小包选了看戏服。架子上挂满红红绿绿的刺绣戏服，旁边还有闪亮的头饰，每一件都很精致。",
                "en": "Ben chose the costumes. Bright red and green embroidered robes hung on the rack beside shiny headdresses, each stitched with fine patterns.",
                "pt": "O Ben escolheu os trajes. No cabide havia vestes bordadas vermelhas e verdes ao lado de adereços brilhantes para a cabeça.",
            },
            {
                "zh-TW": "小包選了看樂器。樂師輕輕敲了一下小鑼，清脆的「噹」一聲響起來，小包也開心地拍拍手。",
                "zh-CN": "小包选了看乐器。乐师轻轻敲了一下小锣，清脆的“当”一声响起来，小包也开心地拍拍手。",
                "en": "Ben chose the instruments. A musician tapped a small gong—'ding!'—and Ben clapped happily along to the steady beat.",
                "pt": "O Ben escolheu os instrumentos. Um músico tocou um pequeno gongo—«tim!»—e o Ben bateu palmas ao ritmo.",
            },
            {
                "zh-TW": "散場了，大家排隊慢慢走出戲棚。小包問：「媽媽，那些長長的白袖子叫什麼？」包媽媽笑著說：「叫水袖。」",
                "zh-CN": "散场了，大家排队慢慢走出戏棚。小包问：“妈妈，那些长长的白袖子叫什么？”包妈妈笑着说：“叫水袖。”",
                "en": "When the show ended, everyone walked calmly out of the theatre. Ben asked, 'Mommy, what are the long white sleeves called?' 'Water sleeves,' she smiled.",
                "pt": "No fim do espetáculo, todos saíram devagar do teatro. O Ben perguntou: «Mamã, como se chamam aquelas mangas brancas compridas?» «Mangas de água», respondeu ela.",
            },
            {
                "zh-TW": "回家路上，小包輕輕哼著剛才聽到的鑼鼓節奏，說：「下次有粵劇，我們早點來坐前排吧！」",
                "zh-CN": "回家路上，小包轻轻哼着刚才听到的锣鼓节奏，说：“下次有粤剧，我们早点来坐前排吧！”",
                "en": "On the walk home, Ben tapped out the drum rhythm he remembered. 'Next time there's Cantonese opera, let's come early and sit near the front!'",
                "pt": "A caminho de casa, o Ben bateu o ritmo dos tambores que ouviu. «Da próxima vez que houver ópera cantonesa, vamos chegar cedo!»",
            },
        ],
        "7-10": [
            {
                "zh-TW": "週末下午，小包和包媽媽走進一座用竹枝和鐵皮搭成的神功戲棚。棚外掛著一排紅燈籠，裡面已經響起咚咚的鑼鼓聲，不少長輩和家長都帶著小朋友來欣賞粵劇。",
                "zh-CN": "周末下午，小包和包妈妈走进一座用竹枝和铁皮搭成的神功戏棚。棚外挂着一排红灯笼，里面已经响起咚咚的锣鼓声，不少长辈和家长都带着小朋友来欣赏粤剧。",
                "en": "On Saturday afternoon, Ben and Mommy Bao walked into a temporary bamboo opera theatre hung with red lanterns. Inside, gongs and drums echoed as families gathered to enjoy a live Cantonese opera show.",
                "pt": "Numa tarde de sábado, o Ben e a Mamã Bao entraram num teatro tradicional de bambu decorado com lanternas vermelhas. Lá dentro já soavam os gongos e tambores para uma apresentação de ópera cantonesa.",
            },
            {
                "zh-TW": "大幕拉開，台上的演員穿著色彩鮮豔的刺繡戲服，一邊揮動長長的水袖，一邊用粵語唱出故事。包媽媽輕聲說，粵劇講究「唱、做、念、打」，每個動作都有意思。",
                "zh-CN": "大幕拉开，台上的演员穿着色彩鲜艳的刺绣戏服，一边挥动长长的水袖，一边用粤语唱出故事。包妈妈轻声说，粤剧讲究“唱、做、念、打”，每个动作都有意思。",
                "en": "The curtains opened to reveal performers in bright embroidered costumes, gesturing gracefully with long water sleeves as they sang in Cantonese. Mommy Bao whispered that Cantonese opera combines singing, acting, speaking, and acrobatics—every movement tells the story.",
                "pt": "A cortina abriu-se e os artistas apareceram com trajes bordados, movendo as longas mangas de água enquanto cantavam em cantonês. A Mamã Bao explicou que a ópera cantonesa une canto, representação, recitação e acrobacias.",
            },
            {
                "zh-TW": "舞台一側坐著幾位樂師，正在演奏鑼鼓、二胡和笛子。音樂有時急促、有時舒緩，配合著演員的出場和轉身。小包也跟著節奏輕輕點頭。",
                "zh-CN": "舞台一侧坐着几位乐师，正在演奏锣鼓、二胡和笛子。音乐有时急促、有时舒缓，配合着演员的出场和转身。小包也跟着节奏轻轻点头。",
                "en": "At the side of the stage sat the musicians playing gongs, drums, erhu, and bamboo flute. The tempo sped up or softened to match every entrance and turn. Ben nodded along to the beat.",
                "pt": "De lado no palco sentavam-se os músicos com gongos, tambores, erhu e flauta de bambu. A música acompanhava cada entrada e gesto dos artistas, e o Ben marcava o ritmo com a cabeça.",
            },
            {
                "zh-TW": "中場休息時，後台剛好開放一小塊參觀區。包媽媽問小包：「我們只有一點時間，你想先去看戲服和頭飾，還是先去認識樂師用的樂器？」",
                "zh-CN": "中场休息时，后台刚好开放一小块参观区。包妈妈问小包：“我们只有一点时间，你想先去看戏服和头饰，还是先去认识乐师用的乐器？”",
                "en": "During intermission, a small corner near backstage opened to visitors. Mommy Bao asked, 'We have a little time—would you like to see the costumes and headdresses first, or learn about the instruments?'",
                "pt": "Durante o intervalo, abriu uma pequena área de visita perto dos bastidores. A Mamã Bao perguntou: «Temos um pouco de tempo—queres ver primeiro os trajes e adereços, ou conhecer os instrumentos?»",
            },
            {
                "zh-TW": "小包決定先去看戲服。木架上掛著紅、黃、綠各色刺繡戲服，頂上擺著綴滿珠飾的盔帽。包媽媽告訴他，不同角色穿的顏色和款式都不一樣，觀眾一看就能認出人物身分。",
                "zh-CN": "小包决定先去看戏服。木架上挂着红、黄、绿各色刺绣戏服，顶上摆着缀满珠饰的盔帽。包妈妈告诉他，不同角色穿的颜色和款式都不一样，观众一看就能认出人物身分。",
                "en": "Ben chose the costumes. Red, yellow, and green embroidered robes hung on the wooden rack beneath beaded headdresses. Mommy Bao explained that colours and patterns help the audience recognise each character right away.",
                "pt": "O Ben escolheu os trajes. Vestes bordadas vermelhas, amarelas e verdes pendiam do suporte por baixo de adereços brilhantes. A Mamã Bao explicou que as cores ajudam o público a reconhecer cada personagem.",
            },
            {
                "zh-TW": "小包決定先去認識樂器。桌上擺著小鑼、紅鼓和二胡，樂師親切地講解它們怎麼發出聲音，還讓小包輕輕敲了一下小鑼。清亮的聲響讓小包露出了笑容。",
                "zh-CN": "小包决定先去认识乐器。桌上摆着小锣、红鼓和二胡，乐师亲切地讲解它们怎么发出声音，还让小包轻轻敲了一下小锣。清亮的声响让小包露出了笑容。",
                "en": "Ben chose the instruments. On the table sat a small gong, a red drum, and an erhu. The musician showed how each instrument is played and let Ben gently tap the gong once, making a crisp ring that made him smile.",
                "pt": "O Ben escolheu os instrumentos. Na mesa estavam um pequeno gongo, um tambor vermelho e um erhu. O músico mostrou como funcionam e deixou o Ben tocar uma vez no gongo.",
            },
            {
                "zh-TW": "表演結束後，觀眾紛紛鼓掌。走出戲棚，小包回頭看了一眼高高的竹架，說：「原來沒有鋼筋水泥，也能搭出這麼穩固的大戲台。」",
                "zh-CN": "表演结束后，观众纷纷鼓掌。走出戏棚，小包回头看了一眼高高的竹架，说：“原来没有钢筋水泥，也能搭出这么稳固的大戏台。”",
                "en": "After the final applause, Ben looked back at the tall bamboo frame outside. 'I didn't know bamboo poles could hold up such a big, sturdy stage,' he said.",
                "pt": "Depois dos aplausos finais, o Ben olhou para a alta estrutura de bambu cá fora. «Não sabia que canas de bambu podiam sustentar um palco tão grande e firme!»",
            },
            {
                "zh-TW": "回家的巴士上，小包翻出剛才拍的戲服照片給包媽媽看。他說：「回家我想查查粵劇的臉譜顏色，下次再來看戲就看得更明白了。」",
                "zh-CN": "回家的巴士上，小包翻出刚才拍的戏服照片给包妈妈看。他说：“回家我想查查粤剧的脸谱颜色，下次再来看戏就看得更明白了。”",
                "en": "On the bus home, Ben scrolled through the costume photos they had taken. 'When we get home, I want to look up what the face-paint colours mean before we come again.'",
                "pt": "No autocarro para casa, o Ben reviu as fotografias dos trajes. «Quando chegarmos, quero descobrir o significado das cores da maquilhagem na ópera cantonesa.»",
            },
        ],
    },
    "tram": {
        "3-6": [
            {
                "zh-TW": "今天天氣很好。小包和包媽媽站在電車站等車，遠遠聽到「叮叮、叮叮」的鈴聲，一輛綠色雙層電車慢慢駛來了。",
                "zh-CN": "今天天气很好。小包和包妈妈站在电车站等车，远远听到“叮叮、叮叮”的铃声，一辆绿色双层电车慢慢驶来了。",
                "en": "It was a bright, sunny day. Waiting at the tram stop, Ben and Mommy Bao heard 'ding-ding, ding-ding!' as a green double-decker tram rolled slowly up.",
                "pt": "Estava um belo dia de sol. Na paragem, o Ben e a Mamã Bao ouviram «ding-ding, ding-ding!» e viram um elétrico verde de dois andares aproximar-se devagar.",
            },
            {
                "zh-TW": "包媽媽牽著小包走上車。他們走到上層，挑了一排靠窗的座位坐下，準備出發。",
                "zh-CN": "包妈妈牵着小包走上车。他们走到上层，挑了一排靠窗的座位坐下，准备出发。",
                "en": "Mommy Bao held Ben's hand as they climbed upstairs to the top deck and picked seats right by the window.",
                "pt": "A Mamã Bao deu a mão ao Ben enquanto subiam ao andar de cima e escolheram lugares junto à janela.",
            },
            {
                "zh-TW": "電車開動了，窗外一間間商店、大樹和行人慢慢往後退。小包看著街景，開心地向窗外揮揮手。",
                "zh-CN": "电车开动了，窗外一间间商店、大树和行人慢慢往后退。小包看着街景，开心地向窗外挥挥手。",
                "en": "The tram started moving. Shops, green trees, and pedestrians rolled calmly past the window while Ben gave a cheerful wave.",
                "pt": "O elétrico arrancou devagar. Lojas, árvores e pessoas passaram pela janela enquanto o Ben acenava contente.",
            },
            {
                "zh-TW": "快到下一站了。包媽媽問小包：「你要下車去看電車文化館，還是搭去海邊看船呢？」",
                "zh-CN": "快到下一站了。包妈妈问小包：“你要下车去看电车文化馆，还是搭去海边看船呢？”",
                "en": "The next stop was coming up. Mommy Bao asked, 'Shall we get off to visit the tram gallery, or ride toward the harbour to see the boats?'",
                "pt": "Estava quase a chegar a próxima paragem. A Mamã Bao perguntou: «Queres sair para ver o museu dos elétricos ou continuar até ao mar ver os barcos?»",
            },
            {
                "zh-TW": "小包選了電車文化館。玻璃櫃裡放著精緻的綠色小電車模型，牆上還有許多舊照片。",
                "zh-CN": "小包选了电车文化馆。玻璃柜里放着精致的绿色小电车模型，墙上还有许多旧照片。",
                "en": "Ben chose the tram gallery. Inside a glass display sat a neat green model tram, beside old photographs on the wall.",
                "pt": "O Ben escolheu o museu dos elétricos. Numa vitrina estava uma miniatura verde do elétrico, ao lado de fotografias antigas.",
            },
            {
                "zh-TW": "看完展覽出來，街上又響起「叮叮」聲。小包拉著包媽媽的手說：「下次我們再來搭電車！」",
                "zh-CN": "看完展览出来，街上又响起“叮叮”声。小包拉着包妈妈的手说：“下次我们再来搭电车！”",
                "en": "Back outside, another tram rang 'ding-ding!' down the road. Ben tugged Mommy Bao's hand and said, 'Let's ride the tram again next time!'",
                "pt": "Lá fora, outro elétrico tocou «ding-ding!». O Ben puxou a mão da Mamã Bao e disse: «Vamos andar de elétrico outra vez!»",
            },
            {
                "zh-TW": "小包選了去海邊。維港海面上有紅色的、黃色的和綠色的小船，隨著海浪輕輕漂浮。",
                "zh-CN": "小包选了去海边。维港海面上有红色的、黄色的和绿色的小船，随着海浪轻轻漂浮。",
                "en": "Ben chose the waterfront. Red, yellow, and green boats bobbed gently across the blue harbour water.",
                "pt": "O Ben escolheu a beira-mar. Barcos vermelhos, amarelos e verdes baloiçavam devagar na água azul do porto.",
            },
            {
                "zh-TW": "吹了一會兒海風，包媽媽牽起小包準備回家。小包笑著說：「今天搭了叮叮，還看了好多船！」",
                "zh-CN": "吹了一会儿海风，包妈妈牵起小包准备回家。小包笑着说：“今天搭了叮叮，还看了好多船！”",
                "en": "After enjoying the sea breeze, Mommy Bao took Ben's hand to head home. 'We rode the Ding Ding and saw so many boats today!' Ben grinned.",
                "pt": "Depois de sentir a brisa do mar, a Mamã Bao deu a mão ao Ben para voltar para casa. «Hoje andámos no Ding Ding e vimos muitos barcos!» disse ele.",
            },
        ],
        "7-10": [
            {
                "zh-TW": "星期天早上，小包和包媽媽站在港島的電車站旁。遠處傳來清脆的「叮叮、叮叮」雙響鈴聲，一輛綠色雙層電車沿著鐵軌慢慢駛近。小包說，這是香港最特別的交通工具之一。",
                "zh-CN": "星期天早上，小包和包妈妈站在港岛的电车站旁。远处传来清脆的“叮叮、叮叮”双响铃声，一辆绿色双层电车沿着铁轨慢慢驶近。小包说，这是香港最特别的交通工具之一。",
                "en": "On Sunday morning, Ben and Mommy Bao waited at a tram stop on Hong Kong Island. A clear double-bell 'ding-ding!' echoed as a green double-decker tram glided slowly along the rails.",
                "pt": "Numa manhã de domingo, o Ben e a Mamã Bao esperavam na paragem na ilha de Hong Kong. Um toque duplo de «ding-ding!» anunciou o elétrico verde de dois andares que avançava devagar pelos carris.",
            },
            {
                "zh-TW": "上車時，包媽媽提醒小包扶好樓梯扶手。他們坐在上層靠窗的位置，包媽媽告訴他，香港電車自 1904 年開始行駛，至今全部車隊都保持雙層設計。",
                "zh-CN": "上车时，包妈妈提醒小包扶好楼梯扶手。他们坐在上层靠窗的位置，包妈妈告诉他，香港电车自 1904 年开始行驶，至今全部车队都保持双层设计。",
                "en": "As they climbed to the upper deck, Mommy Bao reminded Ben to hold the handrail. Sitting by the window, she told him Hong Kong Tramways started in 1904 and runs the world's only fleet made entirely of double-decker trams.",
                "pt": "Ao subirem ao andar de cima, a Mamã Bao lembrou o Ben de segurar o corrimão. Sentados à janela, contou-lhe que os elétricos funcionam desde 1904 e são uma frota única composta apenas por veículos de dois andares.",
            },
            {
                "zh-TW": "電車沿著大街不緊不慢地前進。從上層往下看，路邊的茶餐廳、街市、巴士和行人都看得清清楚楚。小包忍不住向街角的小朋友揮揮手。",
                "zh-CN": "电车沿着大街不紧不慢地前进。从上层往下看，路边的茶餐厅、街市、巴士和行人都看得清清楚楚。小包忍不住向街角的小朋友挥挥手。",
                "en": "The tram rolled steadily down the avenue. From upstairs, Ben had a clear view of cafes, street markets, buses, and busy sidewalks below, and waved to another child at the corner.",
                "pt": "O elétrico seguia com calma pela avenida. Lá de cima, o Ben via claramente cafés, mercados, autocarros e passeios movimentados, e acenou a uma criança na esquina.",
            },
            {
                "zh-TW": "電車快到中段站點了。包媽媽看看時間，問小包：「我們可以下車去參觀電車文化館，也可以繼續搭去海旁看船，你想選哪一個？」",
                "zh-CN": "电车快到中段站点了。包妈妈看看时间，问小包：“我们可以下车去参观电车文化馆，也可以继续搭去海旁看船，你想选哪一个？”",
                "en": "As they neared the next stop, Mommy Bao checked the time and asked, 'We can hop off at the tram gallery or keep riding to the waterfront to watch the harbour boats. Which do you pick?'",
                "pt": "Perto da paragem seguinte, a Mamã Bao olhou para o relógio e perguntou: «Podemos sair para visitar o museu dos elétricos ou seguir até à marginal para ver os barcos. Qual preferes?»",
            },
            {
                "zh-TW": "小包選擇去參觀電車文化館。展櫃裡陳列著不同年代的電車模型和黑白舊照片，他仔細比較了以前的木製車身和今天的設計有什麼不同。",
                "zh-CN": "小包选择去参观电车文化馆。展柜里陈列着不同年代的电车模型和黑白旧照片，他仔细比较了以前的木制车身和今天的设计有什么不同。",
                "en": "Ben chose the tram gallery. Display cases held model trams and black-and-white photos from past decades. He looked closely to compare older wooden-framed trams with today's design.",
                "pt": "O Ben escolheu o museu dos elétricos. As vitrinas mostravam miniaturas e fotografias antigas a preto e branco, e ele comparou os modelos antigos de madeira com os atuais.",
            },
            {
                "zh-TW": "走出文化館，又一輛綠色叮叮從港島街角轉過來。小包指著車頂的電弓說：「原來它靠上面的電線供電，所以這麼安靜又環保。」",
                "zh-CN": "走出文化馆，又一辆绿色叮叮从港岛街角转过来。小包指着车顶的电弓说：“原来它靠上面的电线供电，所以这么安静又环保。”",
                "en": "Stepping outside, another green tram turned the corner. Pointing up at the overhead pole, Ben said, 'Because it runs on overhead electricity, it's quiet and produces no exhaust on the street.'",
                "pt": "Cá fora, outro elétrico verde virou a esquina. Apontando para o cabo aéreo, o Ben disse: «Como funciona a eletricidade, é silencioso e não deita fumo na rua.»",
            },
            {
                "zh-TW": "小包選擇繼續搭到海旁。下車走到欄杆邊，能同時看見靠邊行駛的叮叮電車和維多利亞港上往來的小船，海風吹得非常舒服。",
                "zh-CN": "小包选择继续搭到海旁。下车走到栏杆边，能同时看见靠边行驶的叮叮电车和维多利亚港上往来的小船，海风吹得非常舒服。",
                "en": "Ben chose to ride on to the waterfront. Standing by the railing, he could see both the green tram gliding past and colourful boats crossing Victoria Harbour.",
                "pt": "O Ben escolheu seguir até à beira-mar. Junto à grade, conseguia ver ao mesmo tempo o elétrico verde a passar e os barcos a atravessar a Baía de Vitória.",
            },
            {
                "zh-TW": "黃昏時分，小包和包媽媽搭上回程車。小包數著沿途經過的車站名牌，決定回家後畫一張港島叮叮電車的路線圖。",
                "zh-CN": "黄昏时分，小包和包妈妈搭上回程车。小包数着沿途经过的车站名牌，决定回家后画一张港岛叮叮电车的路线图。",
                "en": "In the late afternoon, Ben and Mommy Bao boarded the tram back home. He read off each station name along the route and planned to draw a map of the tram line that evening.",
                "pt": "Ao final da tarde, o Ben e a Mamã Bao apanharam o elétrico de volta. Foi contando os nomes das paragens e decidiu desenhar um mapa da linha quando chegasse a casa.",
            },
        ],
    },
}

CHEUNGCHAU_OVERLAY_UPDATES = {
    5: {
        "zh-TW": "熱鬧的飄色巡遊",
        "zh-CN": "热闹的飘色巡游",
        "en": "Lively Piu Sik parade!",
        "pt": "Desfile animado!",
    },
    6: {
        "zh-TW": "我做的平安包",
        "zh-CN": "我做的平安包",
        "en": "My own Ping On bun!",
        "pt": "O meu pão da paz!",
    },
}


def _log(msg: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass

    load_local_env()
    books_js = ROOT / "js" / "books_data.js"
    raw = books_js.read_text(encoding="utf-8")
    marker = "window.CityTalesBooks ="
    idx = raw.find(marker)
    header = raw[: idx + len(marker)]
    body = raw[idx + len(marker) :].lstrip()
    json_str = body[: body.rfind("})();")].rstrip()
    if json_str.endswith(";"):
        json_str = json_str[:-1].rstrip()
    books: Dict[str, Any] = json.loads(json_str)

    # 1. Apply polished human-written prose & verify ZERO clichés / 甩 / 麵包 / dup p7-p8 BEFORE spending any API credits
    for key, band_map in POLISHED_TEXT.items():
        b = books[key]
        for band, new_pages in band_map.items():
            pages = b["variants"][band]["pages"]
            assert len(pages) == len(new_pages) == 8, f"{key}/{band} page count mismatch"
            for p, txt_map in zip(pages, new_pages):
                p["full_text"] = copy.deepcopy(txt_map)
                if key == "cheungchau" and int(p["page_no"]) in CHEUNGCHAU_OVERLAY_UPDATES:
                    p["image_text"] = copy.deepcopy(CHEUNGCHAU_OVERLAY_UPDATES[int(p["page_no"])])
            # Assert distinct p7 and p8 across ALL languages
            for l in DEFAULT_LANGUAGES:
                assert pages[6]["full_text"][l] != pages[7]["full_text"][l], f"{key}/{band}/{l} p7==p8!"

        # Check forbidden clichés/metaphors/甩/麵包
        for band in ("3-6", "7-10"):
            for p in b["variants"][band]["pages"]:
                for l in DEFAULT_LANGUAGES:
                    for fld in ("full_text", "image_text"):
                        s = p[fld].get(l, "")
                        sl = s.lower()
                        for bad in FORBIDDEN_SUBSTRINGS:
                            assert bad.lower() not in sl, f"FORBIDDEN '{bad}' in {key}/{band}/p{p['page_no']}/{fld}/{l}: {s}"

            # Stage-1 safety gate
            pseudo = {
                "target_languages": DEFAULT_LANGUAGES,
                "title": b["title"],
                "outline": b.get("outline") or {},
                "pages": b["variants"][band]["pages"],
                "quiz": b["variants"][band]["quiz"],
            }
            rep = scan_story_values_safety(pseudo)
            assert rep["passed"], f"{key}/{band} Stage-1 failed: {rep['flags']}"

        # Verify 3-6 and 7-10 parity
        p36, p710 = b["variants"]["3-6"]["pages"], b["variants"]["7-10"]["pages"]
        assert [p.get("branch_id") for p in p36] == [p.get("branch_id") for p in p710]
        assert [(p["page_no"], p.get("choice")) for p in p36 if isinstance(p.get("choice"), dict)] == [
            (p["page_no"], p.get("choice")) for p in p710 if isinstance(p.get("choice"), dict)
        ]
        b["pages"] = p36

    _log("PRE-FLIGHT OK: All 4 books x 2 bands x 4 langs passed zero-cliché, zero-甩, zero-麵包, distinct p7/p8, parity, and Stage-1 safety!")

    # 2. Re-render cheungchau p5 & p6 text overlays from raw/ ($0)
    cc_art = ROOT / "generated" / "cheungchau_seedream5"
    for pno, ov_map in CHEUNGCHAU_OVERLAY_UPDATES.items():
        raw_png = cc_art / "raw" / f"page_{pno:02d}.png"
        assert raw_png.exists(), f"Missing raw PNG: {raw_png}"
        for l in DEFAULT_LANGUAGES:
            out_png = cc_art / l / f"page_{pno:02d}.png"
            render_text_overlay(raw_png, ov_map[l], out_png, lang=l, render_style="caption_card", speaker="narrator")
        _log(f"Re-rendered cheungchau p{pno} overlays (4 langs, $0)")

    # 3. Regenerate ALL 256 narration MP3s (4 books x 2 bands x 8 pages x 4 voices, max_workers=2)
    langs = list(DEFAULT_LANGUAGES)
    voice_langs = _voice_langs_for(langs)
    t_all = time.time()
    for key in ("cheungchau", "taio", "opera", "tram"):
        b = books[key]
        for band in ("3-6", "7-10"):
            t0 = time.time()
            vfolder = f"{key}_voice" if band == "3-6" else f"{key}_voice_7_10"
            vdir = ROOT / "generated" / vfolder
            v_pages = []
            for p in b["variants"][band]["pages"]:
                vf = dict(p["full_text"])
                vf["yue"] = vf.get("zh-TW", "")
                vi = dict(p["image_text"])
                vi["yue"] = vi.get("zh-TW", "")
                v_pages.append(
                    {
                        "page_no": p["page_no"],
                        "scene_id": p["scene_id"],
                        "branch_id": p.get("branch_id"),
                        "speaker": "narrator",
                        "full_text": vf,
                        "image_text": vi,
                    }
                )
            tool_synthesize_story_narration(
                story_json={
                    "story_id": f"{key}-{band}",
                    "theme": b["theme"],
                    "age_band": band,
                    "target_languages": voice_langs,
                    "pages": v_pages,
                },
                output_dir=str(vdir),
                languages=voice_langs,
                text_source="full_text",
                provider="openrouter",
                max_workers=2,
                progress_cb=lambda done, total, pno, vl, k=key, bd=band: (
                    _log(f"  [{k} {bd}] {done}/{total} (p{pno} {vl})") if done % 16 == 0 or done == total else None
                ),
            )
            _log(f"=== [{key} {band}] 32 MP3s DONE in {time.time()-t0:.1f}s ===")

        # Refresh 3-Stage compliance (including EPUB3 XML checks for both 3-6 and 7-10)
        epub_map = {
            f"citytales_{key}_zh-TW_3-6.epub": build_epub3_bytes(b, lang="zh-TW", age_band="3-6", static_dir=ROOT),
            f"citytales_{key}_zh-TW_7-10.epub": build_epub3_bytes(b, lang="zh-TW", age_band="7-10", static_dir=ROOT),
        }
        b["compliance"] = run_stage3_export_compliance(
            b, lang="zh-TW", age_band="3-6", static_dir=ROOT, epub_bytes_map=epub_map
        )
        assert b["compliance"]["overall_passed"], f"{key} Stage-3 compliance failed!"

    tmp = books_js.with_suffix(".js.tmp")
    tmp.write_text(f"{header} {json.dumps(books, ensure_ascii=False, indent=2)};\n}})();\n", encoding="utf-8")
    os.replace(tmp, books_js)
    _log(f"ALL DONE in {time.time()-t_all:.1f}s | WROTE {books_js} ({books_js.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
