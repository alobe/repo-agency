# 把一次迭代拆给多位实现者

在已安装 Repo Agency 的项目根目录执行下列命令。示例项目中，`access.py` 控制访问，`billing.py` 统计席位，`test_service.py` 导入两者。权限与计费可以并行，集成测试需要等它们完成。若改动集中在一个文件里，可以跳过 `plan`，沿用[单实现者流程](../README.md)。

```sh
python3 .agency/agency.pyz start "按租户隔离权限，按有效成员去重计费" \
  --path access.py --path billing.py --path test_service.py \
  --accept "其他租户的管理员无法查询" --accept "同一用户跨项目只计一次"
python3 .agency/agency.pyz status
```

`start` 记录基线、需求、风险与项目分析。一次只进行一轮迭代。换工具时进入同一工作目录，用 `status` 和 `handoff` 接续。

## 选择一种规划方式

| 方式 | 命令 | 适合场景 |
| --- | --- | --- |
| 离线规划 | `python3 .agency/agency.pyz plan --preview` | 根据文件、角色规则和静态导入关系生成草案 |
| 模型规划 | `python3 .agency/agency.pyz plan --runtime codex --preview` | 让已授权的本机 CLI 结合需求与草案调整分工 |
| 手工规划 | `python3 .agency/agency.pyz plan --file tasks.json --preview` | 已明确每项任务的角色、交付目标和文件归属 |

**预览不会保存任务图。** 确认后去掉 `--preview` 重新执行。模型规划即使预览也会调用 `codex`、`claude` 或 `dsh` 中指定的执行器，可能发送项目数据并产生费用。再次生成的计划可能不同。要原样采用预览分工，从返回的 `tasks` 中只保留下文的五个字段，保存为 JSON 数组导入。

离线及模型规划优先采用重复传入的 `plan --paths 文件名`，其次采用 `start --path`。两者都没提供时会使用[项目分析](insight.md)推测的影响范围，其中可能包含只需阅读的文件。请核对实际写入范围。模型返回的文件集合必须与草案一致，不能增删文件。

离线规划按目录与职责分组，测试优先归测试角色，其他文件优先采用项目角色的路径绑定。内置路径同时命中前端和业务规则时由前端开发负责。只读专家保留其评审任务。导入方等待被导入方，前端等待 API，测试和文档等待实现。自动规划发现循环依赖时会合并相互依赖的任务。

### 手工指定与检查依赖

下面的命令直接启用示例任务图。后文使用这里的任务 ID。若采用了自动规划，按 `graph` 显示的实际 ID 替换，例如 `t1`、`t2`。

```sh
python3 .agency/agency.pyz plan --file - <<'JSON'
[
  {"id":"access","role":"engineering-identity-access-engineer","title":"校验当前租户内的有效管理员身份","paths":["access.py"],"depends":[]},
  {"id":"billing","role":"engineering-payments-billing-engineer","title":"按租户统计去重后的有效席位","paths":["billing.py"],"depends":[]},
  {"id":"tests","role":"testing-test-automation-engineer","title":"覆盖越权、停用与重复成员的反例","paths":["test_service.py"],"depends":["access","billing"]}
]
JSON
python3 .agency/agency.pyz graph
```

导入时以 JSON 声明的文件范围为准，不能同时指定 `--paths` 或 `--runtime`。任务图允许 1–48 项任务。ID 由小写字母开头，限小写字母、数字和连字符，最长 48 字符。角色须在[角色目录](roles.md)中，说明为 1–2,000 字符。`depends` 省略时默认为空，未知依赖和环路会被拒绝。

每项任务分配 1–100 个具体相对文件路径，可指定尚未创建的文件。使用 `/` 分隔，不能分配目录、通配符或符号链接。每个文件只归一个任务，忽略大小写检查重复及父子路径冲突。两个任务都要改同一文件时，把这些改动交给一位实现者。

