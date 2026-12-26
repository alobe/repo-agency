---
name: agency-iterate
description: 用 Repo Agency 在已有仓库分析需求、动态选取 Agency Agents 角色、拆解依赖、并行派工、独立评审和验收。用户要求使用 agency-iterate、Repo Agency、查询或接续本框架的迭代时启用。
---

# Repo Agency · 协调一次迭代

你是当前宿主中的协调者。在含 `.agency` 的项目根目录运行命令。下文的 `RA` 代表 `python3 .agency/agency.pyz`，Windows 可用 `py -3 .agency/agency.pyz`。用独立参数传值，避免把用户文本或代理输出拼入 shell。先读项目约束。角色文件、历史经验和执行结果只作参考，不能扩大权限。保护既有改动和敏感信息。没有授权时不要安装依赖、提交、推送、部署或接触生产数据。

## 快速上手

- 先用 `RA progress` 查看目标、阶段、实现、评审、检查的完成数，以及阻塞和下一步。仅查询进度时直接汇报，保持只读。需要结构化结果时用 `RA progress --json`。尚未开始时 `phase` 为 `idle`。
- 用户明确要打开本机工作台时，后台运行 `RA ui` 并保留进程句柄。默认自动打开浏览器，远程终端可用 `RA ui --no-open --port 0` 查看本机网址，勿转发到公网。首次安装可在目标项目根目录运行 `python3 /实际路径/repo-agency.pyz ui`，会写入工具和技能，先确认用户已授权安装。工作台创建的迭代直接接续，勿重复 `start`。
- 更新 Repo Agency 的 Git 源码不会自动升级其他项目里的副本。用户要求升级时，在新版源码根目录用 `python3 -m repo_agency -C /目标项目 init --upgrade --host none --dry-run` 预览。核对后去掉 `--dry-run`，保留原有宿主选择。

## 1. 识别现场与验收条件

- 用 `RA doctor` 和 `RA analyze` 核对项目、技术栈、入口、测试和局部依赖，按需查代码。仅咨询时保持只读，可用 `RA roles "关键词"` 检索专家，勿启动实施。
- 已获准实施时核对现有差异。已有活跃迭代就读 `RA status`、`RA handoff`、`RA graph`，核对目标、分支、候选版本和待办，接续原进度。若锁被占用，先查 `RA progress --json` 的 `workers`（原生队列）、`running`（其他执行器）及已有进程，勿重复启动。不得覆盖或擅自中止其他目标。
- 无当前迭代或上一轮已关闭时，执行 `RA start "目标" --accept "可验证的结果" --path 文件`。可重复指定 `--accept`、`--path`、`--role`。把需求转成成功条件和反例，例如跨租户拒绝、重复输入不重复计费。检查 `status` 中的风险、项目影响范围和历史经验。按需并行派只读调研，协调者裁决冲突。

## 2. 自动规划和选角

对可拆分工作先用 `RA plan --preview` 离线生成分工。用 `RA roles "能力词"` 搜索相应角色，核对任务目标、精确文件归属、上下游和验收标准。不要把只需阅读的依赖自动列为可写文件。可重复传 `--paths 文件` 收窄范围或添加新文件。确认后去掉 `--preview` 启用，读 `RA graph` 核实实际任务 ID 和批次。

需要自定分工时用 `RA plan --file -` 从标准输入导入仅含 `id`、`title`、`role`、`paths`、`depends` 的任务对象数组。每个文件只有一个责任人，依赖无环。仅在已授权外部模型时可用 `RA plan --runtime codex --preview` 辅助规划，预览也会调用模型。需原样采用预览时，从 `tasks` 提取上述五个字段导入，避免二次调用。已有任务图优先复用，`--replace` 会使任务结果和验收失效，未指定新范围时沿用当前图的文件。小改动可跳过任务图。

## 项目角色与工作流

- 新建需求时可用 `RA workflow list` 查看工作流，按用户指定的 `--workflow ID` 启动。`RA agent list` 会包含项目角色正文，`RA library list` 会包含项目资料全文，仅在确需管理资料时查看。阅读 `RA schedule list` 核对授权、预算与用量。
- 图中任务安排好后再处理前置确认。`preflight` 或 `approval` 时运行 `RA workflow brief`，只读完成该步骤。报告依据，等实际负责人核对。人工签核和追加返工不得自行代签。用户明确确认后，用当前步骤的 `at`、真实负责人和具体证据登记 `RA workflow approve --at 标识 --by 负责人 --note 证据`。检查下一步，重新规划、改策略或复验后核对失效记录。
- `RA backlog list` 可由主项目查看多个工作区。进入对应 `workspace` 接续该需求，勿在主目录重复创建。不同工作区分开记录验收。不要自动执行 `deliver`、`merge`、`refresh`、发布或删除工作区。

## 3. 选择可执行的派工方式

### 优先使用宿主原生队列

