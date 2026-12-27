"""Resolve decisions before planning. Connect numeric acceptance to actual check output.

This module never evaluates expressions or runs commands from a requirement. Only the
project's verification process can supply observations. Keep unselected proposals and
private source locations out of all worker briefs.
"""

import calendar
import json
import os
import re
import stat
import tempfile
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from unicodedata import normalize

from . import evidence, preview, project

# Unit recognition is deliberately conservative. For other units use an explicit
# assertion ("inventory = 5 items"), including the operator and unit.
_CURRENCY = {
    "元": "CNY",
    "人民币": "CNY",
    "人民币元": "CNY",
    "¥": "CNY",
    "RMB": "CNY",
    "CNY": "CNY",
    "$": "USD",
    "美元": "USD",
    "USD": "USD",
    "€": "EUR",
    "EUR": "EUR",
    "欧元": "EUR",
    "£": "GBP",
    "GBP": "GBP",
    "英镑": "GBP",
}
_AMOUNT = r"(?:CNY|RMB|USD|EUR|GBP|[¥€$£]|人民币元?|美元|欧元|英镑|元)"
_NUMBER = r"[-+]?(?:\d{1,3}(?:,\d{3}){1,6}|\d{1,18})(?:\.\d{1,8})?"
_PRICE = re.compile(
    rf"(?<![\d.])(?:(?P<num>{_NUMBER})\s*(?P<unit>{_AMOUNT})(?!素|数据)"
    rf"|(?P<prefix>{_AMOUNT})\s*(?P<val>{_NUMBER})(?!\d|\.\d))",
    re.I,
)
_METRIC = re.compile(
    rf"(?P<op><=|>=|≤|≥|==|=|<|>|不少于|至多|不超过|至少|等于|at least|at most)\s*"
    rf"(?P<num>{_NUMBER})\s*(?P<unit>[%\w°][%\w°/-]{{0,15}})(?=$|[\s。.!?,;，；])",
    re.I,
)
_OPERATORS = {
    "≤": "<=",
    "≥": ">=",
    "==": "=",
    "不少于": ">=",
    "至多": "<=",
    "不超过": "<=",
    "至少": ">=",
    "等于": "=",
    "at least": ">=",
    "at most": "<=",
}
_DATE = re.compile(
    r"(?:(\d{4})\s*年\s*)?(\d{1,2})\s*月\s*(\d{1,2})\s*[日号]|"
    r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+(\d{1,2})\b",
    re.I,
)
_SAME = re.compile(r"同日|当日|当天|(?<!不)含升级日|same[- ]day|on (?:the )?upgrade date", re.I)
_NEXT = re.compile(r"次日|翌日|第二天|次天|不含升级日|next[- ]day|following day|day after", re.I)
_BILL = re.compile(
    r"计费|起算|差价|应收|应补|金额|补款|收费|日费|账单|prorat|billing|\b(?:sur)?charges?\b", re.I
)
_MONTHLY = re.compile(r"月差价|每月差价|月费差额|monthly (?:difference|delta)", re.I)
_QUESTION = re.compile(
    r"^(?:[-*+]\s*)?(?:(?:问|问题|Q|Question)\s*[:：]\s*(.+)|"
    r"(?:关键问题|必须确认|阻塞问题|Required question|Blocking)\s*[:：]\s*(.+))$",
    re.I,
)
_MANDATORY = re.compile(r"^(?:\[|【)(?:关键|必答|阻塞|必须确认|required|blocking)(?:\]|】)\s*", re.I)
_REPLACES = re.compile(r"^(?:\[|【)(?:替换|replace)\s*[:：]?\s*([0-9,，、 ]+)(?:\]|】)\s*", re.I)


def _norm(text):
    return normalize("NFKC", text).strip()


