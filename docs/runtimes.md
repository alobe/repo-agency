# 选择执行器

在已安装 Repo Agency 的项目根目录运行 `python3 .agency/agency.pyz doctor`。`cli_found` 仅检查 PATH 的绝对路径中是否有 `codex`、`claude` 和 `dsh`。确认 `dsh` 指向 DeepSeek Harness，并单独核对各工具的版本、账户和数据权限。真实模型调用可能发送项目数据并产生费用。初次体验可先运行[离线演示](../examples/README.md)。

模型偏好、备用执行器、可信适配器、敏感任务限制与预算见[调度指南](scheduling.md)。

## 选择执行方式

| 需求 | 使用方式 |
| --- | --- |
| 已有主代理会话，希望由宿主创建子代理 | `--runtime native` 将任务放入本地队列，等待宿主领取并回传结果 |
| 让工具直接启动新进程 | `--runtime codex`、`claude` 或 `dsh` 选择默认执行器。每项任务使用新会话，通过任务书和项目文件交接 |
| 分别指定实现者和评审者 | `--assign 任务ID=执行器` 覆盖图中指定的实现任务，可重复使用。`--review-runtime` 指定所有评审的执行器。两者都可选择 `native` |
| 已有人工或子代理成果 | 用 `brief` 和 `record` 交接实现或评审。图中实现任务用 `task-brief` 和 `task-record`，见[逐项执行](orchestration.md#逐项执行和登记) |

**写入位置由任务图决定。** 只运行 `start` 时，一名实现者直接修改主项目。用 `plan` 启用任务图后，自动执行需要有提交的 Git 仓库。每项实现任务使用[独立工作树](worktrees.md)，同批完成并检查写入范围后再集成。两种流程的评审者都只读检查主项目中的集成结果。

下面的示例假设已用 `graph` 确认任务 `t2`。默认用 Codex 实现，由 Claude Code 处理 `t2`，最后用 DeepSeek Harness 评审。

```sh
python3 .agency/agency.pyz run all --runtime codex --assign t2=claude \
  --review-runtime dsh --jobs 2 --allow-write
python3 .agency/agency.pyz status
```

`run` 默认仅派发待办评审。`run build` 和 `run all` 需要 `--allow-write`。`--jobs` 为每阶段并发上限，范围 1–4，默认 2。评审报告需提供证据，末行单独写 `VERDICT: PASS` 或 `VERDICT: CHANGES`，正文不能再出现结论标记。用 `verify` 执行实际检查，或在 `run all`、`run reviews` 中加 `--run-checks` 顺序执行已审阅的项目 `checks`。`--finish` 仅在符合[归档条件](orchestration.md#复核返工与归档)时生效。

## 原生子代理

```sh
python3 .agency/agency.pyz run all --runtime native --jobs 2 --allow-write
```

启动后保持协调进程运行。宿主需另开终端或使用[可写 MCP](mcp.md#用宿主的原生子代理执行)，通过 `workers` 查看队列，按临时 ID 调用 `worker-brief`。宿主负责创建子代理，指定任务的 `cwd` 和 `writable` 限制，使用 `worker-return` 回传证据。详见[原生派工流程](orchestration.md#使用宿主的原生子代理)。没有宿主处理队列时，任务会超时。

## CLI 适配器

| 执行器 | 权限与结果 |
| --- | --- |
| [Codex](https://developers.openai.com/codex/noninteractive/) | `codex exec --json --ephemeral` 保留 Git 检查，使用 `read-only` 或 `workspace-write`，关闭嵌套子代理和工作区沙箱联网。检查 `turn.completed`，提取最后一条已完成的回答。 |
| [Claude Code](https://code.claude.com/docs/en/headless) | `claude -p --output-format json` 使用 `dontAsk`。只提供 Read、Grep、Glob，写任务增加 Edit、Write 和 `Edit(./**)` 规则。禁用 MCP 工具，不提供 Bash。要求成功的 `result` 且无权限拒绝。 |
| [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/bundle/headless/README.md) | `dsh headless --json` 使用 `read-only` 或 `workspace-write`，需人工批准的请求会被拒绝。核对首尾会话 ID、工具结果和 `final.reason.kind`。默认 headless 配置可能需要单独设置 API 密钥。 |

三个 CLI 均通过标准输入接收任务。适配器使用临时文件承接输入输出，丢弃标准错误，拒绝超过 32 MiB 的标准输出。进程需返回 0 和非空最终回答。成功报告可能含敏感信息。模型进程不继承 `GIT_*`。模型和验证子进程都移除五项需求导入配置变量，其他环境仍可能包含凭据。工作树无法隔离凭据、进程和网络。只在可信项目使用，必要时另加容器或专用系统账户。

`--timeout` 默认每项 600 秒。CLI 超时时会尝试终止进程组或进程树，`native` 超时只停止等待。重派前确认旧代理已停止并检查主目录，特别是单实现者已写入的文件和此前已集成的批次。
