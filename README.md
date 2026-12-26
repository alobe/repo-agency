# Repo Agency

[![CI](https://github.com/alobe/repo-agency/actions/workflows/ci.yml/badge.svg)](https://github.com/alobe/repo-agency/actions/workflows/ci.yml)
[![MIT](https://img.shields.io/badge/license-MIT-087f69)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab)](https://www.python.org/downloads/)

**简体中文** · [English](README.en.md) · [下载发行版](https://github.com/alobe/repo-agency/releases/latest) · [使用示例](examples/README.md) · [参与贡献](CONTRIBUTING.md)

直接在现有 SaaS 项目里组织一次多人研发迭代。协调者从需求、依赖和实际改动中选角色，分配可写文件，为能并行的实现者准备独立工作树。评审和检查都绑定到同一份候选代码。切换 Codex、Claude Code 或 DeepSeek Harness 时，项目内的交接记录保留进度。

**1.0.0** · Python 3.10+ 标准库 · 284 个离线角色 · 12 类可编辑风险规则 · CLI、项目 Skill、MCP 和中文工作台

| 任务 | 操作 |
| --- | --- |
| 把需求交给当前宿主 | 安装后调用 `agency-iterate`，让宿主使用原生子代理 |
| 指定不同工具分别实现和评审 | 用 `plan` 建图，`run all` 配合 `--assign` 与 `--review-runtime` |
| 查看正在执行的任务或复盘 | 用 `dashboard --serve` 在本机管理，或用 `dashboard` 导出单文件快照 |
| 接入其他主代理 | 通过 [MCP](docs/mcp.md) 读取状态和任务书，按权限回传结果 |

查看[24 款外部工具与组合的对照研究](docs/comparison.md)和[原生子代理样例](examples/seat_service/README.md)。

![工作台展示权限和计费任务并行实现，再经集成测试、三项评审与验收](docs/assets/dashboard.png)

## 从源码运行离线示例

只需 Python 3.10+ 和 Git，无需配置模型账号。以下命令创建临时 Git 项目，由脚本模拟代理，实际执行文件集成和测试。

```sh
git clone https://github.com/alobe/repo-agency.git
cd repo-agency
python3 tools/build.py
python3 examples/parallel.py
```

## 安装到已有项目

从 [GitHub Releases](https://github.com/alobe/repo-agency/releases/latest) 下载 `repo-agency.pyz`，或使用上一步构建的 `dist/repo-agency.pyz`。在程序所在目录运行以下命令，将示例路径换成目标项目根目录。`--dry-run` 只显示预计写入的文件。

```sh
python3 repo-agency.pyz init /path/to/project --dry-run
python3 repo-agency.pyz init /path/to/project
cd /path/to/project
python3 .agency/agency.pyz doctor
```

Windows 可把 `python3` 换成 `py -3`。Git 工作区需可调用 Git。无需安装全局包，也不会改写现有的 AGENTS.md、CLAUDE.md、项目依赖或根目录的 .gitignore。遇到同名第三方配置会停止。无网络也可安装、检索、生成任务书和记录本地验证。

在目标目录新开一个能发现项目技能的 Codex、Claude Code 或 DeepSeek Harness 会话，发送这段话即可开始。需要该宿主允许调用工具和子代理。

> 使用 agency-iterate 修复多租户席位查询。同一用户跨项目只计一次，禁止跨租户查询。读取当前项目，按文件依赖拆任务并动态选人。用宿主原生子代理在独立工作树里并行实现，集成后独立评审，跑项目检查并归档。不要调用外部 CLI、提交或部署。

将其中的业务目标换成自己的需求。若当前工具没有自动发现技能，可以直接让它阅读项目内的 `.agents/skills/agency-iterate/SKILL.md` 或相应宿主的路径。其他工具只要能读取任务书和返回工作结果，也能用下面的手动流程。

### 安装范围

| 参数 | 实际写入的技能目录 |
| --- | --- |
| 默认 `--host all` | `.agents/skills/agency-iterate` 供 Codex、DSH 共用，另写入 `.claude/skills/agency-iterate` |
| `--host codex` | `.agents/skills/agency-iterate` |
| `--host claude` | `.claude/skills/agency-iterate` |
| `--host dsh` | `.dsh/skills/agency-iterate` |
| `--host none` | 仅安装项目核心，无宿主技能 |

重复安装会保留原有宿主；升级使用新版发布包执行 `init /path/to/project --upgrade`。发生冲突时先核对本地修改。执行 `python3 .agency/agency.pyz uninstall --dry-run` 预览，移除末尾的 `--dry-run` 才实际卸载。仅清理校验值相符的程序与技能，保留手改文件、项目配置、角色、安装记录和本地历史。

## 一次多角色迭代

下例假定已有提交的 Git 项目含 `access.py`、`billing.py` 和 `test_service.py`。在项目根目录执行。仅运行到 `graph` 时，工具不调用模型、不改业务文件。

```sh
python3 .agency/agency.pyz analyze
python3 .agency/agency.pyz start "按租户校验管理员权限，按有效成员去重计费" \
  --path access.py --path billing.py --path test_service.py \
  --accept "外租户管理员无权查询" --accept "同一用户跨项目只计一次"
python3 .agency/agency.pyz plan
python3 .agency/agency.pyz graph
```

默认分工下，权限和计费可同时实现。集成后的代码交给测试任务，最后由独立人员审查代码、鉴权和计费。每个文件只分配给一位实现者。若现有导入关系不同，任务顺序随之变化。可加 `plan --preview` 先看草案，或通过 `plan --file -` 导入明确分工。

以下命令会实际启动已安装且获授权的三个 CLI，可能产生费用。示例假设计费的任务 ID 为 `t2`，且已在配置中写入并审阅项目的 `checks`。Codex 承接默认实现任务，Claude Code 接手计费，DSH 负责只读评审。满足要求才会自动归档。

```sh
python3 .agency/agency.pyz run all --runtime codex --assign t2=claude \
  --review-runtime dsh --allow-write --jobs 2 --run-checks --finish
```

- 没有预配置检查时，去掉 `--run-checks --finish`，集成后单独执行实际的 `verify` 和 `finish`。要在本轮评分、写经验，留到手工 `finish` 前完成。
- 用当前宿主派原生子代理时，由宿主在后台启动 `run all --runtime native --allow-write`，通过 `workers`、`worker-brief`、`worker-return` 或 MCP 处理任务。协调进程会等待回传，单独在前台运行它无法自行启动宿主子代理。
- 返工时用 `reopen t2` 重开计费及依赖它的测试。其余已完成任务继续有效，新候选需要重新评审和验证。所有动作留在本地，工具不自动提交或推送。
- 待命令结束后，用 `handoff` 查看证据。跨轮通过 `learn` 记录可复用的经验，通过 `rate` 评价已有交付记录的角色。只从已完成的匹配迭代召回最多三条经验和一位额外评审者。`insights` 展示历史统计。

完整说明见[任务编排](docs/orchestration.md)、[项目分析](docs/insight.md)、[工作树集成与故障恢复](docs/worktrees.md)和[宿主差异](docs/runtimes.md)。

## 工作台

```sh
# 生成 .agency/local/dashboard.html，可离线打开
python3 .agency/agency.pyz dashboard

# 仅在 127.0.0.1 启动，终端显示访问地址，Ctrl+C 关闭
python3 .agency/agency.pyz dashboard --serve
```

工作台包含迭代总览、任务依赖、专家团队、评审与验收、项目分析、历史与复盘。点击节点查看文件、交付说明和对应候选版本。项目分析显示生成页面时的项目状态，已归档的验收保留原始记录。本机模式下刷新可读取最新进度，活跃迭代允许增减非强制评审、重开任务、评分和记录经验。重开只更新状态，派工仍由宿主或 CLI 触发。执行期间的写锁和过期版本检查会拒绝冲突修改。

离线快照内嵌需求、路径、角色简介、评审证据和本地历史等信息，无外部资源。分享前检查内容。本机模式仅用于可信的本地设备和账户，不向公网转发。

## 单写入者与手工交接

下面以新一轮无需任务图的小改动为例。所有示例在项目根目录运行。启动一次迭代后，可在同一份工作区中切换宿主。已启动的迭代不必重复 start。

```sh
python3 .agency/agency.pyz roles "多租户权限" --limit 3
python3 .agency/agency.pyz start "修复多租户席位计费" --path billing.py \
  --accept "同一用户在多个项目只计一次" --accept "其他租户的管理员不能查询"
python3 .agency/agency.pyz status
python3 .agency/agency.pyz brief build
```

1. 将 `brief build` 的输出交给一个实现者。目标目录同一时刻只给一个执行者写入。核对它的实际改动后，用 `record build` 登记。可用 `--note -` 从标准输入接收说明。
2. 再查 `status`，它会根据新增、修改和删除路径重新选人。例如出现数据库迁移脚本后，可能增加数据库可靠性评审。想手动补人可用 `invite testing-api-tester`，变更团队后要重新核对当前候选。
3. 对 `reviews` 中的每个角色运行 `brief <角色ID>`，交给独立评审者。仅在收到实际结果后登记。把下方示意值替换成实际执行者、证据和评审开始时的完整 `candidate`。评审不通过加 `--changes`，返工后重记 build 和评审。

```sh
python3 .agency/agency.pyz record build --by "实际实现者" --note "实际变更和未测事项"
python3 .agency/agency.pyz status
python3 .agency/agency.pyz brief engineering-code-reviewer
python3 .agency/agency.pyz record engineering-code-reviewer --by "独立评审者" \
  --at "评审开始时的candidate" --note "逐项核实的证据"
```

4. 用实际项目命令运行验证，示例适用于 Python 的 unittest 项目。对 Node 项目可以改为 `verify --name unit -- npm test`。核实测试被发现、没有异常跳过，且覆盖用户要求。每项检查要使用不同的名字。
5. 在 `status` 显示 `ready` 后调用 `finish`。这只会归档迭代，不会提交、合并或发布代码。

```sh
python3 .agency/agency.pyz verify --name unit -- python3 -B -m unittest -v
python3 .agency/agency.pyz status
python3 .agency/agency.pyz handoff
python3 .agency/agency.pyz finish
python3 .agency/agency.pyz history
```

`handoff` 输出 Markdown，分享前应检查内容。请把重定向得到的报告放在项目外，避免它改变代码快照。若要放弃当前迭代，执行 `abandon "原因"`，会保留代码和历史。

## 无任务图时用本机 CLI 自动派工

这条路径适合已配置并授权本机工具、明确允许它们读取代码和使用模型额度的用户。先执行 `start`，再选用以下示例之一。每次 CLI 调用会收到任务、项目上下文、相关报告和单份角色正文。操作前请先审阅[运行权限与限制](docs/runtimes.md)。

```sh
# 由 Codex 实现，Claude Code 只读评审，最多同时两位评审
python3 .agency/agency.pyz run all --runtime codex --review-runtime claude --allow-write --jobs 2

# 或者，在已有实现记录后让 DSH 执行仍待处理的评审
python3 .agency/agency.pyz run reviews --runtime dsh
```

`run all` 只派当前需要的实现和评审，末尾仍须执行本地 `verify` 和 `finish`。单独执行 `run build --runtime codex --allow-write` 会主动重派实现。失败时先检查 `handoff` 和实际修改，再决定重派。没有自动无限重试。各 CLI 需要分别安装、配置和登录。未启用任务图时，实现者直接修改本机工作区。

## 项目拥有的规则

- `.agency/config.json` 指定实现者、常规评审者、按中英文关键词或路径触发的评审规则，以及必检命令。内置规则覆盖身份权限、计费、隐私、安全、迁移、API、前端、国际化、性能、交付、测试和文档。角色和执行器可以分别选择。
- `.agency/context.md` 记录允许分享的架构、业务规则与先前回归经验。每个任务会带上此文件。不要存入凭据、生产数据或完整会话。
- `.agency/roles/<id>.md` 存放项目自定义角色。详见[选角、规则和上游版本](docs/roles.md)。
- `.agency/local/` 默认由 Git 忽略。这里存放本机任务、历史、锁及快照。一个工作区最多一轮活跃迭代。配置和技能可随项目分发，活跃任务不会随普通 Git clone 自动迁移。切换工具时使用原工作目录。

将必过检查写入 `config.json` 的 `checks` 字段。以下片段用于替换原来的空对象，其他配置保留。

```json
{
  "checks": {
    "unit": ["npm", "test"],
    "lint": ["npm", "run", "lint"]
  }
}
```

运行 `verify --name unit -- npm test` 和 `verify --name lint -- npm run lint`，或在 `run all`、`run reviews` 上明确指定 `--run-checks`。工具不会自行执行从源码清单推测的命令。未指定必检列表时，至少要有一项验证。每轮已经运行的检查都会保留，默认同名命令参数必须一致。若误写了命令，可以审查后显式用 `verify --name 名称 --replace-command -- 正确命令` 更正，仍须匹配配置。

## 验收边界

| 阶段 | 下一步 |
| --- | --- |
| `build` | 尚未登记当前实现、版本变化或存在返工意见。复查后完成实现 |
| `review` | 按角色收集当前候选的独立评审 |
| `verify` | 运行所需检查。命令失败、超时、执行期间代码变化都不会通过 |
| `ready` | 可以归档。finish 时会再次核对当前候选 |
| `finished` / `abandoned` | 本轮已归档，可开始下一轮 |

候选标识关联迭代、工作文件内容、权限、角色和项目策略。已有改动进入基线，扫描时保留曾经见过的风险路径。重新登记实现后，要重做评审和检查。快照可能开销较大，Git 子模块、外部数据库及环境变量需另行验证。详见[快照范围](docs/snapshot.md)。

框架在可信工作区协调任务。它无法鉴别人类身份，无法阻止有写权限的进程改动本地证据，也无法仅凭命令退出码判断测试覆盖是否充分。重要项目仍应保留独立 CI、分支保护和真实人工审批。规则匹配可解释，可能漏掉业务语义或命中否定语句。并行实现需要已有提交且无子模块、未解决冲突或快照符号链接的 Git 仓库。工作树提供文件副本，无法限制进程读取系统、网络或主目录中的其他数据。

## 离线演示与源码构建

```sh
python3 tools/build.py
python3 examples/demo.py
python3 examples/parallel.py
python3 -B -m unittest discover -v
```

[多租户计费演示](examples/README.md)包含模拟 Codex 与 Claude CLI 的单写流程，以及通过原生队列分发三项任务的并行流程。两者都实际改动临时项目并运行检查。源码可选用 `python3 -m pip install .` 安装为 `repo-agency` 命令。使用已下载的 wheel 时可运行 `python3 -m pip install --no-deps /path/to/repo_agency-1.0.0-py3-none-any.whl`。无需同时安装 wheel 和 pyz。

全部内置角色取自 [Agency Agents](https://github.com/msitarzewski/agency-agents/tree/da7d0e86cf249f9912e9352c0e882ad52b7d8b54)，保留上游 [MIT 许可](repo_agency/data/LICENSE-agency-agents.txt)。运行时不下载角色，不会把全部正文送入模型。

## 开源与社区

- [贡献指南](CONTRIBUTING.md) · [行为准则](CODE_OF_CONDUCT.md) · [安全政策](SECURITY.md) · [版本历史](CHANGELOG.md)
- [提交问题](https://github.com/alobe/repo-agency/issues/new/choose)时请使用脱敏的最小复现。涉及漏洞请按安全政策私下报告。
- Repo Agency 采用 [MIT 许可证](LICENSE)。上游角色库的署名、版本和许可见[第三方声明](THIRD_PARTY_NOTICES.md)。本项目由社区独立开发。
