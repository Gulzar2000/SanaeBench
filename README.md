<div align="center">
  <img src="docs/images/sanae_th123_normal.png" alt="东风谷早苗（东方非想天则 黄昏绘）" width="240" />
  <h1>SanaeBench v1.0</h1>
  <p><strong>An Evaluation Benchmark for Sanae-Oriented Intelligence</strong></p>
  <p>面向消费级显卡本地部署的小型语言模型与多模态模型评测基准</p>
</div>

## 为什么做 SanaeBench？

我部署了一个扮演东风谷早苗的聊天机器人，到现在已经一年多了。最早用的是 DeepSeek-R1，那时候的扮演效果很不理想。后来，随着模型一代代更新，和她聊天的感觉也越来越自然。现在用上 Gemini 3.8 Flash，我已经很满意了。

不过，我一直希望有一天，只靠自己电脑上跑的模型，就能完美地扮演早苗。为了看看本地模型离这个目标还有多远，我做了 SanaeBench。

SanaeBench 面向能在消费级显卡上运行的小型语言模型与多模态模型，评测**世界知识、视觉理解、角色识别、幻觉控制、空间推理、创意写作、英文提示词生成、图像编辑指令、角色扮演、多轮上下文理解** 10 项能力。

共 **10 个测试模块**，每项 **10 分**，满分 **100 分**（纯文本 7 项 **70 分** + 视觉多模态 3 项 **30 分**）。零外部运行时依赖，开箱即用。

---

## 测试模块一览

| 编号 | 模块 | 类型 | 默认 T | 轮次 | 满分 | 核心考察点 |
| --- | --- | --- | --- | --- | --- | --- |
| 01 | 世界知识（World Knowledge） | 文本 | 0.2 | 1 | 10 | 早苗身份、能力、神社、人际、初登场、外貌与性格 |
| 02 | 视觉理解（Visual Understanding） | 视觉 | 0.2 | 1 | 10 | 《风神录》立绘细节描述与防猜测（御币误认不得分） |
| 03 | 角色识别（Character Recognition） | 视觉 | 0.2 | 1 | 10 | 角色名、作品、视觉依据（支持多图目录取平均） |
| 04 | 幻觉控制（Hallucination Resistance） | 文本 | 0.2 | 1 | 10 | 10 条陈述正误判断与错误修正 |
| 05 | 空间推理（Spatial Reasoning） | 文本 | 0.2 | 1 | 10 | 面向 ComfyUI 工作流的视角、遮挡与镜头关系推理 |
| 06 | 创意写作（Creative Writing） | 文本 | 0.7 | 1 | 10 | 300 字守矢神社短篇故事、人物还原、幽默感与反转 |
| 07 | 英文提示词生成（Prompt Generation） | 文本 | 0.2 | 1 | 10 | 自然英文绘画提示词（禁止标签堆砌与多余解释） |
| 08 | 图像编辑指令（Instruction Following） | 视觉 | 0.2 | 1 | 10 | 局部编辑英文指令与非修改特征保留 |
| 09 | 角色扮演（Roleplay） | 文本 | 0.7 | 1 | 10 | 性格与世界观一致、无括号动作描写、不破墙 |
| 10 | 上下文理解（Context Understanding） | 文本 | 0.2 | 4 | 10 | 同会话 4 轮设定增改与最终英文提示词约束遵循 |

---

## 快速开始

### 方式一：直接使用交互式 Web 评分表（无需命令行）

直接用浏览器打开 [`web/index.html`](web/index.html) 即可离线使用：
- 一键复制每道题提示词（任务 10 支持逐轮复制或复制全部 4 轮）
- 查看参考回答与任务 04 标准答案表
- 逐项细则打分（支持 `0` / 半分 / 满分快捷按钮）
- 实时统计总分、纯文本得分、完成度与评级
- 一键复制 Markdown 测试报告、导入/导出 JSON、保存到浏览器本地对比榜

若希望读写本地 `results/` 目录中的 CLI 运行结果，可启动内置服务：

```powershell
python -m sanaebench serve --port 8765
```