def _number(raw):
    if type(raw) is Decimal and raw.is_finite() and -8 <= raw.adjusted() <= 17:
        raw = format(raw, "f")
    if type(raw) not in (str, int, float) or not re.fullmatch(_NUMBER, str(raw)):
        raise ValueError("数值应为有限十进制数，最多 18 位整数、8 位小数。")
    try:
        d = Decimal(str(raw).replace(",", ""))
    except InvalidOperation as exc:
        raise ValueError("无法识别实测数值。") from exc
    if d.adjusted() > 17:
        raise ValueError("最多 18 位整数。")
    return format(d.normalize(), "f") if d else "0"


def _unit(name):
    if not isinstance(name, str) or not re.fullmatch(r"[%\w°¥€$£][%\w°/-]{0,15}", _norm(name)):
        raise ValueError("请核对实测单位。")
    name = _norm(name)
    return _CURRENCY.get(name.upper(), name)


def _prices(text):
    return [
        (_number(m["num"] or m["val"]), _unit(m["unit"] or m["prefix"])) for m in _PRICE.finditer(_norm(text))
    ]


# A range needs two adjacent numeric endpoints. Words describing a date, a
# choice of payment channel or where a total is displayed are not endpoints.
_BOUNDS = re.compile(
    rf"{_NUMBER}\s*(?:{_AMOUNT})?\s*(?:至|到|或|~|–|—|-|to\b|or\b|and\b)\s*"
    rf"(?:{_AMOUNT}\s*)?{_NUMBER}",
    re.I,
)
_PRICE_RULE = re.compile(
    r"起算|开始计费|按天计费|计费起点|收取?差价|补差价|应收|应补|日费|"
    r"(?:收取?|补收?|补缴)\s*(?=[¥$€£+\d])|"
    r"prorat|bill(?:ing|ed)?\s+(?:starts?|from)|\b(?:sur)?charges?\b",
    re.I,
)
_WHEN = re.compile(
    r"(?:当天|次日|当日|翌日|第二天|次天|同日)(?:开始|起|是否|要|就|也|开始算)?"
    r"(?:计费|收费|起算|收取?差价|收取?费用|补差价)"
    r"|(?:same[- ]day|next[- ]day)\s+(?:billing|charge)"
    r"|(?:billing|charge) (?:starts? |from )?(?:on )?(?:the )?(?:upgrade date|day after|next day)",
    re.I,
)
_ASK_START = re.compile(
    r"(?:收取?差价|补差价|计费|收费|起算|哪天收|哪天算|哪一天算)(?:吗|呢|么)?\s*[?？]?$"
    r"|(?:bill|charge) (?:on )?(?:the )?(?:upgrade date|next day)\??$",
    re.I,
)


def _range(text):
    for match in _BOUNDS.finditer(text):
        # Exclude spans like 'from 2024 to 2025' elsewhere in a sentence.
        if (
            _AMOUNT_AT_END.search(text[: match.start()])
            or re.match(_AMOUNT, text[match.end() :].lstrip(), re.I)
            or _prices(match[0])
        ):
            return True
    return False


_AMOUNT_AT_END = re.compile(rf"(?:{_AMOUNT})\s*$", re.I)


def _billing_fact(text):
    """Use positive evidence of a billing decision, not just a shared day."""
    if _MONTHLY.search(text):
        return True
    if timing := _WHEN.search(text):
        # Require a complete timing predicate, e.g. "same day billing",
        # not an adjective in "same day billing notification".
        if _prices(text) or re.match(r"^(?:$|[,.;:?!。；、？]|吗|呢|么)", text[timing.end() :].lstrip()):
            return True
    if not _prices(text):
        return False
    return bool(
        _PRICE_RULE.search(text)
        or (_DATE.search(text) and re.search(r"(?:当天|次日|当日|翌日|同日)\s*[,，|]\s*[\d¥$€£]", text))
    )


def _replaceable(text):
    if not _billing_fact(text):
        return False
    if _MONTHLY.search(text) and len(_prices(text)) == 1:
        return False
    # Keep independent conditions, including multi-clause conditions that
    # mention billing only to describe *when* a separate action must happen.
    if _prices(text):
        return bool(
            (
                _DATE.search(text)
                or "月底" in text
                or "月末" in text
                or _SAME.search(text)
                or _NEXT.search(text)
            )
            and (_PRICE_RULE.search(text) or _WHEN.search(text))
        )
    return bool(
        (_SAME.search(text) or _NEXT.search(text))
        and (_ASK_START.search(text) or re.search(r"(?:same|next)[- ]day billing\.?$", text, re.I))
    )


