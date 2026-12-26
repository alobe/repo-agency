# 离线演示：多租户席位计费

在 Linux、macOS 或 WSL 上用 Python 3.10 及以上版本运行。在源码根目录执行以下命令，已有构建产物时可跳过第一行。

```sh
python3 tools/build.py
python3 examples/demo.py
```

也可以指定已信任的发布包，例如 `python3 examples/demo.py /path/to/repo-agency.pyz`。

**Codex 和 Claude 都是脚本模拟的本地进程。** 脚本只给子进程设置临时工具目录作为 `PATH`，不传入真实模型凭据，无需登录或联网。Repo Agency 命令、代码写入和 Python 回归测试均实际执行。演示结束后自动清理临时项目。

1. 原始计费函数直接返回记录数。3 项测试都能捕获缺陷。
2. `start` 根据需求选出代码、身份权限和计费评审角色。`run all` 让模拟 Codex 写入预设修复，再由 3 个模拟 Claude 进程分别核对指定代码片段。`verify` 实际运行回归测试。
3. 脚本故意回退计费函数。此前的实现、评审和测试记录均显示 `stale`，第一次 `finish` 应被拒绝。
4. 重新实现、评审和验证后，第二次 `finish` 成功，历史记录中只有一次归档。

这套演示可以复查命令调度和验收逻辑。真实模型的代码质量、登录状态和权限配置仍需分别验证。