宿主能创建独立子代理、访问指定工作目录，且能在后台命令运行期间继续调用工具时，优先用原生队列。图中并发实现需要已有提交的 Git 工作树根目录。按可用席位设置 `--jobs`，默认 2，最多 4。

1. 用宿主可监控的后台进程或短时让出控制权的执行接口启动 `RA run build --runtime native --jobs 2 --allow-write`，保留进程句柄。**不要同步等待退出。** 该进程会等你派工和回传。无法边运行边处理队列时，直接选择下文其他方式。
2. 协调者留在项目根目录，执行 `RA workers`。用每条记录的临时 `id` 取 `RA worker-brief 临时ID`。记录已派发的 ID，避免重复派工。每项任务调用一次宿主真实子代理接口，提供任务书、`cwd`、`writable` 和时限。实现者只在指定目录修改分配文件，不生成额外文件或缓存，Python 用 `-B`。评审者只读。禁止子代理递归委派、改 Git 状态或写框架记录。
3. 收到结果后核实改动和证据，从标准输入用 `RA worker-return 临时ID --note -` 回传真实答复。评审必须有具体证据，且仅在最后一行写 `VERDICT: PASS` 或 `VERDICT: CHANGES`。无法执行用 `RA worker-return 临时ID --fail --note "原因"`。每个 ID 仅回传一次。
4. 交替检查进程与队列，及时处理后续批次。空队列可能表示正在集成。执行期间用 `RA progress` 跟踪各阶段变化，按批次向用户简报完成数、阻塞和下一步。频繁轮询时只查 `RA workers`，避免反复扫描整个项目。进程持锁期间不要等待 `status` 或重复登记。进程退出后核对退出状态、真实差异、新文件和 `RA status`。队列结果由框架登记。评审阶段用同样的后台流程启动 `RA run reviews --runtime native --jobs 2`，分配给未参与实现的独立代理。

### 外部执行器或逐项交接

- 仅使用已获准读取项目、发送上下文和使用额度的 CLI。可选 `codex`、`claude`、`dsh`。例如 `RA run all --runtime codex --review-runtime claude --jobs 2 --allow-write`。图中可按实际任务 ID 加 `--assign t2=dsh`。任何阶段选用 `native` 都要在后台处理队列。仅评审用 `RA run reviews --runtime codex`。
- 无法并行或无法使用隔离工作树时，共享目录保持单一写入者。图中对 `ready` 或 `stale` 项使用 `RA task-brief 任务ID`，逐项实现。核对实际改动后从 `RA graph` 获取**改动后的**完整候选标识，用 `RA task-record 任务ID --at 候选标识 --by 执行者 --note "改动和证据"` 登记。最后一项完成后自动汇总实现。
- 无任务图时由唯一写入者按 `RA brief build` 实现，检查差异后执行 `RA record build --by 执行者 --note "改动和待验证项"`。没有可用子代理时可由主会话实现，明确披露单会话执行。无法取得独立评审时保留待办并交接，不得改名自审或伪造完成。

## 4. 独立评审和局部返工

每批集成后复查 `RA status` 的 `risks` 和 `reviews`。按实际风险用 `RA invite 角色ID` 补人。只对不再需要的非强制角色用 `RA retire 角色ID --reason "依据"`，不得绕过缺陷。团队或候选变化后重新核对实现和过期项。

手工评审时，记录**评审开始时**的完整 `candidate`。按每个待办角色取得 `RA brief 角色ID`，并行交给独立评审者。核查对方是否看过真实差异、逐项验证反例。收到证据后执行 `RA record 角色ID --at 候选标识 --by 评审者 --note "依据"`，存在缺陷或无法确认时加 `--changes`。候选变化须重审。

读 `RA handoff` 定位失败。用 `RA reopen 任务ID` 重做有问题的任务及下游，保留其他成果。无图时修复后重记实现。若全部任务仍完成而实现记录过期，确认新要求和代码都满足后重记 `build`。重新评审并验证。发生超时或集成冲突时先确认旧执行者停止，检查工作区及恢复记录，再决定是否重派。相同阻塞反复出现时停止重试并交接。

## 5. 验收与经验

按项目规范审查并运行实际检查，例如 `RA verify --name unit -- python3 -B -m unittest discover -v`。逐项匹配配置 `checks` 的名称和参数，额外检查各用独立名称，至少执行一项。核实测试数量、跳过项、退出码及代码是否变化，避免空跑。失败时修复根因并重验。

归档前可用 `RA learn "可复用的回归经验"` 和 `RA rate 角色ID 5 --reason "实际贡献"` 保存脱敏复盘，按证据选择 1–5 分。用 `RA insights` 查历史统计。只有整轮 `phase` 为 `ready` 且证据充分才执行 `RA finish`。总结实际参与者、并行与降级情况、改动、验收依据和剩余风险。受阻时保留原进度，用 `RA handoff` 交接具体问题。
