# 20261226-051244-3539e6 · finished

按租户计费。members 是 (workspace,user,role,active) 元组列表。access.py 的 may_view 只有本租户至少一条有效 admin 或 owner 记录的 actor 可查，返回布尔值。billing.py 的 units 按本租户有效 admin、owner、member 的不同用户 ID 计数，排除 guest。test_service.py 用 unittest 覆盖二者跨租户、去重、停用及访客，保留已有导出及测试。

候选版本 `e6dcba6223a4c32a815a868dcd58d86bc49b863cc191a96d82d6362f90544d5a`
Git 起点 59e126b4ba91774f21bc0491bf7d623d60b07bf8 → 当前 59e126b4ba91774f21bc0491bf7d623d60b07bf8
## 范围
- access.py
- billing.py
- notes.txt
- test_service.py
## 分工与验收
- build · engineering-minimal-change-engineer · done
- engineering-code-reviewer · pass
  - 核实原始需求及实际代码差异，报告可复现问题。
- engineering-identity-access-engineer · pass
  - 验证有效身份的正常路径和未授权访问被拒绝的反例。涉及租户时包含跨租户访问。
- engineering-payments-billing-engineer · pass
  - 用具体样例核对金额或用量边界，验证重复记录或重试不会重复计入。
- t1 · . · backend · 按租户计费。members 是 (workspace,user,role,active) 元组列表。access.py 的 may_view 只有本租户至少一条有效 admin 或 owner 记录的 actor 可查，返回布尔值。billing.py 的 units 按本租户有效 admin、owner、member 的不同用户 ID 计数，排除 guest。test_service.py 用 unittest 覆盖二者跨租户、去重、停用及访客，保留已有导出及测试。 · done
- t2 · . · billing · 按租户计费。members 是 (workspace,user,role,active) 元组列表。access.py 的 may_view 只有本租户至少一条有效 admin 或 owner 记录的 actor 可查，返回布尔值。billing.py 的 units 按本租户有效 admin、owner、member 的不同用户 ID 计数，排除 guest。test_service.py 用 unittest 覆盖二者跨租户、去重、停用及访客，保留已有导出及测试。 · done
- t3 · . · tests · 按租户计费。members 是 (workspace,user,role,active) 元组列表。access.py 的 may_view 只有本租户至少一条有效 admin 或 owner 记录的 actor 可查，返回布尔值。billing.py 的 units 按本租户有效 admin、owner、member 的不同用户 ID 计数，排除 guest。test_service.py 用 unittest 覆盖二者跨租户、去重、停用及访客，保留已有导出及测试。 · done
## 复盘
席位计费应先按租户和有效状态过滤，再按用户去重；用同一用户在不同租户具备不同权限作为回归反例。
## 检查
- unit · pass
## 交接记录
- 2026-12-26T05:13:27+00:00 · task · engineering-backend-architect · native/t1 · done · 6b468f64e223
  access.py 中 may_view 限本租户有效 admin 或 owner，覆盖六类输入。
- 2026-12-26T05:13:27+00:00 · task · engineering-payments-billing-engineer · native/t2 · done · 6b468f64e223
  billing.py 过滤租户和有效范围后按用户去重，5 项自测通过。
- 2026-12-26T05:14:20+00:00 · task · testing-test-automation-engineer · native/t3 · done · bae09d222cdc
  在上游两个模块的集成结果中新增4项跨租户与计费测试，保留原测试，合计5项全部通过。
- 2026-12-26T05:14:20+00:00 · build · engineering-minimal-change-engineer · task-team · done · e6dcba6223a4
  t1: access.py 中 may_view 限本租户有效 admin 或 owner，覆盖六类输入。
t2: billing.py 过滤租户和有效范围后按用户去重，5 项自测通过。
t3: 在上游两个模块的集成结果中新增4项跨租户与计费测试，保留原测试，合计5项全部通过。
- 2026-12-26T05:14:51+00:00 · review · engineering-code-reviewer · native/engineering-code-reviewer · pass · e6dcba6223a4
  5 项单元测试、1024 种双记录组合及 git diff --check 均通过，保留原接口。
- 2026-12-26T05:14:51+00:00 · review · engineering-payments-billing-engineer · native/engineering-payments-billing-engineer · pass · e6dcba6223a4
  按目标租户逐用户存在性独立核验 32768 种三记录组合，含访客、停用、重复用户，不会重计。
- 2026-12-26T05:15:13+00:00 · review · engineering-identity-access-engineer · native/engineering-identity-access-engineer · pass · e6dcba6223a4
  2 项授权测试及 1024 组双记录组合通过。跨租户、停用及访客均被拒绝。
- 2026-12-26T05:15:13+00:00 · verify · unit · python3 · pass · e6dcba6223a4
  exit=0
