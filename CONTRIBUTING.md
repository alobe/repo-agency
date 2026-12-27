# 参与 Repo Agency

欢迎提交缺陷报告、文档改进、测试和代码。参与讨论前请阅读[行为准则](CODE_OF_CONDUCT.md)。可能影响权限、数据保密或验收可信度的问题，请按[安全报告流程](SECURITY.md)私下提交。

## 提出问题

先查阅[已有 Issue](https://github.com/alobe/repo-agency/issues)。报告缺陷时，请给出项目版本、操作系统、Python 与 Git 版本、最小复现步骤、预期结果和实际结果。涉及宿主兼容性时，请补充宿主名称、版本及使用的执行模式。使用虚构数据，删去日志中的凭据、用户路径和客户信息。

计划调整任务图格式、候选版本规则或默认权限时，建议先在 Issue 中说明使用场景、兼容性影响和迁移方案。

## 保留目标与反例

请先读 [执行约定](AGENTS.md) 和 [目标与验收基线](docs/outcomes.md)。改动决议、执行器、交付流程或 UI 时，给出能暴露回归的反例。按[迭代验收说明](docs/iteration-harness.md)新增承诺和观测，用 `python3 -B tools/iteration.py compare --base "$BASE"` 对比改动前后。CI 和发布工作流会在干净提交运行 `python3 -B tools/iteration.py finish --base "$BASE"`，包括 `outcomes.py --all-tests`、实际升级和成品核对。准备 Linux、Git、Chromium、Playwright 与 Xvfb，首次打包需要下载已锁定的运行时。完成后打开 `build/outcomes.html`，按涉及的角色查看同一输入在新旧程序中的结果。

## 本地开发与验证

在自己的分支上开发。使用 Python 3.10 或更高版本，安装 Git 以覆盖工作树测试。运行时只依赖 Python 标准库。在源码根目录运行以下命令。

```sh
python3 -B -m unittest discover -v
python3 tools/build.py
python3 -B tools/build_desktop.py
python3 dist/repo-agency.pyz --version
git diff --check
```

修改派工、工作树或验收逻辑时，建议构建后再运行[离线演示](examples/README.md)。`python3 examples/parallel.py` 需要 Git，`python3 examples/demo.py` 需要 POSIX 环境。两者在临时项目中模拟代理，无需模型账户。请核对跳过的测试，区分模拟验证和真实宿主验证。

修改工作台时，可先单独运行浏览器回归测试。完整验收还会运行其余浏览器路径。测试在临时目录里创建项目，检查窄屏和桌面上的整行点击、弹窗、筛选、同步和键盘焦点。需要在开发环境安装 Python 的 `playwright` 包和 Chromium。运行时不需要这两项依赖。

```sh
python3 -B tools/check_workbench.py
python3 -B tools/check_delivery.py
python3 -B tools/check_compare.py
```

## 提交 Pull Request

- 每个 PR 聚焦一个问题，说明行为变化、关联 Issue、验证命令和结果，标明未覆盖的平台或场景。
- 修复缺陷时加入能复现原问题的回归测试。涉及并行写入、权限或验收时，覆盖失败路径和既有改动的保护。
- 修改用户可见行为时，同步检查 [README](README.md)、[使用文档](docs/) 和[宿主技能](repo_agency/skill.md)。更新内置角色时遵循[固定版本与重建说明](docs/roles.md)，保留上游来源和许可。
- 提交前审阅实际差异，包括 AI 生成的内容。请勿上传本地迭代记录、工作台导出、凭据或构建产物。
