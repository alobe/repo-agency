# Changelog

## [Unreleased] — 3.1.0 候选版

- 增加[项目自身的迭代验收](docs/iteration-harness.md)。同一输入分别运行基准包与候选包，核对升级、测试、浏览器、便携包与最终交付文件。
- 调整计费条件、关键问题和手动决议的处理。保留不同日期的金额与额外要求，升级后恢复进行中需求的明确金额要求。
- 客户页面绑定检查回执，换页不能复用人工复核结果。待签单改派前须撤回。指派、交接和用量记录按实际成员区分。
- 修复连续验收时点下一项没有响应的问题。保存后刷新中断可以只读取结果，避免重复提交。
- 增加独立的订阅试用入口。需要 Git，固定本机脚本不调用模型。运行真实业务项目仍需另外授权。
- Adds side-by-side iteration checks, active-order upgrade verification, measured previews, member-level usage, ticket withdrawal and an offline subscription trial.

## [3.0.0] — 团队协作与版本签回 / Team delivery

- 提供 Windows x64、Linux x64 及 macOS 双架构便携版，含运行时和订阅计费练习项目。保留轻量启动包、命令行、聊天技能和离线验收。
- 团队工作台支持按项目邀请、指派、提醒、变更需求、设计标注、核对实测和客户在线体验。跨设备需 HTTPS。团队需求默认要求客户确认。
- 必答问题约束开发。明确的量化规则需项目检查返回匹配的实测值。旧回执、重验或改写说明无法解除同一内容的客户退回。
- 执行器区分通知、接收和运行，按确认的授权调度工作树、评审与项目检查。失败后可按新授权接续。
- 新决议、在线交付和签回记录使用状态版本 3。升级时保留历史，较旧程序会拒绝继续处理新版状态。升级前请暂停执行器并停止旧工作台。
- Added runtime-inclusive desktop packages, a project-scoped team workbench, required decisions, measured acceptance, authorized execution and client previews with version-bound confirmation. Upgrade all project tools before sharing new-format records. [Verification](docs/outcomes.md)

## [2.5.0] — 从需求到客户验收 / From request to customer feedback

