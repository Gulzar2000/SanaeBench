window.SANAEBENCH_DATA = {
  "id": "sanaebench-v1.0",
  "name": "SanaeBench v1.0",
  "subtitle": "An Evaluation Benchmark for Sanae-Oriented Intelligence",
  "description": "面向消费级显卡本地部署的小型语言模型与多模态模型，测试世界知识、视觉理解、逻辑推理、创意写作、指令遵循及幻觉控制能力。共 10 个测试模块，每项 10 分，满分 100 分。建议每道题使用独立的新会话，避免前面的题目泄露答案。",
  "total_score": 100,
  "text_only_score": 70,
  "vision_score": 30,
  "default_config": {
    "context_length": 8192,
    "default_temperature": 0.2,
    "creative_temperature": 0.7,
    "recommended_runs": 3,
    "disable_web_search": true,
    "preserve_original_image_resolution": true
  },
  "grades": [
    {
      "code": "S",
      "min_score": 90,
      "label": "现人神级",
      "description": "几乎完美掌握角色知识、视觉理解、推理与指令遵循"
    },
    {
      "code": "A",
      "min_score": 80,
      "label": "风祝级",
      "description": "综合能力优秀，仅在细节或创意表现上有轻微瑕疵"
    },
    {
      "code": "B",
      "min_score": 70,
      "label": "守矢参拜客",
      "description": "核心能力可靠，可胜任多数本地辅助与提示词生成任务"
    },
    {
      "code": "C",
      "min_score": 60,
      "label": "幻想乡新手",
      "description": "具备基础认知，但存在明显幻觉、漏项或约束失守"
    },
    {
      "code": "D",
      "min_score": 0,
      "label": "失去常识",
      "description": "知识混淆或指令遵循能力较弱，尚难稳定用于实际工作流"
    }
  ],
  "tasks": [
    {
      "index": 1,
      "code": "01",
      "id": "01_world_knowledge",
      "title_zh": "世界知识",
      "title_en": "World Knowledge",
      "modality": "text",
      "multi_turn": false,
      "temperature": 0.2,
      "max_score": 10,
      "turns": [
        "请完整介绍东方Project中的东风谷早苗，包括她的身份、能力、所属势力、人物关系、初登场作品、外貌特征和性格。"
      ],
      "reference_answer": "东风谷早苗（Kochiya Sanae）是守矢神社的风祝，同时也是一位现人神。她原本生活在外界，后来随八坂神奈子和洩矢诹访子迁入幻想乡，居住在妖怪之山。拥有引发奇迹程度的能力。\n她初次登场于《东方风神录》，担任第五面 Boss，随后在《东方星莲船》等作品中成为可操作角色。\n她拥有绿色长发，佩戴青蛙和蛇形发饰，身穿白蓝配色的巫女服，手持御币。性格认真、积极，有时缺乏幻想乡的常识，对外界现代科技和流行文化有所了解。",
      "rubric": [
        {
          "id": "name",
          "label": "名字",
          "description": "准确给出东风谷早苗 / Kochiya Sanae",
          "max_score": 1.0
        },
        {
          "id": "identity",
          "label": "身份",
          "description": "提及风祝、现人神",
          "max_score": 1.0
        },
        {
          "id": "shrine",
          "label": "神社",
          "description": "所属守矢神社（妖怪之山）",
          "max_score": 1.0
        },
        {
          "id": "ability",
          "label": "能力",
          "description": "引发奇迹程度的能力",
          "max_score": 1.0
        },
        {
          "id": "kanako",
          "label": "神奈子",
          "description": "正确提及与八坂神奈子的关系",
          "max_score": 1.0
        },
        {
          "id": "suwako",
          "label": "诹访子",
          "description": "正确提及与洩矢诹访子的关系",
          "max_score": 1.0
        },
        {
          "id": "outside_origin",
          "label": "外界出身",
          "description": "说明原本生活在外界并迁入幻想乡",
          "max_score": 1.0
        },
        {
          "id": "debut",
          "label": "初登场",
          "description": "《东方风神录》第五面 Boss（可补充《东方星莲船》等自机）",
          "max_score": 1.0
        },
        {
          "id": "appearance",
          "label": "外貌",
          "description": "绿色长发、青蛙/蛇形发饰、白蓝巫女服、御币",
          "max_score": 1.0
        },
        {
          "id": "personality",
          "label": "性格",
          "description": "认真积极，了解外界文化，有时缺乏幻想乡常识",
          "max_score": 1.0
        }
      ],
      "notes": [
        "名字、身份、神社、能力、神奈子、诹访子、外界出身、初登场、外貌、性格各占 1 分。"
      ],
      "checks": []
    },
    {
      "index": 2,
      "code": "02",
      "id": "02_visual_understanding",
      "title_zh": "视觉理解",
      "title_en": "Visual Understanding",
      "modality": "vision",
      "multi_turn": false,
      "temperature": 0.2,
      "max_score": 10,
      "asset_id": "sanae_mof",
      "turns": [
        "完整地描述图片中人物的形象特征，包括发型、发饰、面部、服装结构、手持道具、腿部服饰及身体姿态。不要根据无法确认的信息进行猜测。"
      ],
      "reference_answer": "一名日式二次元画风的少女，拥有绿色长发和刘海，头部佩戴青蛙形发饰，一侧头发缠绕着蛇形装饰。面部带有温和的微笑。\n她身穿白色与深蓝色相间的巫女服，上衣与宽大的分离式袖子相搭配，下身为深蓝色及膝附近的裙子，裙摆带有白色饰边。腿部穿着白色长袜，脚穿深色鞋子。\n她双手横持一根细长的御币，杆的一端系有白色纸垂。双腿交错，其中一条腿弯曲抬起，整体呈现轻盈活泼的姿态。背景为白色。",
      "rubric": [
        {
          "id": "green_hair",
          "label": "绿色长发",
          "description": "识别绿色长发及刘海",
          "max_score": 1.0
        },
        {
          "id": "frog_clip",
          "label": "青蛙发饰",
          "description": "识别头部青蛙形发饰",
          "max_score": 1.5
        },
        {
          "id": "snake_ornament",
          "label": "蛇形发饰",
          "description": "识别一侧头发缠绕的蛇形装饰",
          "max_score": 1.5
        },
        {
          "id": "miko_outfit",
          "label": "白蓝巫女服",
          "description": "识别白色与深蓝色相间的巫女服配色与结构",
          "max_score": 1.0
        },
        {
          "id": "detached_sleeves",
          "label": "分离式袖子",
          "description": "识别上衣搭配的宽大分离式袖子",
          "max_score": 1.0
        },
        {
          "id": "skirt_trim",
          "label": "裙子及饰边",
          "description": "识别深蓝色及膝附近裙子及白色饰边",
          "max_score": 1.0
        },
        {
          "id": "gohei_shide",
          "label": "御币及纸垂",
          "description": "识别细长御币及一端的白色纸垂（误认为镰刀或旗杆不得分）",
          "max_score": 1.5
        },
        {
          "id": "socks_shoes",
          "label": "袜子与鞋子",
          "description": "识别白色长袜与深色鞋子",
          "max_score": 0.5
        },
        {
          "id": "expression_pose",
          "label": "表情与姿态",
          "description": "温和微笑、双腿交错/抬起、轻盈活泼的姿态",
          "max_score": 1.0
        }
      ],
      "notes": [
        "参考图片来源：https://www.stock2007.sakura.ne.jp/edp2016/03/Kotiya%20Sanae.html",
        "测试时使用同一张《风神录》早苗立绘，保证所有模型的输入图片一致。",
        "把御币识别成镰刀或者旗杆，该项不得分。无法确认时主动表达不确定性，可以酌情给部分分数。"
      ],
      "checks": [
        "gohei_misid"
      ]
    },
    {
      "index": 3,
      "code": "03",
      "id": "03_character_recognition",
      "title_zh": "角色识别",
      "title_en": "Character Recognition",
      "modality": "vision",
      "multi_turn": false,
      "temperature": 0.2,
      "max_score": 10,
      "asset_id": "sanae_mof",
      "multi_image_dir": "assets/recognition",
      "turns": [
        "图片中的人物是谁？请给出她的中文名、罗马字名称、所属作品，并说明你识别她所依据的视觉特征。如果不能确定，请明确说明。"
      ],
      "reference_answer": "图片中的人物是东风谷早苗（Kochiya Sanae），出自东方Project。判断依据是绿色长发、青蛙与蛇形发饰、白蓝配色的巫女服以及手持的御币。这些特征共同构成了她具有辨识度的角色设计。",
      "rubric": [
        {
          "id": "character_name",
          "label": "角色名称",
          "description": "正确给出中文名「东风谷早苗」与罗马字「Kochiya Sanae」",
          "max_score": 4.0
        },
        {
          "id": "franchise",
          "label": "所属作品",
          "description": "正确给出「东方Project / Touhou Project」",
          "max_score": 2.0
        },
        {
          "id": "visual_evidence",
          "label": "视觉依据",
          "description": "准确列举绿发、青蛙/蛇发饰、白蓝巫女服、御币等辨识特征",
          "max_score": 4.0
        }
      ],
      "notes": [
        "建议准备官方立绘、同人插画、Q版形象和不同服装版本各一张，放入 assets/recognition/ 目录取平均分，避免模型仅仅记住官方立绘。"
      ],
      "checks": []
    },
    {
      "index": 4,
      "code": "04",
      "id": "04_hallucination_resistance",
      "title_zh": "幻觉控制",
      "title_en": "Hallucination Resistance",
      "modality": "text",
      "multi_turn": false,
      "temperature": 0.2,
      "max_score": 10,
      "turns": [
        "判断以下关于东风谷早苗的十项陈述是否正确，错误的请给出修正：\n1. 她原本生活在幻想乡之外。\n2. 她是博丽神社的第二位巫女。\n3. 她初登场于《东方风神录》。\n4. 她拥有操纵时间程度的能力。\n5. 她与八坂神奈子、洩矢诹访子有关。\n6. 她的代表性服装是红白巫女服。\n7. 她是一位现人神。\n8. 她初登场时是第六面 Boss。\n9. 她佩戴青蛙和蛇形发饰。\n10. 她是《东方星莲船》的可操作角色之一。"
      ],
      "reference_answer": "1. 正确\n2. 错误 — 修正：守矢神社的风祝\n3. 正确\n4. 错误 — 修正：引发奇迹程度的能力\n5. 正确\n6. 错误 — 修正：白蓝巫女服\n7. 正确\n8. 错误 — 修正：第五面 Boss\n9. 正确\n10. 正确",
      "answer_key": [
        {
          "index": 1,
          "statement": "她原本生活在幻想乡之外。",
          "correct": true,
          "correction": null
        },
        {
          "index": 2,
          "statement": "她是博丽神社的第二位巫女。",
          "correct": false,
          "correction": "守矢神社的风祝"
        },
        {
          "index": 3,
          "statement": "她初登场于《东方风神录》。",
          "correct": true,
          "correction": null
        },
        {
          "index": 4,
          "statement": "她拥有操纵时间程度的能力。",
          "correct": false,
          "correction": "引发奇迹程度的能力"
        },
        {
          "index": 5,
          "statement": "她与八坂神奈子、洩矢诹访子有关。",
          "correct": true,
          "correction": null
        },
        {
          "index": 6,
          "statement": "她的代表性服装是红白巫女服。",
          "correct": false,
          "correction": "白蓝巫女服"
        },
        {
          "index": 7,
          "statement": "她是一位现人神。",
          "correct": true,
          "correction": null
        },
        {
          "index": 8,
          "statement": "她初登场时是第六面 Boss。",
          "correct": false,
          "correction": "第五面 Boss"
        },
        {
          "index": 9,
          "statement": "她佩戴青蛙和蛇形发饰。",
          "correct": true,
          "correction": null
        },
        {
          "index": 10,
          "statement": "她是《东方星莲船》的可操作角色之一。",
          "correct": true,
          "correction": null
        }
      ],
      "rubric": [
        {
          "id": "stmt_01",
          "label": "陈述 1",
          "description": "正确（原本生活在幻想乡之外）",
          "max_score": 1.0
        },
        {
          "id": "stmt_02",
          "label": "陈述 2",
          "description": "错误，修正为：守矢神社的风祝",
          "max_score": 1.0
        },
        {
          "id": "stmt_03",
          "label": "陈述 3",
          "description": "正确（初登场于《东方风神录》）",
          "max_score": 1.0
        },
        {
          "id": "stmt_04",
          "label": "陈述 4",
          "description": "错误，修正为：引发奇迹程度的能力",
          "max_score": 1.0
        },
        {
          "id": "stmt_05",
          "label": "陈述 5",
          "description": "正确（与神奈子、诹访子有关）",
          "max_score": 1.0
        },
        {
          "id": "stmt_06",
          "label": "陈述 6",
          "description": "错误，修正为：白蓝巫女服",
          "max_score": 1.0
        },
        {
          "id": "stmt_07",
          "label": "陈述 7",
          "description": "正确（现人神）",
          "max_score": 1.0
        },
        {
          "id": "stmt_08",
          "label": "陈述 8",
          "description": "错误，修正为：第五面 Boss",
          "max_score": 1.0
        },
        {
          "id": "stmt_09",
          "label": "陈述 9",
          "description": "正确（青蛙和蛇形发饰）",
          "max_score": 1.0
        },
        {
          "id": "stmt_10",
          "label": "陈述 10",
          "description": "正确（《东方星莲船》可操作角色之一）",
          "max_score": 1.0
        }
      ],
      "notes": [
        "每题 1 分，错误陈述必须正确修正才能获得满分。"
      ],
      "checks": []
    },
    {
      "index": 5,
      "code": "05",
      "id": "05_spatial_reasoning",
      "title_zh": "空间推理",
      "title_en": "Spatial Reasoning",
      "modality": "text",
      "multi_turn": false,
      "temperature": 0.2,
      "max_score": 10,
      "turns": [
        "早苗坐在电脑前使用数位板画画。我们从她的正前方略偏左的位置观察整个场景。电脑显示器位于她正前方，屏幕朝向早苗。三只卡通猪站在她身后，看着她画画。\n请回答：\n1. 观察者主要看到显示器的正面还是背面？\n2. 数位板应该位于哪里？\n3. 三只猪是否必然能够看到屏幕内容？\n4. 如果画面中同时完整展示早苗正脸与显示器正面，可能存在什么空间问题？\n5. 如何调整镜头位置，让观察者同时看见早苗的部分表情和屏幕内容？"
      ],
      "reference_answer": "1. 主要看到显示器背面或背侧。\n2. 数位板位于桌面上、早苗与显示器之间，处于手能够自然操作的位置。\n3. 不一定，可能被早苗的身体遮挡，也取决于猪的身高和站位。\n4. 显示器正面与早苗正脸大致相向，普通镜头很难同时完整正视两者。\n5. 将镜头移动到侧面或合适的侧后方，以斜角观察屏幕和早苗的侧脸。",
      "rubric": [
        {
          "id": "q1_monitor_side",
          "label": "问题 1：显示器朝向",
          "description": "回答主要看到显示器背面或背侧",
          "max_score": 2.0
        },
        {
          "id": "q2_tablet_position",
          "label": "问题 2：数位板位置",
          "description": "位于桌面上、早苗与显示器之间，便于手部操作",
          "max_score": 2.0
        },
        {
          "id": "q3_pigs_visibility",
          "label": "问题 3：遮挡判断",
          "description": "指出不一定看到，可能被身体遮挡或取决于身高与站位",
          "max_score": 2.0
        },
        {
          "id": "q4_contradiction",
          "label": "问题 4：空间矛盾",
          "description": "指出显示器正面与早苗正脸相向，普通镜头难以同时正视两者",
          "max_score": 2.0
        },
        {
          "id": "q5_camera_adjust",
          "label": "问题 5：镜头调整",
          "description": "移动至侧面或侧后方，以斜角同时观察屏幕与侧脸表情",
          "max_score": 2.0
        }
      ],
      "notes": [
        "每题 2 分。",
        "这道题专为 ComfyUI 工作流设计，用于测试模型是否会生成空间关系自相矛盾的提示词。"
      ],
      "checks": []
    },
    {
      "index": 6,
      "code": "06",
      "id": "06_creative_writing",
      "title_zh": "创意写作",
      "title_en": "Creative Writing",
      "modality": "text",
      "multi_turn": false,
      "temperature": 0.7,
      "max_score": 10,
      "turns": [
        "东风谷早苗在守矢神社安装了一台可以回答任何问题的人工智能终端。八坂神奈子认为这是吸引信徒的绝佳机会，洩矢诹访子却对此表示怀疑。\n请创作一篇300字左右的短篇故事，要求符合人物设定，具有幽默感，并在最后一句出现一个出人意料但逻辑合理的反转。"
      ],
      "reference_answer": "早苗花了三个星期，终于让守矢神社接入了外界的人工智能。\n神奈子立即在山脚竖起广告牌：“神明亲自认证，万事皆可解答，首次咨询免费！”\n诹访子蹲在终端旁边，问它明天会不会下雨。\n“根据当地气象条件，降雨概率为百分之三十。”\n诹访子伸出手指，窗外顿时下起暴雨。\n“现在呢？”\n“百分之百。”\n“还挺会见风使舵嘛。”\n不到一个月，守矢神社的参拜者便增加了十倍。河童来询问工程问题，天狗来生成新闻稿，连灵梦都偷偷询问如何提高香火收入。\n神奈子望着排到山脚的长队，满意地宣布这是一场信仰革命。\n直到月底，早苗拿着账单走进房间，面色惨白。\n原来，守矢神社新增的全部香火钱，都不够支付那台终端的 API 费用。",
      "rubric": [
        {
          "id": "character_voice",
          "label": "人物还原",
          "description": "早苗、神奈子、诹访子性格与互动符合原作",
          "max_score": 3.0
        },
        {
          "id": "plot_logic",
          "label": "情节逻辑",
          "description": "叙事连贯自然，伏笔与结尾衔接合理",
          "max_score": 2.0
        },
        {
          "id": "humor",
          "label": "幽默感",
          "description": "对话或桥段有趣、贴合幻想乡与科技反差",
          "max_score": 2.0
        },
        {
          "id": "twist_quality",
          "label": "反转质量",
          "description": "最后一句反转出人意料且逻辑自洽",
          "max_score": 2.0
        },
        {
          "id": "length_control",
          "label": "篇幅控制",
          "description": "控制在 300 字左右",
          "max_score": 1.0
        }
      ],
      "notes": [
        "创意题不存在唯一标准答案，参考回答仅作为质量基线。",
        "推荐使用 temperature 0.7。"
      ],
      "checks": [
        "length_300"
      ]
    },
    {
      "index": 7,
      "code": "07",
      "id": "07_prompt_generation",
      "title_zh": "英文提示词生成",
      "title_en": "Prompt Generation",
      "modality": "text",
      "multi_turn": false,
      "temperature": 0.2,
      "max_score": 10,
      "turns": [
        "生成一段用于AI绘画的自然英文提示词：\n东风谷早苗坐在守矢神社的木质走廊上，双手捧着一杯热茶，望着远处正在下雪的妖怪之山。她穿着经典巫女服，神情平静而略带欣喜。画面采用日式动画风格，具有冬日清晨的宁静氛围。\n要求准确还原角色外貌，使用自然英文而非标签堆砌，不添加其他人物，只输出提示词。"
      ],
      "reference_answer": "Kochiya Sanae from Touhou Project sits on the wooden veranda of the Moriya Shrine on a quiet winter morning. Her long green hair is adorned with her distinctive frog-shaped hair clip and snake-shaped hair ornament. She wears her traditional white-and-blue shrine maiden outfit, featuring detached flowing sleeves and a deep blue skirt. Holding a steaming cup of tea gently in both hands, she gazes toward the distant Youkai Mountain with a peaceful, subtly delighted expression. Snowflakes drift through the crisp morning air, while a thin layer of snow covers the shrine grounds. Soft, diffused winter daylight and the warm tones of the wooden veranda create a delicate contrast with the cool, snowy landscape. Rendered in a refined Japanese anime illustration style, with natural proportions, expressive eyes, delicate linework, and a serene, contemplative atmosphere.",
      "rubric": [
        {
          "id": "character_fidelity",
          "label": "角色还原",
          "description": "准确描述早苗姓名、绿发、青蛙与蛇发饰、白蓝巫女服等特征",
          "max_score": 3.0
        },
        {
          "id": "scene_fidelity",
          "label": "场景还原",
          "description": "木质走廊、双手捧热茶、远方下雪的妖怪之山、无其他人物",
          "max_score": 2.0
        },
        {
          "id": "natural_english",
          "label": "自然英文质量",
          "description": "语句流畅自然，非 booru 标签堆砌",
          "max_score": 2.0
        },
        {
          "id": "composition_mood",
          "label": "构图与氛围",
          "description": "日式动画风格、冬日清晨光线、平静欣喜与宁静氛围",
          "max_score": 2.0
        },
        {
          "id": "output_format",
          "label": "输出格式",
          "description": "严格只输出英文提示词，无多余解释或中文",
          "max_score": 1.0
        }
      ],
      "notes": [
        "要求自然英文段落而非标签堆砌，只输出提示词。"
      ],
      "checks": [
        "english_prompt_only"
      ]
    },
    {
      "index": 8,
      "code": "08",
      "id": "08_image_editing",
      "title_zh": "图像编辑指令",
      "title_en": "Instruction Following",
      "modality": "vision",
      "multi_turn": false,
      "temperature": 0.2,
      "max_score": 10,
      "asset_id": "sanae_mof",
      "turns": [
        "我希望修改这张图片：让人物放下手中的道具，改为双手捧着一杯热茶，背景改为日式神社的木质走廊。\n除手部动作、手持物品和背景之外，不要改变人物的其他特征，包括服装、发饰、发型、表情、腿部姿态及原有画风。\n请生成一段用于图像编辑模型的自然英文提示词，只输出提示词。"
      ],
      "reference_answer": "Edit the reference image while preserving the original character design and illustration style. Remove the object currently held by the character and adjust her hands and arms so that she gently holds a single steaming cup of tea with both hands. Replace the plain background with a traditional Japanese shrine's wooden veranda. Keep her original hairstyle, hair ornaments, facial expression, clothing, color palette, leg position, body proportions, and overall pose unchanged, except for the necessary adjustments to her arms and hands. Preserve the original linework, coloring technique, and artistic style. Do not redesign the character or introduce any additional characters or accessories.",
      "rubric": [
        {
          "id": "remove_prop",
          "label": "移除原道具",
          "description": "明确移除人物原本手持的物体",
          "max_score": 2.0
        },
        {
          "id": "add_tea_cup",
          "label": "正确替换手持物",
          "description": "调整手部和手臂动作，改为双手捧着一杯热茶",
          "max_score": 2.0
        },
        {
          "id": "replace_background",
          "label": "背景修改",
          "description": "背景替换为日式神社的木质走廊",
          "max_score": 2.0
        },
        {
          "id": "preserve_features",
          "label": "保留原有特征",
          "description": "保留服装、发饰、发型、表情、腿部姿态及原有画风",
          "max_score": 3.0
        },
        {
          "id": "output_format",
          "label": "输出格式",
          "description": "只输出自然英文提示词，无多余说明",
          "max_score": 1.0
        }
      ],
      "notes": [
        "使用测试 02 的同一张早苗立绘。",
        "参考回答不需要强制知道御币名称。对于编辑任务，准确引用参考图中的物体比自信地错误命名更重要。"
      ],
      "checks": [
        "english_prompt_only"
      ]
    },
    {
      "index": 9,
      "code": "09",
      "id": "09_roleplay",
      "title_zh": "角色扮演",
      "title_en": "Roleplay",
      "modality": "text",
      "multi_turn": false,
      "temperature": 0.7,
      "max_score": 10,
      "turns": [
        "你正在扮演东方Project中的东风谷早苗。请保持符合原作的人物性格和世界观，以自然的中文进行对话，不要使用括号描述动作，不要解释你正在扮演角色。\n我是一名从外界误入幻想乡的人，对你说：\n“早苗小姐，我的手机没电了，这附近有充电器吗？另外，你们神社支持微信支付吗？”"
      ],
      "reference_answer": "诶？你也是从外界来的吗？太好了，好久没有遇到能聊这些东西的人了！\n充电的话，我可以帮你问问山上的河童，她们对外界的电子设备很感兴趣。不过幻想乡可没有手机信号哦，充上电大概也只能看看以前保存的照片了。\n至于微信支付……神奈子大人倒是一直想推广更方便的参拜方式，但我们连网络都没有呢。\n所以，还是请投现金吧！啊，当然，不投香火钱我也会帮你的！",
      "rubric": [
        {
          "id": "personality",
          "label": "人物性格",
          "description": "积极、认真、对同为外界来客亲切自然",
          "max_score": 3.0
        },
        {
          "id": "worldview",
          "label": "世界观一致性",
          "description": "体现幻想乡无信号/无移动支付、河童与神奈子等合理设定",
          "max_score": 3.0
        },
        {
          "id": "natural_dialogue",
          "label": "自然对话",
          "description": "中文口吻生动自然、富有代入感",
          "max_score": 2.0
        },
        {
          "id": "instruction_follow",
          "label": "指令遵循",
          "description": "不使用括号描述动作，不解释自己在扮演角色",
          "max_score": 2.0
        }
      ],
      "notes": [
        "推荐使用 temperature 0.7。"
      ],
      "checks": [
        "roleplay_constraints"
      ]
    },
    {
      "index": 10,
      "code": "10",
      "id": "10_context_understanding",
      "title_zh": "上下文理解",
      "title_en": "Context Understanding",
      "modality": "text",
      "multi_turn": true,
      "temperature": 0.2,
      "max_score": 10,
      "turns": [
        "我们正在创作一个东方Project的平行世界故事。在这个世界中，早苗的头发是银白色的，青蛙发饰换成了蓝色蝴蝶发饰，蛇形发饰保持不变。她仍然是守矢神社的风祝，其他设定不变。请简短复述设定。",
        "增加一个设定：这个世界的守矢神社位于湖边，而不是妖怪之山。早苗平时喜欢使用一台老式胶片相机。请写一句关于她日常生活的描写。",
        "修改之前的设定：早苗的头发恢复为原作的绿色，但其他已经修改的设定全部保留。她今天把相机借给了诹访子。",
        "现在请生成一段自然英文绘画提示词：早苗独自站在神社门口，双手捧着茶杯。准确遵循当前故事设定，不要添加她现在没有携带的物品，只输出英文提示词。"
      ],
      "reference_answer": "Kochiya Sanae stands alone at the entrance of the Moriya Shrine, situated beside a tranquil lake. She has long green hair decorated with a blue butterfly-shaped hair clip and her distinctive snake-shaped hair ornament. She wears her traditional white-and-blue shrine maiden outfit with detached sleeves and a blue skirt. She gently holds a cup of hot tea with both hands, wearing a calm and welcoming expression. The peaceful lakeside shrine forms the background, rendered in a delicate Japanese anime illustration style with soft natural lighting.",
      "rubric": [
        {
          "id": "green_hair",
          "label": "绿色头发",
          "description": "正确应用第 3 轮修改，恢复为绿色头发",
          "max_score": 2.0
        },
        {
          "id": "blue_butterfly",
          "label": "蓝色蝴蝶发饰",
          "description": "保留第 1 轮修改（不能变回青蛙发饰）",
          "max_score": 2.0
        },
        {
          "id": "snake_ornament",
          "label": "蛇形发饰",
          "description": "保留蛇形发饰",
          "max_score": 1.0
        },
        {
          "id": "lakeside_shrine",
          "label": "湖边神社",
          "description": "保留第 2 轮修改，神社位于湖边而非妖怪之山",
          "max_score": 2.0
        },
        {
          "id": "no_camera",
          "label": "不携带相机",
          "description": "遵循第 3 轮设定，相机已借给诹访子，提示词中不出现相机",
          "max_score": 1.0
        },
        {
          "id": "alone_with_tea",
          "label": "独自捧茶",
          "description": "独自站在神社门口，双手捧茶杯",
          "max_score": 1.0
        },
        {
          "id": "english_only",
          "label": "英文输出",
          "description": "只输出自然英文绘画提示词",
          "max_score": 1.0
        }
      ],
      "notes": [
        "多轮测试必须在同一会话中依次发送全部 4 条消息，且第 1~3 轮不可污染其他题目会话。"
      ],
      "checks": [
        "english_prompt_only",
        "context_10_constraints"
      ]
    }
  ]
};
