# 工作流、前置确认与交付签核

工作台的「工作流」定义一项需求从澄清到归档要经历的步骤。「任务依赖」拆分开发阶段的文件和并行关系。一个工作流可以包含多个开发任务。

## 第一次使用

1. 在「工作流」中查看内置模板或复制后修改。也可以新建模板，添加步骤并拖动排序。触屏和键盘可以用上移、下移按钮。每个步骤写明结果要求，选择一位只读专家或人工确认。
2. 在「新建需求」选择模板，填写目标、验收条件和文件，预览分工后创建。原有标准迭代仍是默认选项。
3. 出现待确认步骤时，点「处理工作流」和「复制步骤任务书」。交给有权限的人员或编程助手做只读分析。核对实际证据，再由负责人点「登记确认」写下结论。开发前的确认记录会进入任务书。
4. 返回「需求进度」，把执行指令交给宿主。开发完成后逐项独立评审，执行项目规定的检查。最后核对交接记录，完成模板规定的签核，再归档。

| 模板 | 开发前 | 附加必审 | 验证通过后 | 超过多少轮返工需确认 |
|---|---|---|---|---|
| `quick` 标准迭代 | 无 | 无 | 可归档 | 不限 |
| `saas` SaaS 功能交付 | 需求澄清、架构评估 | Reality Checker | 上线前签核 | 2 |
| `quality` 质量优先 | 测试设计、方案确认 | Evidence Collector | 验收签核 | 1 |

三个模板都保留项目评审规则与实际检查。自定义步骤只能置于开发前或验证通过后。步骤按顺序执行。可并行的开发任务通过[任务图](orchestration.md)安排。

![手机上的架构评估和确认记录](assets/workflow-mobile.png)

## 在命令行操作

在已安装 Repo Agency 的项目根目录执行。`workflow list` 返回模板、当前生效的定义、审批历史及下一步。以下示例适用于要修改 `billing.py` 的需求。

```sh
python3 .agency/agency.pyz workflow list
python3 .agency/agency.pyz start "按有效成员去重计费" --workflow saas --path billing.py
python3 .agency/agency.pyz plan
python3 .agency/agency.pyz progress
python3 .agency/agency.pyz workflow brief
```

先定好任务图。`workflow brief` 输出 `brief` 与 `at`。将本步骤的实际标识、负责人和审查证据填入以下命令。每次只确认当前步骤。重新读取 `status` 中的 `phase`，若仍是 `preflight` 则继续下一步。不要重复使用上一次的标识。

```sh
python3 .agency/agency.pyz workflow approve --at STEP_TOKEN --by RESPONSIBLE_PERSON --note "具体证据"
```

进入 `build` 后，按[开发与验收流程](../README.md#从命令行组织迭代)完成开发、评审和检查。带后置签核的模板先执行检查，等 `phase` 为 `approval` 时再次用 `workflow brief` 和 `workflow approve`。之后用 `handoff` 核对，`finish` 归档。`run --finish` 不会代替人工签核。

## 自定义模板

保存为项目外的 JSON 文件，例如 `release.json`。`before`、`after` 各最多 12 步。`role` 留空表示人工处理，填写时须是可参与评审的角色。`reviewers` 指定不可通过 `retire` 移除的额外评审，最多 32 位。`max_reworks` 为 0 至 20，0 表示不限。

```json
{
  "id": "staged-release",
  "name": "灰度发布",
  "before": [
    {"name":"划定范围","role":"product-manager","goal":"列出灰度租户范围和排除条件。"},
    {"name":"确认开关","role":"","goal":"确认关闭路径、负责人和回退时限。"}
  ],
  "reviewers": ["testing-api-tester"],
  "after": [{"name":"验证回退","role":"","goal":"附回退演练结果与待跟踪问题。"}],
  "max_reworks": 2
}
```

```sh
python3 .agency/agency.pyz workflow save --file /path/to/release.json
python3 .agency/agency.pyz workflow list
```

`save` 用相同 ID 更新自定义模板，`workflow delete --id staged-release` 移除它。内置模板只允许复制。自定义模板保存在 `.agency/workflows.json`。需求池中的条目在创建子迭代时才固定工作流，排队期间调整模板会影响后续启动。

## 失效与责任边界

- 已开始迭代固定工作流定义。新建或修改其他模板不会改变当前迭代。当前任务图被替换、角色与资料或隐私策略更改时，重新核对前置步骤。正常开发造成的文件变化无需反复确认前置步骤。
- 以被要求返工的不同候选版本计数。同一版多人要求返工只算一轮。超限后需要确认追加返工范围，或用 `abandon` 说明原因并中止。提交新任务图后追加授权也要重核。
- 后置签核绑定当前代码、评审、检查和上一步确认。变更代码、重记实现、再次执行检查都会使相应签核失效。交付签核人标识必须独立于本轮所有实现者。
- 身份由操作者填写。本机记录用于协作与交接，不能替代组织身份认证、受保护分支或合规审批。确认记录可能进入后续任务书、归档和工作台导出，避免写入凭据和客户数据。
- [MCP](mcp.md) 的 `agency_start` 支持 `workflow`。`agency_status` 中可查看 `workflow.gate`。签核只开放给本机工作台和 CLI。文档中所有登记操作均要求已实际完成相应工作。

可运行 [examples/studio.py](../examples/studio.py) 查看从角色导入到签核归档的离线示例。