[整理需求单](https://repo-agency.wang-2014.chatgpt.site/#intake) · [下载桌面启动包](https://github.com/alobe/repo-agency/releases/download/v2.5.0/repo-agency-desktop.zip) · [交付示例](https://github.com/alobe/repo-agency/blob/v2.5.0/docs/delivery.md) · [聊天启动](https://github.com/alobe/repo-agency/blob/v2.5.0/docs/chat.md)

### 一份需求，四种参与方式

- 产品在浏览器整理聊天记录和说明，导出含验收条件与待确认问题的 Markdown 需求单。默认不附原文。
- 开发在桌面选择项目，导入需求单。让编程助手「使用 agency-iterate 打开工作台，等我交接」，再从工作台交给正在等待的会话。已有代码可直接送独立评审。
- 测试在「验收与反馈」逐条记录实测结果，按需并排查看设计图和截图。启用逐条验收后，只有当前版本的每一条都通过才能归档。
- 负责人选择对外文字，制作离线 HTML 验收单。客户回传 JSON，导入退回意见后须重新验收。已归档的交付可以据此生成后续需求草稿。

### 安装与升级

[桌面启动包](https://github.com/alobe/repo-agency/blob/v2.5.0/docs/desktop.md)需要 Python 3.10+ 和 Tk。解压后选项目即可打开本机工作台。旧项目先停止派工，在桌面确认升级，或用新版程序执行 `python3 repo-agency.pyz init /path/to/project --upgrade --host none --dry-run`，核对后去掉 `--dry-run`。升级保留配置和历史，进行中的工作需要重验。请统一各会话版本。

交接只通知本机等待会话。项目操作沿用原有授权。客户验收单由负责人手动传递，不验证客户身份。归档前如需正式签署，请走团队约定的签署流程。

### English

Write a Markdown brief in the browser and open a local project with the desktop picker. Hand off to a waiting coding assistant or submit existing work for review. Testers can compare screenshots and record evidence for each criterion. Customers can return feedback from a standalone HTML form. Imported objections block completion until the affected items are checked again.

The desktop kit requires Python 3.10+ with Tk. For existing projects, stop active work and confirm the upgrade in the picker. Settings and history are preserved. Recheck active iterations and use the same version across hosts. The exchange is offline and does not authenticate signers.

[Source changes](https://github.com/alobe/repo-agency/compare/v2.4.0...v2.5.0) · [SHA-256](https://github.com/alobe/repo-agency/releases/download/v2.5.0/SHA256SUMS.txt)

## [2.4.0] — 角色权限与验收证据 / Role permissions and acceptance evidence

[角色审计和实测](https://github.com/alobe/repo-agency/blob/v2.4.0/docs/review-2.4.md) · [284 个角色明细](https://github.com/alobe/repo-agency/blob/v2.4.0/docs/role-inventory.md) · [六个社区项目对照](https://github.com/alobe/repo-agency/blob/v2.4.0/docs/community-roles.md) · [下载程序](https://github.com/alobe/repo-agency/releases/download/v2.4.0/repo-agency.pyz)

- 默认 17 个角色可开发，267 个只读。中文名、核查依据和实际权限可以在角色中心检索。内置任务书只引用本地整理的专业要求。
- 每条验收标明谁来查。验收条件和授权摘录也能触发专审。新项目默认启用 16 类规则，新增无障碍、可靠性、事件幂等和模型质量。
- 独立评审看不到同事的结论。修复手工录入返工结论被记为通过、空报告或全跳过的 unittest 误判通过等问题。
- 四个独立 Codex 会话在临时计费项目完成两项开发、两项评审和一次集成检查。角色清单逐项测试不等同于模型专业能力认证。

**升级提醒**　暂停派工，停止工作台。下载并核对校验和后，在项目根目录执行以下命令。已有配置、显式角色权限和历史保留。未设置权限的旧版 Markdown 角色默认只读，已分配此类角色的任务需要重新核对，旧验收须重做。

```sh
python3 -I -S ~/Downloads/repo-agency.pyz init --upgrade --host none --dry-run
python3 -I -S ~/Downloads/repo-agency.pyz init --upgrade --host none
python3 .agency/agency.pyz doctor --roles
python3 .agency/agency.pyz sync-rules
```

最后一条只预览。确认采纳后执行 `python3 .agency/agency.pyz sync-rules --apply`，只补缺失的新规则。

### English

17 built-in roles can implement changes by default and 267 are review-only. Acceptance criteria route to named reviewers. New projects add accessibility, reliability, idempotency and model quality checks. Review briefs omit peer verdicts. Explicit rejections, empty evidence and all-skipped direct unittest runs can no longer count as successful checks.

Upgrades preserve configuration and explicit role assignments. Unconfigured legacy Markdown roles now default to review-only. Recheck active plans and repeat acceptance checks. Use `doctor --roles` to inspect effective permissions and `sync-rules` to preview missing rules. Add `--apply` to append them.

## [2.3.0] — 需求资料与聊天启动 / Requirement files and chat launch

[从聊天开始](https://repo-agency.wang-2014.chatgpt.site/#start) · [工作台图解](https://github.com/alobe/repo-agency/blob/v2.3.0/docs/materials.md) · [需求示例](https://github.com/alobe/repo-agency/tree/v2.3.0/examples/requirements) · [下载单文件程序](https://github.com/alobe/repo-agency/releases/download/v2.3.0/repo-agency.pyz)

在项目中打开 Codex、Claude Code 或 DeepSeek Harness，首次使用先按[安装消息](https://github.com/alobe/repo-agency/blob/v2.3.0/docs/chat.md)安装用户技能。以后直接说

> 使用 agency-iterate 初始化、启动工作台，把 ~/需求/订阅升级 里的资料带进新建需求，我先看分工。

- 从文件、文件夹、拖放或本机路径开始。已有迭代时，新草稿进入需求池，不打断手上的工作。
- 核对从需求文档提取的标题与验收条件，查看 Excel 公式和保存值、HTML 原型文字及图片。PDF 和设计源文件可保存副本，不做 OCR。
- 勾选后才把正文摘录交给 Agent。目标和验收条件始终会进入任务书。确认前会重新核对本机路径来源。工作台不会自动调用模型。

**从旧版升级**。暂停派工，停止旧工作台。下载并核对校验和后，在项目根目录执行以下命令。请按实际下载位置调整路径。已有配置、自定义角色和历史保留。升级后须重新验收进行中的任务。

```sh
python3 -I -S ~/Downloads/repo-agency.pyz init --upgrade --host none --dry-run
python3 -I -S ~/Downloads/repo-agency.pyz init --upgrade --host none
python3 -I -S .agency/agency.pyz workbench
```

### English

Install the personal skill once per host. Ask it to open a local workbench with a file or folder. Review the suggested title, acceptance checks, spreadsheet formulas and prototype text before creating an iteration. An active iteration sends new drafts to the backlog. Workers receive the approved goal and checks. Sharing document excerpts is opt-in. The Python standard library remains the only runtime requirement.

[Installation guide](https://github.com/alobe/repo-agency/blob/v2.3.0/README.en.md). Stop older workbenches and workers before upgrading. Revalidate active work afterward.

## [2.2.0] — 简化工作台 / Compact workbench

[官网示例](https://repo-agency.wang-2014.chatgpt.site/#demo) · [工作台图解](https://github.com/alobe/repo-agency/blob/v2.2.0/docs/design-2.2.md) · [下载单文件程序](https://github.com/alobe/repo-agency/releases/download/v2.2.0/repo-agency.pyz)

- 进度页按开发、评审和验收分组，点「未完成」只看待办。每组显示完成数，异常状态单独标出。
- 点任务行看详情，点角色行打开配置。停用、删除等操作仍需单独确认。
- 创建、预览和确认共用一个对话框。五个管理页共用一套加载占位，后台刷新保留已加载的列表。
- 官网首页提供可操作的席位计费示例。点任务看职责，再点一次回到阶段说明。

已有项目请暂停派工，关闭旧工作台，用新程序在项目根目录运行以下命令。请按下载位置调整路径。配置、自定义角色和历史记录会保留，**进行中的迭代需要重新验收**。

```sh
python3 ~/Downloads/repo-agency.pyz init --upgrade --host none --dry-run
python3 ~/Downloads/repo-agency.pyz init --upgrade --host none
python3 .agency/agency.pyz ui
```

### English

Track outstanding work in a grouped list. Open a task or role by clicking its row. Destructive actions still require confirmation. The workbench keeps a single dialog, preserves the current view on refresh and uses one loading placeholder across management pages.

[Installation guide](https://github.com/alobe/repo-agency/blob/v2.2.0/README.en.md). Pause workers and close the older workbench before upgrading. Revalidate active work after the update.

## [2.1.0] — 紫色主题与工作台改版 / Violet workbench

[官网](https://repo-agency.wang-2014.chatgpt.site/) · [工作台图解](https://github.com/alobe/repo-agency/blob/v2.1.0/docs/design-2.1.md) · [下载单文件程序](https://github.com/alobe/repo-agency/releases/download/v2.1.0/repo-agency.pyz)

- **需求进度** 集中展示开发、评审和验收，按阶段提示下一步。点「未完成」就能找到阻塞项。
- **快速导航** 将 11 个页面分成迭代协作、团队与策略、项目记录三组。手机和窄窗口可用「全部页面」跳转。
- **团队与工作流** 支持在成员选择器里搜索和查看已选数量。工作流突出当前步骤，需求池显示文件被哪条需求占用。
- **界面与交互** 官网、本机工作台和离线快照采用紫色主题。改进窄屏弹窗、键盘焦点与对比度。修复刷新时连接中断可能在终端打印异常的问题。

下载 `repo-agency.pyz`，进入项目根目录后运行 `python3 ~/Downloads/repo-agency.pyz ui`。请按下载位置调整路径。已有项目请先暂停派工并关闭旧工作台，用新程序执行以下命令。配置、宿主选择、角色和历史保留，**进行中的迭代需要重新验收**。

```sh
python3 ~/Downloads/repo-agency.pyz init --upgrade --host none --dry-run
python3 ~/Downloads/repo-agency.pyz init --upgrade --host none
python3 .agency/agency.pyz ui
```

### English

The website, local workbench and offline report share a violet theme. The overview separates development, review and verification, with a shortcut to the next relevant step. Use the compact page picker on narrow screens. Search the roster, see which approval is due and identify requests sharing a file. Keyboard focus now follows dialog transitions.

[Read the installation guide](https://github.com/alobe/repo-agency/blob/v2.1.0/README.en.md). Pause workers and close the old workbench before upgrading with the new download. The commands above retain host choices, configuration, roles and history. Revalidate active work after upgrading.

## [2.0.0] — 项目专家与多需求协作 / Project agents and parallel requests

[官网与角色试验区](https://repo-agency.wang-2014.chatgpt.site/#roles) · [中文指南](https://github.com/alobe/repo-agency/blob/v2.0.0/README.md) · [English guide](https://github.com/alobe/repo-agency/blob/v2.0.0/README.en.md) · [评审记录](https://github.com/alobe/repo-agency/blob/v2.0.0/docs/review-2.0.md)

- **Agent 中心** 支持从描述生成草稿、跨工具导入、角色版本恢复、七套团队模板及 JSON 分享。新建项目角色默认只读评审。
- **技能与知识** 将可共享的项目资料绑定到指定角色。导入和工具标识不授予执行权限。
- **工作流** 支持前置确认、独立评审、实际检查、返工额度和最终签核。默认标准流程保留原来的使用方式。
- **调度与成本** 支持按任务或角色选择执行器与模型、可信本机适配器、敏感任务限制、只读故障回退和用量统计。费用为调用前估算，实际以账单为准。
- **需求池** 支持 GitHub Issues、Jira、飞书或 JSON 单向导入。独立工作树隔离需求，检查文件冲突。仅通过显式命令进行本地交付和快进合入。

下载 [repo-agency.pyz](https://github.com/alobe/repo-agency/releases/download/v2.0.0/repo-agency.pyz)，在项目根目录运行 `python3 /path/to/repo-agency.pyz ui`。需要 Python 3.10+，并行工作树需要已提交的 Git 仓库。默认不会调用付费模型。

**从旧版升级** 请先停止派工。用新文件运行 `python3 repo-agency.pyz init /path/to/project --upgrade --host none --dry-run`，核对后移除 `--dry-run` 再执行。保留现有宿主、配置和历史，未完成迭代需重新验收。旧版手写角色保留原有开发能力，纯审核角色请设置 `review_only` 或在工作台切换到只读。

### English

Create and version project roles, attach Markdown skills and knowledge, define approval checkpoints, set per-role routing and budgets, and run parallel requests in separate Git worktrees. New managed roles default to review-only. Host permissions, network isolation and identity checks remain the operator’s responsibility. Usage estimates can differ from invoices. External tracker integrations are one-way.

Run `python3 /path/to/repo-agency.pyz ui` at the project root. For upgrades, stop workers and preview `init /path/to/project --upgrade --host none --dry-run` using the new app. Repeat without `--dry-run` and revalidate active work. The release includes the standalone app, wheel, source archive and SHA-256 checksums.

## [1.1.0] — 本机工作台与进度跟踪 / Local workbench and progress

### 中文

- 新增[中英文官网](https://repo-agency.wang-2014.chatgpt.site/)，可交互查看席位计费案例和安装指南。源码位于 `website/`。
- 在项目根目录运行 `ui`，首次自动安装，后续复用已有配置。填写需求和验收条件、预览分工、确认创建后，复制执行指令交给宿主。创建迭代不会调用模型。
- 工作台分别显示开发、独立评审和检查进度，支持查看任务证据、重开和归档。新增 `progress` 与 `progress --json`，执行期间也能查询阻塞和下一步。
- `plan --replace` 默认沿用已分配文件。支持含方括号的动态路由，拒绝已存在却未纳入快照的目标。
- 重记实现会更新候选标识。独立评审会核对本轮全部实现者。修复中断回滚、旧原生任务、验证超时和升级冲突等问题。详见[中文评审记录](docs/review-1.1.md)。
- **升级前停止派工**，用新版程序运行 `python3 repo-agency.pyz init /path/to/project --upgrade --host none --dry-run`，确认后去掉 `--dry-run`。保留宿主选择、配置和历史，进行中的迭代需要重验。见[升级说明](README.md#安装升级和卸载)。

### English

- Explore the [bilingual project site](https://repo-agency.wang-2014.chatgpt.site/) and follow a sample billing change through review and rework. Source lives in `website/`.
- Launch `ui` from a project root to install or reuse the local workbench. Preview assignments, create an iteration and copy instructions to the host. Creation makes no model calls.
- Track development, reviews and checks separately. Inspect task evidence, reopen work or archive a passing iteration. Use `progress` or `progress --json` to see blockers and next steps during execution.
- Preserve assigned files when replacing plans, support literal route names such as `app/[tenant]/page.tsx` and reject existing targets missing from the snapshot.
- Issue a new candidate when implementation is recorded again. Check reviewer independence against all prior contributors. Improve interrupted write recovery, expired native requests, verification timeouts and upgrade locking.
- **Upgrade** with the new archive using `python3 repo-agency.pyz init /path/to/project --upgrade --host none --dry-run`. Stop dispatch, review the preview and repeat without `--dry-run`. See [upgrade instructions](README.en.md#install-and-upgrade).

## [1.0.0] — First public release

- Analyze an existing project locally and plan scoped tasks from file dependencies, a JSON plan or an explicitly selected CLI.
- Route 284 bundled Agency Agents roles using project rules, risk signals, reviewed lessons and role ratings.
- Run independent tasks in isolated Git worktrees. Check file ownership and integrate each batch before starting dependent tasks.
- Use native subagent delegation, Codex, Claude Code and DeepSeek Harness in one project. Expose 13 read-only and 7 optional coordination tools over MCP.
- Associate reviews and checks with a candidate. Reopen a task and its dependents without discarding independent results.
- Export an offline workbench or run a local management view on loopback.

### Upgrading from 0.1.0

Run `python3 repo-agency.pyz init /path/to/project --upgrade` with the new archive. Project configuration, custom roles and history are preserved. Existing rules are not overwritten. Recheck active work because the updated policy version invalidates previous acceptance.

[3.0.0]: https://github.com/alobe/repo-agency/releases/tag/v3.0.0
[2.5.0]: https://github.com/alobe/repo-agency/releases/tag/v2.5.0
[2.4.0]: https://github.com/alobe/repo-agency/releases/tag/v2.4.0
[2.3.0]: https://github.com/alobe/repo-agency/releases/tag/v2.3.0
[2.2.0]: https://github.com/alobe/repo-agency/releases/tag/v2.2.0
[2.1.0]: https://github.com/alobe/repo-agency/releases/tag/v2.1.0
[2.0.0]: https://github.com/alobe/repo-agency/releases/tag/v2.0.0
[1.1.0]: https://github.com/alobe/repo-agency/releases/tag/v1.1.0
[1.0.0]: https://github.com/alobe/repo-agency/releases/tag/v1.0.0
