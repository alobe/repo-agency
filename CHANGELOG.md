# Changelog

## [1.0.0] — First public release

- Analyze an existing project locally and plan scoped tasks from file dependencies, a JSON plan or an explicitly selected CLI.
- Route 284 bundled Agency Agents roles using project rules, risk signals, reviewed lessons and role ratings.
- Run independent tasks in isolated Git worktrees. Check file ownership and integrate each batch before starting dependent tasks.
- Use native subagent delegation, Codex, Claude Code and DeepSeek Harness in one project. Expose 13 read-only and 7 optional coordination tools over MCP.
- Associate reviews and checks with a candidate. Reopen a task and its dependents without discarding independent results.
- Export an offline workbench or run a local management view on loopback.

### Upgrading from 0.1.0

Run `python3 repo-agency.pyz init /path/to/project --upgrade` with the new archive. Project configuration, custom roles and history are preserved. Existing rules are not overwritten. Recheck active work because the updated policy version invalidates previous acceptance.

[1.0.0]: https://github.com/alobe/repo-agency/releases/tag/v1.0.0
