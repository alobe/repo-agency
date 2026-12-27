"""June billing for the subscription example. Charge integer yuan in this fixture."""

from pathlib import Path

HERE = Path(__file__).resolve().parent
DAYS = 30
DELTA = 90
OPTIONS = {"same_day": "当天起算", "next_day": "次日起算"}


def policy():
    rule = (HERE / "policy.txt").read_text(encoding="utf-8").strip()
    if rule not in OPTIONS:
        raise ValueError("请指定 same_day 或 next_day")
    return rule


def days(day, rule):
    if type(day) is not int or not 1 <= day <= DAYS or rule not in OPTIONS:
        raise ValueError("请核对升级日期和计费规则")
    return DAYS - day + (rule == "same_day")


def charge(day, rule=None):
    return days(day, policy() if rule is None else rule) * DELTA // DAYS
