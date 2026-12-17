<h1 align="center"><img src="docs/assets/accrelith.jpg" width="160" height="160" alt="Accrelith"></h1>
<p align="center"><strong>换个对话，不必从头教 AI 做科研。</strong></p>
<p align="center"><a href="README.md">English</a> · <a href="#开始使用">交给 Codex 安装</a></p>

**Accrelith 是一个开源的 AI 科研工作流系统，让你在每一次研究中积累的经验，都能成为下一次研究的起点。**

你与 AI 反复打磨的工作方法、确认过的研究方案、精心调整的图表风格、经过核查的研究成果，以及那些付出代价才换来的经验教训，都值得被长期保留。

Accrelith 通过 Codex、Obsidian 和本地工作台，将这些散落在对话中的知识沉淀为由你掌控、可追溯、可复用的科研资产。随着研究不断推进，你的 AI 也越来越了解你做科研的方式。

[![Accrelith 将分散在 AI 对话中的研究方案、可复用的方法、核查过的结果和决策依据保存下来，供以后继续使用。](docs/assets/research-workflow.jpg)](docs/assets/research-workflow.jpg?raw=1)

上次读文献时，你花了半小时才让 AI 把作者报告的发现和你自己的推断分开写，还给每条发现标上了原文页码。换个对话读下一篇，又得从头交代一遍。

你可以让 Codex 把这套读文献的方法写成一条通用规范，在 Obsidian 里审阅并确认。下次读论文时，Codex 会先检索适用的规范，换个课题也能沿用。Accrelith 取意于 *accretion*（逐层积累）和 *monolith*（磐石），希望你在第一个课题里教给 AI 的方法，到了第十个课题依然用得上。

## 一项研究，有四类东西值得留下

### Protocol · 确认这项研究的方案

把研究问题、纳排标准、变量定义、统计假设和文献依据写进一份由你确认的方案。补做敏感性分析时，Codex 可以对照这一版，找出本轮要改变的假设，以及应当沿用的口径。

**「我们是哪一版把随访时间从三年改成五年的？」** 在 Obsidian 里打开方案，按 **⌘F**（Windows 和 Linux 用 **Ctrl+F**），输入「三年」，点「查找版本变更」。即使最新版里已经没有「三年」这两个字，也能找到当时的修改。

点「历史版本」可以打开当时的全文，读那一版的评论，或选「与上版对比」查看具体改动。只想看「随访时间」这一节历次改了什么，点标题旁的「章节历史」即可。

### Standards · 留下可复用的工作规范

把你反复打磨过的方法写成别人也能照做的规范。例如，一条出图规范可以规定坐标轴单位、置信区间格式，以及按期刊版面缩小后要检查什么。Codex 在开始任务前检索适用规范。项目专用规则留在本项目，通用规范可以带到后续研究。

### Results · 选定正式结果，保留来路

每份保留的估计值、表格和图片都对应一次分析运行，可以查到生成它的代码、使用的数据来源和核查记录。你审阅具体产出，决定哪一份成为正式结果。以后即使换图，也查得到上一版选了什么、出自哪次运行。[正式结果的选择与追溯](skills/accrelith/references/results.md)

### Memory · 记住当初为什么这样决定

试过哪种方法、当时看到了什么证据、为什么放弃，都可以留在同一条决策记录里。下次再讨论这个方法时，Codex 可以找出当时的依据，你也能据此判断新证据是否足以改变原来的决定。

Codex Skill 负责查找规范、在项目里开展工作，本地工作台记录版本和正式结果的选择。你在 Obsidian 里审阅一条规范再决定是否生效，也可以选中研究方案中的一句话，给读到的那一版留评论。接入可选的只读 MCP 后，ChatGPT 也能检索绑定的仓库，读取规范和方案全文。[Codex Skill](skills/accrelith/SKILL.md) · [本地工作台](council/README.md) · [MCP 接入说明](mcp/README.zh-CN.md)

## 还没想定的事，先在讨论区逐段看

有些研究决定，很难在一次对话中想清楚。

比如，你在考虑要不要换一种统计方法做主分析。Codex 查了文献，比较了几种方法的假设和实际表现，写了几千字。你读到第三段，想问「这两种方法用的是同一批人吗？」读到最后的建议，又想问「如果只换统计方法，其他条件都不动，结果还会差这么多吗？」

这时，你可以告诉 Codex **「把这份分析放到 Obsidian 的讨论区，每个问题单独写一节，等我逐段点评。」**

打开链接，像审阅 Word 文档一样，选中原句，在右侧写下你的疑问。读完后，让 Codex 逐条回复，或者直接修改这份讨论稿。再打开同一个链接，看到的就是改过的正文。之前引用的原句、你的评论和 Codex 的回复都还在。

这样可以来回讨论好几轮。等你想清楚了，就让 Codex 把最终决定写进研究方案，点「丢弃」把讨论稿和留言一起移入回收站。[讨论稿操作说明](skills/accrelith/references/discussions.md)

## 同一件事，以后怎么做？

