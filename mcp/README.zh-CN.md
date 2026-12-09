# Accrelith MCP

[English](README.md)

让 ChatGPT 读取你在 Obsidian 里审阅的规范、方案、批注和附件。MCP 每次请求都读取 Accrelith 当前绑定的本地笔记仓库。Obsidian Sync 更新文件后，下一次请求就能看到新内容。

## 接入

在 Accrelith 根目录运行 `python scripts/install.py --with-mcp`。按产品 README 绑定 Obsidian 仓库后，进入 `mcp/` 运行 `uv run python run.py vault`，核对仓库名和顶层目录。默认绑定文件为安装目录下的 `Standards/vault.local.json`。使用另一份安装的绑定时，可在 MCP 的 `.env` 中设置 `OPPEN_VAULT_BINDING` 为该文件的完整路径。[安装与绑定](../README.zh-CN.md#开始使用)

### 从项目治理 MCP 升级

更新服务并在原来的 ChatGPT 连接上重新授权 `obsidian:read`，然后刷新工具列表。原有 HTTPS 地址和本机登录口令可以继续使用。新版工具只读仓库；旧项目登记、讨论写入、证据提交和项目文件下载权限均已退出 MCP。需要查看的项目内容应先出现在绑定的笔记仓库中。

## 可读取的内容

| 工具 | 用法 |
| --- | --- |
| `list_files` | 从仓库根目录或指定的相对目录浏览。用 `next_offset` 翻页。 |
| `search` | 按路径或正文查找规范、方案和批注。可以指定 `folder`，结果带摘录、文件标识和 Obsidian 链接。达到查询上限时返回 `truncated`。 |
| `read_file` | 按仓库相对路径读取。Markdown、Bases 定义、Canvas 等文本按 UTF-8 读取，二进制附件按 base64 读取。 |
| `fetch` | 用搜索结果的 `id` 取原文。长文件按返回的 `next_offset` 续读。 |

例如，问「请在 Protocols 里查找这项研究的方案，读出我对入组条件的批注，并附上原笔记链接」。搜索也会找到仓库里可见的历史版和工作稿，引用时应核对笔记中的版次。Bases 文件返回视图定义，视图中的笔记可以单独读取。正文可以包含指向其他文件的链接，MCP 只在绑定仓库内读取。隐藏目录（包括 `.obsidian` 和 `.trash`）、符号链接、硬链接及本机排除的路径均不可读取；单次读取上限为 256 KiB。

### 没有公网域名：使用 Secure MCP Tunnel

这种方式通过 OpenAI 官方 Tunnel 连接你的电脑，不需要配置公网入站端口。你需要先在 OpenAI Platform 中取得 **Tunnel ID** 和 **运行密钥（runtime key）**，并确保工作区已开通相应权限。具体准备步骤见 [OpenAI 的 Tunnel 指南](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels)。

1. 下载与你的系统对应的 [tunnel-client](https://github.com/openai/tunnel-client/releases/latest)，将它加入 PATH。如果不想配置 PATH，也可以把程序的完整路径填入 `.env` 的 `OPPEN_TUNNEL_CLIENT`。
2. 将 `.env.example` 复制一份，命名为 `.env`。
3. 打开 `.env`，填入 `OPPEN_TUNNEL_ID` 和 `CONTROL_PLANE_API_KEY`。
4. 依次运行：

```sh
uv run python run.py setup
uv run python run.py tunnel init
uv run python run.py tunnel doctor
uv run python run.py tunnel run
```

`init` 保存连接配置，`doctor` 检查配置，`run` 启动连接。之后在 ChatGPT 开发者模式的应用设置中，选择对应的 Tunnel 并连接。

保持最后一个命令运行；关闭它或让电脑休眠后，GPT 就无法继续访问。以后如果移动了项目文件夹、更换了 Python 环境或 Tunnel ID，需要相应更新 Tunnel 的连接配置。

这种方式使用 Tunnel 密钥认证，不需要下面 HTTP 模式的登录口令。本机 MCP 通信已做测试，通过真实 ChatGPT 账号连接 Tunnel 还未实测。

### 已有域名和 HTTPS 转发：使用 HTTP + OAuth

将 `.env.http.example` 复制为 `.env`，填入自己的域名。例如：

```dotenv
OPPEN_PUBLIC_URL=https://projects.example.com
```

域名这一项不需要加 `/mcp`。然后运行：

```sh
uv run python run.py setup
uv run python run.py serve
```

把你的 HTTPS 域名转发到 **`127.0.0.1:8766`**，在 ChatGPT 中填写 **`https://你的域名/mcp`**，认证方式选择 **OAuth**。

连接时会打开授权页。登录口令保存在本机的 **`.runtime/owner-access.txt`** 中，打开这个文件即可查看。输入口令并同意授权后，GPT 就能读取绑定仓库中允许访问的笔记与附件。

如果使用 frpc 或其他反向代理，请把**整个域名的请求**转发到这个端口。除了 `/mcp`，登录和授权还要使用其他路径，只转发 `/mcp` 会导致连接失败。HTTPS 证书和转发规则需要你自己配置。

### 在 macOS 后台运行

HTTP 模式可以用下面的命令在后台运行：

```sh
uv run python service.py start    # 启动
uv run python service.py status   # 查看状态
uv run python service.py restart  # 重启，修改 .env 后使用
uv run python service.py stop     # 停止
```

希望登录电脑后自动启动，可以运行 `uv run python service.py install`；取消自动启动用 `uv run python service.py uninstall`。

这个后台管理脚本只适用于 macOS。Windows 和 Linux 可以保持 `run.py serve` 在终端运行，或交给自己常用的进程管理工具。Tunnel 模式则保持 `run.py tunnel run` 运行即可。

## 检查连接

在 ChatGPT 中刷新工具，然后让它列出笔记仓库的顶层目录。HTTP 模式通过 OAuth 授权，以原有域名的 `/mcp` 为入口。Tunnel 模式通过本机 stdio 使用同一组只读工具。使用 `OPPEN_EXCLUDE_ROOTS` 可以排除仓库内的指定目录。若本机未绑定仓库，工具会报告绑定不可用。

在 `mcp/` 下运行 `uv sync --locked --dev`、`uv run ruff check .` 和 `uv run pytest -q` 可验证实现。