# Only a recognisable, single billing assertion can be rewritten wholesale.
# If other words remain, the owner needs to split out the additional obligation.
_BILLING_WORDS = re.compile(
    r"订阅|升级|套餐|用户|应收取?|需收取?|应补缴?|补收|补缴|收取?|费用|需补|差价|"
    r"计费|收费|起算|月末|月底|生效|金额|开始|按|从|为|的|在|时|后|起|"
    r"\b(?:an?|the|on|from|for|upgrade|upgrades|subscription|bill|billing|fee|charge|surcharge|starts?)\b|"
    r"[\s,.;:。；、]",
    re.I,
)


def _check_rewrite(criteria, refs):
    for index, raw in enumerate(criteria, 1):
        text = _norm(raw)
        if index not in refs and not (_WHEN.search(text) and _billing_fact(text)):
            continue
        if _MONTHLY.search(text) and len(_prices(text)) == 1:
            continue
        residue = text
        for pattern in (_DATE, _PRICE, _MONTHLY, _WHEN, _SAME, _NEXT, _BILLING_WORDS):
            residue = pattern.sub(" ", residue)
        if residue.strip():
            raise ValueError(
                f"第 {index} 条还含有其他限定。请把起算日、应收金额与其他要求分行，确认后再重算。"
            )


def _billing_question(entry):
    question = _norm(entry["question"])
    return (
        not entry["required"]
        and not entry["choices"]
        and not entry["replaces"]
        and bool(
            (_SAME.search(question) or _NEXT.search(question))
            and _billing_fact(question)
            and _ASK_START.search(question)
        )
    )


def _spec(label, index):
    """Take the final amount of a clear assertion, never the monthly input."""
    text = _norm(label)
    if _prices(text) and _range(text):
        return None
    m = _METRIC.search(text)
    if m and not m["unit"][0].isdigit():
        op = m["op"].lower()
        return {
            "index": index,
            "label": label,
            "op": _OPERATORS.get(op, op),
            "value": _number(m["num"]),
            "unit": _unit(m["unit"]),
        }
    prices = _prices(text)
    if not prices:
        return None
    if len(prices) > 1 and (not _MONTHLY.search(text) or len(prices) != 2):
        return None
    if len(prices) == 1 and _MONTHLY.search(text) and not _DATE.search(text):
        return None
    value, unit = prices[-1]
    price = list(_PRICE.finditer(text))[-1]
    before, after = text[: price.start()].rstrip(), text[price.end() :].lstrip()
    op = "="
    if before.endswith(("不低于", "至少")) or after.startswith("以上"):
        op = ">="
    elif before.endswith(("不超过", "至多")) or after.startswith(("以下", "以内")):
        op = "<="
    return {"index": index, "label": label, "op": op, "value": value, "unit": unit}


def _lines(text):
    fenced = False
    for n, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if line.startswith(("```", "~~~")):
            fenced = not fenced
        elif not fenced and line:
            yield n, line


def _questions(text):
    section = False
    for n, line in _lines(text):
        if line.startswith("#"):
            section = bool(re.fullmatch(r"##\s*(?:待确认问题|开放问题|Open questions)", line, re.I))
        match = _QUESTION.fullmatch(line)
        if match:
            yield n, match[1] or match[2], bool(match[2])
        elif section and re.match(r"^[-*+]\s+", line):
            yield n, line[1:].strip(), False


def _indexes(raw, total):
    if (
        not isinstance(raw, list)
        or len(raw) > total
        or any(type(i) is not int or not (1 <= i <= total) for i in raw)
        or len(set(raw)) != len(raw)
    ):
        raise ValueError("替换的验收条件已变化，请重新核对。")
    return sorted(raw)


