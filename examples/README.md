# 需求资料和离线演示

在本机工作台选择 [requirements](requirements) 文件夹，可用一份 PRD、一张 Excel 表和一个 HTML 原型试建需求。预期识别 7 条验收标准，7 月 22 日升级的补差价为 32.26 元。详见[使用步骤](../docs/materials.md)。

## 三个脚本演示

从源码根目录使用 Python 3.10 或更高版本运行。前两个示例默认读取 `dist/repo-agency.pyz`。已有构建包时可以跳过构建，或将受信任的 pyz 路径作为脚本的第一个参数。

```sh
python3 tools/build.py
python3 examples/parallel.py
python3 examples/demo.py
python3 examples/studio.py dist/repo-agency.pyz
```

**三个示例均以脚本模拟实现者和评审者，无需模型账户。** Repo Agency 的派工、文件修改、回归测试和归档会实际执行。示例会创建临时项目并在结束时清理，不会改动当前项目的业务代码。

## 多位实现者并行工作

[`parallel.py`](parallel.py) 需要 Git。它在临时仓库中建立初始提交，为多租户席位计费自动规划任务，然后启动以下协调命令。

```sh
python3 .agency/agency.pyz run all --runtime native --jobs 2 --allow-write --run-checks
```

1. 模拟宿主领取两个同时就绪的任务，确认它们使用不同的 [Git 工作树](../docs/worktrees.md)，分别修改 `auth.py` 和 `billing.py`。
2. 集成后，下一位实现者确认已收到两项改动，新增 `test_seats.py`，运行权限和计费测试。
3. 三位模拟评审者分别在主项目中执行完整测试或专项测试。宿主通过 [`worker-return`](../docs/orchestration.md#使用宿主的原生子代理) 提交报告，协调进程再次运行配置好的单元测试。
4. 示例登记评分和一条经验，执行 `finish`，最后用 `insights` 核对完成次数、参与角色、评分和复盘记录。

## 单实现者与跨 CLI 评审

[`demo.py`](demo.py) 使用 POSIX 脚本模拟 Codex 和 Claude Code，适用于 Linux、macOS 和 WSL。子进程的 PATH 只指向临时替身目录。

原始实现会触发 3 项回归失败。模拟 Codex 修改主项目的 `billing.py`，3 个模拟 Claude Code 进程核对指定代码片段，随后 `verify` 实际执行测试。脚本故意回退代码，确认实现、评审与检查均显示 `stale`，且首次 `finish` 被拒绝。重新完成一轮验收后，历史中应只有一次成功归档。

## 项目专家和工作流

[`studio.py`](studio.py) 创建临时项目，导入只读台账审计员，绑定知识与技能，修复一笔重复冲销。脚本验证角色隔离、开发前确认、开发后签核、检查与归档。省略参数会从本地源码构建工具。见[角色指南](../docs/agents.md)。

三个示例验证本地流程，真实宿主的能力、账户和权限需要另行核对。接入项目可参考[执行器选择](../docs/runtimes.md)和 [MCP 配置](../docs/mcp.md)。
