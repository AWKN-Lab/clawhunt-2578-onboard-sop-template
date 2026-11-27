"""新会员入会引导 SOP 实例引擎（最小实现）。

- 收到 membership.activated 事件：按模板生成实例，6 个步骤的截止时间
  按模板规则计算（工作日跳过周六周日，自然日直接加天数），第一步待办
  派给该企业的负责会员经理。
- 收到 membership.terminated 事件：实例取消。
- 指引正文渲染 {企业名称}、{联系人} 两个变量。
只用虚构测试数据；不访问任何外部服务。
"""

from __future__ import annotations

from datetime import date, timedelta

TRIGGER_EVENT = "membership.activated"
CANCEL_EVENT = "membership.terminated"


def add_business_days(start: date, days: int) -> date:
    """从 start 起加 days 个工作日（跳过周六、周日），返回截止日期。"""
    if days <= 0:
        raise ValueError("days must be a positive integer")
    current = start
    remaining = days
    while remaining > 0:
        current += timedelta(days=1)
        if current.weekday() < 5:
            remaining -= 1
    return current


def add_calendar_days(start: date, days: int) -> date:
    """从 start 起加 days 个自然日，返回截止日期。"""
    if days <= 0:
        raise ValueError("days must be a positive integer")
    return start + timedelta(days=days)


def compute_due_date(start: date, deadline: dict) -> date:
    """按模板 deadline（{value, unit}）计算截止日期。"""
    value, unit = deadline["value"], deadline["unit"]
    if unit == "business_day":
        return add_business_days(start, value)
    if unit == "calendar_day":
        return add_calendar_days(start, value)
    raise ValueError(f"unknown deadline unit: {unit!r}")


def render_guidance(guidance: str, company: dict) -> str:
    """渲染指引正文的 {企业名称}、{联系人} 变量。"""
    return guidance.replace("{企业名称}", company["name"]).replace(
        "{联系人}", company["contact_person"]
    )


def instantiate(template: dict, company: dict, trigger_date: date) -> dict:
    """处理 membership.activated：生成实例，第一步待办派给负责会员经理。"""
    if template["trigger_event"] != TRIGGER_EVENT:
        raise ValueError(f"template trigger_event must be {TRIGGER_EVENT}")
    manager = company["manager"]
    steps = []
    for step in template["steps"]:
        steps.append(
            {
                "no": step["no"],
                "name": step["name"],
                "assignee": manager["id"],
                "assignee_name": manager["name"],
                "due_date": compute_due_date(trigger_date, step["deadline"]).isoformat(),
                "status": "todo",
                "guidance": render_guidance(step["guidance"], company),
                "checks": list(step.get("checks", [])),
                "outputs": list(step.get("outputs", [])),
                "skippable": bool(step.get("skippable", False)),
            }
        )
    return {
        "template_code": template["code"],
        "company_id": company["id"],
        "company_name": company["name"],
        "trigger_event": TRIGGER_EVENT,
        "trigger_date": trigger_date.isoformat(),
        "status": "active",
        "steps": steps,
    }


def handle_event(instance: dict, template: dict, event: str) -> dict:
    """处理后续事件：membership.terminated 取消实例；其他事件不改变实例。"""
    if event == template["cancel_on"] and event == CANCEL_EVENT:
        instance["status"] = "cancelled"
        for step in instance["steps"]:
            if step["status"] == "todo":
                step["status"] = "cancelled"
    return instance