def _question(raw, forced, total):
    required = forced or bool(_MANDATORY.match(raw))
    body = _MANDATORY.sub("", raw)
    target = _REPLACES.match(body)
    refs = []
    if target:
        refs = _indexes([int(n) for n in re.findall(r"\d+", target[1])], total)
        body = body[target.end() :]
    parts = [part.strip() for part in body.replace("｜", "|").split("|")]
    if any(not p or len(p) > 600 for p in parts) or len(parts) > 13:
        raise ValueError("请精简问题和选项，每项最多 600 字、12 个候选项。")
    choices = [{"value": p, "label": p, "criteria": [p]} for p in dict.fromkeys(parts[1:])]
    return {
        "id": "q:" + parts[0],
        "question": parts[0],
        "choices": choices,
        "required": required,
        "replaces": refs,
        "sources": [],
    }


def _date(text):
    m = _DATE.search(text)
    if not m:
        return None
    year = int(m[1]) if m[1] else None
    month = (
        int(m[2])
        if m[2]
        else "jan feb mar apr may jun jul aug sep oct nov dec".split().index(m[4].lower()) + 1
    )
    start = int(m[3] or m[5])
    if not 1 <= month <= 12 or (month == 2 and not year):
        return None
    days = calendar.monthrange(year or 2001, month)[1]
    return (month, start, days) if 1 <= start <= days else None


def _rate(lines, dates):
    """Use one explicit monthly difference or a consistent, exact daily price."""
    month, _, end = dates[0]
    if any((m, days) != (month, end) for m, _, days in dates):
        raise ValueError("发现不同账期，请将每个账期的起算规则分开确认。")
    monthly = set()
    observations = set()
    for text in lines:
        p = _prices(text)
        if not p:
            continue
        if _MONTHLY.search(text):
            monthly.add((Decimal(p[0][0]) / end, p[0][1]))
            if len(p) == 1:
                continue
        when = _date(text)
        same = bool(_SAME.search(text))
        if when not in dates or same == bool(_NEXT.search(text)):
            continue
        if len(list(_DATE.finditer(text))) != 1 or len(p) > 1 + bool(_MONTHLY.search(text)):
            raise ValueError("每行只写一个升级日期和对应金额，请分行确认。")
        count = end - when[1] + int(same)
        observations.add((count, Decimal(p[-1][0]), p[-1][1]))
    candidates = monthly or {(price / n, u) for n, price, u in observations if n and price > 0}
    if not candidates:
        return None
    if len(candidates) != 1:
        raise ValueError("资料的日费或币种不一致，请核对月差价和起算日期。")
    rate, unit = candidates.pop()
    if not monthly and rate != rate.quantize(Decimal("0.01")):
        raise ValueError("暂时算不出精确日费，请提供月差价。")
    for count, amount, label in observations:
        if unit != label or (rate * count).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) != amount:
            raise ValueError("示例金额与计费日数不符，请核对月差价、日期和金额。")
    return rate, unit


def _billing_choices(lines, english=False, replace_money=False):
    dates = sorted(
        {
            d
            for line in lines
            if (d := _date(line))
            and _prices(line)
            and not (_MONTHLY.search(line) and len(_prices(line)) == 1)
        }
    )
    if not dates:
        dates = sorted({d for line in lines if (d := _date(line))})
    rate = _rate(lines, dates) if dates else None
    if replace_money and not rate:
        raise ValueError("缺少计算依据，无法替换原金额。请注明完整日期、月差价或起算日对应的金额。")
    answers = []
    for value, include in (("same_day", True), ("next_day", False)):
        label = (
            ("Bill from the upgrade date" if include else "Bill from the next day")
            if english
            else ("升级当天开始计费" if include else "升级次日开始计费")
        )
        items = [label]
        if rate:
            month, _, end = dates[0]
            daily, unit = rate
            items = []
            for day in sorted({d[1] for d in dates} | {end}):
                amount = (daily * (end - day + int(include))).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                )
                money = _number(amount)
                if english:
                    items.append(f"{label}. {calendar.month_name[month]} {day} charge {money} {unit}")
                else:
                    items.append(
                        f"{label}，{month} 月 {day} 日应补 {money} {'元' if unit == 'CNY' else unit}"
                    )
        answers.append({"value": value, "label": label, "criteria": items})
    return answers


