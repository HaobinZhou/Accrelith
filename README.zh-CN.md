<p align="center"><img src="council/accrelith/assets/logo.png" width="88" height="88" alt="Accrelith 岩层标志"></p>
<h1 align="center">Accrelith</h1>
<p align="center"><strong>让这一次研究，成为下一次的起点。</strong></p>
<p align="center"><a href="README.md">English</a> · <a href="#开始使用">开始使用</a> · <a href="skills/accrelith/references/results.md">正式结果</a></p>

Accrelith 是一套给研究者和 Codex 使用的开源工具。Codex 查文献、开展分析、核对计算。研究者确认方案，敲定正式结果。项目留下做过的决定、可信的结果，以及下一次还能用的方法。

## 一句话敲定正式结果

假设你正在研究种子的发芽率。Codex 已生成了一张候选图，你想先核对分母。

> **你**　没有发芽的种子也算进分母了吗？<br>
> **Codex**　算进去了。这次播种 120 粒，84 粒发芽，图中的 70% 来自这次运行的原始计数。<br>
> **你**　把这个定为最终结果。

Accrelith 更新正式结果索引，保留上一版和本次核对记录。之后写报告时，可以从这张图找到对应的研究方案、分析代码和原始估计。

## 一次研究留下什么

| | 项目中可以找到的东西 |
| --- | --- |
| **Protocol · 方案** | 你确认的研究设计、关键定义，以及支持这些选择的文献。 |
| **Results · 结果** | 一次分析的估计、图表、诊断与验证，以及你选定的正式版本。 |
| **Standards · 方法** | 可以再次使用的工作方法和经过测试的检查脚本。 |
| **Memory · 认识** | 值得保留的经验、放弃过的方向，以及当时做决定的理由。 |

## 开始使用

用 GitHub 的 **Code** 按钮克隆本仓库，在仓库目录运行以下命令。需要 Git 和 uv。

```sh
uv run --python 3.12 scripts/install.py --python 3.12 --skill-dir "$HOME/.agents/skills"
```

在自己的研究项目里打开 Codex，说「用 `$accrelith` 管理这个项目」。已有安装可以沿用原来的 Skill 目录。Windows 需要允许创建目录符号链接。

拉取仓库后即可阅读[写作 Standard](council/accrelith/public_standards/STANDARD-WRITING.md)。按上一步安装后，在仓库目录运行 `python skills/accrelith/scripts/accrelith.py standards search STANDARD-WRITING` 即可检索全文，无需配置 Obsidian。

Accrelith 1.0.0 创建的项目使用 `accrelith:v1`。历史 OppenCouncil v5 项目继续使用 `oppencouncil:v5`，原有方案、决定和结果可以直接读取。[升级说明](docs/migration.md)

## 名字的来历

*Accretion* 是吸积，*lithos* 是石头。天体在吸积中增长，一套研究方法也在一次次工作中逐渐成形。*Intelligence through accumulation.* 智能源于积累。

[工作台](council/README.md) · [MCP 接入](mcp/README.md) · [Skill](skills/accrelith/SKILL.md) · [MIT 许可证](LICENSE)
