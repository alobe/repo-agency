# Changelog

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

[1.1.0]: https://github.com/alobe/repo-agency/releases/tag/v1.1.0
[1.0.0]: https://github.com/alobe/repo-agency/releases/tag/v1.0.0