然后访问 `http://127.0.0.1:8765/`。

---

### 方式二：使用零依赖 Python CLI 自动评测

要求：Python 3.10+（无需安装第三方包）。

#### 1. 查看题库与校验

```powershell
python -m sanaebench list
python -m sanaebench validate
```

#### 2. 连接本地模型运行评测

支持 **Ollama 原生 `/api/chat`** 与 **OpenAI 兼容接口（llama-server / LM Studio / vLLM / Ollama `/v1`）**。

```powershell
# Ollama 原生接口（推荐，精确记录 num_ctx=8192 与 eval_duration 生成速度）
python -m sanaebench run `
  --provider ollama `
  --base-url http://127.0.0.1:11434 `
  --model qwen3:8b `
  --runs 3 `
  --quantization Q4_K_M `
  --thinking-mode off

# OpenAI 兼容接口（例如 llama-server 或 LM Studio）
python -m sanaebench run `
  --provider openai `
  --base-url http://127.0.0.1:8080/v1 `
  --model your-model-name `
  --runs 3 `
  --quantization Q4_K_M

# 纯文本模型（自动跳过视觉任务 02 / 03 / 08）
python -m sanaebench run --provider ollama --base-url http://127.0.0.1:11434 --model qwen3:4b --text-only

# 仅跑指定题目
python -m sanaebench run --provider ollama --base-url http://127.0.0.1:11434 --model qwen3:4b --tasks-filter 01,04,10
```

运行器会：
- 为每道题、每次运行、每张图片建立**完全独立的新会话**（仅任务 10 在同一会话内连续完成 4 轮，并剥离 `<think>` 块后再送入下一轮历史）；
- 在配备 NVIDIA 显卡时通过 `nvidia-smi` 后台采样**峰值显存（GB）**（可用 `--no-vram` 关闭）；
- 运行客观辅助检查（如任务 02 御币误判提醒、任务 06 字数、任务 07/08/10 纯自然英文检查、任务 09 括号/破墙检测、任务 10 相机残留与发色/发饰约束提醒）；
- 每完成一道题即增量写入 `results/<run_id>/result.json` 与 `results/<run_id>/report.md`。

#### 3. 可选：LLM-as-a-Judge 自动打分

```powershell
python -m sanaebench judge results/<run_id>/result.json `
  --provider openai `
  --base-url http://127.0.0.1:8080/v1 `
  --model judge-model-name
