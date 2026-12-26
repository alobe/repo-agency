# 为任务安排执行器并限制费用

在项目根目录运行 `python3 .agency/agency.pyz schedule` 查看本轮用量、最近 50 次尝试和历史统计。查看、编辑配置、离线规划均不调用模型。下文的 `run` 和 `plan --runtime` 可能向供应商发送项目内容、产生费用，请先核对授权。

## 指定任务、角色和模型

以下例子假定 `graph` 已列出 `t1` 和 `engineering-code-reviewer`。将模型占位符替换为本机 CLI 支持的模型名。

```sh
python3 .agency/agency.pyz run all --runtime native --allow-write \
  --assign t1=codex:YOUR_BUILD_MODEL \
  --role-runtime engineering-code-reviewer=claude:YOUR_REVIEW_MODEL \
  --jobs 2
```

实现任务 `t1` 用 Codex，代码评审用 Claude Code，其余交给当前宿主的原生队列。[原生队列](runtimes.md#原生子代理)需要宿主实际领取任务并交回结果。项目角色绑定的技能、知识和工具清单作为参考材料，不能授予工具权限。

每项任务按以下顺序确定执行器。

1. `--assign 任务ID=执行器[:模型]` 只作用于任务图的实现任务。
2. `--role-runtime 角色ID=执行器[:模型]` 同时适用于该角色的实现和评审。
3. 角色档案中的偏好仅在本次命令中通过 `--allow-route 执行器[:模型]` **精确授权**后启用。例如角色绑定 `claude` 和 `expert` 时，须提供 `--allow-route claude:expert`。仅填模型的档案使用本阶段默认执行器匹配。以上三种选项均可重复。
4. 其余任务使用 `--runtime` 和可选 `--model`。评审默认沿用同一组合。指定 `--review-runtime` 后，评审改用该执行器的默认模型，也可通过 `--review-model` 单独指定。

`codex`、`claude`、`adapter` 支持本次模型参数。`native` 和 `dsh` 使用宿主配置，指定模型会报错。DSH 的模型选择见[官方默认模型说明](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/core/agent-default-model/README.md)。

如确实允许备用执行器接收同一任务，可给 `run reviews` 或 `run all` 加 `--fallback claude:YOUR_MODEL`。只有只读评审遇到程序缺失或进程超时，且候选版本未变时，才会另派一次。写入任务、权限拒绝、非零退出、协议错误和返工结论均不自动切换。备用尝试另计预算，受同一敏感范围限制。相同执行器和模型不会重试。

## 配置预算与敏感范围

```sh
python3 .agency/agency.pyz schedule budget --data '{"max_calls":12,"max_jobs":2,"max_tokens":120000,"reserve_tokens":2000,"usd_per_million":10,"max_cost_usd":1.2}'
python3 .agency/agency.pyz schedule budget --data '{"sensitive_paths":["private/**","**/billing/*.py"],"sensitive_roles":["engineering-payments-billing-engineer"]}'
```

第二条只修改指定字段。价格为演示值，请换成团队认可的预估单价。`schedule budget --file budget.json` 也接受 JSON 对象。配置写入 `.agency/scheduling.json`，可随项目共享。

| 配置 | 默认 | 生效范围 |
| --- | --- | --- |
| `max_calls` | 0 | 每轮最多派工次数，含模型规划、实现、评审、失败、原生队列和备用尝试。0 表示不限 |
| `max_jobs` | 4 | 1–4，与本次 `--jobs` 取较小值 |
| `max_tokens` | 0 | 每轮输入、输出 Token 预算。0 表示不限 |
| `max_cost_usd` | 0 | 每轮美元预算。非零时必须给出 `usd_per_million`。0 表示不限 |
| `usd_per_million` | 0 | 每百万 Token 估算美元价格。0 表示未报价 |
| `reserve_tokens` | 1024 | 每项任务在启动前预留的输出 Token 数 |
| `local_only` | false | 打开后仅允许 `native` 和本次明确授权的本机 `adapter` |
| `sensitive_paths`、`sensitive_roles` | [] | 相对路径模式和角色 ID，任一命中即限制本轮派工 |

路径用 `/` 分隔，匹配忽略大小写，支持目录名和 `*` 模式。匹配覆盖本轮路径、规划输入、项目分析列出的受影响文件和依赖。调度也会检查项目上下文 `.agency/context.md`、配置 `.agency/config.json`、角色来源（`.agency/agents.json`、`.agency/roles/<id>.md` 或内置包 `.agency/agency.pyz`）及绑定的 `.agency/skills/<id>.md` 和 `.agency/knowledge/<id>.md`。

本轮会保留已用资料的来源路径。即使解绑或删除资料，后续任务仍可能读到引用过它的报告。角色匹配也包含工作流、历次任务报告和审批记录中的角色，移除评审人不会清除已提交报告的限制。引用旧复盘时，本轮还会继承来源归档路径、原迭代的文件和资料路径及有记录的角色。只要命中一项，本轮所有任务均受限，可用 `plan` 离线规划。调度无法识别自由文本中的秘密，需要整个项目始终限制在本机时，设为 `{"local_only":true}`。修改敏感范围会使原有验收证据过期，单独调整额度可继续使用已有成果。

**预算在派工前检查。** 先按任务书 UTF-8 字节数除以 3 向上取整，再加预留输出。调度器先核对整批最低需求，启动各执行者前再逐项扣留额度。同一项目的控制命令持有项目锁，线程并发共享记账锁。中断留下的 `reserved` 记录仍占用额度。已完成调用优先采用 CLI 返回的用量和金额，缺失时按任务书和回复估算，失败且没有回复时保留原预估。若后续新增金额预算，历史未报价的调用按此次单价折算。

实际工具读取、隐藏上下文、多轮推理和供应商分档价格可能使金额或 Token 超出预估。在途调用可能超额，后续调用会重新核对余量。严格账单上限应在供应商侧同时设置。手工 `record`、`verify` 和宿主在队列外自行发起的调用不纳入此账本。

记录保存在 `.agency/local/usage/<迭代ID>.json`，不保存任务书、响应正文、适配器路径或密钥。`estimated` 表示 Token 为估算，`cost_estimated` 表示金额为估算。若任一次费用未知，汇总 `cost_usd` 为 `null`，可查看 `known_cost_usd` 和 `unknown_cost_calls`。历史按角色、执行器、请求模型统计。推荐优先选成功记录经样本量平滑后较稳定的组合，同分优先用时较短者。成功表示执行器正常返回，评审要求返工也是有效响应。推荐不会自动启用新模型，交付质量请结合评审记录和 `insights` 判断。

## 接入企业本机 Agent

`--runtime adapter --adapter /绝对路径` 每次显式指定已审阅的程序。支持项目目录外的可执行程序或 Python 脚本，Windows 使用 `.exe` 或 `.py`。脚本由当前 Python 以 `-I -B` 运行。程序在指定任务目录启动，未提供自定义命令行或 Shell 拼接入口。项目配置和工作台均不能指定可执行文件。

程序从标准输入读取一个 UTF-8 JSON 对象，字段为 `version=1`、`role`、`task`、`model`、`writable`、`prompt`。空模型名表示使用适配器默认值。成功应以 0 退出，标准输出只返回一个 JSON 对象。下面是一条带用量的评审回复。

```json
{"ok":true,"result":"已核对两个边界条件。\nVERDICT: PASS","usage":{"input_tokens":800,"output_tokens":120},"cost_usd":0.0012}
```

`usage` 和 `cost_usd` 可省略。失败返回非零退出码或 `{"ok":false}`。评审必须包含证据与单独的最终结论。程序只需返回最终文本，不应写出内部推理、调试日志或密钥。

下面是可以离线运行的只读例子。将脚本保存在项目之外，如 `/opt/team/syntax_review.py`。它只核对当前任务目录的 `source.py` 语法，不会自动批准功能。

```python
import ast
import json
from pathlib import Path
import sys

job = json.load(sys.stdin)
if job["version"] != 1 or job["writable"] or job["model"]:
    sys.exit(2)

try:
    ast.parse(Path("source.py").read_text(encoding="utf-8"))
    evidence = "source.py 语法通过，还需独立核对验收条件。"
except (OSError, UnicodeError, SyntaxError):
    evidence = "source.py 无法读取或语法检查失败。"

print(json.dumps({"ok": True, "result": evidence + "\nVERDICT: CHANGES"}))
```

在测试项目中先完成实现登记，再执行以下命令。预期进入返工状态，`handoff` 中可以看到证据。

```sh
python3 .agency/agency.pyz run reviews --runtime adapter --adapter /opt/team/syntax_review.py
python3 .agency/agency.pyz handoff
python3 .agency/agency.pyz schedule
```

CLI、本机适配器和验证命令的子进程不继承导入用的 `REPO_AGENCY_GITHUB_TOKEN`、`REPO_AGENCY_JIRA_SITE`、`REPO_AGENCY_JIRA_EMAIL`、`REPO_AGENCY_JIRA_TOKEN` 和 `REPO_AGENCY_FEISHU_TOKEN`。其他环境变量仍可能包含凭据。

**本机进程和原生队列的边界**　它们都可能通过自己的配置联网。Repo Agency 无法验证企业程序是否在本地推理，也无法强制任意程序遵循只读标记。确保宿主和程序可信，在隔离环境中限制目录、凭据与网络，敏感项目应单独核查数据流向。
