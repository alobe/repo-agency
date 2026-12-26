# 为一次迭代选角色

在已安装 Repo Agency 的项目根目录执行以下命令。检索和生成任务书均可离线完成。

```sh
python3 .agency/agency.pyz roles "多租户权限" --limit 3
python3 .agency/agency.pyz roles "subscription billing"
python3 .agency/agency.pyz role engineering-identity-access-engineer
```

`roles` 检索 ID、名称、部门和简介，优先精确匹配。每个内置角色都有可检索的中文名称。工作台的角色中心还能按“可开发”“仅评审”和核查内容筛选。省略查询词并传入 `--limit 500` 可浏览全部角色。`role` 按 ID 读取单份正文。两条命令都不会启动代理。

工作台的[角色中心](agents.md)可以导入项目角色、绑定资料和回滚版本。手写 Markdown 仍可使用。

## 查看实际权限

默认 17 个内置角色可承担开发任务，267 个仅评审。详见[逐项清单](role-inventory.md)。内置任务书使用本地编写的专业核查方法，原文仅供查阅。项目自定义正文仍作为参考进入任务书。角色的工具声明不会给宿主增加权限。

```sh
python3 .agency/agency.pyz doctor --roles
python3 .agency/agency.pyz sync-rules
```

第一条检查启用的角色、工作流、绑定和当前分工，失败返回非零退出码。第二条只预览。需要补入旧项目时执行 `python3 .agency/agency.pyz sync-rules --apply`，只追加缺失的四类新规则，保留已有同名项和用户删掉的旧规则。详见[升级注意事项](review-2.4.md#升级已有项目)。

## 确定本轮需要的评审

```sh
python3 .agency/agency.pyz start "按租户统计席位" --path teams.py \
  --accept "同一人在两个项目中只计一个席位"
python3 .agency/agency.pyz status
```

在没有其他相关改动的仓库里，默认规则会得到以下结果。

| 触发词 | 评审角色 | 应提供的证据 |
| --- | --- | --- |
| 租户 | `engineering-identity-access-engineer` | 本租户管理员查询成功，另一租户管理员查询被拒绝 |
| 席位 | `engineering-payments-billing-engineer` | 同一人出现在两个项目的样例与实际计数 |

`status` 的 `risks` 记录命中原因和验收要求，`reviews` 显示待评审项。`acceptance_reviewers` 与验收条件逐条对应。每条都有常规评审员，条件直接命中的专家也列在该条下。仅由文件路径或其他上下文触发的专家保留各自的风险检查。分工清单不能证明验收已经通过。常规代码评审由配置的 `reviewer` 承担。同一个专家匹配两条规则时，保留两项验收要求。若改动后来涉及 `db/migrations/001.sql`，重新查看状态会增加数据库迁移评审。迭代中见过的风险路径会保留，包括开始时已有的未提交修改。

固定专家可在创建迭代时通过 `--role <id>` 追加。需要其他专业时，先检索再显式追加。例如，无障碍评审可指定 `--role testing-accessibility-auditor`。默认规则覆盖 16 类常见变化，包含无障碍、运行可靠性、事件幂等和模型质量。目标、逐条验收条件、获准共享的资料摘录与路径分别匹配。相关历史迭代还可带入至多一位高分评审者，见[历史经验](orchestration.md#评审人员和历史经验)。像“无需改动支付”这样的否定句仍会匹配“支付”。请结合任务检查选角依据。

## 添加项目角色和规则

例如在 `.agency/roles/ledger-auditor.md` 中写入以下内容。

```md
# 台账审计员

复核冲销、退款后的余额与台账明细。

用两次相同冲销请求构造反例，给出冲销前后的余额和凭证数。
```

角色文件使用 UTF-8，首行为一级标题，下一非空行为可检索的简介。文件名去掉 `.md` 即 ID。角色和规则 ID 仅用小写英文字母、数字及词间单个连字符。项目角色不能取名 `build` 或与内置角色同名。角色文件放在此目录的第一层，目录和文件均不能是符号链接。

向 `.agency/config.json` 的 `rules` 数组追加以下对象，保留原有的 `schema`、`implementer` 和 `reviewer` 等字段。

```json
{
  "id": "ledger-reversal",
  "role": "ledger-auditor",
  "keywords": ["冲销", "ledger reversal"],
  "paths": ["**/ledger/*"],
  "acceptance": "重复冲销同一凭证，余额只变动一次。"
}
```

用 `python3 .agency/agency.pyz doctor --roles` 检查配置。调整生效规则或所选角色正文后，重新核对当前候选版本的评审状态。

- `review_only` 设为 `true` 时，禁止把对应角色分给开发任务。旧规则省略此项时按角色自身权限选择。
- `id` 在规则中唯一。`role` 必须指向已有角色。`acceptance` 为非空验收说明。
- `keywords` 和 `paths` 可省略其一。任一关键词或路径命中便会触发，每条规则只触发一次。原因展示首个命中的关键词和路径。空规则列表关闭配置文件中的自动匹配。角色中心另存的触发词和团队仍生效。
- 关键词为普通文本，忽略大小写，把空白、下划线和连字符视为分隔符。中文按子串匹配，英文要求词界，例如 `ui` 不会命中 `build`。
- 路径相对项目根目录，忽略大小写，统一用 `/`。按 Python `fnmatch` 规则匹配完整路径，`*` 可以跨目录，开头的 `**/` 也允许零层目录。因此示例同时匹配 `ledger/a.py` 和 `server/ledger/sub/b.py`。路径匹配只比较名称，不读取文件正文。

[默认规则](../repo_agency/data/rules.json) 在初始化时复制到项目配置。可按实际目录删改，避免只调整一处文案却唤起多个专家。角色文件仅提供专业参考，授予工具权限、执行命令和发送项目数据仍由宿主及项目策略控制。

## 角色来源与离线重建

当前包保留 [Agency Agents 固定提交](https://github.com/msitarzewski/agency-agents/tree/da7d0e86cf249f9912e9352c0e882ad52b7d8b54) 的 284 份 Markdown 及 [MIT 许可](../repo_agency/data/LICENSE-agency-agents.txt)。[目录索引](../repo_agency/data/catalog.json) 记录每个角色的原始路径。ID 使用上游 Markdown 文件名去掉扩展名，可能与宿主安装时生成的名称不同。

仅维护者重建时需要 Git、PyYAML 和含该提交的本地上游仓库。在 Repo Agency 源码根目录执行以下命令。

```sh
python3 tools/build_catalog.py /path/to/agency-agents --check
python3 tools/build_catalog.py /path/to/agency-agents
python3 -m unittest -v tests.test_roles
```

第一条仅逐字节核对。第二条读取固定提交的 Git 对象，按上游 `divisions.json` 提取角色，不读取未提交改动，也不更改项目的选角规则。升级上游版本时需复核新角色内容、许可、默认规则引用和测试中的版本及数量。
