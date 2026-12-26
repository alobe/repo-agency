# 在同一个 SaaS 仓库里，多个 Agent 怎么协作？

> 本研究以 1.0 为基线。1.1 新增本地工作台创建需求及进度跟踪，见[当前用法](../README.md)与[版本评审](review-1.1.md)。

**多智能体研发工作台与编排工具比较** · 2026-12-26 · 公开资料研究与本地执行记录

> **结论**　OpenTeams 已有 Agency 角色与跨工具分工，LoopForge 覆盖从需求到 PR 的自托管流程，gstack 和 BMAD Loop 已有工作树与集成检查。Repo Agency 把风险选角、限定文件的并行实现、下游返工和版本验收放进已有代码目录。本报告对照 24 个产品或组合，并附一轮实际席位计费交付的证据。

## 01　结论如何得出

研究对象是**在已有 Git 项目内完成迭代**的产品。对比从需求到交付的路径，优先收录能直接消费 Agency 角色、能调度真实编程工具、或能跨会话保留交付依据的方案。纯模型群聊、通用智能体 SDK、从零生成应用的平台作为相邻市场处理。材料来自公开官方文档、仓库、工作流提示模板和关键源码。对照产品依据公开材料，Repo Agency 另有本地执行记录。各链接反映所引版本，公开代码可能领先于已发布安装包。没有找到公开说明的能力不能据此判为不支持。

**要说清“动态组队”，先分开四种动作。**

1. **发现角色**。当前仓库里需要谁？是按模板点名、已有团队中路由，还是从外部目录检索？能否在看到新代码后调整？
2. **执行任务**。角色是同一会话改变口吻，还是独立子会话，或真的启动另一个编码 CLI？能否看见同一份实际修改？
3. **移交工作**。新的执行者拿到的是聊天摘录、任务状态、未提交补丁、还是可复查的验收记录？能否脱离原工作台？
4. **接受交付**。工作进程结束、审阅者同意、自动测试通过、允许合并是四个不同的状态。哪一层能强制阻止继续？

## 02　能力对照表

表中写的是可查到的具体机制。入口指用户从哪里开始，角色指由谁选择执行者，执行列区分同宿主委派和跨工具运行。点击产品名或文末的机制链接查看原始资料。网页版可按产品或能力关键词检索。

