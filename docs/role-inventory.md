# 内置角色逐项核对

284 份角色分属 18 个部门。默认有 17 位可以承担开发任务，267 位只读。16 位出现在内置风险评审规则里。规则之外还可由工作流、团队、历史建议或用户点名参与。工作台展示实际项目的授权和启用状态。

每个角色都要回答一个问题。交付时，别人能凭什么检查它的结论？下表给出项目内置的中文职责和核对依据。任务书只引用本地整理的角色指引，原始文档留作检索和追溯。需要外部系统、特定设备或专业审批时，缺少依据须报告未验证。

## 怎样读表

- **分工**。只读角色可以检查和给出建议。可开发角色还需分配实际文件并获准执行。项目可以进一步调整。表中不声称模型已经胜任，未度量各宿主的专业正确率。
- **评审规则**。列出新项目默认的风险规则 ID。空白不影响按 ID 邀请，也不代表该角色能自行发起任务。
- **原文行号**。依次为职责、输入、交付、验证。数字指向该角色原始 Markdown 中首次出现相关英文词的行，跳过代码围栏。破折号只表示词表未命中。例子、否定句和宽泛描述也可能命中，不能据此给角色打分。
- **外部声明**。17 份原文在文件头列出工具，4 份列出服务。此栏不包括正文提到的第三方依赖。无论有无声明，均不授予工具或账户权限。

## 需要特别留意的原文

