<h1 align="center"><img src="docs/assets/accrelith.jpg" width="160" height="160" alt="Accrelith"></h1>
<p align="center"><strong>换个对话，不必从头教 AI 做科研。</strong></p>
<p align="center"><a href="README.md">English</a> · <a href="#开始使用">交给 Codex 安装</a></p>

Accrelith 是一套开源工具，帮你把用 Codex 做定量研究时积累的经验留下来。你确认过的研究方案、调过多次才满意的出图方法、最终写进论文的结果，以及放弃某条分析路径的理由，都可以保存在自己的项目和 Obsidian 笔记仓库里。换个对话，仍能接着做。换个课题，已经打磨好的方法也用得上。

[![Accrelith 将分散在 AI 对话中的研究方案、可复用的方法、核查过的结果和决策依据保存下来，供以后继续使用。](docs/assets/research-workflow.jpg)](docs/assets/research-workflow.jpg?raw=1)

你可能花了半小时才调好一张投稿图，让坐标轴标签不再挤在一起，置信区间清晰可读，曲线打印成黑白也能分辨。新开一个对话，却得把这些要求从头讲一遍。还有些疏漏更难察觉。补做敏感性分析时，入组口径可能悄悄变了。定稿时也可能误用上一次运行的主图。上周刚排除的模型，这周 AI 又提了一遍，因为当时放弃它的理由只留在旧对话里。

一份通用提示词可以要求 AI「认真核对」，却很难预先写出你的研究该用哪个分母、哪几项比较需要校正，或你的团队习惯怎样在图上呈现不确定性。这些细节要在实际工作中打磨。Accrelith 取意于 *accretion*（逐层积累）和 *monolith*（磐石），希望你在第一个课题里教给 AI 的方法，到了第十个课题依然用得上。

## 一项研究，有四类东西值得留下

### Protocol · 确认这项研究的方案

把研究问题、纳排标准、变量定义、统计假设和文献依据写进一份由你确认的方案。补做敏感性分析时，Codex 可以对照这一版，找出本轮要改变的假设，以及应当沿用的口径。

### Standards · 留下可复用的工作规范

把你反复打磨过的方法写成别人也能照做的规范。例如，一条出图规范可以规定坐标轴单位、置信区间格式，以及按期刊版面缩小后要检查什么。Codex 在开始任务前检索适用规范。项目专用规则留在本项目，通用规范可以带到后续研究。

### Results · 选定正式结果，保留来路

每份保留的估计值、表格和图片都对应一次分析运行，可以查到生成它的代码、使用的数据来源和核查记录。你审阅具体产出，决定哪一份成为正式结果。以后即使换图，也查得到上一版选了什么、出自哪次运行。

### Memory · 记住当初为什么这样决定

试过哪种方法、当时看到了什么证据、为什么放弃，都可以留在同一条决策记录里。下次再讨论这个方法时，Codex 可以找出当时的依据，你也能据此判断新证据是否足以改变原来的决定。

Codex Skill 负责查找规范、在项目里开展工作，本地工作台记录版本和正式结果的选择。你在 Obsidian 里审阅一条规范再决定是否生效，也可以选中研究方案中的一句话，给读到的那一版留评论。接入可选的只读 MCP 后，ChatGPT 也能检索绑定的仓库，读取规范和方案全文。[Codex Skill](skills/accrelith/SKILL.md) · [本地工作台](council/README.md) · [MCP 接入说明](mcp/README.zh-CN.md)

## 同一件事，以后怎么做？

| 研究场景 | 只靠聊天记录 | 使用 Accrelith |
| --- | --- | --- |
| 再画一张投稿图 | 翻出上一轮改图的对话，重新交代排版细节。 | 让 Codex 调用已确认的出图规范，按最终刊印尺寸核对导出的图。 |
| 补做敏感性分析 | 从旧对话拼出原口径，再检查新脚本有没有顺手改掉别的定义。 | 以已确认的 Protocol 为起点，明确这次只变哪项假设，把产出留在对应运行下。 |
| 改稿时核对一个数字 | 在几份看起来都像终稿的文件里猜哪份用过。 | 从选定的正式结果查回原始估计、生成代码和核查记录。 |
| 换个窗口继续研究 | 再解释一遍为什么当初否决了那个模型。 | 让 Codex 读当前方案，到 Memory 中找出那项决定及其依据。 |