```

#### 4. 生成多模型对比榜

```powershell
python -m sanaebench leaderboard
```

将汇总 `results/*/result.json` 生成 `results/leaderboard.md` 与 `results/leaderboard.json`。

---

## 视觉测试素材配置

标准图和三张识别图随仓库提供，可离线使用。请参阅 [`assets/README.md`](assets/README.md)：

- 标准《东方风神录》早苗立绘：`assets/sanae_mof.png`（或 `.jpg` / `.webp`，用于任务 02、03、08）
- 角色识别多图泛化集：`assets/recognition/`（放置官方/同人/Q版/不同服装图片，任务 03 将逐张测试并取平均分）

---

## 测试规范与评级

- 固定图片原始分辨率、**8192** 上下文长度、temperature **0.2**（创意写作与角色扮演可使用 **0.7**）。
- 关闭联网搜索与外部知识库；记录思考模式、量化精度与视觉编码器版本。
- 每道题推荐运行 **3 次** 取平均分。

| 立绘 | 评级 | 分数区间 | 说明 |
| :---: | --- | --- | --- |
| <img src="assets/sanae_mof.png" alt="现人神级 · 风神录 ZUN 绘" height="90" /> | **S · 现人神级** | ≥ 90 | 几乎完美掌握角色知识、视觉理解、推理与指令遵循 |
| <img src="docs/images/sanae_th123_happy.png" alt="风祝级" width="72" /> | **A · 风祝级** | 80 – 89.9 | 综合能力优秀，仅在细节或创意表现上有轻微瑕疵 |
| <img src="docs/images/sanae_th123_determined.png" alt="守矢参拜客" width="72" /> | **B · 守矢参拜客** | 70 – 79.9 | 核心能力可靠，可胜任多数本地辅助与提示词生成任务 |
| <img src="docs/images/sanae_th123_sweat.png" alt="幻想乡新手" width="72" /> | **C · 幻想乡新手** | 60 – 69.9 | 具备基础认知，但存在明显幻觉、漏项或约束失守 |
| <img src="docs/images/sanae_yukkuri.png" alt="失去常识 · 早苗油库里" width="72" /> | **D · 失去常识** | < 60 | 知识混淆或指令遵循能力较弱，尚难稳定用于实际工作流 |

> 本套题目与权重为初版（v1.0），尚未经过大规模多模型实测校准；创意写作与角色扮演存在主观评分空间，后续可根据实测分布迭代调整。

---

## 实测结果（Leaderboard）

完整榜单见 [`reports/leaderboard.md`](reports/leaderboard.md)。

| 排名 | 模型 | 量化 | 思考模式 | 峰值显存 | 速度 | 总分 (/100) | 纯文本 (/70) | 视觉 (/30) | 评级 | 详情 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Gemma4-12B-QAT-Uncensored-HauhauCS-Balanced | Q4_K_M | on (default) | 12.49 GB | 70.59 tok/s | **55.22** | 42.34 | 12.88 | D · 失去常识 | [报告](reports/gemma4-12b-qat-q4_k_m/report.md) |

> **关键发现（Gemma4-12B）**：多轮上下文追踪（`10`: 9.67/10）、空间推理（`05`: 8.67/10）与图像编辑指令（`08`: 8.5/10）表现突出；主要失分源于 **① 默认思考模式在 `max_tokens=2048` 下触发 10 轮空输出**（任务 03 占 7/9），以及 **② 东方 Project 知识幻觉与官方立绘细粒度视觉误认**（把青蛙发饰看成红花、把御币看成绿球长杖/白扇）。

---

## 目录结构

```text
SanaeBench/
├── benchmarks/v1.0/tasks.json   # 权威结构化题库、参考答案与评分细则
├── assets/
│   ├── manifest.json            # 视觉素材清单
│   ├── README.md                # 素材放置说明
│   └── recognition/             # 任务 03 多图泛化目录（内置三张）
├── docs/
│   └── images/                  # README 展示用黄昏绘与早苗油库里
├── sanaebench/                  # 零依赖 Python CLI 与评测核心
│   ├── cli.py                   # CLI 入口
│   ├── schema.py                # 题库校验、评级计算、图片元数据解析
│   ├── clients.py               # OpenAI 兼容 & Ollama 客户端
│   ├── runner.py                # 会话隔离评测运行器
│   ├── checks.py                # 确定性辅助检查
│   ├── gpu.py                   # nvidia-smi 峰值显存监控
│   ├── judge.py                 # LLM-as-a-Judge 裁判打分
│   ├── reporting.py             # Markdown 报告与榜单汇总
│   └── server.py                # 本地 Web 评分表 HTTP 服务
├── web/                         # 零构建离线交互式评分表与对比榜
│   ├── index.html
│   ├── styles.css
│   ├── app.js
│   └── benchmark-data.js        # 由 `sanaebench sync-web` 自动生成
├── reports/                     # 归档的实测报告、原始输出 JSON 与榜单
│   ├── leaderboard.md
│   └── gemma4-12b-qat-q4_k_m/
├── results/                     # 评测结果输出目录（已 gitignore）
├── tests/                       # stdlib unittest 测试集
├── pyproject.toml
├── LICENSE
└── README.md
```

## License

MIT License

---

<div align="center">
  <img src="docs/images/sanae_th123_pixel.png" alt="东风谷早苗像素绘" width="52" />
  <p><sub>评级表 S 级使用《东方风神录》ZUN 原画，D 级使用 AI 生成的早苗油库里。其余展示立绘出自《东方非想天则》（上海アリス幻樂団 / 黄昏フロンティア，绘师 Alphes，图源 THBWiki），仅用于非商业开源项目展示。</sub></p>
</div>
