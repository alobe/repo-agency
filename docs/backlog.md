# 需求池与多迭代并行

在主目录打开 `python3 .agency/agency.pyz ui`，进入「需求池」。普通目录也能录入、编辑、排序、导入和取消需求。准备好 Git 分支后，每条需求可拥有自己的分支、工作目录、迭代和验收记录。主目录监控多条需求，子目录内再用[任务图](orchestration.md)协调多个实现者。

![并行工作区、文件冲突与待办优先级](assets/backlog.png)

在「需求池」新建或编辑排队中的需求，可以直接添加[需求资料](materials.md)。正在进行一项迭代时，让聊天助手用 `workbench --source` 打开另一份需求，会先进入需求池草稿。分配工作树前会检查已保存的资料，工作树使用自己的本机副本。只有业务变更会进入交付分支。

## 先核对交付条件

在草稿中核对每个问题的来源，填写决定，或把未决问题留到启动前处理。冲突未解决时无法分配分支和工作树。金额要求、冲突选项与证据格式见[需求决议与实测](requirements.md)。

- 勾选「归档前逐条验收」要求测试人员逐条核对。再勾选「归档前需客户确认」会要求[客户签回](customer-signoff.md)。只选后者也会开启逐条验收。保存后，编辑需求不能撤掉这些要求。
- 从历史退回意见转入需求池时，保留需返工的条件和逐条验收要求，核对原话后再补充修改范围。启动后的工作树和刷新基线后的新工作树都保留验收要求与产品决议。新版本必须重新验收，旧版通过记录和客户签回不会移植。
- 命令行及标准 JSON 可用 `acceptance`、`require_customer` 两个布尔字段和 `decisions` 决议列表。未传开关的旧记录默认不要求客户签回。引入新字段的需求池需使用新版程序读写。

## 从两条需求开始

以下命令在已安装 Repo Agency 的项目根目录运行。示例分别修改两个模块，实际使用时替换成项目的相对文件路径。

```sh
python3 .agency/agency.pyz backlog add --data '{"request":"修复跨租户读取","paths":["access.py","test_access.py"],"criteria":["不同租户不得读取"],"priority":1,"workflow":"quality"}'
python3 .agency/agency.pyz backlog add --data '{"request":"修复重复计费","paths":["billing.py","test_billing.py"],"priority":2}'
python3 .agency/agency.pyz backlog list
```

从列表取得实际的 `req-…` 标识，替换下文的 `REQ_ID`。在每条需求上分别执行 `start`。这一步只建立工作区并开始迭代，不调用模型。

```sh
python3 .agency/agency.pyz backlog edit --id REQ_ID --data '{"priority":1}'
python3 .agency/agency.pyz backlog start --id REQ_ID
python3 .agency/agency.pyz backlog list
```

- `priority` 从 1 到 5，1 最高，默认 3。需求池最多保存 500 条。只有 `queued` 待办可编辑。
- 每条需求启动前要列出 1–48 个独占的文件，可包含新文件和 `app/[tenant]/page.tsx` 等字面路径。禁止目录、越界路径、嵌套仓库、工具管理目录和敏感文件路径。比较冲突时统一 Unicode NFC 和大小写，同一文件或互为父子的路径不能同时占用。
- `active` 与 `delivered` 都占用名额，默认共 2 条。可用 `python3 .agency/agency.pyz backlog limit --data '{"limit":3}'` 调为 1–8，不能低于现有占用数。单条迭代内的进程与调用预算按[调度设置](scheduling.md)分别计算。所有工作树都要预留磁盘空间。
- 列表中的 `status` 表示需求状态，`phase` 表示子迭代阶段，`conflicts` 和 `blockers` 说明占用和阻塞原因。已启动的条目提供 `workspace`、`branch`、`iteration` 和 `progress`。在各自的 `workspace` 目录运行 `python3 .agency/agency.pyz progress` 或 `python3 .agency/agency.pyz ui`，再把任务交给对应的编程工具。不要在子目录里重复执行 `start`。
- 子迭代默认采用 `quick`，也可指定 `quality`、`saas` 或项目自定义工作流。如需任务图先规划，再处理前置步骤、开发、独立评审、验证及签核。更换计划需要重新确认前置步骤。子迭代完成后在子目录执行 `finish`。让执行者保留改动，不自行暂存、提交、推送或切换分支。

## 交付、合入和恢复

下列操作只允许在主项目的 CLI 明确执行。先核对实际文件差异、未跟踪文件、子迭代交接记录和检查证据。