| 产品或组合 | 入口与选角 | 执行与代码边界 | 交接、验收及限制 |
|---|---|---|---|
| **Repo Agency 1.0（研究时版本）** | 仓库 Skill、CLI、MCP，按风险、路径与历史选角 | 宿主原生子代理或混合 CLI，分批独立工作树 | 文件归属检查、局部返工、候选版本验收、离线与本机工作台 |
| [Agency Agents App](https://github.com/msitarzewski/agency-agents-app) | 桌面浏览和选择 Agency 角色 | 为多种工具生成配置 | 记录安装文件与漂移，管理对象是角色配置 |
| [Agency × Hermes](https://github.com/msitarzewski/agency-agents/blob/da7d0e86cf249f9912e9352c0e882ad52b7d8b54/integrations/hermes/README.md) | 按能力检索、查看、载入 | 通过 Hermes 原生生命周期委派 | 要区分返回角色提示、已派发和最终完成 |
| [Agency Router](https://github.com/Dream-Fsh/agency-router/blob/df6157915435061d9345066ff6d998c61fa46803/SKILL.md) | Codex Skill 从本地 Agency 库组队 | 宿主并行委派，声明文件归属 | 提示协调者整合、运行验收，依赖宿主执行指令 |
| [DSH Agency · kaijia323](https://github.com/kaijia323/dsh-agency-agents/blob/d2018f51e1b27986462cddbbe31f439d9498072d/README.md) | 检索中文专家、读取 NEXUS 剧本 | 真正创建角色子代理，可并发 | 角色注入依赖 persona 能力，详见下一节 |
| [DSH Agency · MichengAI](https://github.com/MichengAI/dsh-agency-agents/blob/e50c453516458d097188a547f91182acc06643cc/README.md) | 可视化管理专家和团队 | 接力、并行和评审，按宿主能力降级 | 区分启用专家与实际启动任务 |
| [Agency Orchestrator](https://github.com/jnMetaCode/agency-orchestrator/blob/575ffdc13e319d11042cafd088e8c96482b97262/README.md) | Studio、桌面与 CLI，从专家库组队 | 多提供方、步骤依赖、产出文件 | 支持续跑、反馈返工。默认连接器有写入限制 |
| [OpenTeams](https://github.com/openteams-lab/openteams/blob/09c4138790e16d5a975289a37647844cd8f34709/README.md) | 桌面工作台，Agency 衍生成员，按可用名单分工 | 跨 CLI 会话协作、可按会话开工作树 | 步骤重试、条件式评审返工、成本记录 |
| [腾讯 LoopForge](https://github.com/Tencent/LoopForge/blob/e66fbac189bbf11379da13cd62c5954df6e6687c/README.md) | 自托管工作台，Main Bot 和项目角色 | 每个 LOOP 角色可选 CLI，支持 Claude Code、Codex、DSH | 运行快照、脚本、人工审批、退回、PR |
| [Multica](https://github.com/multica-ai/multica/blob/4ba109ea9d8ee7cc6fcc54a9cafb99a14ecf637a/apps/docs/content/docs/squads.mdx) | 把 Issue 指派给 Squad，队长在成员内选人 | 多工具执行器，团队里可有人类成员 | 指派给队伍不会自动提高并发，按工单接力 |
| [Paperclip](https://github.com/paperclipai/companies#agency-agents) | 预建 AI 公司，可导入 Agency 组织 | 按组织、负责人和 Issue 工作 | 可配运行时审查和批准，排除原执行者 |
| [Conductor](https://www.conductor.build/changelog/0.107.0-introducing-conductors) | 长期协调会话，创建和跟进工作区 | 多个编码工具，工作区可分开 | 可向人提问，提供 Checks。要看检查结果而非空闲状态 |
| [Paradev（原 Superset）](https://docs.paradev.com/skills) | 桌面工作台、Skill 与 MCP | 创建工作区、启动、等待、读取不同 CLI | 历史记录支持范围随 CLI 而异，交接涉及敏感上下文 |
| [Vibe Kanban](https://www.vibekanban.com/docs/integrations/vibe-kanban-mcp-server) | 看板及 MCP，可选 executor 和 variant | 工作区下多个会话共享文件 | 本地会话操作与自托管项目管理分离，维护状态见下文 |
| [AWS Labs CAO](https://github.com/awslabs/cli-agent-orchestrator/blob/734fd94c34f16aa067be55e88da4328dc58d1943/docs/agent-profile.md) | CLI、MCP、Web，从已装角色按能力检索 | 跨 CLI 分派，可选工作树 | Python 工作流并发，持久日志恢复。YAML 语义有区别 |
| [Agent Orchestrator](https://github.com/OrchestratorInc/agent-orchestrator/blob/9b33ad3cef8a78cbf496831f66ba1434bbf16d68/README.md) | CLI、MCP 和工作台，派 worker 或子任务 | 多宿主，子代理默认共享目录，可选择隔离 | 支持切换执行器，用交接说明和变更文件重建上下文 |
| [gstack Crew](https://github.com/garrytan/gstack/blob/5e799b65190b66681baa41d6810e049fb21b4ea0/docs/captain-without-capy.md) | 本地控制器，按任务给范围和宿主 | Claude Code 与 Codex 可混跑，各自工作树 | 路径冲突预检、预算、崩溃恢复、按指定 SHA 进入合并队列 |
| [Ruflo](https://github.com/ruvnet/ruflo/blob/main/v3/@claude-flow/codex/src/dual-mode/cli.ts) | 双工具任务模板、可自定义 worker | Claude 与 Codex 可顺序或并发 | 使用工作树时，依赖任务完成后仍需集成代码 |
| [Gas Town](https://github.com/gastownhall/gastown) | 持久任务、专职角色和队列 | 多执行器、工作树、任务记录 | 合并队列有检查路径，未配置时不能假设执行测试 |
| [BMAD Loop](https://github.com/bmad-code-org/bmad-loop/blob/1bb0c431bc7ce9d629a757ec05f52d44dc3cb29c/README.md) | 从故事或票据启动，由程序控制阶段 | 可按阶段切换 CLI，票据可并行隔离 | 复查磁盘、基线、变更和命令结果，失败返工。早期测试版 |
| [Sopify + Orca](https://github.com/evidentloop/sopify/blob/2fb6aaee3f46bf0c6db25222771a03ab6283897f/docs/orca.md) | 仓库内计划和凭据，外层负责派工 | 一个负责人，受限执行者与独立复核者 | 跨会话交接、计划版本、代码 SHA、命令和证据 |
| [Superpowers](https://github.com/obra/superpowers/blob/main/skills/subagent-driven-development/SKILL.md) | 多宿主 Skill，按计划给每项任务派新人 | 宿主有委派能力时执行 | 逐任务核对规格和质量，最后审查整个分支 |
| [Claude Code Agent Teams](https://code.claude.com/docs/en/agent-teams) | 交互会话内团队、消息、共享任务 | 同宿主，需安排文件分工 | 实验功能，完成钩子能拒绝结束，非交互模式有限制 |
| [Codex](https://developers.openai.com/codex/subagents/) | 项目自定义角色、原生子代理 | 同宿主继承沙箱，可另用应用工作树 | 多个并行对话与同一次迭代的统一验收需要分开配置 |
| [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/docs/subsystems/subagent.md) | 本地子代理，另有官方外部插件 | 可委派给原生 Claude Code 和 Codex | 外部委派为一次性任务，父级要自己检查代码变更 |

## 03　最接近原设想的项目，分别走到了哪一步

### OpenTeams　可视化组队与退回范围

[管理团队文档](https://github.com/openteams-lab/openteams/blob/09c4138790e16d5a975289a37647844cd8f34709/docs/zh-Hans/advanced-usage/create-team.mdx#L7-L40)写明预设 160 名成员来自 Agency Agents 的改编，并可给成员指定 Agent、模型、工作区路径、职责、技能。这里的数量只对所引版本有效。它甚至已有 [DSH 执行器源码](https://github.com/openteams-lab/openteams/blob/09c4138790e16d5a975289a37647844cd8f34709/crates/executors/src/executors/deepseek_harness.rs)，具体发行版可用性需另核。

[工作流规划模板](https://github.com/openteams-lab/openteams/blob/09c4138790e16d5a975289a37647844cd8f34709/docs/qa/workflow-prompt-reference.md#L86-L100)要求按可用成员 ID 分配任务。评审节点只有声明了 reviewScope，才会形成明确的退回重做范围。这个细节说明“有审查员”和“知道该把什么退回给谁”有很大距离。

[同工作区并发模板](https://github.com/openteams-lab/openteams/blob/09c4138790e16d5a975289a37647844cd8f34709/docs/qa/workflow-prompt-reference.md#L318-L326)要求成员先建独立工作树再同步。和平台为整个会话提供的工作树是两个层级。团队准则文档也明示依靠智能体遵从。

### 腾讯 LoopForge　从需求到 PR 的自托管流程

[项目说明](https://github.com/Tencent/LoopForge/blob/e66fbac189bbf11379da13cd62c5954df6e6687c/README.md#L37-L69)同时提供两种模式。临时需求由 Main Bot 叫项目角色介入。流程成熟后，把 Agent、脚本、人工决策和子流程保存成 LOOP。每个角色能分开选执行器、模型、规则、技能和工具。代码和组织都有自己的基础设施时，这条路线已经覆盖相当多的需求。

[工作区设计](https://github.com/Tencent/LoopForge/blob/e66fbac189bbf11379da13cd62c5954df6e6687c/docs/conversation-workspaces.md#L30-L48)揭示了关键边界。普通对话的子代理与 Main Bot 共享已绑定工作区。平台能保存快照、重试、接管，不能由“有 Docker”推导出每个成员都看见隔离的工作副本。对坚持在原仓库中启动、无需常驻平台的团队，部署和项目登记成本是另一个决策因素。

### Agency Router、Hermes 与 DSH　宿主内选角和委派

[Codex 社区 Skill](https://github.com/Dream-Fsh/agency-router/blob/df6157915435061d9345066ff6d998c61fa46803/SKILL.md)已把理解需求、选协调者与互补专家、避免多人写同一文件、并行派工、整合和验收写成流程。它是很好的最低成本对照组。上游的 [Hermes 插件](https://github.com/msitarzewski/agency-agents/blob/da7d0e86cf249f9912e9352c0e882ad52b7d8b54/integrations/hermes/README.md)则实现检索、查看、载入、委派四种接口。不能用角色数量作为区分标准。

[kaijia323 的 DSH 插件](https://github.com/kaijia323/dsh-agency-agents/blob/d2018f51e1b27986462cddbbe31f439d9498072d/src/tools.js#L229-L272)已有并发团队工具。[委派源码](https://github.com/kaijia323/dsh-agency-agents/blob/d2018f51e1b27986462cddbbe31f439d9498072d/src/delegation.js#L60-L80)会检查 provider 的 persona 能力。[官方 Codex](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/subagent/subagent-codex/README.md#L73-L77) 和 [Claude Code](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/subagent/subagent-claude-code/README.md#L75-L79) 插件接收独立文本任务，不能追问同一外部子会话。把这三个插件同时装上，不代表专家身份能原样跨工具传递。适配器需要把角色要点、读写边界和验收要求转成目标执行器可接受的完整任务，并另行核对结果。

### 两个名字很像的项目，解决不同问题

- **jnMetaCode / Agency Orchestrator** 有[自动组队](https://github.com/jnMetaCode/agency-orchestrator/blob/575ffdc13e319d11042cafd088e8c96482b97262/src/cli/compose.ts)和分步产出。其 [Claude 连接器](https://github.com/jnMetaCode/agency-orchestrator/blob/575ffdc13e319d11042cafd088e8c96482b97262/src/connectors/claude-code.ts#L151-L166)默认关闭工具，[Codex 连接器](https://github.com/jnMetaCode/agency-orchestrator/blob/575ffdc13e319d11042cafd088e8c96482b97262/src/connectors/codex-cli.ts#L19-L28)传入只读沙箱。适合比较多角色分析、脚手架与交付文档。复用 CLI 登录凭证并不能证明各步骤拥有真实项目的写权限。
- **OrchestratorInc / Agent Orchestrator** 有[跨 Agent 子任务](https://github.com/OrchestratorInc/agent-orchestrator/blob/9b33ad3cef8a78cbf496831f66ba1434bbf16d68/backend/internal/session_manager/prompt.go#L721-L758)、[DSH 接口](https://github.com/OrchestratorInc/agent-orchestrator/blob/9b33ad3cef8a78cbf496831f66ba1434bbf16d68/docs/harnesses/deepseek-harness.md#L71-L93)和[切换执行器](https://github.com/OrchestratorInc/agent-orchestrator/blob/9b33ad3cef8a78cbf496831f66ba1434bbf16d68/backend/internal/service/chat/provider_switch.go#L887-L938)。它会停止原执行器，整理交接说明和变更文件，再启动目标执行器。默认共享目录能看到未提交修改，而从最近提交开出的工作树未必看得到。审查者拿到哪份代码，必须单独确认。

### AWS CAO、gstack 和 BMAD Loop　自建执行引擎前的三项对照

[CAO 的 find_profiles](https://github.com/awslabs/cli-agent-orchestrator/blob/734fd94c34f16aa067be55e88da4328dc58d1943/docs/agent-profile.md#L279-L292)能够用能力描述和标签搜索已安装的角色。[工作流说明](https://github.com/awslabs/cli-agent-orchestrator/blob/734fd94c34f16aa067be55e88da4328dc58d1943/docs/workflows.md#L1-L24)区分支持分支并发的 Python 层和功能更有限的 YAML 层。工作流文件被成功解析，仍然不能证明会并发执行。

[gstack 的本地运行器](https://github.com/garrytan/gstack/blob/5e799b65190b66681baa41d6810e049fb21b4ea0/crew/lib/crew-local-runner.ts#L603-L713)会检查事先声明的路径冲突，[运行文档](https://github.com/garrytan/gstack/blob/5e799b65190b66681baa41d6810e049fb21b4ea0/docs/captain-without-capy.md#L18-L39)覆盖隔离、花费边界、崩溃恢复与合并。两份计划路径没有重叠，依然可能分别改变同一 API 的提供端和消费端。最终需要联合测试。

[BMAD Loop 的票据并行](https://github.com/bmad-code-org/bmad-loop/blob/1bb0c431bc7ce9d629a757ec05f52d44dc3cb29c/docs/tickets-guide.md#L114-L146)包含有序集成和候选结果复验。在这种分工下，模型解释需求和提出改动，程序判断进程退出、基线、重试预算及验证命令。其[配置参考](https://github.com/bmad-code-org/bmad-loop/blob/1bb0c431bc7ce9d629a757ec05f52d44dc3cb29c/docs/reference/configuration.md#L140-L150)所引版本默认 permission_mode 为 bypass，不能直接照搬到有真实凭证的开发机。

### Sopify + Orca　对仓库内交接方案最直接的挑战

[详细协作约定](https://github.com/evidentloop/sopify/blob/2fb6aaee3f46bf0c6db25222771a03ab6283897f/docs/orca.md)已经包括唯一计划维护者、受限的执行者、独立审查者、计划版本、代码 SHA、未提交 diff、命令、结果、证据位置和复核人。换会话时校验计划、检查点和交接记录。它还明确 worker_done 只表示执行者返回。

因此，单独提出“在仓库放一个 .agency 目录，记录计划和 SHA”也不够独特。SaaS 风险的识别与反例验收是另外两个可独立比较的环节。

## 04　同一个 SaaS 需求，工作流的差异会出现在哪里

**桌面推演，未实际运行。** 假设已有 B2B SaaS 将按项目收费改为按工作区活跃席位收费。一个人在多个项目只计一次。只有当前工作区管理员能看账单，降级在下一个账期生效。已有客户不应被重复扣款。

| 变更时刻 | 现成方案可覆盖的环节 | 团队还要做的判断或配置 |
|---|---|---|
| 产品说“增加席位计费” | Agency Router 和 Hermes 能找计费专家，OpenTeams 给可用成员派任务 | 明确生效时间、计费身份、退款与存量客户规则。产品决策有歧义时先确认 |
| 阅读代码后发现按项目存成员、跨租户缓存 | Multica 队长可改派，CAO 可检索更多 profile | 识别同一用户在多租户下权限不同，决定补身份专家，明确用哪个回归用例证明 |
| 前后端同时修改 | gstack 能分工作树，LoopForge 能安排脚本和人工步骤 | 冻结金额单位、账期时区、接口契约。独立工作树仍可能连同一测试数据库或使用相同端口 |
| 编码工具额度耗尽 | Agent Orchestrator 能切换执行器，Sopify 可留交接记录 | 识别尚未提交的补丁、未通过的验收和未授权外发的上下文。下一人从正确版本继续 |
| 审阅时计费事件处理代码又改了 | BMAD Loop 可复测，Paperclip 能要求独立审批 | 先前测试对应旧版代码。按改动范围作废相关结果，无法判断影响时重跑完整必测集 |
| 合并前收到三份“通过” | 工作台能收集答案，CI 能运行仓库检查 | 最终合并候选必须通过合同规定的自动检查，保留人工批准项。模拟支付事件，不动生产账单 |

### 对应的实际交付

把上面的大需求收窄到两条可执行规则，在独立的 Python 项目里跑了一轮原生子代理协作。成员数据使用合成元组。任务 A 校验目标租户管理员，任务 B 计算去重席位数。二者从共同基线进入各自工作树，集成后 C 读取两份结果补测。

| 观察对象 | 实际结果 | 证据边界 |
|---|---|---|
| 代码写入 | 3 个任务完成，3 个业务文件发生修改，原有未跟踪笔记保留 | 使用项目外临时 Git 工作树，主仓库 HEAD 保持不变 |
| 租户边界 | 只有目标租户有效的 owner 或 admin 可查看 | 覆盖跨租户同名用户、停用、访客及有效身份共存 |
| 计费规则 | 对有效 admin、owner、member 的用户 ID 去重 | 对 32,768 组三记录组合独立比对计数，未接入真实账单或支付系统 |
| 最终验收 | 代码、身份、计费 3 份评审与 5 项单元测试通过 | 候选标识前 12 位为 `e6dcba6223a4`，只代表这一轮样例 |
| 变更后复核 | 另一次自动化测试重开 A，保留 B，重跑 A 和 C，并重新验收 | 真实 Git、真实检查命令、模拟执行者。原生样例未刻意制造返工 |

此次记录来自 1.0 开发构建，实际调用宿主的原生子代理。由协调者派发和回传，评审包含跨任务复核和协调者复核。独立性依靠宿主和参与者遵守分工，框架仅能校验登记的标识。没有把原生任务数当成独立模型或独立人类的数量。正式包另对任务标题和 `access.py` 的路径选角做了细化。

## 05　Repo Agency 1.0 与已有产品的具体分界

| 同类能力 | 现成产品已覆盖 | 本次实现及代价 |
|---|---|---|
| 角色发现 | Agency App 管理角色文件，Agency Router、Hermes 和 DSH 插件可在宿主内发现、选取或委派角色 | 284 份固定版本正文随程序离线安装。需求、初始差异、后续路径和项目规则决定必审角色。保留命中过的风险，能解释增选原因，也可能产生误报 |
| 跨宿主 | OpenTeams、LoopForge、Agent Orchestrator 提供多执行器接入 | 单个任务可覆盖执行器，另选评审执行器。CLI 进程按任务新建，原生模式由当前宿主派发。通过工作文件、任务摘要和候选证据换工具，不能续接其他工具内部的隐含会话 |
| 编排粒度 | Multica 在工单和队长之间移交，LoopForge 复用脚本与人工步骤，OpenTeams 声明退回范围 | 单工作区一次活跃迭代，按精确文件和任务依赖切分。环路合并或拒绝，返工沿下游传播。跨仓库项目组合和组织审批不在本地调度范围 |
| 并发写入 | gstack Crew 已有工作树、路径冲突检查、预算与合并管理 | 从包括未提交编辑的同一工作区快照复制。整批校验实际文件变化、暂存区和基线，越界不集成。一个文件只能归一人，磁盘使用随同批工作树数增加 |
| 交接与验收 | Sopify + Orca 记录计划和证据，BMAD Loop 复验候选，Paperclip 可要求独立审批 | 工作区内容、权限位、规则、任务图和评审名单参与版本标识。归档前核对当前实现、全部评审和检查。可写本地目录的人能改记录，无法替代独立服务端审批 |
| 历史与复盘 | 桌面工作台可以保留会话，组织平台保留工单和运行记录 | 仅从本机已完成迭代按风险、目录、扩展名召回最多 3 条明确记录的经验，增选至多一位有好评的评审者。规则排序可追溯，样本少时容易偏向熟悉的领域 |
| 交互入口 | Conductor、Paradev 和 Vibe Kanban 提供长期工作空间或多会话管理 | 现有项目内放置 Skill、CLI 和 stdio MCP。网页展示任务图和证据，允许有限的本机协调操作。没有远程多人登录、托管调度、费用结算或自动部署 |

**核心判断**　角色数量、多 CLI、工作树、交接档案都已有先例。这里的差异集中于一次改动如何触发专项评审，哪些任务可继续沿用，证据对应哪份代码，以及谁能在原工作区接手。功能组合有重叠，公开资料无法证明全球首创，也无法推出质量或成本领先。

### 宿主和执行权限

- **Claude Code** 的 [Agent Teams](https://code.claude.com/docs/en/agent-teams) 与 [Dynamic Workflows](https://code.claude.com/docs/en/workflows) 提供宿主内协作机制。本工具的外部调用使用非交互模式，限制读写工具，不提供 Bash。项目命令另由验证器运行。
- **Codex** 的[自定义子代理](https://developers.openai.com/codex/subagents/)与[应用工作树](https://developers.openai.com/codex/app/worktrees/)可分别配置。这里由项目调度器分配工作树。外部适配器按 JSONL 完成事件解析最终消息。
- **DeepSeek Harness** 的宿主委派与外部 headless 会话路径不同。适配器核对 session 和 final 的标识、退出原因以及失败工具事件。三款工具均可在原生队列中由宿主协调，也可作为新进程调用，实际可用范围取决于具体版本、权限与登录。
- **外部接管** 涉及 [Paradev MCP](https://docs.paradev.com/mcp-server) 及其[会话交接](https://docs.paradev.com/agent-sessions)、[Agent Orchestrator 本机 MCP](https://github.com/OrchestratorInc/agent-orchestrator/blob/9b33ad3cef8a78cbf496831f66ba1434bbf16d68/docs/cli/README.md#L437-L468) 和 [CAO 跨提供方示例](https://github.com/awslabs/cli-agent-orchestrator/blob/734fd94c34f16aa067be55e88da4328dc58d1943/examples/basics/cross-provider/README.md)。[CCG 的 DSH 版](https://github.com/fengshao1227/ccg-workflow/tree/main/dsh-ccg)展示了通过提供方 API 混用模型的另一条路径。
- **管理边界** 可从 [Vibe Kanban 维护公告](https://www.vibekanban.com/blog/shutdown)、[Paperclip 运行时审批](https://github.com/paperclipai/paperclip/blob/6c29d0bb2e5688f73b98d1355a652811ba55e926/docs/guides/execution-policy.md#L40-L46)、[Multica 权限模型](https://github.com/multica-ai/multica/blob/4ba109ea9d8ee7cc6fcc54a9cafb99a14ecf637a/apps/docs/content/docs/security-model.mdx#L12-L18)和[许可](https://github.com/multica-ai/multica/blob/4ba109ea9d8ee7cc6fcc54a9cafb99a14ecf637a/LICENSE#L24-L47)、[Gas Town 未配置检查时的行为](https://github.com/gastownhall/gastown/blob/c781c1204077a55db0f0a5413293d518ca69ee43/internal/refinery/batch.go#L359-L376)看出。工具支持某项能力与组织实际启用该能力有差距。

## 06　多 Agent 在什么条件下值得

- [Anthropic 的多智能体研究系统复盘](https://www.anthropic.com/engineering/multi-agent-research-system)指出，依赖紧密、共享上下文多的任务比独立研究更难并行。其约 15 倍 Token 数据以普通聊天为对照，**不可换算成软件迭代成本倍数**。
- [Towards a Science of Scaling Agent Systems](https://arxiv.org/abs/2512.08296) 对 260 种配置进行比较。可分解任务和顺序规划任务的结果方向不同，不能从“人数更多”推导出“完成更快”。这些基准没有给上述产品排性能名次。
- [Why Do Multi-Agent LLM Systems Fail?](https://arxiv.org/abs/2503.13657) 将 14 类失效模式归纳为系统设计、代理间不一致、任务验证三组。团队分工是否清晰、交接状态是否准确、失败能否拦截，比角色形象是否逼真更值得审查。
- [Cursor 的长期编码实验](https://cursor.com/blog/scaling-agents)采用规划者、执行者和周期判断者分工。这是架构实验记录，不代表桌面版面向所有用户提供同一机制。

### 本次证据的适用范围

实测覆盖本地项目分析、调度、原生委派、文件集成、评审记录和归档。三个外部 CLI 的启动参数与协议由替身进程或测试桩核对，未以三个真实账户混跑。没有对 24 个对照项逐一安装跑分，也没有用同一组私有 SaaS 项目测量模型费用、等待时间或漏检率。受此限制，结果只比较机制、操作边界与已有证据。

**资料边界**　表格比较有意避开模型榜单、下载量和星标。它也不推断产品可靠性、市场占有率或团队生产率。重点仓库链接锁定调研时读取的提交，部分在线文档与其他仓库指向持续更新页面。源码引用仅说明所引实现路径。