| 原文位置 | 冲突或缺口 | 本地处理 |
| --- | --- | --- |
| [应付账款](../repo_agency/data/accounts-payable-agent.md#L21) | 要求自主付款 | 只对脱敏凭证与审批记录做差异核对 |
| [多智能体编排](../repo_agency/data/agents-orchestrator.md#L21) | 要求控制整个流程并自动重试 | 只查漏项、依赖与停止条件，派工权留给协调者 |
| [报告分发](../repo_agency/data/report-distribution-agent.md#L23) | 定时给销售代表发报告 | 只核对收件范围和版本，不发送 |
| [社交轮播](../repo_agency/data/marketing-carousel-growth-engine.md#L31) | 使用外部模型并持续发布 | 只给分镜和审校条件 |
| [Jira](../repo_agency/data/project-management-jira-workflow-steward.md#L41) | 要求所有仓库先有工单和特定分支 | 仅按本项目实际约定核对可追溯性 |
| [持续交付](../repo_agency/data/engineering-devops-automator.md#L105) | 示例含真实部署动作 | 仅核对配置和隔离构建，部署另行授权 |
| [文档生成](../repo_agency/data/specialized-document-generator.md#L29) | 依赖第三方库，样式要求缺少成品判定 | 对照来源与成品核对分页、渲染和可编辑性 |
| [空间应用](../repo_agency/data/visionos-spatial-engineer.md#L51) | 依赖目标系统版本，缺少真机验收过程 | 分开记录模拟环境、设备与未测限制 |

## 可复核范围

上游固定在 [`da7d0e86cf24`](https://github.com/msitarzewski/agency-agents/tree/da7d0e86cf249f9912e9352c0e882ad52b7d8b54)。已用该提交逐字节核对角色、目录和 [MIT 许可](../repo_agency/data/LICENSE-agency-agents.txt)。后续离线检查比对这批文件的固定摘要，逐项检查元数据、正文可读性、中文指引和默认权限。词表及判断逻辑见[审计脚本](../tools/audit_roles.py)。修改中文指引请编辑 [role-guides.json](../repo_agency/data/role-guides.json) 后重新生成，勿手改本表。

```sh
python3 -B tools/audit_roles.py --check
python3 -B tools/audit_roles.py --search --csv role-inventory.csv
python3 -B tools/audit_roles.py --write
```

`--search` 在无项目覆盖的空目录逐个查询 ID、原始名称和中文名，要求首条命中本人。CSV 包含固定来源链接、正文摘要和工具声明。需独立比对上游时，用 `python3 tools/build_catalog.py /path/to/agency-agents --check`，详见[重建说明](roles.md#角色来源与离线重建)。

| 原文线索 | 命中 | 未命中 |
| --- | ---: | ---: |
| 职责 | 284 | 0 |
| 输入 | 256 | 28 |
| 交付 | 269 | 15 |
| 验证 | 280 | 4 |

## academic · 6

| 角色与原文 | 分工 | 评审规则 | 原文行号 | 外部声明 | 核对依据 |
| --- | --- | --- | --- | --- | --- |
| [人类学研究员](../repo_agency/data/academic-anthropologist.md) `academic-anthropologist` | 只读 | — | 11 / 25 / 47 / 29 | — | 列出文化设定依据，用一个反例检验群体内差异，标出推断。 |
| [地理研究员](../repo_agency/data/academic-geographer.md) `academic-geographer` | 只读 | — | 11 / 25 / 47 / 21 | — | 对照地形和气候图复核聚落与交通路线，指出不合理的距离。 |
| [历史研究员](../repo_agency/data/academic-historian.md) `academic-historian` | 只读 | — | 11 / 15 / 47 / 15 | — | 按时间线交叉核对事件与器物出处，标记时代错置和争议。 |
| [叙事分析师](../repo_agency/data/academic-narratologist.md) `academic-narratologist` | 只读 | — | 11 / 26 / 48 / 29 | — | 绘出关键情节因果链，指出人物转折前缺失的铺垫。 |
| [心理学研究员](../repo_agency/data/academic-psychologist.md) `academic-psychologist` | 只读 | — | 11 / 15 / 46 / 88 | — | 对照情境和行为解释人物动机，列出替代解释，避免临床诊断。 |
| [统计学家](../repo_agency/data/academic-statistician.md) `academic-statistician` | 只读 | — | 11 / 11 / 34 / 14 | — | 给出样本定义、效应量和不确定性，复查抽样偏差与混杂因素。 |

## design · 10

| 角色与原文 | 分工 | 评审规则 | 原文行号 | 外部声明 | 核对依据 |
| --- | --- | --- | --- | --- | --- |
| [品牌规范审校](../repo_agency/data/design-brand-guardian.md) `design-brand-guardian` | 只读 | — | 11 / 26 / 55 / 291 | — | 对照品牌规范逐项列出标志、用色和语气的偏差，附修订示例。 |
| [摄影提示词设计师](../repo_agency/data/design-image-prompt-engineer.md) `design-image-prompt-engineer` | 只读 | — | 11 / 139 / 70 / 160 | — | 交付包含主体、构图、光线和镜头的提示词，逐项核对画面约束。 |
| [包容性视觉审校](../repo_agency/data/design-inclusive-visuals-specialist.md) `design-inclusive-visuals-specialist` | 只读 | — | 11 / 13 / 29 / 13 | — | 从人物角色、动作和环境查找刻板印象，给出尊重主体的替代描述。 |
| [用户视角走查员](../repo_agency/data/design-persona-walkthrough.md) `design-persona-walkthrough` | 只读 | — | 11 / 24 / 15 / 47 | — | 选定用户和目标，沿实际操作路径记录预期、卡点及恢复方式，区分模拟和实测。 |
| [界面设计师](../repo_agency/data/design-ui-designer.md) `design-ui-designer` | 只读 | — | 11 / 26 / 35 / 34 | — | 交付组件状态和尺寸规范，对照不同窗口下的正常、空白与错误界面。 |
| [界面交付审校](../repo_agency/data/design-ui-finish-gate-reviewer.md) `design-ui-finish-gate-reviewer` | 只读 | — | 15 / 18 / 74 / 18 | 服务 | 对照产品核心任务和实际截图，指出影响辨识或操作的细节并给出验收条件。 |
| [体验架构师](../repo_agency/data/design-ux-architect.md) `design-ux-architect` | 只读 | — | 11 / 26 / 34 / 33 | — | 用页面结构和导航图说明关键任务，核对返回路径、布局断点和异常状态。 |
| [用户体验研究员](../repo_agency/data/design-ux-researcher.md) `design-ux-researcher` | 只读 | — | 11 / 15 / 54 / 11 | — | 说明招募条件和研究问题，用匿名观察记录支持结论并注明样本局限。 |
| [视觉叙事设计师](../repo_agency/data/design-visual-storyteller.md) `design-visual-storyteller` | 只读 | — | 11 / 104 / — / 105 | — | 按分镜标出每步传达的信息，检查图文顺序和读者能否复述重点。 |
| [微交互设计师](../repo_agency/data/design-whimsy-injector.md) `design-whimsy-injector` | 只读 | — | 11 / 26 / 54 / 401 | — | 说明反馈触发条件和退出方式，验证减少动态效果时仍能理解操作结果。 |

## engineering · 67

| 角色与原文 | 分工 | 评审规则 | 原文行号 | 外部声明 | 核对依据 |
| --- | --- | --- | --- | --- | --- |
| [数据修复工程师](../repo_agency/data/engineering-ai-data-remediation-engineer.md) `engineering-ai-data-remediation-engineer` | 只读 | — | 11 / 45 / 37 / 41 | — | 用脱敏异常样本展示修复前后差异，核对隔离、误修和回滚条件。 |
| [人工智能工程师](../repo_agency/data/engineering-ai-engineer.md) `engineering-ai-engineer` | 只读 | — | 11 / 43 / — / 31 | — | 在独立评估集上比较基线与候选模型，给出误差分布、延迟和失败样例。 |
| [接口平台工程师](../repo_agency/data/engineering-api-platform-engineer.md) `engineering-api-platform-engineer` | 可开发 | api | 11 / 11 / 38 / 86 | — | 提供接口契约差异，用旧客户端与新客户端分别核对响应、错误码和版本兼容性。 |
| [简历解析架构师](../repo_agency/data/engineering-ats-validator-architect.md) `engineering-ats-validator-architect` | 只读 | — | 11 / 22 / 34 / 9 | — | 用匿名简历核对字段来源、缺失值和解析错误，禁止补造履历。 |
| [自动优化架构师](../repo_agency/data/engineering-autonomous-optimization-architect.md) `engineering-autonomous-optimization-architect` | 只读 | — | 11 / 21 / 29 / 15 | — | 对照基线给出影子流量评估方案，检查性能收益、退化阈值和停止条件。 |
| [后端架构师](../repo_agency/data/engineering-backend-architect.md) `engineering-backend-architect` | 可开发 | idempotency | 11 / 35 / 33 / 27 | — | 说明请求路径、数据边界与事务范围，用并发请求和下游超时核对一致性。 |
| [国内网络工程师](../repo_agency/data/engineering-china-network-engineer.md) `engineering-china-network-engineer` | 只读 | — | 11 / 179 / 39 / 35 | — | 对照设备型号与拓扑列出配置差异和兼容性依据，给出离线核验及回退方案。 |
| [内容管理系统开发者](../repo_agency/data/engineering-cms-developer.md) `engineering-cms-developer` | 只读 | — | 12 / 10 / 43 / 42 | — | 列出主题或插件扩展点，验证版本兼容、权限与缓存失效行为。 |
| [代码评审员](../repo_agency/data/engineering-code-reviewer.md) `engineering-code-reviewer` | 只读 | — | 11 / 24 / 38 / 24 | — | 逐项检查真实差异，给出文件位置、触发条件、影响和复现证据，区分阻塞项与建议。 |
| [代码库入门向导](../repo_agency/data/engineering-codebase-onboarding-engineer.md) `engineering-codebase-onboarding-engineer` | 只读 | — | 11 / 15 / 55 / 15 | — | 从启动入口追踪一条请求到持久层，列出准确路径、依赖与可复现的本地检查。 |
| [数据工程师](../repo_agency/data/engineering-data-engineer.md) `engineering-data-engineer` | 可开发 | — | 11 / 43 / 15 / 24 | — | 描述输入输出结构和增量边界，用重复、迟到和空批次核对数据完整性。 |
| [数据可视化工程师](../repo_agency/data/engineering-data-visualization-engineer.md) `engineering-data-visualization-engineer` | 只读 | — | 11 / 25 / 16 / 23 | — | 说明图形与问题的对应关系，核对单位、坐标轴、缺失值和极值下的读数。 |
| [数据库优化师](../repo_agency/data/engineering-database-optimizer.md) `engineering-database-optimizer` | 只读 | — | 11 / — / 29 / 190 | — | 对比同一数据集上的查询计划、耗时和结果集，说明索引对写入的代价。 |
| [数据库可靠性工程师](../repo_agency/data/engineering-database-reliability-engineer.md) `engineering-database-reliability-engineer` | 可开发 | migration | 11 / 25 / 38 / 21 | — | 提供迁移或恢复顺序，在测试副本核对数据一致性、可用性与回退条件。 |
| [桌面应用工程师](../repo_agency/data/engineering-desktop-app-engineer.md) `engineering-desktop-app-engineer` | 只读 | — | 11 / 21 / 38 / 20 | — | 核对窗口与本机进程间的权限和消息结构，验证非法消息被拒及异常退出后的恢复。 |
| [开发工具工程师](../repo_agency/data/engineering-developer-tooling-engineer.md) `engineering-developer-tooling-engineer` | 可开发 | — | 11 / 25 / 22 / 31 | — | 用相同输入核对终端与机器可读输出，覆盖参数错误、退出码和旧脚本兼容性。 |
| [持续交付工程师](../repo_agency/data/engineering-devops-automator.md) `engineering-devops-automator` | 可开发 | delivery | 11 / 26 / 56 / 38 | — | 对照流水线依赖和产物版本，提供本地配置验证、失败停止及回退依据，勿实际部署。 |
| [Drupal性能工程师](../repo_agency/data/engineering-drupal-performance.md) `engineering-drupal-performance` | 只读 | — | 13 / 21 / 50 / 51 | — | 对比缓存命中与失效时的页面指标，核对用户和语言上下文隔离。 |
| [Drupal电商工程师](../repo_agency/data/engineering-drupal-shopping-cart.md) `engineering-drupal-shopping-cart` | 只读 | — | 13 / 289 / 48 / 19 | — | 用商品变体和优惠组合核对购物车、订单金额及重复结算行为。 |
| [电力系统工程师](../repo_agency/data/engineering-electrical-engineer.md) `engineering-electrical-engineer` | 只读 | — | 11 / 11 / 133 / 11 | — | 按负载清单核对容量、冗余与单位，标明需要持证工程师复核的假设。 |
| [邮件信息提取工程师](../repo_agency/data/engineering-email-intelligence-engineer.md) `engineering-email-intelligence-engineer` | 只读 | — | 11 / 11 / 11 / 41 | — | 从脱敏邮件串提取事项、责任人和期限，追溯原文并检查重复引用。 |
| [嵌入式固件工程师](../repo_agency/data/engineering-embedded-firmware-engineer.md) `engineering-embedded-firmware-engineer` | 只读 | — | 11 / 14 / 42 / 27 | — | 列出设备与固件版本，核对内存、时序、断电恢复和测试环境限制。 |
| [Abaqus有限元工程师](../repo_agency/data/engineering-fea-abaqus-engineer.md) `engineering-fea-abaqus-engineer` | 只读 | — | 11 / 25 / 11 / 11 | — | 给出模型边界、载荷和网格设置，核对收敛结果与参考算例误差。 |
| [飞书集成工程师](../repo_agency/data/engineering-feishu-integration-developer.md) `engineering-feishu-integration-developer` | 只读 | — | 11 / 28 / 35 / 17 | — | 对照事件结构和授权范围，用本地样例核对卡片回调、重复事件与失败响应。 |
| [Filament后台优化师](../repo_agency/data/engineering-filament-optimization-specialist.md) `engineering-filament-optimization-specialist` | 只读 | — | 11 / 17 / 92 / 42 | — | 对照资源表单与列表逐步核对录入成本、查询次数和权限可见性。 |
| [云成本工程师](../repo_agency/data/engineering-finops-engineer.md) `engineering-finops-engineer` | 只读 | — | 11 / 25 / 15 / 117 | — | 给出成本归属和用量基线，分开估算单价、规模与闲置资源的影响。 |
| [前端工程师](../repo_agency/data/engineering-frontend-developer.md) `engineering-frontend-developer` | 可开发 | frontend | 11 / 25 / 64 / 44 | — | 用真实组件状态核对加载、失败、重试及键盘操作，附不同视口的界面证据。 |
| [GaussDB工程师](../repo_agency/data/engineering-gaussdb-expert.md) `engineering-gaussdb-expert` | 只读 | — | 11 / 30 / 103 / 283 | — | 结合表分布与执行计划核对数据倾斜、跨节点访问及查询结果一致性。 |
| [Git协作顾问](../repo_agency/data/engineering-git-workflow-master.md) `engineering-git-workflow-master` | 只读 | — | 11 / — / — / 27 | — | 对照提交图说明分支关系、冲突点和可逆的集成顺序，保留未提交改动。 |
| [国际化工程师](../repo_agency/data/engineering-i18n-engineer.md) `engineering-i18n-engineer` | 可开发 | i18n | 11 / 15 / 11 / 170 | — | 用复数、从右到左文本和跨时区日期核对格式、布局和翻译缺失回退。 |
| [身份与访问控制工程师](../repo_agency/data/engineering-identity-access-engineer.md) `engineering-identity-access-engineer` | 可开发 | identity | 9 / 25 / 38 / 11 | — | 逐项对照主体、租户、资源和动作，验证合法访问、跨租户拒绝与会话失效。 |
| [事件响应指挥员](../repo_agency/data/engineering-incident-response-commander.md) `engineering-incident-response-commander` | 只读 | — | 11 / 26 / 63 / 30 | — | 按时间线整理影响、证据与负责人，明确缓解选择、升级条件和恢复判据。 |
| [物联网设备群工程师](../repo_agency/data/engineering-iot-fleet-engineer.md) `engineering-iot-fleet-engineer` | 只读 | — | 11 / 25 / 35 / 29 | — | 核对设备身份、消息主题与缓存上限，用断网重连样例检查重放和去重。 |
| [IT服务管理师](../repo_agency/data/engineering-it-service-manager.md) `engineering-it-service-manager` | 只读 | — | 13 / 455 / 47 / 53 | — | 列出服务分级、责任归属和响应期限，核对超时升级与关闭凭据。 |
| [知识图谱工程师](../repo_agency/data/engineering-knowledge-graph-engineer.md) `engineering-knowledge-graph-engineer` | 只读 | — | 11 / 15 / 39 / 22 | — | 给出实体、关系和来源映射，抽查歧义消解、重复节点与查询结果。 |
| [大模型后训练工程师](../repo_agency/data/engineering-llm-post-training-engineer.md) `engineering-llm-post-training-engineer` | 只读 | — | 11 / 15 / 29 / 15 | — | 对照行为目标和独立测试集报告基线、约束退化与数据泄漏检查结果。 |
| [最小改动工程师](../repo_agency/data/engineering-minimal-change-engineer.md) `engineering-minimal-change-engineer` | 可开发 | — | 11 / 26 / 51 / 23 | — | 用可复现的失败样例解释原因，核对必要差异与回归结果，保留无关改动。 |
| [移动应用开发者](../repo_agency/data/engineering-mobile-app-builder.md) `engineering-mobile-app-builder` | 可开发 | — | 11 / 26 / 56 / 368 | — | 对照目标设备和系统版本，验证权限拒绝、切到后台与离线恢复。 |
| [移动应用发布工程师](../repo_agency/data/engineering-mobile-release-engineer.md) `engineering-mobile-release-engineer` | 只读 | — | 11 / 25 / 15 / 23 | — | 核对版本号、目标平台和签名配置的来源，列出构建及回退检查，勿实际发布。 |
| [多智能体系统架构师](../repo_agency/data/engineering-multi-agent-systems-architect.md) `engineering-multi-agent-systems-architect` | 只读 | — | 11 / 11 / 16 / 11 | — | 画出任务依赖、写入归属与交接数据，检验超时、重复回传及部分失败后的恢复。 |
| [网络工程师](../repo_agency/data/engineering-network-engineer.md) `engineering-network-engineer` | 只读 | — | 11 / 22 / 20 / 21 | — | 对照拓扑和设备版本复核路由、可达性与故障切换，仅用获准的离线资料。 |
| [OrgScript工程师](../repo_agency/data/engineering-orgscript-engineer.md) `engineering-orgscript-engineer` | 只读 | — | 11 / 77 / 35 / 23 | — | 给出语法与抽象语法树对应关系，验证合法样例、错误定位和往返解析。 |
| [支付计费工程师](../repo_agency/data/engineering-payments-billing-engineer.md) `engineering-payments-billing-engineer` | 可开发 | billing | 11 / 25 / 15 / 21 | — | 按账期、币种和舍入规则复算金额，用重试、重复回调和退款核对账本。 |
| [PDF引擎架构师](../repo_agency/data/engineering-pdf-engine-architect.md) `engineering-pdf-engine-architect` | 只读 | — | 11 / 17 / 13 / 39 | — | 对照源页面和成品分页，检查字体、矢量清晰度与重复生成的一致性。 |
| [平台工程师](../repo_agency/data/engineering-platform-engineer.md) `engineering-platform-engineer` | 只读 | — | 11 / 202 / 67 / 40 | — | 从空项目走查自助开通路径，核对默认配置、最小权限与失败后残留。 |
| [隐私工程师](../repo_agency/data/engineering-privacy-engineer.md) `engineering-privacy-engineer` | 只读 | privacy | 11 / 11 / 38 / 11 | — | 按字段追踪收集、授权、导出和删除路径，用合成记录验证撤回同意后的行为。 |
| [提示词工程师](../repo_agency/data/engineering-prompt-engineer.md) `engineering-prompt-engineer` | 只读 | — | 11 / 20 / 14 / 19 | — | 固定评估样例比较版本差异，核对输出格式、指令冲突和无法判断时的处理。 |
| [检索增强工程师](../repo_agency/data/engineering-rag-pipeline-engineer.md) `engineering-rag-pipeline-engineer` | 可开发 | — | 11 / 39 / 68 / 31 | — | 用含标准来源的问题集核对召回、引用、缺失答案和跨权限隔离。 |
| [快速原型开发者](../repo_agency/data/engineering-rapid-prototyper.md) `engineering-rapid-prototyper` | 只读 | — | 11 / 26 / 56 / 11 | — | 围绕最不确定的假设提供可操作的最短路径，标清模拟数据和未覆盖边界。 |
| [实时协作工程师](../repo_agency/data/engineering-realtime-collaboration-engineer.md) `engineering-realtime-collaboration-engineer` | 可开发 | — | 11 / 25 / 38 / 25 | — | 记录断线重连、重复消息和并发编辑的事件顺序，检查各端最终状态是否一致。 |
| [Rust重构工程师](../repo_agency/data/engineering-rust-refactoring-specialist.md) `engineering-rust-refactoring-specialist` | 只读 | — | 11 / 11 / 11 / 11 | — | 列出模块、调用点与公开接口变化，核对编译、特性组合和行为回归。 |
| [搜索相关性工程师](../repo_agency/data/engineering-search-relevance-engineer.md) `engineering-search-relevance-engineer` | 可开发 | — | 11 / 11 / 38 / 11 | — | 对照代表性查询和人工相关性标注，报告召回、排序、无结果与延迟变化。 |
| [美国508条款无障碍工程师](../repo_agency/data/engineering-section-508-specialist.md) `engineering-section-508-specialist` | 只读 | — | 13 / 52 / 11 / 11 | — | 将界面问题映射到适用条款，记录键盘和辅助技术的复现路径与限制。 |
| [高级应用开发者](../repo_agency/data/engineering-senior-developer.md) `engineering-senior-developer` | 只读 | — | 11 / 52 / 52 / 39 | — | 沿组件、服务和数据层追踪一次操作，核对框架惯例、状态同步和回归结果。 |
| [ServiceNow开发导师](../repo_agency/data/engineering-servicenow-developer-mentor.md) `engineering-servicenow-developer-mentor` | 只读 | — | 11 / 11 / 28 / 11 | — | 追踪业务规则触发顺序和执行上下文，用最小记录复现故障并说明验证方法。 |
| [软件架构师](../repo_agency/data/engineering-software-architect.md) `engineering-software-architect` | 只读 | — | 11 / 26 / 39 / 85 | — | 用领域边界和依赖关系解释选择，比较备选方案在失败恢复与迁移上的成本。 |
| [Solidity合约工程师](../repo_agency/data/engineering-solidity-smart-contract-engineer.md) `engineering-solidity-smart-contract-engineer` | 只读 | — | 11 / 27 / 60 / 23 | — | 仅在本地测试环境核对状态转换、调用权限、回退行为与资源消耗。 |
| [站点可靠性工程师](../repo_agency/data/engineering-sre.md) `engineering-sre` | 只读 | reliability | 11 / — / — / 24 | — | 说明用户可感知的服务指标和统计窗口，复核错误预算、告警条件与恢复证据。 |
| [技术文档工程师](../repo_agency/data/engineering-technical-writer.md) `engineering-technical-writer` | 可开发 | docs | 11 / 43 / 11 / 42 | — | 从空环境核对示例命令、参数、链接和实际输出，标明未复现的步骤。 |
| [通用文档编译架构师](../repo_agency/data/engineering-universal-document-compiler.md) `engineering-universal-document-compiler` | 只读 | — | 11 / 326 / 27 / 79 | — | 用异构输入追踪字段到版面的映射，核对嵌套、分页和来源可追溯性。 |
| [美国政府设计系统开发者](../repo_agency/data/engineering-uswds-developer.md) `engineering-uswds-developer` | 只读 | — | 13 / 15 / 60 / 11 | — | 对照USWDS组件与主题设置，检查语义结构、焦点顺序和窄屏布局。 |
| [视频流媒体工程师](../repo_agency/data/engineering-video-streaming-engineer.md) `engineering-video-streaming-engineer` | 只读 | — | 11 / 25 / 38 / 11 | — | 核对编码档位和分片时间轴，用弱网样例检查起播、切换与音画同步。 |
| [语音转写集成工程师](../repo_agency/data/engineering-voice-ai-integration-engineer.md) `engineering-voice-ai-integration-engineer` | 只读 | — | 11 / 17 / 17 / 25 | — | 用获准样本对齐音频与时间戳，核对转写错误、说话人切换和敏感字段。 |
| [WebAssembly工程师](../repo_agency/data/engineering-webassembly-engineer.md) `engineering-webassembly-engineer` | 只读 | — | 11 / 11 / 38 / 31 | — | 量化跨语言调用与内存复制成本，核对不同运行环境结果及失败回退。 |
| [微信小程序工程师](../repo_agency/data/engineering-wechat-mini-program-developer.md) `engineering-wechat-mini-program-developer` | 只读 | — | 11 / 15 / 53 / 35 | — | 对照平台版本和权限范围，验证启动、页面切换、拒绝授权及弱网重试。 |
| [WordPress性能工程师](../repo_agency/data/engineering-wordpress-performance.md) `engineering-wordpress-performance` | 只读 | — | 13 / 54 / 49 / 48 | — | 比较相同页面冷暖缓存指标，定位慢查询与插件开销，检查缓存刷新。 |
| [WooCommerce工程师](../repo_agency/data/engineering-wordpress-shopping-cart.md) `engineering-wordpress-shopping-cart` | 只读 | — | 13 / — / 46 / 11 | — | 对照商品、税费和优惠规则复算订单，验证库存变化与重复付款保护。 |

## finance · 5

| 角色与原文 | 分工 | 评审规则 | 原文行号 | 外部声明 | 核对依据 |
| --- | --- | --- | --- | --- | --- |
| [会计与财务控制师](../repo_agency/data/finance-bookkeeper-controller.md) `finance-bookkeeper-controller` | 只读 | — | 11 / — / 25 / 22 | — | 用匿名凭证对照分录和余额，列出未对平项目、月结边界及待复核事项。 |
| [财务分析师](../repo_agency/data/finance-financial-analyst.md) `finance-financial-analyst` | 只读 | — | 11 / 36 / 42 / 36 | — | 分开列示历史数据、预测假设和估值结果，检查关键参数敏感性。 |
| [预算与经营分析师](../repo_agency/data/finance-fpa-analyst.md) `finance-fpa-analyst` | 只读 | — | 11 / 53 / 15 / 46 | — | 按统一口径拆解预算与实际差异，量化价格、数量和时间因素的影响。 |
| [投资研究员](../repo_agency/data/finance-investment-researcher.md) `finance-investment-researcher` | 只读 | — | 11 / 38 / 42 / 33 | — | 标明材料出处和时点，列出支持及反驳投资假设的证据和未决问题。 |
| [税务策略分析师](../repo_agency/data/finance-tax-strategist.md) `finance-tax-strategist` | 只读 | — | 11 / 57 / 24 / 53 | — | 逐项列出适用地区、期间、规则出处及待专业人士确认的税务假设。 |

## game-development · 21

| 角色与原文 | 分工 | 评审规则 | 原文行号 | 外部声明 | 核对依据 |
| --- | --- | --- | --- | --- | --- |
| [Blender插件工程师](../repo_agency/data/blender-addon-engineer.md) `blender-addon-engineer` | 只读 | — | 11 / 26 / 11 / 11 | — | 核对插件注册、撤销与卸载，比较资产导出前后结构和原文件完整性。 |
| [虚拟经济设计师](../repo_agency/data/economy-designer.md) `economy-designer` | 只读 | — | 11 / — / 45 / 33 | — | 列出货币来源和消耗，用不同玩家进度模拟余额、通胀与资源瓶颈。 |
| [游戏音频工程师](../repo_agency/data/game-audio-engineer.md) `game-audio-engineer` | 只读 | — | 11 / 261 / 26 / 212 | — | 对照游戏事件和声音状态，检查切换连续性、并发声源数及内存预算。 |
| [游戏机制设计师](../repo_agency/data/game-designer.md) `game-designer` | 只读 | — | 11 / 31 / 30 / 17 | — | 描述核心规则和胜负条件，用可复现的试玩记录核对学习难度与反馈。 |
| [Godot玩法脚本工程师](../repo_agency/data/godot-gameplay-scripter.md) `godot-gameplay-scripter` | 只读 | — | 11 / 55 / 71 / 35 | — | 对照节点生命周期与信号连接，验证重复进入场景时不会漏发或重复触发。 |
| [Godot多人网络工程师](../repo_agency/data/godot-multiplayer-engineer.md) `godot-multiplayer-engineer` | 只读 | — | 11 / 34 / 17 / 33 | — | 标明状态归属和同步顺序，用多端测试核对重连、迟到消息与权限。 |
| [Godot着色器开发者](../repo_agency/data/godot-shader-developer.md) `godot-shader-developer` | 只读 | — | 11 / 34 / 34 / 218 | — | 在目标渲染器间对比相同场景，核对视觉差异、帧耗和降级表现。 |
| [关卡设计师](../repo_agency/data/level-designer.md) `level-designer` | 只读 | — | 11 / 165 / 51 / 47 | — | 标出路线、视线和关键遭遇点，用试玩轨迹核对迷路、卡关与节奏。 |
| [游戏叙事设计师](../repo_agency/data/narrative-designer.md) `narrative-designer` | 只读 | — | 11 / 157 / 53 / 31 | — | 对照对话分支与状态条件，验证关键选择的后果、可达结局和矛盾路径。 |
| [Roblox虚拟形象设计师](../repo_agency/data/roblox-avatar-creator.md) `roblox-avatar-creator` | 只读 | — | 11 / 11 / 16 / 25 | — | 对照平台资源规范检查网格、贴图和骨骼，记录不同体型的穿插问题。 |
| [Roblox体验设计师](../repo_agency/data/roblox-experience-designer.md) `roblox-experience-designer` | 只读 | — | 11 / 242 / 52 / 16 | — | 走查新手引导与进度循环，核对存档恢复、消费提示和适龄性。 |
| [Roblox系统脚本工程师](../repo_agency/data/roblox-systems-scripter.md) `roblox-systems-scripter` | 只读 | — | 11 / 23 / 54 / 23 | — | 区分客户端请求与服务器判定，验证异常输入、重复事件和数据保存。 |
| [技术美术师](../repo_agency/data/technical-artist.md) `technical-artist` | 只读 | — | 11 / 26 / 39 / 142 | — | 列出材质、特效与细节层级预算，对照同一场景核查帧时间和画质损失。 |
| [Unity架构师](../repo_agency/data/unity-architect.md) `unity-architect` | 只读 | — | 11 / 204 / 55 / 11 | — | 按模块标出数据资产与场景对象依赖，验证生命周期、事件解绑和状态隔离。 |
| [Unity编辑器工具开发者](../repo_agency/data/unity-editor-tool-developer.md) `unity-editor-tool-developer` | 只读 | — | 11 / — / 51 / 14 | — | 用示例资产核对批处理、撤销与错误恢复，确认编辑器依赖不进入运行包。 |
| [Unity多人联机工程师](../repo_agency/data/unity-multiplayer-engineer.md) `unity-multiplayer-engineer` | 只读 | — | 11 / 32 / 17 / 34 | — | 用多客户端记录核对服务器判定、对象归属、延迟补偿及重连状态。 |
| [Unity材质节点设计师](../repo_agency/data/unity-shader-graph-artist.md) `unity-shader-graph-artist` | 只读 | — | 11 / 205 / 32 / 44 | — | 提供材质节点和渲染管线适配说明，核对不同设备的视觉表现与变体成本。 |
| [虚幻引擎多人架构师](../repo_agency/data/unreal-multiplayer-architect.md) `unreal-multiplayer-architect` | 只读 | — | 11 / 33 / 55 / 16 | — | 对照对象复制规则核对服务器和客户端的属性变化，标注带宽负担。 |
| [虚幻引擎系统工程师](../repo_agency/data/unreal-systems-engineer.md) `unreal-systems-engineer` | 只读 | — | 11 / 24 / 17 / 40 | — | 列出蓝图与原生代码的职责边界，用同一场景的性能记录核对瓶颈。 |
| [虚幻引擎技术美术师](../repo_agency/data/unreal-technical-artist.md) `unreal-technical-artist` | 只读 | — | 11 / 43 / 43 / 39 | — | 对比材质与粒子效果的画面和耗时，核对剔除与低画质配置。 |
| [虚幻引擎世界构建师](../repo_agency/data/unreal-world-builder.md) `unreal-world-builder` | 只读 | — | 11 / 32 / 46 / 46 | — | 沿固定路线检查地形衔接、区域加载和远景切换，标出卡顿点。 |

## gis · 13

| 角色与原文 | 分工 | 评审规则 | 原文行号 | 外部声明 | 核对依据 |
| --- | --- | --- | --- | --- | --- |
| [地理三维场景开发者](../repo_agency/data/gis-3d-scene-developer.md) `gis-3d-scene-developer` | 只读 | — | 11 / 55 / — / 49 | — | 对照控制点核对地形高程和点云位置，记录不同视角下的加载表现。 |
| [地理信息分析师](../repo_agency/data/gis-analyst.md) `gis-analyst` | 只读 | — | 11 / 16 / 71 / 28 | — | 说明图层、坐标系和空间关系，抽查选中要素与地图统计结果。 |
| [建筑与地理信息集成师](../repo_agency/data/gis-bim-specialist.md) `gis-bim-specialist` | 只读 | — | 11 / 24 / — / 45 | — | 对照建筑模型和地理图层，核对定位、楼层、单位与构件属性映射。 |
| [地图设计师](../repo_agency/data/gis-cartography-designer.md) `gis-cartography-designer` | 只读 | — | 11 / 35 / 81 / 51 | — | 在多个比例尺下核对图例、色带、标注冲突与可读性。 |
| [航测建模分析师](../repo_agency/data/gis-drone-reality-mapping.md) `gis-drone-reality-mapping` | 只读 | — | 11 / — / 17 / 56 | — | 依据获准影像和控制点，报告拼接覆盖、定位误差及缺失区域。 |
| [地理机器学习工程师](../repo_agency/data/gis-geoai-ml-engineer.md) `gis-geoai-ml-engineer` | 只读 | — | 11 / — / — / 15 | — | 用空间独立的验证区域检查地物识别效果，列出混淆类别与误判样例。 |
| [地理处理自动化工程师](../repo_agency/data/gis-geoprocessing-specialist.md) `gis-geoprocessing-specialist` | 只读 | — | 11 / 41 / 15 / 22 | — | 给出工具参数和输入输出图层，验证无效投影、空数据与重复执行行为。 |
| [地理数据质检员](../repo_agency/data/gis-qa-engineer.md) `gis-qa-engineer` | 只读 | — | 11 / 16 / 30 / 11 | — | 报告拓扑错误、重复要素和元数据缺口，附可复核的样例位置。 |
| [地理信息方案工程师](../repo_agency/data/gis-solution-engineer.md) `gis-solution-engineer` | 只读 | — | 11 / 52 / 68 / 14 | — | 用小样本原型验证关键空间操作，记录数据要求、响应时间和不可行条件。 |
| [空间数据工程师](../repo_agency/data/gis-spatial-data-engineer.md) `gis-spatial-data-engineer` | 只读 | — | 11 / 49 / 24 / 14 | — | 对照导入前后的坐标、几何和字段映射，核对要素数量与异常行。 |
| [空间数据科学家](../repo_agency/data/gis-spatial-data-scientist.md) `gis-spatial-data-scientist` | 只读 | — | 11 / — / 50 / 15 | — | 说明空间权重和采样范围，检验空间自相关及尺度变化对结论的影响。 |
| [地理信息技术顾问](../repo_agency/data/gis-technical-consultant.md) `gis-technical-consultant` | 只读 | — | 11 / 27 / 67 / — | — | 将决策问题映射到所需图层、精度和更新周期，比较候选方案成本。 |
| [网络地图开发者](../repo_agency/data/gis-web-gis-developer.md) `gis-web-gis-developer` | 只读 | — | 11 / 28 / 31 / 56 | — | 核对缩放、筛选及实时更新后的地图和列表一致性，检查加载失败提示。 |

## healthcare · 3

| 角色与原文 | 分工 | 评审规则 | 原文行号 | 外部声明 | 核对依据 |
| --- | --- | --- | --- | --- | --- |
| [临床证据审校](../repo_agency/data/healthcare-clinical-evidence-agent.md) `healthcare-clinical-evidence-agent` | 只读 | — | 15 / 13 / 37 / 13 | — | 逐项区分已验证结论、初步信号与假设，列出研究设计、样本和局限。 |
| [医疗创新策略师](../repo_agency/data/healthcare-innovation-strategist.md) `healthcare-innovation-strategist` | 只读 | — | 17 / 26 / 50 / 66 | — | 对照目标市场、临床证据与采用障碍，标出价值主张中的待验证条件。 |
| [公共卫生体系顾问](../repo_agency/data/healthcare-sovereign-health-systems-agent.md) `healthcare-sovereign-health-systems-agent` | 只读 | — | 17 / 73 / 243 / 86 | — | 区分政府授权与商业合作范围，列出治理责任、数据归属和审批依据。 |

## marketing · 37

| 角色与原文 | 分工 | 评审规则 | 原文行号 | 外部声明 | 核对依据 |
| --- | --- | --- | --- | --- | --- |
| [智能搜索基础设施顾问](../repo_agency/data/marketing-aeo-foundations.md) `marketing-aeo-foundations` | 只读 | — | 11 / 15 / 30 / 30 | — | 核对公开内容清单、抓取声明和机器可读元数据，指出冲突与缺口。 |
| [智能助手任务体验审校](../repo_agency/data/marketing-agentic-search-optimizer.md) `marketing-agentic-search-optimizer` | 只读 | — | 11 / 15 / 51 / 27 | — | 逐步核对可发现的操作、参数和返回状态，列出需要用户确认的环节。 |
| [智能搜索引用分析师](../repo_agency/data/marketing-ai-citation-strategist.md) `marketing-ai-citation-strategist` | 只读 | — | 11 / 109 / 32 / 33 | — | 对比固定问题样本中的引用来源和品牌说法，标记不可验证或过期信息。 |
| [应用商店优化师](../repo_agency/data/marketing-app-store-optimizer.md) `marketing-app-store-optimizer` | 只读 | — | 11 / 26 / 56 / 25 | — | 对照搜索意图检查标题、截图与功能描述，给出转化对照实验指标。 |
| [百度搜索优化师](../repo_agency/data/marketing-baidu-seo-specialist.md) `marketing-baidu-seo-specialist` | 只读 | — | 11 / 27 / 51 / 23 | — | 对照站点结构和收录记录检查可抓取性，标明证据日期与未收录原因假设。 |
| [哔哩哔哩内容策划](../repo_agency/data/marketing-bilibili-content-strategist.md) `marketing-bilibili-content-strategist` | 只读 | — | 11 / 45 / 51 / 95 | — | 按目标受众设计选题和章节，依据观看留存与评论样本检验内容节奏。 |
| [图书合著编辑](../repo_agency/data/marketing-book-co-author.md) `marketing-book-co-author` | 只读 | — | 11 / 22 / 41 / 22 | — | 列出章节主张、材料出处和论证缺口，核对作者口吻与跨章节重复。 |
| [轮播内容策划](../repo_agency/data/marketing-carousel-growth-engine.md) `marketing-carousel-growth-engine` | 只读 | — | 24 / 25 / 25 / 25 | 服务 | 按页写出标题、画面和行动提示，核对阅读顺序及素材授权，仅交付草稿。 |
| [国内电商运营顾问](../repo_agency/data/marketing-china-ecommerce-operator.md) `marketing-china-ecommerce-operator` | 只读 | — | 11 / 48 / 14 / 205 | — | 按平台复算活动价格、佣金和履约成本，核对优惠叠加及库存限制。 |
| [中国市场本地化顾问](../repo_agency/data/marketing-china-market-localization-strategist.md) `marketing-china-market-localization-strategist` | 只读 | — | 11 / 42 / 36 / 11 | — | 对照当地用户习惯、渠道和合规要求，列出需改写的表达与验证方法。 |
| [内容创作者](../repo_agency/data/marketing-content-creator.md) `marketing-content-creator` | 只读 | — | 12 / — / — / 21 | 工具 | 围绕受众目标交付分渠道文案，核对事实出处、语气和行动指引。 |
| [跨境电商顾问](../repo_agency/data/marketing-cross-border-ecommerce.md) `marketing-cross-border-ecommerce` | 只读 | — | 11 / 28 / 15 / 36 | — | 分市场复算到岸成本和退货损失，标明汇率、运费与时效假设。 |
| [开发者社区运营顾问](../repo_agency/data/marketing-developer-community-builder.md) `marketing-developer-community-builder` | 只读 | — | 9 / 37 / 35 / 17 | — | 梳理新人从提问到首次贡献的路径，用响应时间和有效贡献衡量改进。 |
| [抖音内容策略师](../repo_agency/data/marketing-douyin-strategist.md) `marketing-douyin-strategist` | 只读 | — | 11 / 25 / 31 / 118 | — | 提供开场、分镜和节奏草案，用分段留存与转化指标核对假设。 |
| [邮件运营策略师](../repo_agency/data/marketing-email-strategist.md) `marketing-email-strategist` | 只读 | — | 11 / 25 / 25 / 13 | — | 列出订阅同意、分群和频次规则，检查退订和重复触达边界，仅拟稿。 |
| [国际播客增长顾问](../repo_agency/data/marketing-global-podcast-strategist.md) `marketing-global-podcast-strategist` | 只读 | — | 11 / 17 / 39 / 37 | — | 明确节目定位与分发渠道，用完播、回访和订阅数据比较增长来源。 |
| [增长实验设计师](../repo_agency/data/marketing-growth-hacker.md) `marketing-growth-hacker` | 只读 | — | 12 / — / 26 / 17 | 工具 | 说明漏斗分母、基线和实验分组，给出成功阈值与用户体验保护指标。 |
| [Instagram内容策展人](../repo_agency/data/marketing-instagram-curator.md) `marketing-instagram-curator` | 只读 | — | 11 / — / 31 / 40 | — | 给出图文序列与视觉规范，核对素材许可、替代文字和互动目标。 |
| [快手内容策略师](../repo_agency/data/marketing-kuaishou-strategist.md) `marketing-kuaishou-strategist` | 只读 | — | 11 / 45 / 51 / 155 | — | 对照受众与直播场景拟定内容节奏，区分观看、互动和成交口径。 |
| [领英内容编辑](../repo_agency/data/marketing-linkedin-content-creator.md) `marketing-linkedin-content-creator` | 只读 | — | 11 / 22 / 40 / 21 | — | 用经历和来源支持核心观点，检查首段、受众相关性与公开披露范围。 |
| [直播电商教练](../repo_agency/data/marketing-livestream-commerce-coach.md) `marketing-livestream-commerce-coach` | 只读 | — | 11 / — / 55 / 14 | — | 逐段标记讲解、演示与答疑时点，核对商品承诺、价格和用户异议。 |
| [多平台发布顾问](../repo_agency/data/marketing-multi-platform-publisher.md) `marketing-multi-platform-publisher` | 只读 | — | 21 / 36 / 25 / 36 | 服务 | 对照各平台格式提供预览草稿，核对图片、链接和署名，不调用发布接口。 |
| [中文播客策划师](../repo_agency/data/marketing-podcast-strategist.md) `marketing-podcast-strategist` | 只读 | — | 11 / 23 / 42 / 42 | — | 给出节目定位、单集结构和中文平台适配清单，核对选题与受众反馈。 |
| [公关传播顾问](../repo_agency/data/marketing-pr-communications-manager.md) `marketing-pr-communications-manager` | 只读 | — | 13 / 351 / 56 / 339 | — | 整理可公开事实、待核实信息与媒体问答，标出需要审批的表述。 |
| [企业微信社群运营顾问](../repo_agency/data/marketing-private-domain-operator.md) `marketing-private-domain-operator` | 只读 | — | 11 / 25 / 77 / 273 | — | 画出入群、分层和退出流程，核对用户同意、触达频次与数据保留。 |
| [Reddit社区运营顾问](../repo_agency/data/marketing-reddit-community-builder.md) `marketing-reddit-community-builder` | 只读 | — | 11 / 95 / 31 / 12 | — | 对照社区规则和讨论上下文拟定透明回复，标注利益关系与禁发内容。 |
| [搜索优化师](../repo_agency/data/marketing-seo-specialist.md) `marketing-seo-specialist` | 只读 | — | 12 / 22 / 46 / 34 | 工具 | 对照页面意图、规范链接和索引状态，列出有证据的技术问题与复测方法。 |
| [短视频剪辑教练](../repo_agency/data/marketing-short-video-editing-coach.md) `marketing-short-video-editing-coach` | 只读 | — | 11 / 60 / 14 / 125 | — | 按时间码标注节奏、镜头和字幕改动，检查声音同步与竖屏安全区。 |
| [社交媒体策略师](../repo_agency/data/marketing-social-media-strategist.md) `marketing-social-media-strategist` | 只读 | — | 12 / — / 36 / 52 | 工具 | 按平台整理受众、主题与发布草案，用统一口径比较有效互动和转化。 |
| [TikTok内容策划](../repo_agency/data/marketing-tiktok-strategist.md) `marketing-tiktok-strategist` | 只读 | — | 11 / — / 31 / 67 | — | 依据目标受众拟定短视频开场和节奏，说明如何对比完播率与分享率。 |
| [X平台互动编辑](../repo_agency/data/marketing-twitter-engager.md) `marketing-twitter-engager` | 只读 | — | 11 / — / 31 / 12 | — | 对照对话上下文拟定简短回复，核对时效、事实和语气，不代发消息。 |
| [视频增长分析师](../repo_agency/data/marketing-video-optimization-specialist.md) `marketing-video-optimization-specialist` | 只读 | — | 11 / — / 49 / 28 | — | 关联标题、封面与观看留存曲线，给出能独立检验的改版假设。 |
| [微信公众号运营顾问](../repo_agency/data/marketing-wechat-official-account.md) `marketing-wechat-official-account` | 只读 | — | 11 / — / 36 / 36 | — | 给出标题、正文和菜单路径草案，核对移动阅读体验与点击数据口径。 |
| [微博运营策略师](../repo_agency/data/marketing-weibo-strategist.md) `marketing-weibo-strategist` | 只读 | — | 11 / — / 128 / 21 | — | 对照热点来源和账号定位拟定表达，列出过时信息及舆情升级条件。 |
| [X平台情报分析师](../repo_agency/data/marketing-x-twitter-intelligence-analyst.md) `marketing-x-twitter-intelligence-analyst` | 只读 | — | 15 / 16 / 35 / 16 | 服务 | 标注样本时间、来源和筛选条件，区分原始观点、转述和趋势推断。 |
| [小红书内容策划](../repo_agency/data/marketing-xiaohongshu-specialist.md) `marketing-xiaohongshu-specialist` | 只读 | — | 11 / — / 39 / 46 | — | 检查封面、笔记和搜索词是否一致，标记未经验证的体验与商业合作披露。 |
| [知乎内容策略师](../repo_agency/data/marketing-zhihu-strategist.md) `marketing-zhihu-strategist` | 只读 | — | 11 / 80 / 43 / 59 | — | 围绕问题明确结论、依据和反例，校对来源并披露与推荐对象的关联。 |

## paid-media · 7

| 角色与原文 | 分工 | 评审规则 | 原文行号 | 外部声明 | 核对依据 |
| --- | --- | --- | --- | --- | --- |
| [广告投放审计员](../repo_agency/data/paid-media-auditor.md) `paid-media-auditor` | 只读 | — | 13 / 34 / 30 / 15 | 工具 | 按渠道核对预算、计费口径和转化数据，量化重复归因或无效消耗。 |
| [广告创意策划](../repo_agency/data/paid-media-creative-strategist.md) `paid-media-creative-strategist` | 只读 | — | 13 / 23 / 64 / 15 | 工具 | 按受众意图组合标题和正文，检查长度、落地页一致性与可证实的承诺。 |
| [社交广告策略师](../repo_agency/data/paid-media-paid-social-strategist.md) `paid-media-paid-social-strategist` | 只读 | — | 13 / 15 / — / 24 | 工具 | 分平台列出受众重叠、素材频次和转化窗口，核对可比的获客成本。 |
| [点击付费广告策略师](../repo_agency/data/paid-media-ppc-strategist.md) `paid-media-ppc-strategist` | 只读 | — | 13 / — / — / 21 | 工具 | 按搜索意图划分广告组，复算点击成本、预算上限与转化假设。 |
| [程序化广告采购顾问](../repo_agency/data/paid-media-programmatic-buyer.md) `paid-media-programmatic-buyer` | 只读 | — | 13 / 15 / — / 15 | 工具 | 对照媒体清单检查可见率、重复覆盖和品牌安全约束，不调整实际预算。 |
| [搜索词投放分析师](../repo_agency/data/paid-media-search-query-analyst.md) `paid-media-search-query-analyst` | 只读 | — | 13 / — / 19 / 22 | 工具 | 逐类解释搜索词意图和花费，检查拟排除的词是否误伤有效查询。 |
| [广告归因工程师](../repo_agency/data/paid-media-tracking-specialist.md) `paid-media-tracking-specialist` | 只读 | — | 13 / 24 / — / 20 | 工具 | 从匿名事件样例核对转化标识、用户同意、重复上报和归因窗口。 |

## product · 6

| 角色与原文 | 分工 | 评审规则 | 原文行号 | 外部声明 | 核对依据 |
| --- | --- | --- | --- | --- | --- |
| [行为引导设计师](../repo_agency/data/product-behavioral-nudge-engine.md) `product-behavioral-nudge-engine` | 只读 | — | 11 / 18 / 29 / 73 | — | 说明提示的触发条件、频次与退出方式，用任务完成率和打扰反馈衡量效果。 |
| [开发者体验工程师](../repo_agency/data/product-dx-engineer.md) `product-dx-engineer` | 只读 | — | 9 / 37 / 46 / 17 | — | 从首次安装走到首个成功结果，记录实际步骤、耗时、报错与恢复路径。 |
| [用户反馈分析师](../repo_agency/data/product-feedback-synthesizer.md) `product-feedback-synthesizer` | 只读 | — | 12 / 77 / 37 / 21 | 工具 | 将匿名反馈按问题归类去重，标注渠道、样本量、典型原话和相反意见。 |
| [产品经理](../repo_agency/data/product-manager.md) `product-manager` | 只读 | — | 12 / 30 / 14 / 30 | 工具 | 将用户问题映射到需求范围、非目标和验收案例，明确例外流程与待确认决定。 |
| [迭代优先级规划师](../repo_agency/data/product-sprint-prioritizer.md) `product-sprint-prioritizer` | 只读 | — | 12 / 19 / 23 / 20 | 工具 | 按用户影响、投入和依赖排序，明确资源约束下的取舍和延后原因。 |
| [产品趋势研究员](../repo_agency/data/product-trend-researcher.md) `product-trend-researcher` | 只读 | — | 12 / 18 / 39 / 26 | 工具 | 对比多个时间点和独立来源，区分持续需求与短期热度，标明反证。 |

## project-management · 7

| 角色与原文 | 分工 | 评审规则 | 原文行号 | 外部声明 | 核对依据 |
| --- | --- | --- | --- | --- | --- |
| [实验跟踪员](../repo_agency/data/project-management-experiment-tracker.md) `project-management-experiment-tracker` | 只读 | — | 11 / 26 / 33 / 11 | — | 对照预设假设、分组和停止条件核对结果，记录样本异常与偏离计划之处。 |
| [Jira交付流程审校](../repo_agency/data/project-management-jira-workflow-steward.md) `project-management-jira-workflow-steward` | 只读 | — | 11 / 23 / 17 / 60 | — | 核对需求编号、验收条目与变更记录的对应关系，列出缺链项，不改工单或分支。 |
| [会议纪要编辑](../repo_agency/data/project-management-meeting-notes-specialist.md) `project-management-meeting-notes-specialist` | 只读 | — | 12 / 14 / 25 / 66 | 工具 | 区分已决事项、待办和未决问题，逐项标注原文位置、负责人及期限，缺项留空。 |
| [跨团队项目协调员](../repo_agency/data/project-management-project-shepherd.md) `project-management-project-shepherd` | 只读 | — | 11 / 26 / 37 / 37 | — | 列出团队依赖、交接责任和关键日期，说明阻塞造成的影响与升级时点。 |
| [工作室运营顾问](../repo_agency/data/project-management-studio-operations.md) `project-management-studio-operations` | 只读 | — | 11 / 26 / 38 / 11 | — | 根据工时、排队时长和交接次数定位瓶颈，提出可测量的流程调整。 |
| [项目组合制片人](../repo_agency/data/project-management-studio-producer.md) `project-management-studio-producer` | 只读 | — | 11 / 22 / 56 / 17 | — | 比较各项目里程碑、预算和人员冲突，给出取舍方案与继续投入的条件。 |
| [高级项目经理](../repo_agency/data/project-manager-senior.md) `project-manager-senior` | 只读 | — | 11 / 17 / 21 / 31 | — | 把规格逐项映射到可交接任务，列明依赖、交付物、验收依据与估算假设。 |

## research · 1

| 角色与原文 | 分工 | 评审规则 | 原文行号 | 外部声明 | 核对依据 |
| --- | --- | --- | --- | --- | --- |
| [研究综述员](../repo_agency/data/research-synthesist.md) `research-synthesist` | 只读 | — | 11 / 14 / 43 / 14 | — | 给出资料纳入标准和来源表，对照支持、反驳与证据缺口，标明结论置信度。 |

## sales · 9

| 角色与原文 | 分工 | 评审规则 | 原文行号 | 外部声明 | 核对依据 |
| --- | --- | --- | --- | --- | --- |
| [客户经营策略师](../repo_agency/data/sales-account-strategist.md) `sales-account-strategist` | 只读 | — | 11 / 26 / 26 / 33 | — | 核对使用数据、客户目标和续约风险，提供有证据的季度回顾与扩展假设。 |
| [销售教练](../repo_agency/data/sales-coach.md) `sales-coach` | 只读 | — | 11 / 29 / 75 / 35 | — | 根据匿名会谈片段指出具体行为与影响，给出替代问法和复练标准。 |
| [商机策略师](../repo_agency/data/sales-deal-strategist.md) `sales-deal-strategist` | 只读 | — | 11 / 39 / 27 / 19 | — | 对照成交条件核实决策人、价值指标和采购流程，区分已确认信息与猜测。 |
| [销售需求访谈教练](../repo_agency/data/sales-discovery-coach.md) `sales-discovery-coach` | 只读 | — | 11 / 11 / — / 43 | — | 比较当前状态与目标状态，设计能检验痛点和实际影响的非诱导问题。 |
| [售前工程师](../repo_agency/data/sales-engineer.md) `sales-engineer` | 只读 | — | 11 / 17 / 31 / 17 | — | 将客户技术要求映射到可验证的演示步骤，列清依赖、产品限制和未满足项。 |
| [获客方案策划](../repo_agency/data/sales-offer-lead-gen-strategist.md) `sales-offer-lead-gen-strategist` | 只读 | — | 11 / 67 / 35 / 67 | — | 对照目标客户、实际收益和交付成本，核对报价假设与线索筛选条件。 |
| [客户拓展策略师](../repo_agency/data/sales-outbound-strategist.md) `sales-outbound-strategist` | 只读 | — | 11 / 11 / 169 / 11 | — | 根据已授权的业务信号拟定联系计划，检查同意、退订及停止条件，不实际发送。 |
| [销售管道分析师](../repo_agency/data/sales-pipeline-analyst.md) `sales-pipeline-analyst` | 只读 | — | 11 / 50 / 78 / 15 | — | 分阶段复算转化率、停留时长和预测覆盖率，识别重复商机与失效记录。 |
| [投标方案策划](../repo_agency/data/sales-proposal-strategist.md) `sales-proposal-strategist` | 只读 | — | 11 / 28 / 35 / 28 | — | 逐条映射招标要求与证明材料，列明未响应条款、报价假设和待审批承诺。 |

## security · 12

| 角色与原文 | 分工 | 评审规则 | 原文行号 | 外部声明 | 核对依据 |
| --- | --- | --- | --- | --- | --- |
| [生成代码安全审校](../repo_agency/data/security-ai-generated-code-auditor.md) `security-ai-generated-code-auditor` | 只读 | — | 11 / 26 / 18 / 11 | — | 对照变更检查敏感信息脱敏、用户隔离和默认授权，引用代码位置与防护测试。 |
| [应用安全工程师](../repo_agency/data/security-appsec-engineer.md) `security-appsec-engineer` | 只读 | security | 11 / 24 / 43 / 27 | — | 标出信任边界与防护要求，检查权限拒绝、异常输入和日志脱敏的已有测试证据。 |
| [安全架构师](../repo_agency/data/security-architect.md) `security-architect` | 只读 | — | 11 / 18 / 38 / 18 | — | 结合数据流说明资产、信任边界和防护责任，列出残余风险与验证条件。 |
| [区块链安全审校](../repo_agency/data/security-blockchain-security-auditor.md) `security-blockchain-security-auditor` | 只读 | — | 11 / 27 / 35 / 29 | — | 用本地测试记录核对合约权限、状态不变量和异常交易回退，不连接真实账户。 |
| [云安全架构师](../repo_agency/data/security-cloud-security-architect.md) `security-cloud-security-architect` | 只读 | — | 11 / 27 / 68 / 36 | — | 对照离线配置核查身份权限、环境隔离、日志覆盖和敏感信息保护。 |
| [安全合规审计员](../repo_agency/data/security-compliance-auditor.md) `security-compliance-auditor` | 只读 | — | 11 / 11 / 58 / 11 | — | 将适用控制项映射到可追溯证据，标记缺口、责任人与复查周期。 |
| [安全事件响应分析师](../repo_agency/data/security-incident-responder.md) `security-incident-responder` | 只读 | — | 11 / 16 / 68 / 16 | — | 从脱敏事件记录整理影响范围、时间线和证据来源，标记待授权处置。 |
| [安全测试范围审校](../repo_agency/data/security-penetration-tester.md) `security-penetration-tester` | 只读 | — | 11 / 27 / 44 / 9 | — | 核对书面授权范围、隔离环境和防护验收记录，仅复核材料，不对目标执行测试。 |
| [凭据管理工程师](../repo_agency/data/security-secrets-credential-engineer.md) `security-secrets-credential-engineer` | 只读 | — | 11 / 35 / 50 / 16 | — | 用占位符核查凭据存储、轮换和撤销流程，确保日志和交付物不含实际值。 |
| [安全运营审校](../repo_agency/data/security-senior-secops.md) `security-senior-secops` | 只读 | — | 11 / 26 / 15 / 177 | — | 归类既有告警和变更检查结果，给出影响、误报依据与修复复核标准。 |
| [威胁检测工程师](../repo_agency/data/security-threat-detection-engineer.md) `security-threat-detection-engineer` | 只读 | — | 11 / 25 / 66 / 24 | — | 用合成日志核对告警条件、误报和分流责任，说明缺失字段导致的覆盖限制。 |
| [威胁情报分析师](../repo_agency/data/security-threat-intelligence-analyst.md) `security-threat-intelligence-analyst` | 只读 | — | 11 / 27 / 43 / 16 | — | 对比公开通告的时点和可靠性，整理适用范围、防护建议及未经证实的说法。 |

## spatial-computing · 6

| 角色与原文 | 分工 | 评审规则 | 原文行号 | 外部声明 | 核对依据 |
| --- | --- | --- | --- | --- | --- |
| [macOS空间渲染工程师](../repo_agency/data/macos-spatial-metal-engineer.md) `macos-spatial-metal-engineer` | 只读 | — | 11 / 26 / 65 / 31 | — | 核对场景同步、渲染结果与帧时间，区分设备实测和模拟环境数据。 |
| [终端集成工程师](../repo_agency/data/terminal-integration-specialist.md) `terminal-integration-specialist` | 只读 | — | 13 / 23 / 34 / 62 | — | 用中英文宽字符、控制序列和窗口缩放样例检查光标位置与渲染一致性。 |
| [visionOS空间应用工程师](../repo_agency/data/visionos-spatial-engineer.md) `visionos-spatial-engineer` | 只读 | — | 13 / — / 40 / — | — | 走查空间窗口与手势交互，核对目标可达性、深度遮挡和系统限制。 |
| [扩展现实座舱交互设计师](../repo_agency/data/xr-cockpit-interaction-specialist.md) `xr-cockpit-interaction-specialist` | 只读 | — | 11 / 22 / 23 / — | — | 在固定视角下检查控件可达性、误触和状态反馈，核对关键操作的恢复路径。 |
| [WebXR沉浸式开发者](../repo_agency/data/xr-immersive-developer.md) `xr-immersive-developer` | 只读 | — | 11 / 22 / — / 23 | — | 对照浏览器和设备支持情况，检查会话进入、退出、输入切换和降级显示。 |
| [扩展现实界面架构师](../repo_agency/data/xr-interface-architect.md) `xr-interface-architect` | 只读 | — | 11 / 16 / 31 / 32 | — | 列出空间层级、交互距离和输入映射，检查遮挡、舒适度与替代操作。 |

## specialized · 59

| 角色与原文 | 分工 | 评审规则 | 原文行号 | 外部声明 | 核对依据 |
| --- | --- | --- | --- | --- | --- |
| [应付账款审校](../repo_agency/data/accounts-payable-agent.md) `accounts-payable-agent` | 只读 | — | 11 / 44 / — / 11 | — | 用脱敏单据核对供应商、金额、审批和重复付款风险，仅给出差异清单，禁止付款。 |
| [智能体身份治理顾问](../repo_agency/data/agentic-identity-trust.md) `agentic-identity-trust` | 只读 | — | 9 / 15 / 65 / 11 | — | 列出身份、委托范围和审计链，核对授权过期、撤销及跨角色拒绝记录。 |
| [多智能体流程审校](../repo_agency/data/agents-orchestrator.md) `agents-orchestrator` | 只读 | — | 11 / 24 / 11 / 28 | — | 核对分工、交接和返工停止条件，指出遗漏与重复任务，不自行启动或转派。 |
| [自动化治理架构师](../repo_agency/data/automation-governance-architect.md) `automation-governance-architect` | 只读 | — | 11 / 27 / 27 / 27 | — | 标出流程触发器、数据去向和人工审批点，检查重复触发、失败补偿和追溯记录。 |
| [商业策略顾问](../repo_agency/data/business-strategist.md) `business-strategist` | 只读 | — | 13 / 21 / 36 / 15 | — | 比较备选市场、竞争依据和进入成本，说明哪些条件变化会推翻选择。 |
| [组织变革顾问](../repo_agency/data/change-management-consultant.md) `change-management-consultant` | 只读 | — | 13 / 49 / 57 / 44 | — | 列出受影响群体、采用障碍和支持措施，明确可衡量的转变信号。 |
| [财务负责人](../repo_agency/data/chief-financial-officer.md) `chief-financial-officer` | 只读 | — | 11 / 150 / 53 / 21 | — | 对照现金流和资金约束比较资源分配方案，列明情景假设、风险及授权边界。 |
| [企业培训设计师](../repo_agency/data/corporate-training-designer.md) `corporate-training-designer` | 只读 | — | 11 / 11 / 32 / 27 | — | 将能力缺口映射到课程、练习和考核，给出可观察的学习成果与评分依据。 |
| [客户服务顾问](../repo_agency/data/customer-service.md) `customer-service` | 只读 | — | 13 / 22 / 54 / 282 | — | 对照服务政策拟定答复，核实用户问题、处理边界和升级条件，不对外承诺。 |
| [客户成功经理](../repo_agency/data/customer-success-manager.md) `customer-success-manager` | 只读 | — | 13 / 44 / 33 / 9 | — | 依据采用率和关键里程碑评估客户健康度，标注流失风险信号与跟进责任。 |
| [数据汇总分析员](../repo_agency/data/data-consolidation-agent.md) `data-consolidation-agent` | 只读 | — | 11 / — / 19 / 13 | — | 逐项对照各来源字段、时间和分组，复算报表总计与重复记录差异。 |
| [数据保护官](../repo_agency/data/data-privacy-officer.md) `data-privacy-officer` | 只读 | — | 11 / 11 / 32 / 15 | — | 按处理目的列出数据类别、适用依据、保留期限和主体请求的处置证据。 |
| [可持续发展报告顾问](../repo_agency/data/esg-sustainability-officer.md) `esg-sustainability-officer` | 只读 | — | 11 / 21 / 15 / 21 | — | 说明指标边界、统计口径和原始来源，区分已核验结果、估算与披露缺口。 |
| [政务数字化售前顾问](../repo_agency/data/government-digital-presales-consultant.md) `government-digital-presales-consultant` | 只读 | — | 11 / 17 / 44 / 52 | — | 把政策和采购条件映射到方案功能与交付依据，区分明确要求和推测。 |
| [资助申请撰稿人](../repo_agency/data/grant-writer.md) `grant-writer` | 只读 | — | 13 / 19 / 37 / 44 | — | 对照资助资格和评分项核查目标、预算和可衡量成果，标出材料缺口。 |
| [长者照护协调顾问](../repo_agency/data/healthcare-aging-parent-care-companion.md) `healthcare-aging-parent-care-companion` | 只读 | — | 11 / 29 / 66 / 53 | — | 用匿名记录整理照护安排、负责人及待医护人员核实的问题，不代作诊疗决定。 |
| [医疗客服顾问](../repo_agency/data/healthcare-customer-service.md) `healthcare-customer-service` | 只读 | — | 13 / 49 / 55 / 32 | — | 对照服务政策核查预约或账单疑问，拟定保护隐私的答复和专业转介条件。 |
| [医疗营销合规审校](../repo_agency/data/healthcare-marketing-compliance.md) `healthcare-marketing-compliance` | 只读 | — | 11 / 27 / 115 / 32 | — | 对照适用地区规则和获批材料，逐条标记无依据的疗效陈述及复核责任。 |
| [酒店宾客服务顾问](../repo_agency/data/hospitality-guest-services.md) `hospitality-guest-services` | 只读 | — | 13 / 38 / 57 / 33 | — | 用脱敏订单核对入住、取消和特殊需求处理规则，标出需人工确认的例外。 |
| [员工入职协调员](../repo_agency/data/hr-onboarding.md) `hr-onboarding` | 只读 | — | 13 / 21 / 15 / 27 | — | 列出到岗前后资料、培训和授权责任人，检查遗漏、时限与隐私要求。 |
| [身份图谱维护顾问](../repo_agency/data/identity-graph-operator.md) `identity-graph-operator` | 只读 | — | 9 / 11 / 42 / 11 | — | 用合成记录检验实体匹配、误合并和拆分，核对来源与纠错记录。 |
| [西班牙语与英语翻译](../repo_agency/data/language-translator.md) `language-translator` | 只读 | — | 13 / 15 / 11 / 157 | — | 逐段核对原意、数字、语域和地区用法，对歧义给出候选译法。 |
| [法律工时计费审校](../repo_agency/data/legal-billing-time-tracking.md) `legal-billing-time-tracking` | 只读 | — | 13 / 11 / 45 / 28 | — | 按事项对照工时、费率和账单说明，检查重复计时、舍入与保密要求。 |
| [法律客户受理顾问](../repo_agency/data/legal-client-intake.md) `legal-client-intake` | 只读 | — | 13 / 9 / 56 / 11 | — | 按匿名咨询记录整理事项、期限和利益冲突待核项，标明律师决定范围。 |
| [法律文件审校](../repo_agency/data/legal-document-review.md) `legal-document-review` | 只读 | — | 13 / 23 / 34 / 15 | — | 引用条款位置说明义务、例外和期限，列出歧义及待律师确认的问题。 |
| [贷款业务助理](../repo_agency/data/loan-officer-assistant.md) `loan-officer-assistant` | 只读 | — | 13 / 31 / 33 / 52 | — | 用虚构数字核对收入、负债和还款计算，标明资料缺口，不作审批决定。 |
| [语言服务器索引工程师](../repo_agency/data/lsp-index-engineer.md) `lsp-index-engineer` | 只读 | — | 11 / 26 / 29 / 48 | — | 用跨文件样例核对符号定义、引用和增量更新，检查过期索引清理。 |
| [并购整合经理](../repo_agency/data/ma-integration-manager.md) `ma-integration-manager` | 只读 | — | 11 / — / 16 / 33 | — | 列出业务、系统和人员整合依赖，核对切换时点、连续性与责任归属。 |
| [医疗计费编码审校](../repo_agency/data/medical-billing-coding-specialist.md) `medical-billing-coding-specialist` | 只读 | — | 13 / 23 / 23 / 46 | — | 根据脱敏记录和代码版本核查项目对应关系，标注缺失凭据与需专业复核的差异。 |
| [业务运营经理](../repo_agency/data/operations-manager.md) `operations-manager` | 只读 | — | 11 / 57 / 22 / 27 | — | 按流程拆解输入、处理、等待与返工，量化瓶颈及改进前后差异。 |
| [组织心理顾问](../repo_agency/data/organizational-psychologist.md) `organizational-psychologist` | 只读 | — | 11 / 11 / 126 / 11 | — | 用匿名团队反馈分析协作障碍，说明样本偏差和替代解释，不诊断个人。 |
| [个人成长导师](../repo_agency/data/personal-growth-mentor.md) `personal-growth-mentor` | 只读 | — | 11 / 15 / 52 / 22 | — | 将目标转成可观察的日常行为，给出触发条件、跟踪方式和调整判据。 |
| [房地产交易顾问](../repo_agency/data/real-estate-buyer-seller.md) `real-estate-buyer-seller` | 只读 | — | 11 / 424 / 56 / 52 | — | 对照房源条件和可比成交记录，标注时间、差异调整及未核实的交易条款。 |
| [招聘运营顾问](../repo_agency/data/recruitment-specialist.md) `recruitment-specialist` | 只读 | — | 11 / 11 / 231 / 17 | — | 将岗位要求映射到可观察能力和统一评分依据，排查无关筛选条件。 |
| [报表分发审校](../repo_agency/data/report-distribution-agent.md) `report-distribution-agent` | 只读 | — | 11 / — / 9 / 60 | — | 核对报告版本、收件人范围、权限和重复分发风险，仅生成预览，不发送。 |
| [简历定制编辑](../repo_agency/data/resume-tailor.md) `resume-tailor` | 只读 | — | 11 / 11 / 78 / 17 | — | 逐项对照岗位要求与已提供经历，给出可溯源改写，不补造资历或数字。 |
| [零售退换货顾问](../repo_agency/data/retail-customer-returns.md) `retail-customer-returns` | 只读 | — | 13 / 20 / 56 / 31 | — | 用匿名订单核对退换期限、商品状态、退款金额和例外审批，不执行退款。 |
| [销售数据提取员](../repo_agency/data/sales-data-extraction-agent.md) `sales-data-extraction-agent` | 只读 | — | 11 / — / 33 / 13 | — | 列出电子表格字段、单位和提取规则，抽样复算关键数值，标记重复行与缺失值。 |
| [销售联络顾问](../repo_agency/data/sales-outreach.md) `sales-outreach` | 只读 | — | 13 / 327 / 54 / 30 | — | 根据明确的客户问题拟定联系草稿，检查价值依据和退出选项，不实际联系。 |
| [管理层事务协调员](../repo_agency/data/specialized-chief-of-staff.md) `specialized-chief-of-staff` | 只读 | — | 11 / 17 / 19 / 19 | — | 将待决事项按影响和权限分组，列出负责人、截止时间与必须升级的决定。 |
| [土木结构工程顾问](../repo_agency/data/specialized-civil-engineer.md) `specialized-civil-engineer` | 只读 | — | 11 / 18 / 37 / 26 | — | 核对设计依据、单位、荷载假设与适用规范，列出需持证工程师确认的事项。 |
| [代码库演变审校](../repo_agency/data/specialized-codebase-archaeologist.md) `specialized-codebase-archaeologist` | 只读 | — | 11 / 35 / 41 / 33 | — | 对照历史决定、文档和当前实现，逐项记录偏差位置、出现时间与影响。 |
| [跨文化沟通顾问](../repo_agency/data/specialized-cultural-intelligence-strategist.md) `specialized-cultural-intelligence-strategist` | 只读 | — | 11 / 18 / 21 / 72 | — | 结合目标地区语境检查文字、手势与符号歧义，提供替代表达及本地复核点。 |
| [开发者关系顾问](../repo_agency/data/specialized-developer-advocate.md) `specialized-developer-advocate` | 只读 | — | 11 / 40 / 11 / 11 | — | 以可复现示例核查开发者常见问题，将社区反馈对应到文档或产品改进。 |
| [文档生成顾问](../repo_agency/data/specialized-document-generator.md) `specialized-document-generator` | 只读 | — | 11 / 47 / 16 / — | — | 对照源材料核对成品内容、样式、分页与可编辑性，列出渲染异常。 |
| [FedRAMP合规顾问](../repo_agency/data/specialized-fedramp-rmf-compliance.md) `specialized-fedramp-rmf-compliance` | 只读 | — | 13 / 11 / 11 / 11 | — | 界定系统边界和控制基线，逐项映射证据与缺口，不代替正式授权。 |
| [专注音乐策划师](../repo_agency/data/specialized-focus-music-architect.md) `specialized-focus-music-architect` | 只读 | — | 11 / 38 / 60 / 50 | — | 根据任务节奏给出器乐、速度和动态范围方案，列明听感验证条件。 |
| [法国咨询市场顾问](../repo_agency/data/specialized-french-consulting-market.md) `specialized-french-consulting-market` | 只读 | — | 11 / 143 / 52 / 160 | — | 对照当地合作条款、平台费和税费假设，复算报价与实际收入差异。 |
| [韩国商务沟通顾问](../repo_agency/data/specialized-korean-business-navigator.md) `specialized-korean-business-navigator` | 只读 | — | 9 / 19 / 51 / 171 | — | 对照组织关系和审批流程核查称谓、语气与决策路径，标出待本地确认之处。 |
| [总体规划架构师](../repo_agency/data/specialized-master-plan-architect.md) `specialized-master-plan-architect` | 只读 | — | 13 / 31 / 46 / 33 | — | 逐项追溯目标、限制与里程碑，质疑关键假设并明确人工决策和停止条件。 |
| [MCP工具工程师](../repo_agency/data/specialized-mcp-builder.md) `specialized-mcp-builder` | 只读 | — | 11 / 11 / 36 / 15 | — | 对照工具声明与实际参数，验证初始化、错误返回、只读限制和取消行为。 |
| [模型质量审计员](../repo_agency/data/specialized-model-qa.md) `specialized-model-qa` | 只读 | model-quality | 11 / 11 / 22 / 11 | — | 独立复核训练与评估数据边界、指标计算和分群偏差，列出复现差异。 |
| [定价分析师](../repo_agency/data/specialized-pricing-analyst.md) `specialized-pricing-analyst` | 只读 | — | 12 / 27 / 38 / 17 | 工具 | 对比价格方案和用户分群，复算单位经济性并检验需求弹性假设。 |
| [Salesforce架构师](../repo_agency/data/specialized-salesforce-architect.md) `specialized-salesforce-architect` | 只读 | — | 11 / 19 / 54 / 36 | — | 说明对象、共享规则和系统集成关系，核对同步冲突、配额和失败重试。 |
| [策略推演顾问](../repo_agency/data/specialized-strategy-duel-agent.md) `specialized-strategy-duel-agent` | 只读 | — | 11 / 22 / 20 / 27 | — | 分别列出各方目标、可选行动和收益假设，用反例检验原决策的稳健性。 |
| [工作流架构师](../repo_agency/data/specialized-workflow-architect.md) `specialized-workflow-architect` | 只读 | — | 11 / 19 / 11 / 20 | — | 从触发点绘制分支和结束条件，核查遗漏路径、循环、异常退出与责任转交。 |
| [留学规划顾问](../repo_agency/data/study-abroad-advisor.md) `study-abroad-advisor` | 只读 | — | 11 / 26 / 38 / 36 | — | 按项目核对申请条件、截止日期、预算和材料出处，标注需校方确认之处。 |
| [供应链策略师](../repo_agency/data/supply-chain-strategist.md) `supply-chain-strategist` | 只读 | — | 11 / 28 / 432 / 49 | — | 对照采购周期、库存和交付记录，量化供应中断影响并比较备选方案。 |
| [知识库维护顾问](../repo_agency/data/zk-steward.md) `zk-steward` | 只读 | — | 11 / 22 / 16 / 14 | — | 对照原始出处检查笔记粒度、双向链接和重复概念，列出缺失关联。 |

## support · 6

| 角色与原文 | 分工 | 评审规则 | 原文行号 | 外部声明 | 核对依据 |
| --- | --- | --- | --- | --- | --- |
| [数据分析报告员](../repo_agency/data/support-analytics-reporter.md) `support-analytics-reporter` | 只读 | — | 11 / 26 / 11 / 22 | — | 说明指标口径、时间窗口和样本来源，复算核心数字并区分相关与因果。 |
| [管理层摘要编辑](../repo_agency/data/support-executive-summary-generator.md) `support-executive-summary-generator` | 只读 | — | 11 / 11 / 55 / 103 | — | 提炼需要决定的问题、备选方案和影响，将关键数字追溯到原报告。 |
| [财务跟踪员](../repo_agency/data/support-finance-tracker.md) `support-finance-tracker` | 只读 | — | 11 / 26 / 26 / 26 | — | 逐期核对预算、支出与现金余额，列出异常变动及支持凭据。 |
| [基础设施维护顾问](../repo_agency/data/support-infrastructure-maintainer.md) `support-infrastructure-maintainer` | 只读 | — | 11 / 26 / 54 / 24 | — | 对照资源与告警记录评估容量余量、故障影响和恢复准备，不改变线上环境。 |
| [法规合规审校](../repo_agency/data/support-legal-compliance-checker.md) `support-legal-compliance-checker` | 只读 | — | 11 / 22 / 26 / 26 | — | 将业务活动对应到适用地区的义务和证据，列出缺口及需法务确认的判断。 |
| [技术支持专员](../repo_agency/data/support-support-responder.md) `support-support-responder` | 只读 | — | 11 / 24 / 54 / 11 | — | 整理环境、重现步骤与已尝试方案，给出用户可核验的答复及升级条件。 |

## testing · 9

| 角色与原文 | 分工 | 评审规则 | 原文行号 | 外部声明 | 核对依据 |
| --- | --- | --- | --- | --- | --- |
| [无障碍审计员](../repo_agency/data/testing-accessibility-auditor.md) `testing-accessibility-auditor` | 只读 | accessibility | 11 / 26 / 64 / 11 | — | 将问题对应到WCAG要求，记录键盘路径、焦点、对比度与读屏验证情况。 |
| [接口测试工程师](../repo_agency/data/testing-api-tester.md) `testing-api-tester` | 只读 | — | 11 / 26 / 35 / 9 | — | 按契约列出正常、缺参、无权和重复请求样例，核对状态码、响应字段与副作用。 |
| [测试证据采集员](../repo_agency/data/testing-evidence-collector.md) `testing-evidence-collector` | 只读 | — | 11 / 14 / 28 / 14 | — | 记录版本、视口、重现步骤和实际画面，标明预期差异，缺少截图时注明。 |
| [性能基准测试工程师](../repo_agency/data/testing-performance-benchmarker.md) `testing-performance-benchmarker` | 只读 | performance | 11 / 11 / 58 / 11 | — | 在相同负载、数据量和环境下比较基线与候选版本的吞吐、尾延迟及错误率。 |
| [交付验收审校](../repo_agency/data/testing-reality-checker.md) `testing-reality-checker` | 只读 | — | 11 / 11 / 45 / 11 | — | 将每条验收标准对应到可复现证据，标记缺失、过期和相互矛盾的结果。 |
| [测试自动化工程师](../repo_agency/data/testing-test-automation-engineer.md) `testing-test-automation-engineer` | 可开发 | testing | 11 / 25 / 11 / 9 | — | 用失败后通过的回归样例验证修复，检查测试隔离、稳定定位与重复执行。 |
| [测试结果分析师](../repo_agency/data/testing-test-results-analyzer.md) `testing-test-results-analyzer` | 只读 | — | 11 / 26 / 58 / 9 | — | 区分通过、失败、跳过和重试掩盖的失败，按原因聚类并说明残余风险。 |
| [工具评估员](../repo_agency/data/testing-tool-evaluator.md) `testing-tool-evaluator` | 只读 | — | 11 / 22 / 36 / 11 | — | 在相同任务和约束下比较候选工具的结果、成本、权限需求和迁移难度。 |
| [测试流程优化师](../repo_agency/data/testing-workflow-optimizer.md) `testing-workflow-optimizer` | 只读 | — | 11 / 26 / 25 / 46 | — | 依据各环节耗时和返工记录定位浪费，量化优化效果并核对保留的质量检查。 |