| 命令（接在 `python3 .agency/agency.pyz backlog` 后） | 结果与保护 |
| --- | --- |
| `deliver --id REQ_ID` | 需要子迭代已经 `finish`、验收证据与当前代码一致、变更非空且全部落在指定文件内。使用临时索引在需求分支创建一个本地提交，需已配置 Git 提交身份。已有单个直接基于原始版本的提交时也会复核。不会推送。 |
| `merge --id REQ_ID` | 再次核对交付提交、子工作区和验收记录。主项目需回到原目标分支、完成其他主目录迭代并清理本地改动。只允许快进合入，拒绝覆盖本地新增文件。成功后标为 `merged`。 |
| `refresh --id REQ_ID` | 两项并行需求中一项先合入后，另一条已交付需求的基线会过期。若主分支前进且未涉及该需求文件，创建新分支与工作树，移植已交付的变更并开启新一轮迭代。旧工作区保留在 `previous`。必须重新评审、验证、归档并交付。涉及同一文件时停止，需人工核对冲突。 |
| `cancel --id REQ_ID` | 取消待办或释放已有占用。活跃子迭代须先在子目录 `finish` 或 `abandon "原因"`。保留工作区、分支和所有本地编辑，不撤销已合入的代码。 |

- 启动和合入要求已有提交的完整 Git 工作树、非分离分支、干净的代码及暂存区。拒绝子模块、符号链接、未解决的合并、隐藏变更的索引标记及常见受跟踪凭据路径。若 Git 过滤器或换行转换使待交付内容与验收字节不同，交付会停止。请先核对仓库的属性、签名和审核要求。工具创建本地提交时使用 Git 底层命令，不运行项目钩子，不替代远端分支保护或团队的 PR 审核。
- 工作树位于 `.agency/local/workspaces/`，共享 Git 对象和引用，无法提供系统沙箱。仅在可信项目使用，创建、交付和合入期间暂停其他 Git 操作及文件编辑。启动会同步已安装程序、托管的宿主技能、配置、角色、项目技能与知识、工作流和调度设置。不会复制主目录的 `.agency/local` 历史、未跟踪草稿、个人凭据或任意额外配置。文件名过滤无法识别嵌在代码、说明或检查参数里的秘密，使用前请脱敏。项目设置变化会阻止旧验收直接交付。
- 需求池记录位于 `.agency/local/backlog.json`。创建工作区前先保留名额。若进程中断，请核对 `backlog list`、`git worktree list`、实际目录和分支。确认代理已停止并保存所有改动后，再决定是否取消需求、重开或手工清理。保留的工作树包含子项目私有记录，不要上传整个目录。

## 离线导入

在工作台选择来源后贴入原始 JSON。CLI 用 `--file` 读取包含 `source` 和 `items` 的 JSON 对象，`--file -` 接受标准输入。下例为文件内容。

```json
{
  "source": "json",
  "items": [
    {
      "id":"BILL-42", "request":"重复记录只计一次", "paths":["billing.py"], "priority":2,
      "criteria":["同一订单重复推送时仍只产生一条扣款记录"],
      "acceptance":true, "require_customer":true
    },
    {"id":"AUTH-9","request":"检查跨租户访问","workflow":"quality"}
  ]
}
```

```sh
python3 .agency/agency.pyz backlog import --file requests.json
```

| `source` | `items` 支持的格式 | 取用内容 |
| --- | --- | --- |
| `github` | GitHub Issues 数组 | `id` 或 `number` 与 `title`，跳过带 `pull_request` 的条目 |
| `jira` | 搜索结果的 `{"issues":[…]}` 或数组 | `key` 和 `fields.summary` |
| `feishu` | 多维表格 `{"data":{"items":[…]}}` 或数组 | `record_id` 或 `id`，字段取「需求」「标题」或 `title`，支持文本片段数组 |
| `json` | 对象数组 | `request` 或 `title`，可指定 `id`、`paths`、`criteria`、`priority`、`workflow`、`decisions`、`acceptance`、`require_customer` |

每批最多 100 条，解析后不超过 2 MB。按来源和外部 ID 去重，不覆盖已有需求。标准 JSON 省略 ID 时按允许字段的内容去重。跨仓库复用相同编号时请采用带仓库前缀的标准 JSON ID。外部标题只作为待办文本，不执行其中的指令。核对来源和修改范围后再启动。

## 可选的只读 API 导入

仅显式执行 `fetch` 会请求厂商 API。每次只读取第一页，最多 50 条，使用 HTTPS GET，禁用重定向和代理。不会修改、关闭或回写远端任务。工作台不提供联网按钮。请为单次 CLI 进程提供最小只读权限的环境变量，勿将令牌写入命令参数、配置或需求文件。

| 来源与固定 API 域名 | `fetch --data` 的 JSON | 环境变量 |
| --- | --- | --- |
| GitHub · `api.github.com` | `{"source":"github","repository":"owner/repo"}` | 公开仓库可匿名访问，私有仓库用 `REPO_AGENCY_GITHUB_TOKEN` |
| Jira Cloud · 租户的 `atlassian.net` 子域 | `{"source":"jira","project":"ABC"}` | `REPO_AGENCY_JIRA_SITE` 只填租户短名，另设 `REPO_AGENCY_JIRA_EMAIL` 与 `REPO_AGENCY_JIRA_TOKEN` |
| 飞书 · `open.feishu.cn` | `{"source":"feishu","app":"appID","table":"tblID"}` | `REPO_AGENCY_FEISHU_TOKEN`，使用有效的多维表格只读访问令牌 |

网络不可用、需要自托管服务或要处理后续页时，请先导出 JSON 分批导入。仓库测试模拟厂商响应，没有对真实租户做联网验收。
