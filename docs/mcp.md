# 通过 MCP 连接一个项目

Repo Agency 提供本地 stdio 服务。让宿主启动一个进程，就能直接检索角色、读取迭代状态和获取任务书。服务不监听网络端口，无需额外安装 MCP SDK。

在示例中，把 `/work/saas` 换成已经初始化的项目绝对路径，把 `/usr/bin/python3` 换成本机 Python 3.10 或更高版本的可执行文件。Windows 的 JSON 和 TOML 配置也可以使用 `C:/work/saas` 形式的路径。

```sh
/usr/bin/python3 /work/saas/.agency/agency.pyz -C /work/saas mcp
```

上面的命令会等待客户端从标准输入发送消息。通常由下面任意一个客户端配置负责启动，无需手动常驻。首次使用时，可以让主代理调用 `agency_doctor` 核对项目根目录，再调用 `agency_roles` 检索角色。

可写模式下，`agency_start` 接受可选的 `workflow` 参数，例如 `saas`。`agency_status` 的 `workflow.gate` 提示当前待确认步骤。使用本机工作台或 CLI 核对证据和签核。MCP 不提供签核、角色写入或调度授权接口。详见[工作流](workflows.md)。

## Claude Code

在项目的 [`.mcp.json`](https://code.claude.com/docs/en/mcp) 中，将 `repo-agency` 条目加入已有的 `mcpServers` 对象。首次打开项目时检查并批准这条配置。用 `/mcp` 核对服务状态。

```json
{
  "mcpServers": {
    "repo-agency": {
      "type": "stdio",
      "command": "/usr/bin/python3",
      "args": ["/work/saas/.agency/agency.pyz", "-C", "/work/saas", "mcp"]
    }
  }
}
```

## Codex

在受信任项目的 [`.codex/config.toml`](https://developers.openai.com/codex/mcp/) 中添加服务。新会话中用 `/mcp` 检查可用工具。

```toml
[mcp_servers.repo-agency]
command = "/usr/bin/python3"
args = ["/work/saas/.agency/agency.pyz", "-C", "/work/saas", "mcp"]
```

## DeepSeek Harness

在当前配置的 MCP 设置里添加 stdio 服务，命令和参数同上。若使用 [Cordis 配置](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/mcp/mcp-client/README.md)，可用单独的 `--patch` 文件插入一个客户端。这样会保留已有的服务器列表。选择上述两种方式之一，避免重复注册。

```yaml
- insert:
    - id: mcp-repo-agency
      name: '@deepseek-ai/dsh-mcp-client'
      config:
        serverName: repo-agency
        transport: stdio
        command: /usr/bin/python3
        args: ['/work/saas/.agency/agency.pyz', '-C', '/work/saas', 'mcp']
```

例如保存到本机 `/work/agency-mcp.yml`，然后用 `dsh web --patch /work/agency-mcp.yml` 启动。宿主可能把工具名显示为 `mcp__repo-agency__agency_status`。只应在目标项目的会话中加载此配置。

## 工具与权限

默认提供 13 个只读工具。需要让主代理登记任务状态或回传结果时，在服务的 `args` 数组末尾追加独立的 `"--writable"` 参数并重启连接。此时再开放 7 个协调工具。服务按启动时的目录固定项目，工具调用不能切换项目。

| 权限 | 工具 | 用途 |
| --- | --- | --- |
| 只读 | `agency_doctor`、`agency_analyze` | 检查安装和技术栈 |
| 只读 | `agency_roles`、`agency_role` | 搜索专家、读取指定角色 |
| 只读 | `agency_status`、`agency_graph` | 查询候选版本、验收状态、任务依赖 |
| 只读 | `agency_brief`、`agency_task_brief` | 获取实现、评审或图中任务的说明 |
| 只读 | `agency_handoff`、`agency_history`、`agency_insights` | 交接、回顾和查看经验 |
| 只读 | `agency_workers`、`agency_worker_brief` | 查看等待中的原生子代理任务及其任务书 |
| 可写 | `agency_start`、`agency_plan` | 开始迭代，自动拟定并采用任务图 |
| 可写 | `agency_invite`、`agency_retire` | 增补评审者或按规则记录退出原因 |
| 可写 | `agency_record`、`agency_task_record` | 登记有证据的人工或子代理结果 |
| 可写 | `agency_worker_return` | 将子代理的原始报告回传给等待中的控制进程 |

## 用宿主的原生子代理执行

先在终端显式运行 `python .agency/agency.pyz run all --runtime native --allow-write`。这条命令会等待宿主处理任务。主代理按以下顺序调用 MCP 工具。

1. 调用 `agency_workers`，查看待处理任务的 `id`、工作目录 `cwd`、可写标志 `writable` 和到期时间 `expires`。这里的 `id` 是 24 位十六进制字符串，与任务图中的 `t1` 等编号不同。
2. 调用 `agency_worker_brief`，传入上一步得到的 `id`。让宿主创建真实的子代理，交代指定工作目录与读写限制。宿主不具备隔离能力时，不要声称已隔离。
3. 调用 `agency_worker_return`，传入相同 `id` 和完整多行报告 `note`。评审报告需提供证据，最后单独一行写 `VERDICT: PASS` 或 `VERDICT: CHANGES`。执行失败时传入 `"fail":true` 并说明原因。控制进程负责登记结果，无需再调用 `agency_record`。按需继续获取后续任务。

## 手动协调任务图

一个可写会话的典型流程如下。

1. 主代理调用 `agency_start`，传入 `{"request":"修复分页余数","paths":["pages.js","pages.test.js"]}`。用 `agency_plan` 自动划分文件。未匹配到文件时，显式传入 `paths` 数组。
2. 获取 `agency_graph`，按依赖顺序取出已就绪任务。对每个任务调用 `agency_task_brief`，参数形如 `{"id":"t1"}`。主代理使用宿主的原生委派功能，让实现者按任务书工作。
3. 合并改动后重新读取 `agency_graph`，将最新 `candidate` 作为 `at`，连同 `id`、`by` 和 `note` 传给 `agency_task_record`。每次登记后刷新候选版本。
4. 评审者用 `agency_brief` 获取评审任务书。登记评审时，`agency_record` 的 `at` 应使用**评审开始时**的候选版本，`task` 填角色 ID。需要返工时传入 `"changes":true`。过期结果必须重新核对。
5. 操作者在终端执行 `verify` 和 `finish`。服务没有运行命令、调用模型、导入计划文件、安装卸载或关闭迭代的接口。

只在可信项目使用。读取项目时会使用项目扫描逻辑和固定的 Git 查询。角色、任务书、历史与交接记录可能含有业务数据，客户端可将工具返回内容交给模型。不要在这些记录中写入密钥。可写权限只涉及协调记录，仍需按部署环境约束客户端自身的文件、网络和命令权限。

## 协议和离线测试

stdin 和 stdout 使用 UTF-8，每行一条 JSON-RPC 2.0 消息，每条输入上限 1 MiB。支持 [initialize 握手](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle) 和 [2026-07-28 的 server/discover](https://modelcontextprotocol.io/specification/2026-07-28/server/discover)。客户端通过 `tools/list` 获取具体 JSON Schema，调用 `tools/call` 后检查 `isError`。正常结果在 `content[0].text` 中，结构化数据表示为 JSON 文本。

从源码根目录运行 `python -m unittest tests.test_mcp -v`，测试会在临时目录内安装 zipapp 并通过真实子进程和管道收发消息，不依赖任何模型或客户端账户。
