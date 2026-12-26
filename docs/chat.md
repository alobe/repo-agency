# 在 Agent 聊天里打开工作台

在 Codex、Claude Code 或 DeepSeek Harness 里打开项目目录。宿主需要能运行本机 Python 3.10+ 并保留后台进程。已装好技能时直接说

> 使用 agency-iterate 初始化、启动工作台，把地址给我。

首次为这个项目创建 `.agency/`。再次打开会返回同一工作台的地址。只打开工作台不会创建需求、派工或调用外部模型。

## 这台电脑还没装过

在**目标项目**的聊天框粘贴下面整段。它授权当前宿主安装一次用户技能，并为当前项目打开工作台。

> 在当前项目使用 Repo Agency v2.5.0。请从 https://github.com/alobe/repo-agency/releases/download/v2.5.0/ 下载 repo-agency.pyz 和 SHA256SUMS.txt 到独立临时目录，按文件名精确核对前者的 SHA-256。下载失败、缺项、重复或不匹配就停止。校验通过后，在当前项目根目录执行 `python3 -I -S "<下载的 repo-agency.pyz 绝对路径>" skill install --host <当前宿主> --launch`，Codex 用 codex，Claude Code 用 claude，DeepSeek Harness 用 dsh。Windows 用 py -3，远程或无桌面时加 --no-open。只装当前宿主，不升级已有安装。告诉我实际返回的 url。

[单文件程序](https://github.com/alobe/repo-agency/releases/download/v2.5.0/repo-agency.pyz) · [同版校验清单](https://github.com/alobe/repo-agency/releases/download/v2.5.0/SHA256SUMS.txt)。校验可发现文件损坏或错版，发布者身份仍依赖 GitHub 和仓库权限。离线环境可先把这两个文件交给宿主，省去下载。应用本身不会联网下载安装包。

| 当前宿主 | `--host` | 用户技能目录 |
| --- | --- | --- |
| Codex | `codex` | `~/.agents/skills/agency-iterate/` |
| Claude Code | `claude` | `~/.claude/skills/agency-iterate/` |
| [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/docs/subsystems/skills.zh.md) | `dsh` | `~/.dsh/skills/agency-iterate/` |

安装使用宿主默认目录。DSH 也能发现 Codex 的 `~/.agents/skills`。使用自定义配置目录，或当前会话没有重新加载技能时，直接说“读取上表对应目录下的 SKILL.md，按里面的说明打开当前项目工作台”，把目录换成实际路径。项目内同名技能可能优先，旧项目可明确指定读取用户技能。仅装用户技能不改 IDE 配置，用户技能自带可离线运行的 `scripts/agency.pyz`。

## 可以接着说

- “使用 agency-iterate 打开工作台，把 ~/产品资料/订阅升级 这个文件夹带进新建需求，先不创建。” [核对资料和分享范围](materials.md)。
- “使用 agency-iterate，预览 `~/产品资料/结算二期` 这个文件夹。告诉我哪些文件没读到，先别创建需求。”
- “用刚才的资料创建需求，另加 `~/下载/计费规则.xlsx`。只在本地保存，先不分享给执行或评审代理。”
- “使用 agency-iterate，查看这项需求还有哪些验收没通过。”
- “查看工作台地址。”或“停止这个项目的工作台。”

聊天模型能看到你输入的文字和宿主交回的工具结果。敏感文件请在本机工作台中选择。只有明确允许时才把提取文字交给其他 Agent。

## 让当前会话等你交接

> 使用 agency-iterate 打开工作台，等我交接。先核对进度，等我明确开发范围再修改文件。

技能会先给出地址，再等待一次交接。回到工作台，核对目标和分工后点击「交给 Codex」或对应宿主名称，确认交接。默认技能等待 5 分钟。会话超时或无法等待时，可复制执行指令回到原会话。

同一项目一次只有一个等待会话。交接通知包含迭代、版本和阶段标识。工作台不会启动编程助手，接手也不会扩大原会话已有的授权。[查看验收与反馈](delivery.md)

## 管理和排错

下面用 `RA` 代表 `python3 -I -S /实际路径/repo-agency.pyz`。已初始化的项目也可使用其根目录下可信的 `.agency/agency.pyz`。

| 操作 | 命令 |
| --- | --- |
| 查看用户安装、版本和被修改的文件 | `RA skill status --host codex` |
| 只预览安装 | `RA skill install --host codex --dry-run` |
| 仅安装用户技能 | `RA skill install --host codex` |
| 初始化并后台启动，返回 JSON 网址 | `RA workbench --no-open` |
| 打开带资料的草稿 | `RA workbench --source "本机资料目录"`，可重复指定 |
| 查看运行状态或停止 | `RA workbench status`、`RA workbench stop` |
| 保留前台进程 | `RA ui --no-open`，首次安装默认包含项目技能 |
| 只卸载用户技能 | `RA skill remove --host codex` |

后台启动只监听 `127.0.0.1`。网址指向运行宿主的那台机器，打开浏览器取决于其桌面环境。若宿主自动清理后台进程，用前台 `ui` 并保留终端。旧版本启动的前台服务需在原终端停止。默认端口由系统选择，新启动时可用 `--port 8765`。同项目已运行时复用原地址，换端口要先停止。

升级或移除前先停止通过该技能打开的工作台。使用校验过的新版程序执行 `RA skill install --host codex --upgrade --dry-run`，检查后去掉 `--dry-run`。安装和移除均保留手改文件，遇到冲突会停止。用户技能与项目副本分开管理。需要升级项目时另用 `RA init --host none --upgrade --dry-run` 预览，确认后去掉 `--dry-run`。
