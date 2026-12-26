# Repo Agency

[![CI](https://github.com/alobe/repo-agency/actions/workflows/ci.yml/badge.svg)](https://github.com/alobe/repo-agency/actions/workflows/ci.yml)
[![MIT](https://img.shields.io/badge/license-MIT-087f69)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab)](https://www.python.org/downloads/)

[简体中文](README.md) · **English** · [Releases](https://github.com/alobe/repo-agency/releases/latest) · [Contributing](CONTRIBUTING.md)

Coordinate coding agents inside an existing repository. Repo Agency plans tasks from file dependencies, assigns specialist roles and runs independent edits in disposable Git worktrees. Reviews and checks refer to the same candidate, including uncommitted changes. A new host can continue the iteration in the same working directory.

The CLI runs on the Python 3.10+ standard library. Git is required for parallel writers. The current dashboard, workflow instructions and detailed documentation are primarily in Simplified Chinese.

![A run with two parallel implementation tasks, one downstream test task, three reviews and a final check](docs/assets/dashboard.png)

## Run the offline demo

```sh
git clone https://github.com/alobe/repo-agency.git
cd repo-agency
python3 tools/build.py
python3 examples/parallel.py
```

The demo creates a temporary Git repository and uses scripted workers. It exercises real worktrees, file integration, regression tests and archiving without model accounts. The [seat service example](examples/seat_service/README.md) includes code from a separate run with native subagents.

## Install in an existing project

Download `repo-agency.pyz` from [Releases](https://github.com/alobe/repo-agency/releases/latest) or use the file built under `dist/`. From the directory containing the archive, replace the example path with your project root.

```sh
python3 repo-agency.pyz init /path/to/project --dry-run
python3 repo-agency.pyz init /path/to/project
cd /path/to/project
python3 .agency/agency.pyz doctor
```

The installer adds a project-local CLI, editable rules and the `agency-iterate` skill. It preserves existing project instructions. Use `--host none` for the CLI alone or `--host codex`, `--host claude` or `--host dsh` to target one host. For upgrades, run the new archive with `init /path/to/project --upgrade`.

In a host that supports project skills and subagents, open the project and give the coordinator a concrete task. For example,

> Use agency-iterate to fix seat billing. Count an active user once per tenant, even across projects. Deny queries by admins of another tenant. Delegate independent changes to native subagents, review the integrated result and run the project checks. Do not call external CLIs, commit or deploy.

## How a run works

1. **Plan.** `analyze` reads local project structure. `start` records the baseline and selects reviewers. `plan --preview` shows proposed file ownership and dependencies. Use `plan` to adopt the offline plan or `plan --file -` to supply JSON.
2. **Execute.** Native mode requires the host to dispatch subagents and return their reports while the coordinator waits. For external CLI mode, explicitly select installed and authorized tools. Codex, Claude Code and DeepSeek Harness can handle different tasks in one graph. This can send project data and incur charges.
3. **Integrate.** Each task owns a disjoint set of files. Every worker in a batch must succeed and stay within scope before integration. Downstream tasks see the integrated files. Use `reopen TASK_ID` to repeat one task and its dependents.
4. **Review and verify.** Review the actual diff and run checks with `verify`. `finish` archives a passing candidate locally. The tool does not commit, push or deploy application code.
5. **Inspect and resume.** Use `status`, `graph` and `handoff` from the same working directory. `dashboard` writes an offline HTML file under `.agency/local/`. `dashboard --serve` starts a loopback management view.

Use trusted code and trusted executors. Git worktrees isolate file copies, but processes can retain access to host credentials and the network. Keep history, prompts and dashboard exports private. The local MCP server exposes 13 read-only tools by default and 7 more coordination tools with `--writable`.

## Documentation and community

[Orchestration](docs/orchestration.md) · [Runtime adapters](docs/runtimes.md) · [Worktrees](docs/worktrees.md) · [MCP](docs/mcp.md) · [Roles](docs/roles.md) · [Changelog](CHANGELOG.md)

[Report an issue](https://github.com/alobe/repo-agency/issues/new/choose) · [Security policy](SECURITY.md) · [Code of conduct](CODE_OF_CONDUCT.md)

Repo Agency is independently developed under the [MIT license](LICENSE). The 284 bundled role definitions come from [Agency Agents](https://github.com/msitarzewski/agency-agents) under its [original MIT license](repo_agency/data/LICENSE-agency-agents.txt). See [third-party notices](THIRD_PARTY_NOTICES.md).
