---
name: repo-agency-maintenance
description: 修改 Repo Agency 本仓库的产品体验、执行器、交付或安装包时使用。适用于实现、复核和发版前核验。用户业务项目的派工另用 agency-iterate。
---

# 维护 Repo Agency

先确认工作目录是本仓库。阅读 `AGENTS.md`、`docs/outcomes.md` 和 `docs/iteration-harness.md`。遵循用户的交付范围和操作授权。仅运行本地可信提交。

1. 记录改动前基准。核对七类使用者、历史反例及本次用户直接提出的完整结果，列出涉及的账号、输入、状态与交付对象。保留已有工作。
2. 先在 `quality/iterations` 写下完整承诺并单独提交到本地分支，保留第一次提交的范围。在 `tools/probe.py` 编写采集函数。运行 `python3 -B tools/iteration.py plan --base "$BASE"`，用 `check --case 编号` 观察改动前的真实缺口。优先尝试能推翻完成结论的输入。明确保持原行为的重构写明依据，独立核对前后两版。
3. 有交互就从界面操作并读回最终状态。角色之间独立登录。涉及升级就从真实旧版继续进行中的工作。生产数据、付费模型、对外消息和发布按用户授权处理。
4. 用 `python3 -B tools/iteration.py compare --base "$BASE"` 核对基准。任何新失败都保留，新增反例并修复。禁止缩减范围、换掉失败样例、放宽阈值或以重复重试掩盖问题。
5. 在干净提交运行 `python3 -B tools/iteration.py finish --base "$BASE"`，再运行 `python3 -B tools/iteration.py status --base "$BASE"`。按 `build/outcomes.html`、`build/outcomes.md` 和 `build/outcomes.json` 汇报已改变的用户结果、反例、真实与模拟边界、版本和未完成项。