## 一个糖尿病门诊的分母问题

假设一家社区门诊想知道，10 月至 12 月来诊的 2 型糖尿病成人中，有多少人有当季流感疫苗接种记录。有些患者来过不止一次。Codex 用一组虚构数据做了一张图。

> **你**　分母是患者人数还是就诊人次？没查到接种记录的人算进去了吗？
>
> **Codex**　120 名患者每人只算一次。84 人有接种记录，另有 36 人未见记录，也计入了分母。图上报告的是有接种记录的比例，84/120（70%）。
>
> **你**　就采用这张标明 84/120 的图，作为正式结果。

Protocol 写清哪些患者计入分母，Results 记下你选定的图和生成它的那次运行。如果团队曾考虑按就诊人次统计，可以在 Memory 里写清为什么改按人数统计。按人次计算会给复诊更频繁的人更大的权重。以后做同类报告，还可以把「标明计数单位，同时给出分子和分母」写成一条 Standard。[正式结果的选择与追溯](skills/accrelith/references/results.md)

<details>
<summary>在自己的项目里试用</summary>

在自己的研究项目里新开 Codex 对话，告诉它 **「用 `$accrelith` 管理这个项目」**。可以从下面两件小事开始。

- **「帮我起草一条投稿前核对坐标轴单位的规范，把 Obsidian 链接给我。」** 在 Obsidian 里核对措辞和适用范围，确认你希望 Codex 采用的版本。
- **「把当前研究方案发布到我的笔记仓库，供我留意见。」** 打开 `Protocols/` 下的审阅稿，选中原句添加评论。意见会跟随你读到的版次。让 Codex 回应这条意见，再把修订稿带回来审阅。[方案审阅说明](skills/accrelith/references/protocols.md)

</details>

## 谁适合使用？

Accrelith 面向经常用 Codex 做定量研究的个人和团队，包括临床流行病学、经济学、社会科学、生物信息学和数据科学等领域。如果一个课题需要跨很多次对话才能做完，合作者需要复核论文里的数字，或者你想把绘图和质控经验带到下一个课题，这套工具尤其适合你。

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

首次安装如果想用自己已有的 Obsidian 仓库，在最后补一句仓库名即可。Codex 完成后，屏幕上应当已经打开规范总览。新仓库的总览起初可以是空的。起草第一条规范后，就能在这里审阅。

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

<details>
<summary>在第二台电脑上使用同一个笔记仓库</summary>

如果你已使用 Obsidian Sync，在第二台电脑安装 Obsidian 桌面版。让两台电脑上的 Codex 各自打开同一个同步仓库，开启「已安装的第三方插件」和「已启用的第三方插件列表」两项同步。请 Codex 核对第一台已上传、第二台已下载，然后重新打开第二台的仓库，确认规范总览能打开。旧版安装先在第一台更新插件再同步，规范确认继续由原来的审阅主机处理。[Obsidian 同步设置](https://help.obsidian.md/sync/settings)

</details>

<details>
<summary>让 ChatGPT 读取笔记仓库</summary>

请 Codex 配置可选的 MCP 连接。接好后，让 ChatGPT 从 `Standards/` 中摘出一条生效规范的原文，或从 `Protocols/` 下已发布的方案里读出版次和研究问题。已有 `project` HTTPS 连接的用户，更新并重启服务后，在 ChatGPT 中重新关联账户，授权 `obsidian:read`，再刷新工具。四个工具分别是 `list_files`、`search`、`read_file` 和 `fetch`。[MCP 接入说明](mcp/README.zh-CN.md)

</details>

[已有项目的升级说明](docs/migration.md) · [MIT 许可证](LICENSE)