def _billing(request, criteria, files, questions):
    lines = [("需求", line) for _, line in _lines(request)] + [
        (f"条件 {i}", c) for i, c in enumerate(criteria, 1)
    ]
    for f in files:
        lines.extend((f"{f['name']} · {n}", line) for n, line in _lines(f.get("text", "")))
    if not any(_BILL.search(line) for _, line in lines):
        return None
    relevant = [(name, _norm(line)) for name, line in lines if _billing_fact(_norm(line))]
    texts = [line for _, line in relevant]
    if not (any(_SAME.search(t) for t in texts) and any(_NEXT.search(t) for t in texts)):
        return None
    refs = [i for i, c in enumerate(criteria, 1) if _replaceable(_norm(c))]
    for key, entry in list(questions.items()):
        if _billing_question(entry):
            del questions[key]
    en = not re.search(r"[\u4e00-\u9fff]", request + "".join(criteria))
    choices = _billing_choices(texts, en, any(_prices(criteria[i - 1]) for i in refs))
    return {
        "id": "billing-start",
        "question": "When should billing start?" if en else "升级当天收差价吗？",
        "required": True,
        "choices": choices,
        "replaces": refs,
        "sources": list(
            dict.fromkeys(name for name, line in relevant if _SAME.search(line) or _NEXT.search(line))
        ),
    }


def _incompatible(criteria, targets):
    """Group distinct outcomes for otherwise identical metric assertions."""
    groups = {}
    for i, c in enumerate(criteria, 1):
        spec = _spec(c, i)
        if not spec or spec["op"] != "=" or i in targets:
            continue
        key = _PRICE.sub("#", _norm(c)) if _prices(c) else _METRIC.sub("#", _norm(c))
        group = groups.setdefault((re.sub(r"\s", "", key).casefold(), spec["unit"]), {})
        group[i] = spec
    for group in groups.values():
        if len({r["value"] for r in group.values()}) < 2:
            continue
        yield {
            "id": "metric:" + project.digest(project.encode(group))[:16],
            "question": "互斥条件，哪一条生效？",
            "required": True,
            "replaces": list(group),
            "sources": [f"条件 {i}" for i in group],
            "choices": [
                {"label": r["label"], "value": str(i), "criteria": [r["label"]]} for i, r in group.items()
            ],
        }


def suggest(request, criteria, files=()):
    """Return all decisions with source locations, never silently truncate a list."""
    if (
        not isinstance(request, str)
        or not isinstance(criteria, (list, tuple))
        or not all(isinstance(c, str) for c in criteria)
    ):
        raise ValueError("请检查需求文本和验收条件列表。")
    questions = {}
    for f in [{"name": "需求", "text": request}, *files]:
        for n, body, forced in _questions(f.get("text", "")):
            item = _question(body, forced, len(criteria))
            row = questions.setdefault(item["id"], item)
            row["required"] |= item["required"]
            row["sources"].append(f"{f['name']} · {n}")
            if item["replaces"] != row["replaces"] or item["choices"] != row["choices"]:
                raise ValueError("不同资料中同一问题的选项或关联条件不一致，请核对原件。")
    billing = _billing(request, criteria, files, questions)
    out = ([billing] if billing else []) + list(questions.values())
    out.extend(_incompatible(criteria, {i for entry in out for i in entry["replaces"]}))
    if len(out) > 256:
        raise ValueError("待确认问题超过 256 项，请先拆分需求，未创建迭代。")
    return out


def _single(v, n):
    if not isinstance(v, str) or len(v) > n or any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in v):
        raise ValueError(f"请填写不超过 {n} 字的单行内容。")
    return v.strip()


