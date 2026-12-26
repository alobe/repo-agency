"""Project-independent role contracts. No tool or write grants from upstream prose."""

from functools import cache
from importlib.resources import files
import json

# Each default writer has a repository deliverable and a way to check it.
# This is a closed set. A new upstream file cannot quietly expand authority.
WRITERS = {
    "engineering-minimal-change-engineer": "先复现问题，限制变更范围。用同一输入比较改动前后结果，列出保留的原有行为。",
    "engineering-backend-architect": "明确事务边界和状态转换。构造并发、重复请求、部分失败，核对持久化结果和外部副作用次数。",
    "engineering-identity-access-engineer": "列出主体、租户、资源与操作的允许矩阵。覆盖无权限、越租户和角色撤销后的服务端拒绝路径。",
    "engineering-payments-billing-engineer": "按最小货币单位对账。核对舍入时点、账期边界、退款和重复回调，证明一次业务只记一次账。",
    "engineering-api-platform-engineer": "对照现有调用方检查兼容性。给出合法、无效、缺参和重试请求的状态码、响应形状和副作用。涉及回调时先送新版再送旧版，再重放新版，核对最终状态与副作用次数。",
    "engineering-frontend-developer": "还原真实操作顺序，覆盖加载、空、错误、恢复、键盘和窄屏状态。附交互断言或实测截图。",
    "engineering-i18n-engineer": "检查缺失译文回退、复数、长文本和时区切换。给出至少两个区域设置的同一输入输出。",
    "engineering-database-reliability-engineer": "限定为迁移和恢复脚本。在临时数据集演练旧版兼容、重复执行、回填断点与恢复，核对行数和约束。",
    "engineering-devops-automator": "只改项目构建或流水线文件，用本机静态检查或隔离构建核对失败分支及回退步骤。不可触发真实部署。",
    "engineering-technical-writer": "从干净目录跟随文档操作，逐条核对参数、预期输出与版本。注明无法验证的示例。",
    "testing-test-automation-engineer": "给每项关键验收匹配一个能失败的断言。记录修复前失败、修复后通过的同一测试及跳过项。",
    "engineering-data-engineer": "用合成数据核对数据契约、缺失值和重复事件。对比输入输出数量，证明失败重跑不会重复写入。",
    "engineering-mobile-app-builder": "覆盖前后台切换、断网重试、返回栈和权限拒绝。注明实际运行的平台、尺寸和未覆盖设备。",
    "engineering-search-relevance-engineer": "对固定查询集比较排名和召回，检查空结果、租户过滤、拼写变体和索引延迟。",
    "engineering-realtime-collaboration-engineer": "构造断线重连、并发编辑、重复和乱序消息，核对最终版本收敛、授权和冲突恢复。",
    "engineering-rag-pipeline-engineer": "使用脱敏固定语料，检查租户过滤、来源可追溯性、无答案和索引更新。分开报告检索与生成误差。",
    "engineering-developer-tooling-engineer": "在干净项目中验证安装、二次执行、错误退出码、用户配置保留与回滚，覆盖带空格的路径。",
}

CHECKS = {
    "engineering-code-reviewer": "从差异反推可能回归的调用方。每项发现给出文件位置、触发条件、预期与实测，分清阻塞问题和建议。",
    "engineering-privacy-engineer": "追踪采集、存储、查询、导出、日志与删除路径，按接收方比对字段和保留期限。使用合成数据。",
    "security-appsec-engineer": "说明信任边界和最小权限。检查失败时是否拒绝操作、是否泄露内部信息及敏感日志，使用本地合成样例。",
    "testing-accessibility-auditor": "仅用键盘走通主流程，核对焦点归位、可访问名称、错误关联和状态播报。区分自动检测和人工验证。",
    "testing-performance-benchmarker": "固定环境、数据量、并发与预热，比较基线与改动的样本数、延迟分位数、错误率和资源消耗。",
    "testing-api-tester": "以独立调用方身份核对返回值和状态变化，列出正常、边界、重复请求及不兼容变更的实际结果。",
    "engineering-sre": "从用户可见的失败反推告警和恢复路径。核对指标、阈值、检测延迟和恢复信号，不触碰生产环境。",
    "specialized-model-qa": "用固定匿名样本比较基线。覆盖无答案、错误引用、越权数据和退化样例，区分规则校验与主观判断。",
    "product-manager": "写清用户、要完成的事、范围外行为与成功条件。对冲突或缺失的业务规则给出待决项，不擅自代签。",
    "engineering-software-architect": "比较可行方案的兼容性、权限边界、迁移与回退成本。用现有依赖和调用方佐证取舍。",
    "testing-reality-checker": "按原始验收标准独立复现关键操作。明确哪些通过、失败、没有可用环境，未验证项不能判通过。",
    "testing-evidence-collector": "逐条对照原始验收、候选版本、复现命令和可观察结果。指出陈旧、缺失或只来自实现者自述的证据。",
}