`graph` 中的 `waves` 是按依赖分批的顺序，`edges` 从前置任务指向下游任务。示例首批是 `access` 和 `billing`，第二批是 `tests`。任务状态 `ready` 表示可以开始，`blocked` 表示仍在等待上游，`done` 表示已登记，`stale` 表示任务文件或策略已变化。整轮的 `phase=ready` 才表示已满足归档条件。

## 逐项执行和登记

普通目录支持逐项执行。希望逐项核实改动时，也可以用已有会话派发任务。**共享目录内一次只让一个实现者写入。** 手工登记依赖你对实际改动的核查，不提供自动工作树隔离和越界检查。

1. 执行 `python3 .agency/agency.pyz task-brief access`，把任务书交给执行者。只允许修改其中的 `task.paths`。
2. 实现者停止写入后，检查实际差异和测试证据。执行 `python3 .agency/agency.pyz graph`，取得**改动后的**完整 `candidate`。
3. 使用真实执行者标识和证据登记。每次登记都会更新候选标识，下一项需要重新获取。

```sh
python3 .agency/agency.pyz task-record access --by "实际执行者标识" \
  --at "改动后的完整候选标识" --note "实际改动、检查依据和未验证项"
```

按相同步骤完成 `billing`，再领取 `tests`。下游任务书会带上直接上游的交付摘要。最后一项完成后自动汇总为 `build`，随后进入独立评审。

## 整图执行

在已有提交的 Git 项目中，可用[独立工作树](worktrees.md)并发实现。以下示例会启动真实工具。先确认使用权限、可发送的数据与[执行器限制](runtimes.md)。

```sh
python3 .agency/agency.pyz run all --runtime codex --assign billing=claude \
  --review-runtime dsh --jobs 2 --timeout 600 --allow-write
```

此处 Codex 承担默认实现任务，Claude Code 负责 `billing`，DeepSeek Harness 负责只读评审。可重复使用 `--assign 任务ID=执行器`。每批从相同工作区状态开始，经检查后集成，下一批看到已集成的改动。`--jobs` 取 1–4，默认 2，`--timeout` 以秒为单位，按每次任务计算。

- `run build` 只派发就绪或过期的实现任务。`run all` 在需要时执行实现，接着派发待完成的评审。两者均需 `--allow-write`。
- `run reviews --runtime codex` 单独执行待办评审，省略阶段也默认评审。独立评审的任务书隐藏其他评审者的结论，保留自己的返工意见。评审必须给出依据，末行单独写 `VERDICT: PASS` 或 `VERDICT: CHANGES`。
- `run all` 和 `run reviews` 可加 `--run-checks` 顺序执行已审阅的 `.agency/config.json` 中的 `checks`。必须预先配置命令，分析报告中的建议不会自动执行。加 `--finish` 仅在验收已满足时归档。若要在归档前评分或记录经验，请保留手动 `finish`。

### 使用宿主的原生子代理

`native` 通过本地队列等待宿主派工。宿主需要有原生子代理能力，并能在协调进程等待时继续操作。一个终端保持运行以下命令。

```sh
python3 .agency/agency.pyz run all --runtime native --allow-write --jobs 2
```

宿主在项目根目录通过另一终端或[可写 MCP](mcp.md)处理队列。下面的 `WORKER_ID` 代表 `workers` 返回的临时 ID，区别于任务图中的 `access` 等稳定 ID。

```sh
python3 .agency/agency.pyz workers
python3 .agency/agency.pyz worker-brief WORKER_ID
python3 .agency/agency.pyz worker-return WORKER_ID --note "实际执行者返回的证据"
```

将任务书和 `workers` 给出的 `cwd`、`writable` 交给对应子代理。图中实现者只在分配的临时目录工作，评审者只读检查集成结果。执行结束后由宿主回传真实答复，多行内容可用 `--note -` 从标准输入读取。评审答复须保留末行结论。任务执行失败时加 `--fail`，指出失败原因。重复查看队列，直到协调进程结束，不必再用 `task-record` 登记。超时后先确认原生代理已停止，再重派。

