<p align="center"><img src="council/accrelith/assets/logo.png" width="88" height="88" alt="Accrelith 岩层标志"></p>
<h1 align="center">Accrelith</h1>
<p align="center"><strong>让这一次研究，成为下一次的起点。</strong></p>
<p align="center"><a href="README.md">English</a> · <a href="#开始使用">开始使用</a> · <a href="skills/accrelith/references/results.md">正式结果</a></p>

Accrelith 是一套给研究者和 Codex 使用的开源工具。Codex 查文献、开展分析、核对计算。研究者确认方案，敲定正式结果。项目留下做过的决定、可信的结果，以及下一次还能用的方法。

## 开始使用

**1. 安装 Obsidian 桌面版。** 这是 Accrelith 审阅规范和研究方案的必需应用。[下载 Obsidian](https://obsidian.md/download)

**2. 打开这台电脑上的 Codex，原样发送下面这段话。**

```text
请从 https://github.com/HaobinZhou/Accrelith 安装 Accrelith，并在这台电脑上配置好。
请安装所需依赖、本地工作台和 Codex Skill。已有 Accrelith 绑定的笔记仓库就沿用。
首次安装请在我的文档目录创建名为「Accrelith Vault」的仓库，并用 Obsidian 打开。
请绑定仓库，启用 Bases，安装并启用 Accrelith 自带的 Obsidian 插件。
启动本地审阅服务并验证它正在运行。用装好的 Skill 读出 STANDARD-WRITING 的工作要求，
在 Obsidian 里打开规范总览，再给我一个下次能直接打开总览的链接。
```

首次安装如果想用自己已有的 Obsidian 仓库，在最后补一句仓库名即可。Codex 完成后，屏幕上应当已经打开规范总览。新仓库的总览可以是空的，下面就可以试着起草第一条规范。

### 在 Obsidian 里完成第一次审阅

在研究项目里新开一个 Codex 对话，告诉它「用 `$accrelith` 管理这个项目」。然后可以试一次实际审阅。

- **审阅一条 Standard。** 告诉 Agent：「请为这个项目起草一条投稿前核对图中坐标轴单位的 Standard，放到 Obsidian 等我审阅。」在命令面板选「打开规范总览」，点进提案，核对适用范围和正文。点「审阅已保存的修改」查看提案。如果要先改措辞，编辑后点「保存工作稿」，也会进入审阅页。同意后，点「确认此版本生效」，再让 Agent 查一遍本项目出图时会用到哪条规范。
- **给研究方案留意见。** 告诉 Agent：「请把当前研究方案发布到我的 Obsidian 仓库供审阅，把链接给我。」打开 `Protocols/` 下的审阅稿，选中要讨论的原句，点「添加评论」。评论会记录你读的是哪一版。随后可让 Agent 核对意见、在项目里修订原稿，并把新版交给你确认。

### 在 ChatGPT 中读取 Standard 和 Protocol

可选的 MCP 让 ChatGPT 以只读方式访问绑定仓库中可见的笔记和附件。请本地 Agent 安装 MCP 组件、核对仓库绑定，并通过 HTTPS 与 OAuth 或 Secure MCP Tunnel 接入 ChatGPT。[MCP 接入说明](mcp/README.zh-CN.md)

- **读一条 Standard。** 让 ChatGPT 在 `Standards/` 里按标题查找规范，打开全文，再按确认记录核对当前生效的版本。
- **读一份 Protocol。** 先将研究方案发布到 Obsidian，再让 ChatGPT 打开 `Protocols/` 下对应研究的笔记，报告正文标注的版次和审阅状态，摘出研究问题。长文可以逐页读到末尾。

原来使用 `project` HTTPS 连接的用户可以沿用原地址。更新并重启 MCP 服务后，在 ChatGPT 中重新连接账户，确认 `obsidian:read` 授权，再到插件设置点「刷新工具」。刷新后有四个工具，分别是 `list_files`、`search`、`read_file` 和 `fetch`。

### 在第二台电脑上使用同一个笔记仓库

如果你已使用 Obsidian Sync，在第二台电脑安装 Obsidian 桌面版。让两台电脑上的 Codex 各自打开同一个同步仓库，开启「已安装的第三方插件」和「已启用的第三方插件列表」两项同步。请 Codex 核对第一台已上传、第二台已下载，然后重新打开第二台的仓库，确认规范总览能打开。旧版安装先在第一台更新插件再同步，规范确认继续由原来的审阅主机处理。[Obsidian 同步设置](https://help.obsidian.md/sync/settings)

<details>
<summary>给 Codex 的安装参考</summary>

检测 Git 和 uv，按需安装。将代码克隆到笔记仓库之外长期保留的文件夹，升级时沿用原来的 Skill 安装位置。首次安装先在 Obsidian 中创建或打开选定的仓库，待仓库设置目录生成后再绑定。从代码仓库根目录运行以下命令，由 Codex 填入笔记仓库的绝对路径。

```sh
uv run --python 3.12 scripts/install.py --python 3.12 --skill-dir "~/.agents/skills"
uv run --project council --no-sync accrelith-project standards migrate-vault "VAULT_PATH" --review-host
uv run --project council --no-sync python scripts/install_obsidian_standards.py "VAULT_PATH"
uv run --project council --no-sync accrelith --directory . start
uv run --project council --no-sync accrelith --directory . status
uv run --project council --no-sync accrelith-project standards refresh-reviews
uv run --project council --no-sync accrelith-project standards search STANDARD-WRITING
```

插件安装器会把文件复制到绑定的仓库。接着在该仓库允许第三方插件，启用 `council-standards` 和核心插件 `bases`，执行「打开规范总览」（`council-standards:overview`）。Codex 可使用 Obsidian 桌面界面，也可使用已启用的 CLI。验收时核对总览已打开、服务状态为 `"running": true`，且检索结果含写作规范的完整工作要求。[Obsidian CLI 说明](https://help.obsidian.md/cli)

在负责处理确认的电脑上使用 `--review-host`。Windows 需要允许创建目录符号链接。如果 Skill 装在 `~/.agents/skills`，请将当前用户的 `ACCRELITH_DIRECTORY` 设为代码仓库的绝对路径，再重启 Obsidian，让插件找到本地运行环境。

</details>

## 一句话敲定正式结果

举一个虚构的社区门诊例子。门诊想知道，10 月至 12 月来诊的 2 型糖尿病成人中，有多少人有当季流感疫苗接种记录。Codex 根据示例数据做了一张图。

> **你**　分母是患者人数还是就诊人次？没有接种记录的人算进去了吗？<br>
> **Codex**　120 名患者每人只算一次。84 人有接种记录，另有 36 人未见记录，也计入了分母。图中有接种记录的比例是 84/120（70%）。<br>
> **你**　就采用这张标明 84/120 的图，作为正式结果。

Accrelith 会记录你选定的图和生成它的分析。写报告时，可以从图中的 70% 追溯到原来的分子和分母。

## 一次研究留下什么

| | 项目中可以找到的东西 |
| --- | --- |
| **Protocol · 方案** | 你确认的研究设计、关键定义，以及支持这些选择的文献。 |
| **Results · 结果** | 一次分析的估计、图表、诊断与验证，以及你选定的正式版本。 |
| **Standards · 方法** | 可以再次使用的工作方法和经过测试的检查脚本。 |
| **Memory · 认识** | 值得保留的经验、放弃过的方向，以及当时做决定的理由。 |

Accrelith 1.1.0 创建的项目使用 `accrelith:v1`。历史 OppenCouncil v5 项目继续使用 `oppencouncil:v5`，原有方案、决定和结果可以直接读取。需要原生 Protocol 与 Results 时，可单独迁移选定的 v5 科研项目。[升级说明](docs/migration.md)

## 名字的来历

*Accretion* 是吸积，*lithos* 是石头。天体在吸积中增长，一套研究方法也在一次次工作中逐渐成形。*Intelligence through accumulation.* 智能源于积累。

[工作台](council/README.md) · [MCP 接入](mcp/README.zh-CN.md) · [Skill](skills/accrelith/SKILL.md) · [MIT 许可证](LICENSE)
