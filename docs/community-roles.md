# SaaS 迭代需要哪些角色和执行保障

**结论**　保留现有上游快照。优先解决三个会改变交付结果的问题。谁能改代码？验收条件中提到的风险由谁审查？缺少证据时谁能阻止通过？社区里有值得借鉴的专项检查和失败处理办法，整批替换角色库无法解决这些问题。

下文以 [Repo Agency v2.3.0](https://github.com/alobe/repo-agency/tree/13d557be6c9c885aa65d263ea8e6fb57aacb1f8d) 为修改前的对照。所有实测结果均针对这个版本。对六个社区项目，检查了固定提交的角色、流程文档或运行时代码，未运行第三方项目，也没有比较不同模型的生成质量。

## 从一次交付倒推

假设一次订阅升级要改页面和回调，验收还要求跨租户隔离、扣款不重复和键盘可操作。

1. 一个文件只能交给一个有资格的实现者。计费、权限、无障碍都可能需要看同一份改动。审查同一文件无需获得写权限。
2. 需求标题、确认过的验收条件、授权共享的资料、实际变更路径都可能提供风险信号。仅出现在验收中的限制一样重要。用户未授权共享的原文不能用来拼接外发任务书。
3. 新增评审者应能给出其他人没有提供的反例或证据。两个角色名都写着“测试”时，先明确各自要验证什么。无法运行真实读屏器时，应留下未验证项。
4. 结论必须对应一份具体代码和规则。工具没启动、检查未通过、代码发生变化，三种情况需要不同的恢复动作。

## 上游有没有值得追入的角色更新

以 [18 个分区定义](https://github.com/msitarzewski/agency-agents/blob/b8426d6313d39f733f139feae19600b8082eff61/divisions.json) 为准，核对了 [内置清单](https://github.com/alobe/repo-agency/blob/13d557be6c9c885aa65d263ea8e6fb57aacb1f8d/repo_agency/data/catalog.json#L1-L10) 中全部源路径和 Git 文件对象。对比 [固定快照 da7d0e86 与审计时上游 b8426d63](https://github.com/msitarzewski/agency-agents/compare/da7d0e86cf249f9912e9352c0e882ad52b7d8b54...b8426d6313d39f733f139feae19600b8082eff61)，后者多 7 个提交，12 个文件变动。变更涉及 [Trae 接入](https://github.com/msitarzewski/agency-agents/blob/b8426d6313d39f733f139feae19600b8082eff61/integrations/trae/README.md#L1-L16)、工具清单、安装、转换脚本及测试等。

| 核对项目 | 结果 |
| --- | --- |
| 本地与固定快照的角色 Markdown 字节一致 | 284 / 284 |
| 本地与审计时上游的角色 Markdown 字节一致 | 284 / 284 |
| 分区内新增、删除、修改的角色文件 | 0、0、0 |

复核时可以从上述两个上游提交各运行一次 `git ls-tree -r <提交>`，取 `divisions.json` 指定分区下的 Markdown 源文件。以 `catalog.json` 的 `source` 对应路径，用 `git hash-object --no-filters repo_agency/data/<角色 ID>.md` 对照文件对象 ID，并检查分区中有没有清单外的新文件。此次通过 GitHub 的递归 Git Trees 接口获得完整树，两个响应均未截断。字节一致只证明快照忠实，不能证明模型能执行其中的每项职责。

## 六个社区项目能补什么

### 1. Agency Agents · 角色文档的质量底线

[检查脚本](https://github.com/msitarzewski/agency-agents/blob/b8426d6313d39f733f139feae19600b8082eff61/scripts/lint-agents.sh#L149-L169)区分硬错误与提示。元数据缺失与缺少推荐章节的严重程度不同。独立看[协调者定义](https://github.com/msitarzewski/agency-agents/blob/b8426d6313d39f733f139feae19600b8082eff61/specialized/agents-orchestrator.md#L135-L166)还会发现，角色正文可能要求自行调人、重试和处理失败。

**取舍**　缺正文、重复标识、失效绑定会直接让任务书不可用，应该阻止派工。缺示例、依赖不可用的软件、正文与任务权限冲突需要分别报告。协调者可以提供审查视角，派工和重试权必须留在当前协调程序。上游写的重试次数不能覆盖本项目预算。

### 2. VoltAgent · 复用具体反例，逐项审查权限

[Webhook 工程师](https://github.com/VoltAgent/awesome-claude-code-subagents/blob/bb1ae62123a2025aa66124393cca74157f5e15ac/categories/01-core-development/webhook-engineer.md#L34-L53)把重复投递、部分失败和乱序分开。[上线审查角色](https://github.com/VoltAgent/awesome-claude-code-subagents/blob/bb1ae62123a2025aa66124393cca74157f5e15ac/categories/04-quality-security/launch-readiness-auditor.md#L43-L52)要求把已证实的问题与推测分开。另一方面，[代码评审者](https://github.com/VoltAgent/awesome-claude-code-subagents/blob/bb1ae62123a2025aa66124393cca74157f5e15ac/categories/04-quality-security/code-reviewer.md#L1-L6)也声明了写入、编辑和命令行工具，直接照搬会扩大权限。

**取舍**　给已有 API 审查补一个可复现的场景。先送达新版事件，再送旧版，最后重放新版，记录最终业务状态和副作用次数。通用回调无需引入支付角色。涉及金额时再调用已有[计费专家](https://github.com/alobe/repo-agency/blob/13d557be6c9c885aa65d263ea8e6fb57aacb1f8d/repo_agency/data/engineering-payments-billing-engineer.md#L20-L32)。同理，已有[无障碍审计员](https://github.com/alobe/repo-agency/blob/13d557be6c9c885aa65d263ea8e6fb57aacb1f8d/repo_agency/data/testing-accessibility-auditor.md#L145-L170)和[可靠性工程师](https://github.com/alobe/repo-agency/blob/13d557be6c9c885aa65d263ea8e6fb57aacb1f8d/repo_agency/data/engineering-sre.md#L37-L51)，先补调用条件和验证样例，避免再叠一位同职责专家。

### 3. GitHub Spec Kit · 检查有没有人负责每条验收

[分析命令](https://github.com/github/spec-kit/blob/571736d35db0f0611f2faf90bc0703f2eb632670/templates/commands/analyze.md#L114-L121)为需求和成功条件建立稳定标识，再建立任务映射。[覆盖报告](https://github.com/github/spec-kit/blob/571736d35db0f0611f2faf90bc0703f2eb632670/templates/commands/analyze.md#L187-L209)还列出没有对应需求的任务。[清单说明](https://github.com/github/spec-kit/blob/571736d35db0f0611f2faf90bc0703f2eb632670/templates/commands/checklist.md#L9-L16)把需求表述质量和产品实际通过测试区分开。

**取舍**　以确认过的验收为检查对象。即使“其他租户看不到退款记录”只出现在验收条件里，也要检查身份和计费风险。关键词命中只能说明需要谁复核。不能把命中数当作已通过的验收数，也无须为一次小修改强制生成一套规格文件。

### 4. Superpowers · 谁来处理验证不了的事项

[开发流程](https://github.com/obra/superpowers/blob/522986dabe61efd8bee711a6ffe30df679cf6195/skills/subagent-driven-development/SKILL.md#L8-L14)区分任务评审和整体评审。[无法从差异验证的事项](https://github.com/obra/superpowers/blob/522986dabe61efd8bee711a6ffe30df679cf6195/skills/subagent-driven-development/references/cannot-verify.md#L5-L10)交回掌握完整上下文的协调者处理。[返工规则](https://github.com/obra/superpowers/blob/522986dabe61efd8bee711a6ffe30df679cf6195/skills/subagent-driven-development/references/fix-loop.md#L44-L62)限定复查范围并设置停止条件。

**取舍**　让评审明确写出实际检查、观察结果和未验证项。跨任务问题由集成后的检查解决。某个任务通过不代表整条链路通过。逐任务都加一轮模型评审会增加调用成本，可沿用[现有工作流的返工上限和追加授权](https://github.com/alobe/repo-agency/blob/13d557be6c9c885aa65d263ea8e6fb57aacb1f8d/repo_agency/workflow.py#L143-L159)，重点检查跨任务约束。

### 5. LangGraph · 恢复时先判断能否安全重试

[重试实现](https://github.com/langchain-ai/langgraph/blob/b792412387b682fae4e5468f39e197d6bafccd52/libs/langgraph/langgraph/pregel/_retry.py#L650-L682)按异常匹配策略，检查最大尝试次数并退避。[检查点接口](https://github.com/langchain-ai/langgraph/blob/b792412387b682fae4e5468f39e197d6bafccd52/libs/checkpoint/langgraph/checkpoint/base/__init__.py#L332-L346)把中间写入与任务身份关联。检查点本身不能保证外部操作只发生一次。

**取舍**　保留[本项目的只读备用执行器限制](https://github.com/alobe/repo-agency/blob/13d557be6c9c885aa65d263ea8e6fb57aacb1f8d/repo_agency/scheduling.py#L455-L481)。评审执行器不可用时可以按授权改用备用执行器，评审判定失败不能触发换人重试。写入中断后先核对工作树，不能在未知副作用上重复写入。沿用[任务失效传播](https://github.com/alobe/repo-agency/blob/13d557be6c9c885aa65d263ea8e6fb57aacb1f8d/repo_agency/team.py#L69-L79)保留未受影响的工作，无需为此引入完整的图运行时。

### 6. OpenAI Agents SDK · 工具请求与实际执行分开

[工具输入与输出的处理结果](https://github.com/openai/openai-agents-python/blob/9df823344a055f074ff9758cf97e3887b0f0c586/src/agents/tool_guardrails.py#L48-L85)区分正常继续、拒绝内容后继续和中断执行。[函数工具示例](https://github.com/openai/openai-agents-python/blob/9df823344a055f074ff9758cf97e3887b0f0c586/examples/basic/tool_guardrails.py#L49-L99)分别检查工具输入和返回值。

**取舍**　角色声明的工具只是一项请求。已有[参考资料封装](https://github.com/alobe/repo-agency/blob/13d557be6c9c885aa65d263ea8e6fb57aacb1f8d/repo_agency/resources.py#L61-L70)明确这一点。真正可执行的动作要由宿主权限、项目策略、工作树范围和结果核对共同约束。函数工具的拦截机制不能直接约束另一个 CLI 进程。宿主拥有的系统权限仍是独立边界。

## 修改前复现与判定标准

在干净的临时项目加载 v2.3.0 发布包，使用默认规则，不指定代码路径和附加专家。每条选角案例都从空项目状态独立开始。下表的目标列给出回归判据，不能当成已获得的评审证据。

| 探针 | v2.3.0 实测 | 应满足的目标 |
| --- | --- | --- |
| 枚举 `writable_roles`，再手工把 `app.py` 交给历史学家、协调者、代码评审者和无障碍审计员 | 284 个均进入可写候选，四个手工任务都通过计划校验 | 按承担的开发职责决定默认可写性。手工导入和自动规划都要执行资格校验 |
| 标题“调整结果”，验收“其他租户看不到退款记录” | 仅常规代码评审。将“退款记录”放入标题后会额外命中计费 | 验收条件中的租户和退款分别触发身份和计费核对 |
| “按键盘焦点顺序检查 WCAG” | 仅常规代码评审 | 能找到无障碍审查职责，记录实际键盘流程和未测设备 |
| “检查告警阈值和 SLO” | 仅常规代码评审 | 能找到可靠性审查职责，明确观察窗口、阈值和预期告警 |
| “Webhook 重放不得重复发货” | 常规评审和 API 专家，默认 API 验收未明确重复投递 | 记录重复投递和乱序后的状态，核对发货次数 |
| 评审正文“未验证”，末行 `VERDICT: PASS` | 结论解析函数接受，标为无需返工。这里只测解析，未尝试归档 | 明确未验证的内容不能作为通过证据。格式检查无法判断报告是否属实 |

可定位到 [默认档案](https://github.com/alobe/repo-agency/blob/13d557be6c9c885aa65d263ea8e6fb57aacb1f8d/repo_agency/agents.py#L227-L237)、[可写候选过滤](https://github.com/alobe/repo-agency/blob/13d557be6c9c885aa65d263ea8e6fb57aacb1f8d/repo_agency/agents.py#L302-L312)、[手工计划入口](https://github.com/alobe/repo-agency/blob/13d557be6c9c885aa65d263ea8e6fb57aacb1f8d/repo_agency/planner.py#L69-L84)、[选角输入](https://github.com/alobe/repo-agency/blob/13d557be6c9c885aa65d263ea8e6fb57aacb1f8d/repo_agency/materials.py#L368-L371)、[评审职责组合](https://github.com/alobe/repo-agency/blob/13d557be6c9c885aa65d263ea8e6fb57aacb1f8d/repo_agency/iteration.py#L149-L159)、[API 验收条件](https://github.com/alobe/repo-agency/blob/13d557be6c9c885aa65d263ea8e6fb57aacb1f8d/repo_agency/data/rules.json#L37-L43)和[结论解析](https://github.com/alobe/repo-agency/blob/13d557be6c9c885aa65d263ea8e6fb57aacb1f8d/repo_agency/dispatch.py#L9-L17)。即使角色名和执行者标识不同，也要核对[参与者记录](https://github.com/alobe/repo-agency/blob/13d557be6c9c885aa65d263ea8e6fb57aacb1f8d/repo_agency/iteration.py#L390-L396)与实际宿主会话。字符串不同无法证明两个会话互相独立。

## 来源与许可

以下链接均固定到本次检查的提交，六个仓库在这些版本的根许可均为 MIT。本文归纳方法与决策依据，没有导入其他项目的角色正文、运行时代码或依赖。已捆绑的 Agency Agents 角色继续保留[原许可](../repo_agency/data/LICENSE-agency-agents.txt)。

- [msitarzewski/agency-agents · b8426d63](https://github.com/msitarzewski/agency-agents/blob/b8426d6313d39f733f139feae19600b8082eff61/LICENSE)
- [VoltAgent/awesome-claude-code-subagents · bb1ae621](https://github.com/VoltAgent/awesome-claude-code-subagents/blob/bb1ae62123a2025aa66124393cca74157f5e15ac/LICENSE)
- [obra/superpowers · 522986da](https://github.com/obra/superpowers/blob/522986dabe61efd8bee711a6ffe30df679cf6195/LICENSE)
- [github/spec-kit · 571736d3](https://github.com/github/spec-kit/blob/571736d35db0f0611f2faf90bc0703f2eb632670/LICENSE)
- [langchain-ai/langgraph · b7924123](https://github.com/langchain-ai/langgraph/blob/b792412387b682fae4e5468f39e197d6bafccd52/LICENSE)
- [openai/openai-agents-python · 9df82334](https://github.com/openai/openai-agents-python/blob/9df823344a055f074ff9758cf97e3887b0f0c586/LICENSE)
