# arXiv Research Tracker Skill

一个可本地运行、适合定时执行的 Codex Skill：从 arXiv 获取最近论文，过滤已处理条目，再由模型按自然语言研究主题做语义筛选，生成中文或英文 Markdown 研究简报。

默认配置保持为原始主题版，关注文生图、扩散模型、多模态生成、图像生成模型和视觉语言模型，不包含额外的“学科 + 兴趣”个性化排序层。

## 特点

- 只用 Python 标准库访问 arXiv Atom API，无需额外 Python 依赖。
- 抓取与模型总结分离：脚本负责可靠元数据，Codex 负责语义排序、摘要和趋势分析。
- 两阶段状态提交：只有报告成功写入后才把论文标记为已处理。
- 支持 arXiv 学科、关键词、回看天数、候选数、入选数和报告语言配置。
- 附带完全离线的单元测试，并在 Windows 与 Linux 上运行 GitHub Actions。

## 安装

需要 Python 3.10 或更高版本，以及支持 `SKILL.md` 的 Codex 环境。

克隆仓库后，把 Skill 目录复制到本机 Codex Skills 目录：

```powershell
git clone https://github.com/hyyy-hyy/arxiv-research-tracker-skill.git
cd arxiv-research-tracker-skill
$codexSkills = Join-Path $env:USERPROFILE ".codex\skills"
New-Item -ItemType Directory -Force -Path $codexSkills | Out-Null
Copy-Item -Recurse -Force ".\skills\arxiv-research-tracker" $codexSkills
```

macOS / Linux：

```bash
git clone https://github.com/hyyy-hyy/arxiv-research-tracker-skill.git
cd arxiv-research-tracker-skill
mkdir -p ~/.codex/skills
cp -R skills/arxiv-research-tracker ~/.codex/skills/
```

安装后开启一个新的 Codex 任务，使 Skill 被重新发现。

## 使用

在 Codex 中直接说：

```text
使用 $arxiv-research-tracker 获取最近 4 天与文生图、扩散模型和多模态生成相关的新论文，生成中文研究简报。
```

也可以临时覆盖条件：

```text
使用 $arxiv-research-tracker，只看 cs.CV 和 cs.LG，回看 7 天，最多精选 10 篇，报告写成中文。
```

默认情况下，候选数据、报告和去重状态写入当前项目的 `output/daily-arxiv/`，不会污染 Skill 安装目录。

## 配置

默认配置位于 [`skills/arxiv-research-tracker/assets/default-config.json`](skills/arxiv-research-tracker/assets/default-config.json)：

```json
{
  "research_topic": "文生图、扩散模型、多模态生成、图像生成模型和视觉语言模型",
  "categories": ["cs.CV", "cs.AI", "cs.LG", "cs.CL"],
  "keywords": [
    "text-to-image",
    "image generation",
    "diffusion model",
    "multimodal generation",
    "vision-language model"
  ],
  "lookback_days": 4,
  "max_results": 60,
  "max_selected": 20,
  "language": "zh-CN"
}
```

字段和命令行覆盖方式见 [`configuration.md`](skills/arxiv-research-tracker/references/configuration.md)。

## 手动测试抓取器

以下命令只抓取并生成候选元数据；最终研究简报由 Codex 根据 Skill 工作流生成。

```powershell
python skills/arxiv-research-tracker/scripts/fetch_arxiv.py `
  --config skills/arxiv-research-tracker/assets/default-config.json `
  --output-dir output/daily-arxiv `
  --state output/daily-arxiv/state/seen.json
```

抓取器会输出一行 JSON，其中包含精确的候选 JSON 和 Markdown 路径。报告成功生成后，再运行：

```powershell
python skills/arxiv-research-tracker/scripts/mark_seen.py `
  --candidates output/daily-arxiv/latest-candidates.json `
  --state output/daily-arxiv/state/seen.json `
  --report output/daily-arxiv/你的报告.md
```

## 定时执行

在 Codex Desktop 中创建一个工作日自动任务即可。推荐提示词：

```text
使用 $arxiv-research-tracker，按默认配置获取新论文并生成中文研究简报。把结果保存在当前项目的 output/daily-arxiv；如果没有新论文，也生成简短的零结果报告。
```

例如设置为每周一至周五 09:30。定时任务只负责触发 Skill；研究主题、分类和关键词仍由配置文件统一管理。

## 测试

测试使用本地 Atom fixture，不会访问 arXiv：

```bash
python -m unittest discover -s tests -v
```

## 项目结构

```text
.
├── skills/arxiv-research-tracker/  # 可安装的 Skill
├── tests/                          # 离线单元与流程测试
├── .github/workflows/tests.yml     # Windows/Linux CI
├── LICENSE
└── NOTICE
```

## 来源与许可证

本项目的工作流设计参考了 [gejifeng/daily-arxiv](https://github.com/gejifeng/daily-arxiv)。上游项目采用 MIT 许可证，其许可证副本保存在 [`upstream-license.txt`](skills/arxiv-research-tracker/references/upstream-license.txt)。

本仓库自身以 [MIT License](LICENSE) 发布。项目与 arXiv、Cornell University 或 OpenAI 无官方隶属关系。