| 研究场景 | 只靠聊天记录 | 使用 Accrelith |
| --- | --- | --- |
| 阅读文献 | 每读一篇都要提醒 AI 标明证据出处。 | 按文献阅读规范摘录发现，标出原文页码，另列你的解读。 |
| 设计实验 | 想不起上次为什么放弃了某个对照组。 | 从 Memory 找回当时的证据和决定，判断这次条件是否有变。 |
| 讨论复杂的研究决定 | 刚讨论完第三段，又得往回翻，找下一处想问的原话。 | 在讨论稿里选中原句逐条评论，让 Codex 逐条回复或直接改稿。 |
| 追溯方案为什么修改 | 记得讨论过随访时间，却想不起哪次改的、为什么改。 | 从版本变更找到改动，再读当时的评论和 Memory 里的决策依据。 |
| 编写代码 | 每个新课题都得重新交代目录结构、命名和测试习惯。 | 让 Codex 在新项目里沿用你确认过的通用代码规范。 |
| 补做敏感性分析 | 从旧对话拼出原口径，再检查新脚本有没有改掉其他定义。 | 对照已确认的 Protocol，明确这次只改变哪项假设。 |
| 制作投稿图 | 翻出上次改图的对话，重新交代字体、配色和图例位置。 | 按出图规范排版，再以最终刊印尺寸核对导出的图。 |
| 撰写论文 | 每次改稿都要提醒 AI，别把推测写成定论。 | 按写作规范区分观察结果和可能的解释，逐条核对证据。 |
| 改稿时核对一个数字 | 在几份看起来都像终稿的文件里猜哪份用过。 | 从正式结果查回原始估计、生成代码和核查记录。 |
| 换个窗口继续研究 | 重新交代上次讨论改了哪些地方。 | 让 Codex 读当前方案，再从 Memory 找回关键修改的理由。 |

## 同一句「照上次的做」，两种周五下午

[![周五组会前，研究者反复纠正随访时间点。用上已确认的规范后，Codex 一次交付了 HbA1c 随访图和核对表。](docs/assets/friday-afternoon.zh-CN.png)](docs/assets/friday-afternoon.zh-CN.png?raw=1)

周五下午四点半，你在准备糖尿病门诊的组会。上个季度，你和 Codex 来回改了三轮，终于把那张「基线到三个月的 HbA1c 变化图」做对了。这季度的数据刚到，你开了一个新对话。

### 没用 Accrelith 时

> **你**　把这季度糖尿病门诊的三个月 HbA1c 随访图更新一下，照上次组会那张做。
>
> **Codex**　做好了。基线平均 8.4%，三个月平均 7.5%，下降了 0.9 个百分点。
>
> **你**　等一下。左边和右边是同一批人吗？
>
> **Codex**　左边是 120 名患者的基线均值。右边是随访期内 106 条化验记录的均值，有些患者测了两次。
>
> **你**　那复查两次的人就算了两遍。每人留一次，再用这些人自己的基线重画。
>
> **Codex**　改好了。84 人有随访，每人取了最后一次化验。
>
> **你**　……F——上个月我们就卡在这里。一个人第 89 天和第 104 天都测了，你为什么又选第 104 天？还有，光看这张图，谁知道原来有 120 个人？

图已经画了两遍。你还得翻出上季度的聊天，找当时定下来的取值规则、图注和核对表。

### 用了 Accrelith 之后

上季度改完图，你让 Codex 把这三轮返工整理成一条项目 Standard，审过之后确认生效。它叫 **《糖尿病门诊季度随访图》**，其中一段写的是：

> 按项目 Protocol 规定的访视窗口取值。三个月随访若有多次化验，选最接近第 90 天的一次，距离相同取较早的一次。图上两端使用同一批患者，先算每个人的变化，再汇总。图注列出基线人数、配对人数和缺少随访的人数。随图保留核对表，能查到每人选中了哪次化验。

到了这个周五，你同样开了一个新对话。

> **你**　把这季度糖尿病门诊的三个月 HbA1c 随访图更新一下，照上次组会那张做。
>
> **Codex**　组会图和核对表都做好了。我按已确认的《糖尿病门诊季度随访图》处理了重复化验。第 89 天和第 104 天都做过复查的那位，取了第 89 天。图注写好了：
>
> **「本季度 120 人有基线记录，其中 84 人在三个月窗口内完成复查，36 人缺少该次随访。84 名配对患者的平均 HbA1c 从 8.2% 降至 7.6%，平均下降 0.6 个百分点。」**
>
> **你**　对，就是这张。放进周五的组会。

<details>
<summary>在自己的项目里试用</summary>

在自己的研究项目里新开 Codex 对话，告诉它 **「用 `$accrelith` 管理这个项目」**。可以从下面两件小事开始。

- **「帮我起草一条投稿前核对坐标轴单位的规范，把 Obsidian 链接给我。」** 在 Obsidian 里核对措辞和适用范围，确认你希望 Codex 采用的版本。
- **「把当前研究方案发布到我的笔记仓库，供我留意见。」** 打开 `Protocols/` 下的审阅稿，选中原句点「添加评论」，或点标题旁的「评论本节」。在右侧栏写评论、读回复，点卡片回到原文。当前稿和历史稿各自显示对应版次的留言。让 Codex 回应你的意见，再把修订稿带回来审阅。[方案审阅说明](skills/accrelith/references/protocols.md)

</details>

## 谁适合使用 Accrelith？

- **经常使用 AI 开展科研的研究者。** 从阅读文献、设计实验、编写代码到分析数据、制作图表和撰写论文，你希望 AI 能记住你的工作习惯。
- **对科研严谨性和可复现性有高要求的个人与团队。** 你希望研究方案、分析过程、重要决策和最终成果都有据可查。
- **希望建立个人科研体系的人。** 你在日常研究中不断打磨自己的方法，希望一个课题中积累的经验能用到以后的课题里。

无论你的研究领域是医学、生命科学、物理、化学、工程、经济学还是社会科学，只要你希望 AI 能记住你是怎样做科研的，Accrelith 就可能适合你。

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