def draft(decisions, criteria):
    """Validate user-supplied fields even for unstarted backlog items."""
    if decisions is None:
        return []
    if not isinstance(decisions, list) or len(decisions) > 256:
        raise ValueError("请使用不超过 256 项的决策列表。")
    items = []
    ids = set()
    for item in decisions:
        if not isinstance(item, dict):
            raise ValueError("请核对产品决策。")
        key = _single(item.get("id", ""), 640)
        if not key or key in ids or not isinstance(item.get("optional", False), bool):
            raise ValueError("问题编号缺失、重复或可选状态无效。")
        ids.add(key)
        question = _single(item.get("question", ""), 600)
        answer = _single(item.get("answer", ""), 600)
        new = dict(id=key, question=question, answer=answer, optional=item.get("optional", False))
        if "replaces" in item:
            new["replaces"] = _indexes(item["replaces"], len(criteria))
        items.append(new)
    return items


_FEBRUARY = re.compile(r"(平年|闰年)\s*(?:2|二)\s*月")
_SEPARATOR = re.compile(r"[,;。；]")


def _date_prices(label):
    """Split only distinct explicit dates. Leave ambiguous amounts for the ordinary rejection path."""
    text = _norm(label)
    prices = list(_PRICE.finditer(text))
    if len(prices) < 2 or _MONTHLY.search(text) or _range(text):
        return [label]
    display = label.strip() if len(label.strip()) == len(text) else text
    seen = set()
    items = []
    start = 0
    shared = ""
    for i, amount in enumerate(prices):
        # Find separators BETWEEN prices, never the commas inside a number.
        end = len(text)
        if i + 1 < len(prices):
            split = _SEPARATOR.search(text, amount.end(), prices[i + 1].start())
            if not split:
                return [label]
            end = split.start()
        prefix = text[start : amount.start()]
        dates = list(_DATE.finditer(prefix)) + list(_FEBRUARY.finditer(prefix))
        if len(dates) != 1 or re.search(r"或(?:者)?|\bor\b", prefix, re.I):
            return [label]
        date = dates[0]
        key = _date(prefix) if date.re is _DATE else date[1]
        if not key or key in seen:
            return [label]
        seen.add(key)
        if not i:
            delimiters = list(_SEPARATOR.finditer(prefix[: date.start()]))
            if delimiters:
                shared = display[: delimiters[-1].end()]
        clause = display[start:end].strip()
        items.append(clause if not i else shared + clause)
        start = end + 1
    return items


def resolve(request, criteria, decisions=None, files=()):
    """Recompute all proposals from trusted inputs before admitting any write."""
    questions = {q["id"]: q for q in suggest(request, criteria, files)}
    original = list(criteria)
    replies = {r["id"]: r for r in draft(decisions, original)}
    for key, row in replies.items():
        if key in questions:
            continue
        if not key.startswith("manual:") or not row["question"]:
            raise ValueError("资料或问题已变化，请刷新后确认。")
        questions[key] = dict(
            id=key,
            question=row["question"],
            choices=[],
            required=not row["optional"],
            replaces=[],
            sources=["手动添加"],
        )
    accepted = []
    additions = []
    replaced = set()
    for key, q in questions.items():
        reply = replies.get(key, {"optional": not q["required"], "answer": ""})
        answer = reply["answer"]
        if not answer and (q["required"] or not reply["optional"]):
            raise ValueError("请先确认关键问题：" + q["question"])
        refs = reply.get("replaces", q["replaces"])
        if q["replaces"] and refs != q["replaces"]:
            raise ValueError("待替换条款已变化，请重新确认。")
        derived = []
        if answer:
            if key == "billing-start":
                _check_rewrite(original, refs)
            if q["choices"]:
                chosen = next((opt for opt in q["choices"] if opt["value"] == answer), None)
                if not chosen:
                    raise ValueError("请从已列出的方案中选一项。")
                derived = chosen["criteria"]
            else:
                derived = [answer]
            if replaced.intersection(refs):
                raise ValueError("同一条款不能被多个决策分别改写，请先合并决议。")
            replaced.update(refs)
            additions.extend(derived)
        accepted.append(
            dict(
                id=key,
                question=q["question"],
                answer=answer,
                optional=reply["optional"] and not q["required"],
                replaces=refs,
            )
        )
    resolved = list(dict.fromkeys([c for i, c in enumerate(original, 1) if i not in replaced] + additions))
    expanded = [item for label in resolved for item in _date_prices(label)]
    if (accepted or expanded != resolved) and len(expanded) > 24:
        raise ValueError("展开后验收条件超过 24 条，请合并或拆分需求。")
    resolved = expanded
    if list(_incompatible(resolved, set())):
        raise ValueError("仍有相互冲突的验收条件，请指定答案替换原条款。")
    specs = []
    for i, c in enumerate(resolved, 1):
        spec = _spec(c, i)
        if spec:
            specs.append(spec)
        elif _prices(c) and (_range(_norm(c)) or len(_prices(c)) > 1):
            raise ValueError(f"第 {i} 条包含金额区间或多个结果，请拆成单独的金额条件并注明比较符。")
    contract = {}
    if accepted or specs:
        contract = {
            "original": original,
            "decisions": accepted,
            "specs": specs,
            "sources": {k: item["sources"] for k, item in questions.items()},
        }
    return resolved, contract


