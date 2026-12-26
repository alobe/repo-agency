# 项目角色、原生导入与团队模板

在目标项目根目录运行 `python3 .agency/agency.pyz ui`，打开 **Agent 中心**。用一句话创建角色，或从本地文件导入。预览后核对名称、职责、触发条件和工作范围，再保存。只想体验完整流程时，在 Repo Agency 源码目录运行以下演示。

```sh
python3 -B examples/studio.py
```

[示例](../examples/studio.py)在临时项目导入一位台账审计员，绑定技能与知识，安排另一位开发角色修复重复冲销。开发、评审和签核由脚本模拟，测试与归档实际执行。无需安装模型 CLI。也可把已审阅的 2.0 发行包路径作为第一个参数。

从[官网角色试验区](https://repo-agency.wang-2014.chatgpt.site/#roles)下载的单人 JSON 可以在「导入角色」中预览，使用默认的自动识别即可。保存后按触发词参加评审，常驻团队保持不变。命令行可用 `agent preview --text-file 下载的文件.json` 查看内容。若要替换常驻评审，请使用下文的团队导入流程。

## 创建一位只负责评审的审计员

以下命令均在已安装 Repo Agency 的目标项目执行。`agent suggest` 用本地规则生成可编辑的草稿，不调用模型，也不会保存角色。

```sh
python3 .agency/agency.pyz agent suggest --data '{"text":"台账审计员，复核「冲销」和「重复凭证」，关注 ledger/*.py"}'
python3 .agency/agency.pyz agent save --file - <<'JSON'
{
  "id": "ledger-auditor",
  "name": "台账审计员",
  "description": "复核凭证重试与金额变化",
  "body": "核对冲销前后的余额和明细，给出凭证号重复、金额冲突的反例。",
  "mode": "review",
  "keywords": ["冲销", "重复凭证"],
  "paths": ["**/ledger/*"],
  "acceptance": "同一凭证重试只冲销一次，金额冲突必须报错。"
}
JSON
python3 .agency/agency.pyz roles "冲销"
python3 .agency/agency.pyz role ledger-auditor
```

`agent save` 以 ID 创建或更新角色。新建时提供 `id`、`name` 和 `body`。ID 使用小写英文字母、数字和词间单个连字符，最长 160 个字符，保留 `build`。未提供简介时取正文首行。设置了 `keywords` 或 `paths` 的角色必须有 `acceptance`。

| 工作范围 | 自动评审和邀请 | 开发任务 |
| --- | --- | --- |
| `review`，新建角色默认值 | 支持 | 禁止分配 |
| `build` | 禁止加入 | 支持 |
| `both` | 支持 | 支持，评审者必须独立于实际实现者 |

- 评审匹配目标、验收条件、获准共享的资料摘录或文件路径。没有触发条件时，可显式执行 `invite ledger-auditor`，也可放入常驻团队。`start --role` 和 `invite` 均用于追加评审。
- 开发优先按具体文件分工。测试文件优先分配测试角色。其余文件先尝试项目角色的路径，再尝试配置路径。默认业务规则和前端路径同时命中时，优先由前端开发改页面，保留业务评审。仍未命中时会检查只设置关键词的项目开发角色，再按文件类型回退。多个项目角色同时匹配时按角色 ID 排序。想明确指定文件归属，可[导入任务图](orchestration.md#手工指定与检查依赖)。
- 离线规划、手工导入和模型规划都校验角色可写性。模型规划提供候选角色 ID、名称和简短介绍。`plan --runtime` 可能向外部执行器发送这些资料和项目信息，使用前请核对[执行器授权和预算](scheduling.md)。
- 未配置过的旧版 `.agency/roles/<id>.md` 默认只读。内置角色中仅[清单](role-inventory.md)标出的 17 个默认支持 `both`。项目已保存的工作范围保留。可在角色中心核对，或明确执行 `python3 .agency/agency.pyz agent save --id ledger-auditor --data '{"mode":"both"}'` 更改指定角色的权限。原始正文仍由对应 Markdown 或上游目录维护，编辑正文请另存新 ID。沿用 `.agency/config.json` 的[自定义规则](roles.md#添加项目角色和规则)时，可加 `"review_only": true`，让对应角色退出开发候选，即使其他规则也匹配它。

## 绑定技能、知识和执行偏好

先在项目资料库创建可分享的文本，再按 ID 绑定给角色。下面三条命令可接着前例执行。

```sh
python3 .agency/agency.pyz library save --data '{"kind":"skills","id":"retry-check","text":"重复提交同一凭证，再核对余额变化。"}'
python3 .agency/agency.pyz library save --data '{"kind":"knowledge","id":"receipts","text":"凭证号是幂等键，金额单位为分。"}'
python3 .agency/agency.pyz agent save --id ledger-auditor --data '{"skills":["retry-check"],"knowledge":["receipts"],"tools":["read_files"],"runtime":"claude","model":""}'
```

`skills` 与 `knowledge` 分别引用 `.agency/skills/` 和 `.agency/knowledge/` 下的项目 Markdown。保存时会检查引用。正文可能作为任务书的一部分发给执行器，切勿附上凭据和真实客户数据。`tools` 只声明希望使用的工具标识，不能授予权限或执行命令。

`runtime` 可选 `codex`、`claude`、`dsh`、`native` 或 `adapter`。`model` 可指定模型名，`native` 和 `dsh` 的模型由宿主配置。空字符串表示未指定。执行偏好须经本轮命令行 `--allow-route` 精确授权才会采用。绑定偏好不会创建进程。

`library list` 会列出资料正文与已发现的宿主技能。工作台的「发现项目技能」仅导入当前项目 `.agents/skills`、`.claude/skills` 或 `.dsh/skills` 下一级目录里的 `SKILL.md` 文字。每份最多 32 KiB，每个角色合计 96 KiB。删除前请解除所有绑定，原始技能文件不受影响。`.agency/knowledge` 和 `.agency/skills` 默认可随 Git 分享，`.agency/local` 存放本机私有记录。

## 从原生角色导入

`agent list` 返回全部角色、已发现的项目文件、当前团队、内置模板和修订标识。发现仅枚举文件名。点击预览或显式运行 `agent preview` 才读取所选文件。CLI 可通过 `--text-file` 另选本地文件，网页可上传或粘贴文本。

```sh
python3 .agency/agency.pyz agent list
python3 .agency/agency.pyz agent preview --data '{"path":".claude/agents/audit.md"}'
python3 .agency/agency.pyz agent preview --text-file /path/to/reviewer.toml --data '{"format":"codex"}'
```

返回的 `role` 是可编辑草稿，`warnings` 列出应核对的内容。检查后将 **`role` 对象本身** 存为项目外的 JSON 文件，执行 `python3 .agency/agency.pyz agent save --file /path/to/reviewed-role.json`。不要直接保存整份预览响应。来源中的模型、沙箱、工具和权限设置不会自动生效。

| 格式 | 支持的输入 |
| --- | --- |
| `markdown` | `# 角色名` 后接非空正文 |
| `agency` | Agency Agents 的 Markdown，含 `---` 包围的名称、简介等元数据。服务列表仅识别固定格式并忽略 |
| `claude` | Claude Code 角色文件的扁平 YAML 子集，首行 `---`，名称和简介为单行字符串。工具和模型等已知字段只产生预览提醒 |
| `codex` | 独立 TOML 文件的 `name`、可选 `description` 与 `developer_instructions`，支持常用单行及三引号字符串 |
| `dsh` | 单角色 JSON 对象，含 `id` 或 `name`，提供唯一的 `prompt`、`instructions`、`systemPrompt`、`persona` 或纯 `@deepseek-ai/dsh-persona` 配置。示例为 `{"id":"auditor","persona":{"prefix":"复核余额","suffix":"给出反例"}}` |

默认 `auto` 会尝试识别格式。项目发现范围为 `.claude/agents/*.md`、`.codex/agents/*.toml`、`.agents/agents/*.md`、`.dsh/presets/*.json` 和 `.dsh/agents/*.json`。这些是 Repo Agency 检查的项目路径。DSH 支持提取指定的[角色文本](https://github.com/deepseek-ai/deepseek-harness/tree/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/preset/persona)，完整宿主插件配置不在导入范围内。

每个来源限 128 KiB UTF-8，角色正文限 64,000 字符。拒绝重复字段、未知元数据、复杂 YAML、TOML 配置表、钩子及其他插件。遇到不支持的格式时，可先提取角色说明，按普通 Markdown 预览。所有来源的自然语言仍需人工审查。

### 可选的 GitHub 公开文件

下例会访问网络。仅 CLI 接受显式的 `github` 参数，限 GitHub 文件页或原始文件链接，必须包含完整的 40 位提交 SHA。不接收分支、标签、重定向或私有凭据。

```sh
python3 .agency/agency.pyz agent preview --id project-code-reviewer --data '{"format":"agency","github":"https://raw.githubusercontent.com/msitarzewski/agency-agents/da7d0e86cf249f9912e9352c0e882ad52b7d8b54/engineering/engineering-code-reviewer.md"}'
```

分享或改编导入的材料时，保留原作者要求的许可和署名。

## 团队模板与本地分享

内置团队模板包括 `saas`、`billing`、`privacy`、`api`、`frontend`、`data` 和 `delivery`，每个模板组合三位真实内置专家。应用后替换后续迭代的常驻评审。也可通过 `team` 自选最多 32 位成员，传空数组清空。当前迭代已邀请的成员保留。

```sh
python3 .agency/agency.pyz agent template --id billing
python3 .agency/agency.pyz agent team --data '{"roles":["engineering-code-reviewer","ledger-auditor"]}'
python3 .agency/agency.pyz agent export > /path/outside/project/team.json
```

在另一个已安装 Repo Agency 的项目里，用 `python3 .agency/agency.pyz agent import --file /path/outside/project/team.json` 预览。确认后在工作台选择“应用团队”，或在同一条命令末尾加 `--apply` 再运行导入。必须先检查包内所有角色说明与触发条件。

角色包使用 `repo-agency/team-v1` 格式。内置角色仅引用 ID，沿用接收方的本地绑定。项目角色携带名称、简介、正文、关键词、路径与验收条件，导入时仅用于评审。包内不含执行偏好、技能、知识、工具声明或历史。ID 冲突、非法字段或缺少内置角色时整包拒绝，原有团队不会被替换。

## 编辑、停用与恢复

```sh
python3 .agency/agency.pyz agent save --id ledger-auditor --data '{"description":"核对冲销凭证及其余额"}'
python3 .agency/agency.pyz agent history --id ledger-auditor
python3 .agency/agency.pyz agent rollback --id ledger-auditor --data '{"version":1}'
python3 .agency/agency.pyz agent disable --id ledger-auditor
python3 .agency/agency.pyz agent enable --id ledger-auditor
```

- `save` 可部分更新。停用后从可选目录和常驻团队移除。重新启用后如需常驻，请重新加入团队。项目默认角色、配置规则和当前迭代仍依赖的角色须先解除对应约束。
- 当前角色、绑定和默认团队保存在 `.agency/agents.json`。历史仅保存在 `.agency/local/agent-history/`。恢复会把所选配置写成新版本，保留现有历史。恢复角色不会恢复旧团队成员关系或资料文件内容。
- 修改角色、团队或绑定资料会改变项目策略签名，进行中迭代的旧证据可能过期。用 `progress` 和 `status` 核对，再继续派工。
