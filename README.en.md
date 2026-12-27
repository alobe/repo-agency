# Repo Agency

[![CI](https://github.com/alobe/repo-agency/actions/workflows/ci.yml/badge.svg)](https://github.com/alobe/repo-agency/actions/workflows/ci.yml)
[![MIT](https://img.shields.io/badge/license-MIT-6441cf)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab)](https://www.python.org/downloads/)

[简体中文](README.md) · **English** · [Website](https://repo-agency.wang-2014.chatgpt.site/) · [Releases](https://github.com/alobe/repo-agency/releases/latest) · [Examples](examples/README.md) · [Chat setup](docs/chat.md) · [Requirement files](docs/materials.md)

Take a feature from a customer request to a verified release in an existing repository. Product owners write acceptance criteria, developers use Codex, Claude Code or DeepSeek Harness, testers record what they observed, and customers reply in a browser. Code and internal records stay on the project computer.

[Write a brief](https://repo-agency.wang-2014.chatgpt.site/#intake) · [Portable downloads](docs/portable.md) · [Team guide](docs/hub.md) · [Delivery walkthrough](docs/delivery.md)

## Try a complete iteration

This checkout is the **3.1.0 candidate**. GitHub Releases lists published builds. From this checkout run `python3 -B -m repo_agency trial` or use **Try example** in a desktop kit built from this source. Git is required. The trial creates its own copy and uses deterministic local workers without model calls.

Resolve the conflicting brief and quote, approve the tasks, then review the files and run. Try June 21 and June 30. Check the measured amounts and archive the result. [Walkthrough](examples/subscription/README.md) · [How this project verifies changes](docs/iteration-harness.md)

## Work on one request together

Choose a project or a copy of the included `examples/subscription` folder. Select **Team** (团队协作), then invite each participant under 成员. The default address works on one computer. Use [HTTPS](docs/hub.md) for other devices. Internal members can see project materials. Clients receive only the selected delivery and preview. The team UI is in Chinese.

Use the [subscription example](examples/subscription) to compare two billing dates. Decide which rule applies, preview tasks, authorize an execution scope and compare the project's actual charges with the chosen rule. Designers can mark differences on screenshots. Clients can try the delivered version and request a change or confirm it. A new version requires fresh evidence.

![Review a design against a running version](docs/assets/design-3.0.png)

[Decision and evidence protocol](docs/requirements.md) · [Execution and recovery](docs/harness.md) · [Client confirmation](docs/customer-signoff.md) · [Delivery checks](docs/outcomes.md) · [Native agent run](docs/review-3.0.md)

## Start with what you have

| You have | Next step |
| --- | --- |
| Customer notes | Write a Markdown brief on the website. Review criteria and open questions. Original notes are excluded by default. |
| A project folder | Unzip the launcher and select the folder. Platform kits include Python and Tk. The workbench opens in your local browser. |
| An active request | Open 待我处理 or ask the installed agency-iterate skill to open the workbench and wait for a handoff. |
| An existing implementation | Choose 验收已有成果. Record the author and scope for independent review. |
| A customer delivery | Verify each item in 验收与反馈 and export a separate offline HTML form. Customers return feedback as JSON. |

## Development and review

Repo Agency selects specialists using the request, criteria, file dependencies and actual changes. Independent tasks run in disposable Git worktrees. Reviews and checks apply to the same candidate, including uncommitted changes. Switch hosts and resume in the same working directory.

**3.1.0** · Python 3.10+ standard library · 284 offline roles · 16 editable risk rules · Local workbench, CLI, project skill and MCP

By default, 17 roles can implement changes and 267 can only review. Acceptance criteria also trigger reviews. Run `python3 .agency/agency.pyz doctor --roles` to inspect effective permissions and missing bindings. After upgrading an existing project, preview the new rules with `sync-rules` and add `--apply` to append them.

[Role inventory](docs/role-inventory.md) · [Six community projects](docs/community-roles.md) · [Four-session billing exercise and migration notes](docs/review-2.4.md) (Chinese)

## Try a request without installing

Open the [request playground](https://repo-agency.wang-2014.chatgpt.site/#playground). Ask for a paginated API, a frontend and an end-to-end test. Preview the order of work, inspect independent review checks and copy the plan. Add up to 12 relative file paths to estimate ownership and parallel work.

The playground runs the default rules in your browser. It never uploads input, reads a repository or calls a model. Text alone suggests work areas. File paths enable grouping. Use the local workbench to check actual code dependencies, custom rules and project history.

## Start in chat

Open your project in Codex, Claude Code or DeepSeek Harness. [Copy the first-time setup message](https://repo-agency.wang-2014.chatgpt.site/#start) and send it to your coding assistant. It installs a personal skill for the current host. It needs Python 3.10+ and a host that allows background processes. In any other project, say

> Use agency-iterate to initialize this project and open the workbench. Bring the files in ~/specs/subscriptions into a draft for me to check.

Omit the folder to just open the workbench. An existing server is reused. An active iteration sends new drafts to the backlog. To install from a verified download, run `python3 -I -S /path/to/repo-agency.pyz skill install --host codex --launch`, using `claude` or `dsh` for other hosts. Use `workbench status` or `workbench stop` with the same executable to find the URL or stop the service.

Select or drop the [example folder](examples/requirements). Check the suggested title and criteria against the document, Excel formulas and static HTML text. The approved goal and criteria enter the brief. Only enable excerpt sharing if the selected agents may read that content. PDFs and design files are kept as local copies without OCR. [Formats and limits](docs/materials.md)

## Start from a terminal

Download [repo-agency.pyz](https://github.com/alobe/repo-agency/releases/latest/download/repo-agency.pyz). Run it from your **target project root**, replacing the paths below. On Windows, use `py -3` in place of `python3`.

```sh
cd /path/to/project
python3 /path/to/repo-agency.pyz ui
```

On first use, `ui` installs the project CLI, configuration and host skills. It starts a loopback server on `127.0.0.1` and opens your browser. Subsequent launches reuse the installation. To inspect the proposed files first, run `python3 /path/to/repo-agency.pyz init --dry-run`.

The workbench and detailed documentation are primarily in Simplified Chinese.

1. Choose **新建需求** (New request). Choose files, a folder or a local path, or describe the goal. Confirm acceptance criteria and optionally list writable files, one relative path per line. If omitted, Repo Agency suggests files from the project structure or falls back to one writer.
2. Select **预览分工** (Preview) and review file ownership, dependencies and reviewers. Choose **确认创建** (Create). Changes to code or policy invalidate the preview.
3. Choose **复制执行指令** (Copy instructions) and send the result to your coding agent in the same project. The workbench records the plan. Creating an iteration makes no model calls or application edits. The host dispatches workers and returns evidence.
4. Track development, review and verification separately. Open a task for details, reopen it for rework or archive the iteration once it passes. The workbench checks progress markers every three seconds. Refresh manually to rescan local edits.

You can also ask a host with project skills and subagent support directly.

> Use agency-iterate to fix seat billing. Count each active user once per tenant, even across projects. Deny queries by admins of another tenant. Delegate independent changes to native subagents, review the integrated result and run the project checks. Do not call external CLIs, commit or deploy.

## Add a specialist to your team

Try the [custom reviewer editor](https://repo-agency.wang-2014.chatgpt.site/#roles). Change the sample request to see when the role matches, then download the JSON. Switch the website to English before editing to get an English sample.

1. Open **Agent 中心 → 导入角色** (Agent Center → Import role) in the local workbench. Preview the downloaded file, review the instructions and save. New roles default to review-only. You can also import supported subsets of Agency, Claude Code, Codex and DeepSeek Harness files.
2. In **技能与知识** (Skills and knowledge), add shareable Markdown and bind it through the role editor. Selected text enters the role’s task brief. Outputs can quote that text.
3. Start a request that includes “refund”. Confirm the independent reviewer appears in the preview. Standard iterations keep the original process. The SaaS template adds requirements and architecture checkpoints plus final signoff.
4. Use **需求池** (Backlog) for multiple requests on separate branches. Each request reserves explicit files. Inspect the verified worktree before `backlog deliver` creates a local commit. `backlog merge` permits only fast-forward integration.

![Project role management and permanent reviewers](docs/assets/agents.png)

| Command after `python3 .agency/agency.pyz` | Purpose |
|---|---|
| `agent` | [Create roles, restore versions, choose among seven templates and share review teams](docs/agents.md) |
| `library` | [Bind local Markdown skills and project knowledge](docs/agents.md) |
| `workflow` | [Order steps, limit rework and record approvals](docs/workflows.md) |
| `schedule` | [Inspect routing preferences, sensitive tasks, budgets and call estimates](docs/scheduling.md) |
| `backlog` | [Import GitHub, Jira or Feishu requests and manage worktrees](docs/backlog.md) |

Each command lists local state by default. Use `--file` or `--data` to provide a JSON object for edits. The detailed guides and workbench are in Chinese. Cost and token limits are preflight estimates. Check provider invoices for actual charges.

## Track and resume

Use the installed CLI in your project. `progress` works while the coordinator holds the project lock. It shows the phase, completion counts, blockers, live workers and suggested next step. `idle` means no iteration has started.

```sh
python3 .agency/agency.pyz progress
python3 .agency/agency.pyz progress --json
python3 .agency/agency.pyz ui --no-open --port 0
```

The last command prints a local URL on a system-assigned port. Press Ctrl+C to stop the server. `dashboard` exports a self-contained snapshot under `.agency/local/`. Keep this directory private. It contains local history and evidence, which a regular Git clone does not transfer.

## Run an iteration from the CLI

Start here if you haven't already created an iteration. The following example assumes `access.py` and `billing.py` can change independently, with integration tests in `test_service.py`. Everything through `graph` runs offline.

```sh
python3 .agency/agency.pyz start "Check tenant access and deduplicate billable seats" \
  --path access.py --path billing.py --path test_service.py \
  --accept "Reject other tenants' admins" --accept "Count each active user once"
python3 .agency/agency.pyz plan --preview
python3 .agency/agency.pyz plan
python3 .agency/agency.pyz graph
```

- **Native agents** require the host to start `run all --runtime native --allow-write` in the background and handle `workers`, `worker-brief` and `worker-return` while the coordinator waits. Other hosts can use [MCP](docs/mcp.md).
- **One writer** can skip `plan` for a small change. Use `brief build` and `record build` for implementation, then `brief ROLE` and `record ROLE --at CANDIDATE` for each independent review. Capture the candidate when review starts. See [manual handoffs](docs/orchestration.md).
- **External CLIs** can split work across tools. The example below assumes task `t2` handles billing. Confirm IDs with `graph`, check `doctor` and authorize the installed tools before calling them. They can send project data and incur charges.

```sh
python3 .agency/agency.pyz run all --runtime codex --assign t2=claude \
  --review-runtime dsh --jobs 2 --allow-write
```

Inspect `status` and `handoff` after the command exits. Use `reopen t2` to repeat billing and downstream tests while retaining independent results. Run real checks for your project. For a Python unittest project, use the following commands and confirm the expected tests actually ran.

```sh
python3 .agency/agency.pyz verify --name unit -- python3 -B -m unittest discover -v
python3 .agency/agency.pyz progress
python3 .agency/agency.pyz finish
```

Configure required command arrays in `.agency/config.json` under `checks`. Add `--run-checks --finish` to `run all` or `run reviews` to execute reviewed checks and archive a passing candidate. With no configured checks, run at least one `verify` manually. `finish` archives locally without committing, pushing or deploying.

## Install and upgrade

By default, Codex and DSH share `.agents/skills/agency-iterate` and Claude Code uses `.claude/skills/agency-iterate`. Use `init --host codex`, `claude` or `dsh` for a single host, or `init --host none` for the core CLI alone. A DSH-only installation uses `.dsh/skills/agency-iterate`.

Stop active dispatch before upgrading. Run the **new archive** from its download directory. On an existing installation, `--host none` preserves the selected hosts without adding others.

```sh
python3 repo-agency.pyz init /path/to/project --upgrade --host none --dry-run
python3 repo-agency.pyz init /path/to/project --upgrade --host none
cd /path/to/project
python3 .agency/agency.pyz --version
python3 .agency/agency.pyz doctor
```

Updating a Git checkout leaves installed project copies unchanged. From the updated source root, run `python3 -m repo_agency -C /path/to/project init --upgrade --host none --dry-run`, review and repeat without `--dry-run`. Upgrades preserve configuration, roles, context and history, and stop on edited managed files. Restart the host and recheck active work because the version change invalidates prior acceptance.

Preview removal with `python3 .agency/agency.pyz uninstall --dry-run`. Omit `--dry-run` to remove unmodified managed files and retain local settings and history.

## Try it offline

```sh
git clone https://github.com/alobe/repo-agency.git
cd repo-agency
python3 tools/build.py
python3 examples/parallel.py
python3 examples/studio.py dist/repo-agency.pyz
```

The demo uses scripted workers, a temporary Git project, real file integration and regression tests. No model account is required. The build creates `dist/repo-agency.pyz`. See the [native subagent example](examples/seat_service/README.md) for a separate run.

## Boundaries and resources

Parallel writers require a Git working tree root with a commit, no submodules, no unresolved conflicts and no symlinks in the snapshot. Worktrees isolate file copies. Processes can still access credentials and the network. Use trusted projects and executors, and keep independent CI and human approvals.

[Runtime adapters](docs/runtimes.md) · [Worktrees and recovery](docs/worktrees.md) · [Roles](docs/roles.md) · [Project analysis](docs/insight.md) · [Website source](website/) · [Changelog](CHANGELOG.md)

[Contributing](CONTRIBUTING.md) · [Report an issue](https://github.com/alobe/repo-agency/issues/new/choose) · [Security policy](SECURITY.md) · [Code of conduct](CODE_OF_CONDUCT.md)

Repo Agency is independently developed under the [MIT license](LICENSE). Bundled roles come from [Agency Agents](https://github.com/msitarzewski/agency-agents) under its [original MIT license](repo_agency/data/LICENSE-agency-agents.txt). See [third-party notices](THIRD_PARTY_NOTICES.md).