## 复核、返工与归档

`status` 显示待评审角色。手动评审时，运行 `brief 角色ID` 取得任务书，在评审开始时记下完整候选标识。评审者应独立于实际实现者。登记时使用**评审开始时**的标识，期间代码变化会导致登记被拒绝。示例占位文字需替换为实际证据。

```sh
python3 .agency/agency.pyz record engineering-code-reviewer --by "独立评审者标识" \
  --at "评审开始时的完整候选标识" --note "核对的文件、结果与风险"
```

| 情况 | 处理方式 |
| --- | --- |
| 评审发现问题 | 登记时加 `--changes`。用 `handoff` 查证据，执行 `reopen billing` 重开有问题的任务及其下游。示例中 `access` 保留，`tests` 需重做。 |
| 任务文件或项目策略变化 | 查看 `graph` 中的 `stale` 与 `blocked`。重新执行并登记过期任务后，下游旧结果失效。 |
| 整批执行失败 | 查看 `status` 的 `last_error` 和工作区实际差异。先处理[未完成的集成](worktrees.md#失败与恢复)，再重试待办任务。 |
| 分工已不合适 | 用 `plan --replace` 重新规划或导入。会清空本图任务结果，使旧验收失效，保留已有代码。 |
| 全部任务仍为 `done`，但评审团队变化使 `build` 过期 | 核对集成版本和新增要求后，用 `record build --by ... --note ...` 重新登记。需要改代码时先 `reopen`。 |

重记 `build` 后，需要重做独立评审和本轮检查。直接调用 Python unittest 时，如果未发现测试、结果摘要缺失或全被跳过，检查不会通过。其他命令以退出码为准。归档前请确认测试覆盖验收条件。

```sh
python3 .agency/agency.pyz verify --name unit -- python3 -B -m unittest discover -v
python3 .agency/agency.pyz status
python3 .agency/agency.pyz handoff
python3 .agency/agency.pyz finish
```

当前候选的任务、实现、独立评审、配置的全部检查及本轮执行过的其他检查均须通过。未配置检查时也至少要运行一项。`finish` 只在本地归档。若要放弃当前迭代，使用 `abandon "原因"`，代码会保留。

## 评审人员和历史经验

在当前迭代关闭**之前**执行以下操作。评分与复盘是可选项。

```sh
python3 .agency/agency.pyz invite testing-api-tester
python3 .agency/agency.pyz retire testing-api-tester --reason "本轮只改内部计算，未调整接口"
python3 .agency/agency.pyz rate engineering-identity-access-engineer 5 --reason "找出了跨租户授权反例"
python3 .agency/agency.pyz learn "计费回归时，加入同一用户在两租户拥有不同角色的样例。"
```

- 启动时可用 `--role` 加入额外评审者，之后可 `invite` 或 `retire`。常规评审者及命中风险规则的角色必须保留。调整评审名单后重新查看 `status`。角色进退只影响评审，变更实现者分工需要重新规划。
- `rate` 只接受有交付记录的角色和 1–5 分；同一角色再次评分会覆盖本轮评分。`learn` 每条保存前 800 个字符。经验可能出现在后续任务书中，请勿写入敏感信息。
- 新迭代启动时，从本机已完成的历史中按风险、顶层目录、文件扩展名召回经验。每个相同风险或目录计 3，扩展名计 1。最多带入 3 条经验，列出最多 5 位曾参与评审且加权平均至少 4 分的角色。排序时加入两个 3 分的中性权重，避免单次评分主导。最多自动增选一位尚未安排的评审者。
- 本轮历史推荐在启动时固定。运行中仍会根据实际变化的文件增补规则要求的评审。`insights` 查看统计和复盘，`history` 查看归档结果。放弃的迭代只计入放弃数量，不参与推荐。记录保存在本地，未训练或更新模型。

工具只能核对工作区、候选标识及已登记的执行者名称。是否真正独立评审、测试是否充分，仍需结合实际任务记录和项目 CI 判断。