DIVISIONS = {
    "engineering": "从接口或数据流定位改动，给出会使方案失败的输入、回归断言和恢复条件。",
    "design": "以真实任务路径核对正常、空、失败及恢复状态，说明设备、输入方式和用户能观察到的反馈。",
    "security": "只读复核授权范围内的架构、配置与已有防护证据。禁止主动探测、访问凭据或攻击真实目标。",
    "testing": "复核样本选择、预期、实际结果和可复现步骤，区分通过、失败与未覆盖。",
    "product": "对应到用户任务、成功条件与反例，区分既定需求、推断和待决策项。",
    "project-management": "逐项核对责任人、依赖、交付凭据和阻塞条件，不改工单或联系外部人员。",
    "specialized": "用已授权的项目资料定位事实依据和例外，指出需要复核的专业判断。禁止代办业务、操作外部系统或再委派。",
    "support": "用脱敏案例核对问题复现、服务边界、升级条件和用户可核实的解决结果，不对外回复。",
    "finance": "只用合成或脱敏账目核对计算口径、日期、币种和差异，禁止付款、交易和任何外部操作。",
    "healthcare": "仅用脱敏资料复核信息来源、适用范围与缺失证据。需要专业人员判断的内容须明确留待复核。",
    "sales": "区分可核实需求、客户承诺与推断，按证据列出下一项待确认事实，禁止对外联系或报价。",
    "marketing": "区分原始数据和推断，说明受众、指标分母、比较周期和混杂因素，禁止发布或外联。",
    "paid-media": "核对归因窗口、成本口径、样本量与对照组，禁止投放或调整外部预算。",
    "academic": "给出资料出处、假设和替代解释，标明证据不能支持的推论。",
    "research": "逐条注明主张的来源、证据强度、局限及相反发现。",
    "gis": "明确坐标系、尺度、采集时间与边界误差，用已知地点或样本验证结果。",
    "game-development": "核对初始状态、输入序列、帧率或设备条件、失败与恢复行为，给出可重现测试。",
    "spatial-computing": "区分真机与模拟器证据，核对空间尺度、输入反馈、性能和舒适性限制。",
}


@cache
def guides():
    return json.loads(files("repo_agency").joinpath("data/role-guides.json").read_text(encoding="utf-8"))


@cache
def signature():
    from . import project

    return project.digest(project.encode([guides(), WRITERS, CHECKS, DIVISIONS]))


def guide(rid):
    row = guides().get(rid)
    if not row or not row.get("label") or not row.get("evidence"):
        raise ValueError(f"内置角色 {rid} 缺少职责或验收指引，请核对安装包。")
    return row


def brief(root, rid):
    """Keep the original Markdown accessible via role, never inject an upstream procedure."""
    from . import roles

    meta = roles._bundled().get(rid)
    if meta is None:
        return roles.role_body(root, rid)
    row = guide(rid)
    method = WRITERS.get(rid) or CHECKS.get(rid) or DIVISIONS[meta["division"]]
    return "\n".join(
        x
        for x in (
            f"{row['label']} · {meta['name']}",
            "专业核对 · " + row["evidence"],
            method,
            "仅核对与本次需求有关的内容。缺少工具、权限或样本时列为未验证，不得假设已经执行。",
        )
        if x
    )
