# 用本机 CLI 执行一轮任务

在装好 Repo Agency 的项目根目录运行 `python .agency/agency.pyz doctor`。`cli_found` 仅表示在 PATH 的绝对目录中找到可执行文件。检查二进制来源、版本、登录状态和费用后，再用 `run` 启动模型。尤其要确认 `dsh` 指向 DeepSeek Harness，系统里可能装有同名的其他程序。

## 两种执行方式

原生子代理可以直接接收 `brief` 生成的任务书，用 `record` 登记结果。这个方式适用于已打开的交互会话。

跨工具协作时，`run` 为每项任务新开一个 CLI 进程。各进程在相同项目目录内工作，通过任务书、代码和登记的报告交接。它们没有共享的对话上下文。已用 `start` 建立迭代后，下面的示例让 Claude Code 修改代码，随后让 Codex 并行评审。命令会向模型服务发送数据，可能产生费用。

```sh
python .agency/agency.pyz run all --runtime claude --allow-write --review-runtime codex --jobs 2
python .agency/agency.pyz status
```

只需 DeepSeek Harness 复核当前实现时，使用 `python .agency/agency.pyz run reviews --runtime dsh`。先查看 `status`，已完成的评审无需重复运行。各角色与 CLI 独立选择，任何一个适配器都能接收选定角色的任务书。

## 权限和结果

| 执行器 | 只读评审与实现 | 判定 CLI 本次运行成功的条件 |
| --- | --- | --- |
| [Codex](https://developers.openai.com/codex/noninteractive/) | `codex exec --json --ephemeral` 使用 `read-only` 或 `workspace-write`。保留 Git 仓库检查，使用 `approval_policy=never`，关闭额外可写根目录、工作区沙箱联网和原生子代理。 | 收到完整的 [JSONL 事件](https://github.com/openai/codex/blob/main/codex-rs/exec/src/exec_events.rs)，最后为 `turn.completed`。只取最后一条完成的 `agent_message`，排除进度消息。 |
| [Claude Code](https://code.claude.com/docs/en/headless) | `claude -p --output-format json` 只开 Read、Grep 和 Glob。实现时增加 Edit 和 Write，并使用 `Edit(./**)` 规则。使用 `dontAsk`，禁用斜杠命令和 MCP 工具，不提供 Bash。 | 收到成功的 `result`，无错误、工具拒绝或异常停止。只取 `result` 字段。 |
| [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/bundle/headless/README.md) | [`dsh headless --json`](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/cli-help.md#dsh-headless) 使用 `--permission-mode read-only` 或 `workspace-write`，并用 `--approval-policy never` 拒绝需人工批准的请求。 | 首行 `session` 和末行 `final` 的会话标识相同，`final.reason.kind` 为 `completed`，没有失败的 `tool_result`。只取 `final.text`。 |

此外，进程必须返回 0，最终回答必须是非空文本。适配器识别协议中的显式拒绝，无法从自由文本可靠判断模型是否拒绝、任务是否完成或测试是否真的通过。Claude Code 在此模式下不能自行执行测试。请用 `verify` 运行项目规定的检查，再核对 `status`。

## 运行边界

- 仅在可信项目中使用。各 CLI 继承本机环境，并可能加载配置、钩子或插件。先移除生产凭据和不必要的工具。工作目录与提示词无法隔离进程，文件权限、联网能力和模型服务的数据处理仍需独立控制。强隔离可使用只读挂载、容器或专用系统账户。
- Codex 需要 Git 项目。Claude Code 依赖当前版本支持的 [CLI 参数](https://code.claude.com/docs/en/cli-reference) 和 [权限规则](https://code.claude.com/docs/en/permissions)。DeepSeek Harness 的默认 headless 配置通常从环境、当前目录的 `.env` 或 `$DSH_HOME/.env` 取密钥，GUI 登录未必适用。它也可能在本地持久化会话。
- 任务通过标准输入发送。适配器以系统临时文件承接输入和输出，关闭时删除，丢弃标准错误。单次输出总量超过 32 MiB 时拒绝解析。错误信息不回显原始输入输出。成功报告可能包含敏感信息，分享或交给其他服务前先检查内容。
- `--timeout` 指每个工作进程的超时秒数，默认 600。超时时在 POSIX 系统上终止进程组，在 Windows 上尝试用 `taskkill /T /F` 终止进程树，随后回收直接子进程。脱离进程组的服务或远端任务可能继续运行。已写入的文件不会自动回滚，重试前检查工作区。

从工具源码根目录运行 `python -m unittest tests.test_runtimes -v` 可离线验证参数、标准输入、协议解析、错误脱敏和超时处理。测试启动替身进程，不调用真实模型。
