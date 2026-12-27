# Repo Agency

[![CI](https://github.com/alobe/repo-agency/actions/workflows/ci.yml/badge.svg)](https://github.com/alobe/repo-agency/actions/workflows/ci.yml)
[![MIT](https://img.shields.io/badge/license-MIT-6441cf)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab)](https://www.python.org/downloads/)

**简体中文** · [English](README.en.md) · [项目主页](https://repo-agency.wang-2014.chatgpt.site/) · [下载发行版](https://github.com/alobe/repo-agency/releases/latest) · [示例](examples/README.md) · [聊天启动](docs/chat.md) · [需求资料](docs/materials.md)

让产品、开发、测试和客户围绕同一份需求协作。产品写下验收条件，研发在已有仓库里用 Codex、Claude Code 或 DeepSeek Harness 开发，测试核对实际结果，客户用浏览器反馈。代码和内部记录保存在项目所在电脑。

[整理需求单](https://repo-agency.wang-2014.chatgpt.site/#intake) · [下载自带 Python 的桌面版](docs/portable.md) · [邀请同事与客户](docs/hub.md) · [交付示例](examples/subscription)

## 先试一轮

当前源码为 **3.1.0 候选版**。发行页提供已经发布的版本。在源码目录运行 `python3 -B -m repo_agency trial`，或用此源码构建的桌面包点击「试用示例」。需要 Git，示例自带两份需求资料，开发与复核使用固定本机脚本，不调用模型。

选择起算日后建立任务。核对执行范围，确认执行，点「试算结果」。切到 6 月 30 日，检查当天起算收 3 元、次日起算收 0 元。逐条填写核对依据后归档。[示例操作](examples/subscription/README.md) · [项目自身如何验收](docs/iteration-harness.md)

## 团队一起用

第一次打开，选自己的项目，或复制解压目录里的 `examples/subscription` 做练习。点「团队协作」，在「成员」里给每个人生成自己的链接。默认只供本机使用，跨设备请先[配置 HTTPS](docs/hub.md#跨设备共享)。内部成员能看到该项目的内部资料，客户只看到指定的交付单和体验版本。

拿“升级当天是否收费”试一次。产品对照两份文件，决定当天还是次日开始收费。开发核对文件范围和任务，负责人授权执行。测试看项目实算的金额，设计对照截图，在差异处点一下。客户直接试算并回复。换一个版本，旧验收不能拿来交付。

![设计人员核对客户试算页面，点选差异并填写复核依据](docs/assets/design-3.0.png)

[需求决议与实测协议](docs/requirements.md) · [执行器与失败恢复](docs/harness.md) · [客户签回](docs/customer-signoff.md) · [验收基线](docs/outcomes.md) · [原生子代理实测](docs/review-3.0.md)

## 从手头的工作开始

| 你手里有什么 | 从哪里开始 |
| --- | --- |
| 客户聊天记录或产品说明 | 在官网整理成 Markdown 需求单，核对目标、验收条件和待确认问题。无需安装，默认不附原文。 |
| 项目文件夹 | 解压对应平台的便携包，打开启动文件，选项目。工作台在本机浏览器打开。 |
| 开发到一半的需求 | 在「待我处理」查看下一步，或在聊天里说「使用 agency-iterate 打开工作台，等我交接」。 |
| 已经写好的代码 | 选「验收已有成果」，填写实际实现者和核查范围，直接送独立评审。 |
| 要交给客户的版本 | 在团队工作台绑定版本，核对对外说明，交给客户体验和签回。离线协作可下载验收单。 |

## 开发与评审

Repo Agency 按需求、验收条件、文件依赖和实际改动选择专家，把独立的开发任务分到不同 Git 工作树。评审和检查都绑定到同一份候选代码，换工具时可在原目录接续。

**3.1.0** · Python 3.10+ 标准库 · 284 个离线角色 · 16 类可编辑风险规则 · 本机与团队工作台、CLI、项目技能和 MCP

默认 17 个角色可接开发任务，267 个只读。验收条件也参与选角。运行 `python3 .agency/agency.pyz doctor --roles` 可查当前项目的实际权限和缺失绑定。旧项目升级后用 `sync-rules` 预览新增规则，确认后加 `--apply`。

[逐项核对 284 个角色](docs/role-inventory.md) · [六个社区项目对照](docs/community-roles.md) · [四个独立会话的计费实测与升级说明](docs/review-2.4.md)

## 免安装试分工

打开[官网需求试验区](https://repo-agency.wang-2014.chatgpt.site/#playground)，输入“给订单列表加分页接口、前端页面和端到端测试”。预览会建议先约定接口，再做页面，最后验证完整流程。还可以填写最多 12 个相对文件路径，查看文件归属、可并行任务和独立评审条件，复制整份方案。

试验区只在当前页面使用默认规则，不上传输入、不读仓库、不调用模型。仅输入需求时展示建议分工。填写文件后按路径分组，真实的代码依赖、项目规则和历史需要在本地工作台核对。

## 在聊天里开始

在项目目录打开 Codex、Claude Code 或 DeepSeek Harness。第一次去[官网复制安装消息](https://repo-agency.wang-2014.chatgpt.site/#start)，发给当前工具。它会核对程序、安装一次用户技能并打开工作台。其他项目可以直接说

> 使用 agency-iterate 初始化、启动工作台。

有需求文档时，把路径也说出来。

> 使用 agency-iterate 打开工作台，把 ~/需求/订阅升级 文件夹带进新建需求，我先核对。

浏览器会打开已填好的草稿。正在迭代时，新草稿进入需求池。再打开同一个项目会复用工作台。宿主需要能运行本机 Python 并保留后台进程。[首次安装、查看地址和停止](docs/chat.md)

用[三份示例文件](examples/requirements)试一次。可在工作台选文件夹、拖入文件或填本机路径。展开文档、Excel 和原型，核对提取的标题、验收和公式。确认的目标和验收会写入任务书。默认不共享正文摘录。PDF 和设计源文件保留副本，未做 OCR。[查看支持的格式和隐私边界](docs/materials.md)

![选择需求资料、核对七条验收标准并预览分工](docs/assets/requirements.png)

## 从终端打开

下载 [repo-agency.pyz](https://github.com/alobe/repo-agency/releases/latest/download/repo-agency.pyz)，在**目标项目根目录**运行。把示例中的程序路径换成实际下载位置。Windows 可把 `python3` 换成 `py -3`。

```sh
cd /path/to/project
python3 /path/to/repo-agency.pyz ui
```

首次运行会在项目内安装程序、配置和宿主技能，启动仅监听 `127.0.0.1` 的工作台并打开浏览器。已有安装会直接复用。若想先查看要写入的文件，可先运行 `python3 /path/to/repo-agency.pyz init --dry-run`。

1. 在工作台点击 **新建需求**，添加需求资料，或直接填写目标和可验证的验收条件。展开「工作流与文件范围」可选填允许修改的文件，每行一个项目相对路径。未指定文件时，工具会根据项目分析推荐范围。无法推断时采用单人实现。
2. 点击 **预览分工**，核对每位实现者可写的文件、依赖关系和评审角色，再点 **确认创建**。若代码或规则已变化，请重新预览。
3. **复制执行指令**，发给在同一目录打开的 Codex、Claude Code 或 DeepSeek Harness 会话。工作台负责记录和展示进度，创建需求不会启动模型或修改业务代码。由宿主按授权派工、回传结果和运行检查。
4. 查看开发、评审和验收各自的完成数。点击任务查看文件和交付证据。需要返工时重开相关任务，再让宿主接续。验收满足后可在工作台归档。

例如，需求可写成“修复多租户席位计费”。验收条件可分别写“同一用户跨项目只计一次”和“其他租户的管理员无权查询”。如果项目有 `access.py`、`billing.py` 和 `test_service.py`，权限与计费可并行修改，测试随后验证集成结果。实际分工取决于文件依赖。

也可以直接向支持项目技能和子代理的宿主提出需求。

> 使用 agency-iterate 修复多租户席位计费。同一租户下的有效成员跨项目只计一次，拒绝其他租户的管理员查询。优先用宿主原生子代理并行实现，集成后独立评审，运行项目检查并归档。不要调用外部 CLI、提交或部署。

如果宿主未发现技能，请让它读取项目内的 `.agents/skills/agency-iterate/SKILL.md` 或相应宿主路径。已有迭代时让它接续，无须重复创建。

## 把自己的专家接进来

以「退款审计员」为例，打开[官网的角色试验区](https://repo-agency.wang-2014.chatgpt.site/#roles)，试着把测试需求中的“退款”删掉，观察触发结果，再下载角色 JSON。在本机工作台按下面的步骤操作。

1. **开发与设置 → Agent 中心 → 导入角色**。选择下载的 JSON，预览职责、触发词和验收要求，保存为只读评审。也可以点「一句话创建」，或导入已有的 Claude Code、Codex、DeepSeek Harness 角色文件。
2. **技能与知识 → 添加资料**。写下可共享的业务规则，例如“同一订单重复退款只生成一笔冲销”。回到角色编辑页勾选这份资料。只有绑定的角色会自动收到原文，报告可能引用内容。
3. **新建需求**。输入“支持订单部分退款”，点击预览，检查独立评审里是否有退款审计员。选择「SaaS 功能交付」后还可以在开发前确认方案，验证后签核。先用默认流程也可以。
4. **需求池**。多个需求同时推进时，列出各自的可写文件。启动后分别在独立工作区接续，主面板可查看占用和进度。需要提交或合入时，在主项目中单独操作。

![Agent 中心里的常驻评审、项目角色和版本操作](docs/assets/agents.png)

| 我想做什么 | 入口 |
|---|---|
| 创建、启停、恢复角色，选择七套团队模板或分享 JSON | [角色指南](docs/agents.md) · `agent` |
| 复用本地技能或业务资料 | [资料绑定](docs/agents.md#绑定技能知识和执行偏好) · `library` |
| 编排步骤、签核和返工上限 | [工作流指南](docs/workflows.md) · `workflow` |
| 跨工具分工、限制敏感任务、设置并发与费用 | [调度指南](docs/scheduling.md) · `schedule` |
| 导入 GitHub Issues、Jira、飞书需求，管理独立分支 | [需求池指南](docs/backlog.md) · `backlog` |

每个命令都可以在 `python3 .agency/agency.pyz` 后直接使用。默认列出本地状态，编辑支持 `--file` 或 `--data` 提供 JSON 对象。金额与 Token 是派工前估算，执行中的请求可能超额。请以服务商账单为准。

## 查看进度与交接

在安装后的项目根目录运行。工作台每 3 秒比对进度标记，记录变化时更新。直接在编辑器改动代码后，可手动刷新以重新扫描文件。

```sh
python3 .agency/agency.pyz progress
python3 .agency/agency.pyz progress --json
python3 .agency/agency.pyz ui --no-open --port 0
```

`progress` 在协调进程持锁时也能读取当前进度、阻塞原因、原生任务和正在运行的执行器。尚未开始时显示 `idle`。`ui --no-open` 只打印本机地址，端口 `0` 由系统选择，按 Ctrl+C 关闭服务。

| 需要了解什么 | 在 `python3 .agency/agency.pyz` 后加 |
| --- | --- |
| 本机 CLI 是否可发现、项目配置是否有效 | `doctor`，登录和模型权限需另行核对 |
| 语言、框架、模块、导入关系、建议检查 | `analyze` |
| 从离线目录搜索专家 | `roles "多租户权限" --limit 3` |
| 候选版本、风险、待办评审与必过检查 | `status` |
| 当前分工、依赖、每个任务的状态 | `graph` |
| 回传证据、验收结果和交接说明 | `handoff` |
| 已归档迭代、角色表现和经验 | `history`、`insights` |
| 导出离线快照到 `.agency/local/dashboard.html` | `dashboard` |

状态、经验和归档保存在默认由 Git 忽略的 `.agency/local/`。同一工作区最多有一轮活跃迭代。切换宿主时沿用原目录，普通 Git 克隆不会带走本地历史。工作台和导出的报告可能含需求、文件路径及评审内容，分享前请脱敏。

## 从命令行组织迭代

以下示例适合尚未创建迭代的项目。执行到 `graph` 都是本地操作，不会调用模型。`start --path` 提供预计影响范围，`plan --paths` 可另外指定精确的可写文件。

```sh
python3 .agency/agency.pyz start "按租户校验管理员权限，按有效成员去重计费" \
  --path access.py --path billing.py --path test_service.py \
  --accept "外租户管理员无权查询" --accept "同一用户跨项目只计一次"
python3 .agency/agency.pyz plan --preview
python3 .agency/agency.pyz plan
python3 .agency/agency.pyz graph
```

### 选择执行方式

- 使用**宿主原生子代理**时，让宿主在后台运行 `run all --runtime native --allow-write`，继续用 `workers`、`worker-brief`、`worker-return` 处理队列。单独在前台启动会等待宿主回传，直到完成或超时。其他宿主也可使用 [MCP](docs/mcp.md)。
- 小改动可选**单写入者**，在 `start` 后跳过任务图。唯一实现者领取 `brief build`，在主工作区直接修改。核对改动后用 `record build --by "执行者" --note "改动和证据"` 登记。对每个待审角色执行 `brief 角色ID`，由独立评审者核查并用 `record 角色ID --at 评审开始时的候选标识 --by "评审者" --note "证据"` 回传。要求返工时加 `--changes`。
- 调用**多个外部 CLI** 前，请先核对[权限与限制](docs/runtimes.md)，这些调用可能发送项目数据并产生费用。下例假设 `graph` 中计费任务为 `t2`。Codex 负责默认实现，Claude Code 接手计费，DeepSeek Harness 承担独立评审。

```sh
# 仅在已安装并授权下列三个 CLI 时执行
python3 .agency/agency.pyz run all --runtime codex --assign t2=claude \
  --review-runtime dsh --jobs 2 --allow-write
```

每个任务独占分配文件。同批任务全部成功且通过范围检查后才会集成。`reopen t2` 重开该任务及下游，保留其他独立成果。`plan --replace` 会清空本图任务结果，未提供新范围时沿用当前图文件。详见[三种规划方式、逐项执行与局部返工](docs/orchestration.md)。

### 验证和归档

在 `.agency/config.json` 的 `checks` 字段中设置必检命令，例如 `{"unit":["npm","test"],"lint":["npm","run","lint"]}`。可以逐项运行 `verify`，或为 `run all`、`run reviews` 加 `--run-checks` 执行已审阅的配置，再加 `--finish` 自动归档。未配置必检命令时至少手动运行一项检查。以下示例适用于 Python unittest 项目。

```sh
python3 .agency/agency.pyz verify --name unit -- python3 -B -m unittest discover -v
python3 .agency/agency.pyz progress
python3 .agency/agency.pyz handoff
python3 .agency/agency.pyz finish
```

核对测试数量、跳过项和实际覆盖。每项检查用独立名称，同名命令需保持一致。纠正误写的命令时显式加 `--replace-command`。当前候选的实现、独立评审和所有检查通过后进入 `ready`，此时才可归档。归档前可用 `learn "回归经验"`、`rate 角色ID 5 --reason "实际贡献"` 保存脱敏复盘。`abandon "原因"` 保留历史并中止，不撤销改动。

## 安装、升级和卸载

首次安装默认在 `.agents/skills/agency-iterate` 为 Codex 和 DSH 写入共用技能，并在 `.claude/skills/agency-iterate` 为 Claude Code 写入技能。只装一个宿主可执行 `init --host codex`、`init --host claude` 或 `init --host dsh`，其中单独安装 DSH 使用 `.dsh/skills/agency-iterate`。`init --host none` 首次只安装核心。已有项目指令、依赖和根目录的 `.gitignore` 保持不变。

在 `.agency/config.json` 编辑风险规则和必检命令，向 `.agency/roles/` 添加[自定义角色](docs/roles.md)。`.agency/context.md` 会随任务书交给执行者，只填写可共享的架构和业务约束，勿写入凭据或客户数据。

**升级请使用新下载的程序。** 先停止派工并保存进度。在新版 `repo-agency.pyz` 所在目录执行。`--host none` 用于保留之前的宿主选择，省略时默认补齐全部宿主。

```sh
python3 repo-agency.pyz init /path/to/project --upgrade --host none --dry-run
python3 repo-agency.pyz init /path/to/project --upgrade --host none
cd /path/to/project
python3 .agency/agency.pyz --version
python3 .agency/agency.pyz doctor
```

如果通过 Git 使用源码，更新源码不会自动升级目标项目。在**新版源码目录**中运行 `python3 -m repo_agency -C /path/to/project init --upgrade --host none --dry-run`，核对后移除 `--dry-run` 再执行。升级保留项目配置、自定义角色、上下文与历史。遇到手动修改过的托管文件会停止。版本变化会使进行中迭代的旧验收过期，升级后请重开宿主会话，用 `progress` 核对并重验。

卸载前在目标目录运行 `python3 .agency/agency.pyz uninstall --dry-run`，确认后移除 `--dry-run`。只移除校验值匹配的程序和技能，保留项目配置、角色、安装记录和历史。

## 从源码体验

```sh
git clone https://github.com/alobe/repo-agency.git
cd repo-agency
python3 tools/build.py
python3 examples/parallel.py
python3 examples/studio.py dist/repo-agency.pyz
```

构建生成 `dist/repo-agency.pyz`。演示在临时 Git 项目模拟子代理，实际执行工作树集成、回归测试和归档，无需模型账号。也可用 `python3 -m pip install .` 安装 `repo-agency` 命令。查看[原生代理案例](examples/seat_service/README.md)和[同类工具对照](docs/comparison.md)。

## 适用边界与社区

- 并行开发需要已有提交的 Git 仓库根目录，当前不支持子模块、未解决冲突或快照中的符号链接。工作树隔离文件副本，进程仍可能接触系统凭据和网络。请只在可信项目使用，保留独立 CI 和重要操作审批。普通归档不产生 Git 提交。仅显式执行 `backlog deliver` 才创建本地交付提交，`backlog merge` 仅允许快进合入。工具不会自动推送或部署。
- [项目分析](docs/insight.md) · [选角与自定义规则](docs/roles.md) · [快照范围](docs/snapshot.md) · [工作树与故障恢复](docs/worktrees.md) · [官网源码](website/)
- [参与贡献](CONTRIBUTING.md) · [行为准则](CODE_OF_CONDUCT.md) · [安全政策](SECURITY.md) · [版本历史](CHANGELOG.md) · [报告问题](https://github.com/alobe/repo-agency/issues/new/choose)
- Repo Agency 是独立开发的 [MIT](LICENSE) 开源项目。内置角色来自 [Agency Agents 固定版本](https://github.com/msitarzewski/agency-agents/tree/da7d0e86cf249f9912e9352c0e882ad52b7d8b54)，保留[上游 MIT 许可](repo_agency/data/LICENSE-agency-agents.txt)。详见[第三方声明](THIRD_PARTY_NOTICES.md)。
