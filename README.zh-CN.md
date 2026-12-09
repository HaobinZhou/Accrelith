<p align="center"><img src="council/accrelith/assets/logo.png" width="88" height="88" alt="Accrelith 岩层标志"></p>
<h1 align="center">Accrelith</h1>
<p align="center"><strong>让这一次研究，成为下一次的起点。</strong></p>
<p align="center"><a href="README.md">English</a> · <a href="#开始使用">开始使用</a> · <a href="skills/accrelith/references/results.md">正式结果</a></p>

Accrelith 是一套给研究者和 Codex 使用的开源工具。Codex 查文献、开展分析、核对计算。研究者确认方案，敲定正式结果。项目留下做过的决定、可信的结果，以及下一次还能用的方法。

## 开始使用

**Obsidian 桌面版是 Accrelith 的必需应用。** Agent 在项目文件夹里工作。你在 Obsidian 里审阅 Standard、决定哪一版生效，也可以阅读研究方案并给具体段落留意见。多个项目可以共用一个审阅仓库。

1. 安装 Obsidian 桌面版。打开已有的笔记仓库（vault），或新建一个名为 `Accrelith` 的仓库。仓库就是电脑上的一个文件夹。打开一次，记下这个文件夹的完整路径，稍后交给 Agent。[下载 Obsidian](https://obsidian.md/download) · [创建或打开仓库](https://help.obsidian.md/vault)
2. 打开能在本机运行命令、读写文件的 Agent，例如 Codex。把下面的 `VAULT_PATH` 换成刚才的完整路径，然后把整段话发给它。

   ```text
   请从下面的 GitHub 仓库把 Accrelith 安装到这台电脑。
   https://github.com/HaobinZhou/Accrelith
   我的 Obsidian 仓库是“VAULT_PATH”，用这台电脑审阅和确认 Standard。
   请检查 Git 和 uv，缺少哪个就安装哪个。把仓库克隆到一个长期保留的目录（已有克隆就沿用），
   安装运行环境和 Codex Skill，绑定我的笔记仓库，安装仓库自带的 Obsidian 插件，
   并启动本地审阅服务。请验证服务正在运行、笔记仓库里有 Standards/规范总览.base，
   而且能检索到 STANDARD-WRITING 的全文。最后告诉我该打开哪个仓库、启用哪个插件。
   ```

3. 重新打开这个笔记仓库。在「设置 → 第三方插件」中允许使用第三方插件，然后在已安装列表中启用 **Accrelith 规范**。如果还没启用 **Bases（数据库）**，在「设置 → 核心插件」中打开它。在命令面板搜索「打开规范总览」，即可进入审阅表。新仓库最初可以没有本地规范。[Obsidian 插件设置](https://help.obsidian.md/community-plugins)

<details>
<summary>给 Agent 的安装命令</summary>

以下命令从 Accrelith 仓库根目录依次运行。把两处 `VAULT_PATH` 替换为同一个笔记仓库的绝对路径。Skill 通过符号链接指向这份代码，请将克隆目录保留在原处。

```sh
uv run --python 3.12 scripts/install.py --python 3.12 --skill-dir "~/.agents/skills"
uv run --project council --no-sync accrelith-project standards migrate-vault "VAULT_PATH" --review-host
uv run --project council --no-sync python scripts/install_obsidian_standards.py "VAULT_PATH"
uv run --project council --no-sync accrelith --directory . start
uv run --project council --no-sync accrelith --directory . status
uv run --project council --no-sync accrelith-project standards search STANDARD-WRITING
```

服务状态应显示 `"running": true`，检索应返回[写作 Standard](council/accrelith/public_standards/STANDARD-WRITING.md) 的标题和全文。Obsidian 总览列出本地规范及其审阅状态。多台电脑同步同一仓库时，在负责处理确认的那台电脑上使用 `--review-host`。

Windows 需要允许创建目录符号链接。桌面插件通过环境变量 `ACCRELITH_DIRECTORY` 或默认链接 `~/.codex/skills/accrelith` 找到代码。Windows 用户按上述命令把 Skill 装在 `~/.agents/skills` 时，请让 Agent 把当前用户的 `ACCRELITH_DIRECTORY` 设为克隆目录的绝对路径，再重启 Obsidian。

</details>

### 在 ChatGPT 中读取 Standard 和 Protocol

可选的 MCP 让 ChatGPT 以只读方式访问绑定仓库中可见的笔记和附件。请本地 Agent 安装 MCP 组件、核对仓库绑定，并通过 HTTPS 与 OAuth 或 Secure MCP Tunnel 接入 ChatGPT。[MCP 接入说明](mcp/README.zh-CN.md)

- **读一条 Standard。** 让 ChatGPT 在 `Standards/` 里按标题查找规范，打开全文，再按确认记录核对当前生效的版本。
- **读一份 Protocol。** 先将研究方案发布到 Obsidian，再让 ChatGPT 打开 `Protocols/` 下对应研究的笔记，报告正文标注的版次和审阅状态，摘出研究问题。长文可以逐页读到末尾。

原来使用 `project` HTTPS 连接的用户可以沿用原地址。更新并重启 MCP 服务后，在 ChatGPT 中重新连接账户，确认 `obsidian:read` 授权，再到插件设置点「刷新工具」。刷新后有四个工具，分别是 `list_files`、`search`、`read_file` 和 `fetch`。

### 在第二台电脑上使用同一个笔记仓库

在两台电脑上分别打开「设置 → 同步 → 仓库配置同步」，开启已安装的第三方插件和已启用的第三方插件列表这两项同步。等第一台上传完成、第二台下载完成后，在第二台重启 Obsidian。此前装过旧版 Accrelith 的用户，在第一台电脑更新代码并重新运行插件安装命令，Sync 就会把打包好的插件传过去。负责处理规范确认的电脑还需要安装 Accrelith，并绑定这个仓库作为审阅主机。[Obsidian 同步设置](https://help.obsidian.md/sync/settings)

### 在 Obsidian 里完成第一次审阅

在研究项目里新开一个 Codex 对话，告诉它「用 `$accrelith` 管理这个项目」。然后可以试一次实际审阅。

- **审阅一条 Standard。** 告诉 Agent：「请为这个项目起草一条投稿前核对图中坐标轴单位的 Standard，放到 Obsidian 等我审阅。」在命令面板选「打开规范总览」，点进提案，核对适用范围和正文。点「审阅已保存的修改」查看提案。如果要先改措辞，编辑后点「保存工作稿」，也会进入审阅页。同意后，点「确认此版本生效」，再让 Agent 查一遍本项目出图时会用到哪条规范。
- **给研究方案留意见。** 告诉 Agent：「请把当前研究方案发布到我的 Obsidian 仓库供审阅，把链接给我。」打开 `Protocols/` 下的审阅稿，选中要讨论的原句，点「添加评论」。评论会记录你读的是哪一版。随后可让 Agent 核对意见、在项目里修订原稿，并把新版交给你确认。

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

Accrelith 1.1.0 创建的项目使用 `accrelith:v1`。历史 OppenCouncil v5 项目继续使用 `oppencouncil:v5`，原有方案、决定和结果可以直接读取。需要原生 Protocol 与 Results 时，可单独迁移选定的 v5 科研项目。[升级说明](docs/migration.md)

## 名字的来历

*Accretion* 是吸积，*lithos* 是石头。天体在吸积中增长，一套研究方法也在一次次工作中逐渐成形。*Intelligence through accumulation.* 智能源于积累。

[工作台](council/README.md) · [MCP 接入](mcp/README.zh-CN.md) · [Skill](skills/accrelith/SKILL.md) · [MIT 许可证](LICENSE)