def restore_active_specs(state):
    """Restore clear missing expectations without touching closed records or replaying old decisions."""
    if "delivery" not in state or state.get("closed"):
        return
    contract = state.get("requirements", {})
    known = {item["index"] for item in contract.get("specs", [])}
    missing = []
    for index, label in enumerate(state["criteria"], 1):
        if index not in known and _prices(label) and (spec := _spec(label, index)):
            missing.append(spec)
    if missing:
        contract.setdefault("original", list(state["criteria"]))
        contract.setdefault("decisions", [])
        contract.setdefault("sources", {})
        contract["specs"] = sorted([*contract.get("specs", []), *missing], key=lambda item: item["index"])
        state["requirements"] = contract


def _satisfies(spec, value):
    a, b = Decimal(value), Decimal(spec["value"])
    return {"=": a == b, "<": a < b, ">": a > b, "<=": a <= b, ">=": a >= b}[spec["op"]]


def _read_result(path):
    """Bound untrusted result files and reject ambiguous JSON."""
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > 65536 or info.st_nlink != 1:
        raise ValueError
    flags = (
        os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
    )
    with os.fdopen(os.open(path, flags), "rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            raise ValueError
        raw = f.read(65537)
    if len(raw) > 65536:
        raise ValueError

    def pairs(fields):
        out = dict(fields)
        if len(out) != len(fields):
            raise ValueError
        return out

    return json.loads(raw.decode("utf-8-sig"), parse_float=Decimal, object_pairs_hook=pairs)


def _metrics(path, specs):
    if not path.exists() and not path.is_symlink():
        return []
    entries = _read_result(path)
    if not isinstance(entries, list) or not 1 <= len(entries) <= len(specs):
        raise ValueError
    by_index = {x["index"]: x for x in specs}
    measurements = {}
    for item in entries:
        if not isinstance(item, dict) or set(item) != {"index", "unit", "value"}:
            raise ValueError
        i = item["index"]
        if type(i) is not int or i not in by_index or i in measurements:
            raise ValueError
        unit = _unit(item["unit"])
        value = _number(item["value"])
        spec = by_index[i]
        measurements[i] = {
            "index": i,
            "unit": unit,
            "value": value,
            "ok": unit == spec["unit"] and _satisfies(spec, value),
        }
    return list(measurements.values())


def verify(command, root, timeout, event, s, files):
    """Checks may emit metrics. A missing metric blocks acceptance, not unrelated checks."""
    specs = s.get("requirements", {}).get("specs", [])
    with tempfile.TemporaryDirectory(prefix="agency-results-") as tmp:
        path = Path(tmp) / "observations.json"
        artifact = Path(tmp) / "preview.json"
        env = dict(os.environ, REPO_AGENCY_PREVIEW=str(artifact))
        for key in ("REPO_AGENCY_RESULTS", "REPO_AGENCY_SPECS"):
            env.pop(key, None)
        if specs:
            env.update(REPO_AGENCY_RESULTS=str(path), REPO_AGENCY_SPECS=json.dumps(specs, ensure_ascii=False))
        evidence.check(command, root, timeout, event, env=env)
        try:
            if artifact.exists() or artifact.is_symlink():
                event["preview"] = preview.receipt(root, _read_result(artifact), files)
        except (OSError, TypeError, ValueError, RecursionError, InvalidOperation):
            event["note"] = "预览回执无效，请核对候选文件及其 SHA-256 内容摘要。"
            return
        if not specs:
            return
        try:
            rows = _metrics(path, specs)
        except (OSError, TypeError, ValueError, RecursionError, InvalidOperation):
            event["note"] = "实测文件无效，请用 UTF-8 JSON 列表，逐项提供 index、unit 和 value。"
            return
        if rows:
            event["measurements"] = rows
            wrong = [str(r["index"]) for r in rows if not r["ok"]]
            if wrong:
                event["note"] = "第 " + "、".join(wrong) + " 条实测值或单位与预期不符。"


def measurement(s, index, candidate):
    spec = next((r for r in s.get("requirements", {}).get("specs", []) if r["index"] == index), None)
    if not spec:
        return {}
    result = {"spec": spec, "measurement": None}
    # A newer run of the same check supersedes its output even on failure or omission.
    seen = set()
    for event in reversed(s["events"]):
        if event["kind"] == "build":
            break
        if event["kind"] != "verify" or event["name"] in seen:
            continue
        seen.add(event["name"])
        if event["candidate"] != candidate:
            continue
        for row in event.get("measurements", []):
            if row["index"] == index:
                current = {
                    **row,
                    "check": event["name"],
                    "time": event["time"],
                    "command_digest": event["command_digest"],
                    "candidate": candidate,
                    "ok": event["outcome"] == "pass"
                    and row["unit"] == spec["unit"]
                    and _satisfies(spec, row["value"]),
                }
                if result["measurement"] is None or not current["ok"]:
                    result["measurement"] = current
    return result


def _assert_consistent(text, value, unit, *, required=False):
    if unit in _CURRENCY.values():
        amounts = _prices(text)
    else:
        amounts = [
            (_number(m[1]), unit)
            for m in re.finditer(rf"(?<![\d.])({_NUMBER})\s*{re.escape(unit)}(?![a-zA-Z0-9])", _norm(text))
        ]
    if any(number != value or label != unit for number, label in amounts) or (required and not amounts):
        raise ValueError(f"结果必须与版本实测一致，请填写 {value} {unit}。")


def check_record(s, row, current):
    if row["outcome"] != "pass":
        return
    index = row["index"]
    item = current["rows"][index - 1]
    spec = item.get("spec")
    if spec:
        sample = item.get("measurement")
        if not sample or not sample["ok"]:
            raise ValueError(f"第 {index} 条缺少匹配的项目实测，请运行检查并输出 REPO_AGENCY_RESULTS。")
        _assert_consistent(row["actual"], sample["value"], sample["unit"], required=True)
    else:
        # Upgraded historical iterations may carry monetary expectations but no contract.
        legacy = _spec(s["criteria"][index - 1], index)
        if legacy and legacy["op"] == "=":
            _assert_consistent(row["actual"], legacy["value"], legacy["unit"], required=True)


def check_packet(s, packet, current):
    for row in packet["items"]:
        index = row["index"]
        item = current["rows"][index - 1]
        sample = item.get("measurement")
        spec = item.get("spec")
        if spec:
            if not sample or not sample["ok"]:
                raise ValueError(f"第 {index} 条缺少本版本实测，不能交付。")
            _assert_consistent(row["result"], sample["value"], sample["unit"], required=True)
            price = _spec(row["text"], index)
            if price and any(price[k] != spec[k] for k in ("unit", "op", "value")):
                raise ValueError(f"第 {index} 条对外预期与验收条件不一致。")
        else:
            observed = _prices(item["actual"])
            if len(set(observed)) == 1:
                value, unit = observed[0]
                _assert_consistent(row["result"], value, unit)
            expected = _spec(s["criteria"][index - 1], index)
            if expected and expected["op"] == "=":
                _assert_consistent(row["result"], expected["value"], expected["unit"], required=True)
