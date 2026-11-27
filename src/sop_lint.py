"""SOP 模板 lint（sop-lint 最小实现）。

校验 sop/templates/onboard.json 这类模板配置：必填字段、步骤编号连续、
截止时间规则、变量白名单、可跳过步骤须要求填原因。只做纯本地校验，
不访问任何外部服务；只用虚构测试数据。
"""

from __future__ import annotations

import json
from pathlib import Path

ALLOWED_VARIABLES = {"{企业名称}", "{联系人}"}
ALLOWED_UNITS = {"business_day", "calendar_day"}
TOP_REQUIRED = {
    "code",
    "name",
    "trigger_event",
    "cancel_on",
    "bind_object",
    "owner_role",
    "steps",
}
STEP_REQUIRED = {"no", "name", "owner_role", "deadline", "guidance"}


def _is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def lint_template(data: dict) -> list[str]:
    """返回错误列表；空列表表示 lint 通过。"""
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["SOP_LINT_NOT_OBJECT: template must be a JSON object"]
    for field in sorted(TOP_REQUIRED):
        if field not in data or data[field] in (None, "", []):
            errors.append(f"SOP_LINT_MISSING_FIELD: {field}")
    if "trigger_event" in data and not isinstance(data["trigger_event"], str):
        errors.append("SOP_LINT_BAD_TRIGGER: trigger_event must be a string")
    if "cancel_on" in data and data.get("cancel_on") == data.get("trigger_event"):
        errors.append("SOP_LINT_SAME_EVENT: cancel_on must differ from trigger_event")
    steps = data.get("steps")
    if not isinstance(steps, list):
        errors.append("SOP_LINT_NO_STEPS: steps must be a non-empty list")
        return errors
    if not steps:
        errors.append("SOP_LINT_NO_STEPS: steps must be a non-empty list")
        return errors
    for index, step in enumerate(steps):
        tag = f"step {index + 1}"
        if not isinstance(step, dict):
            errors.append(f"SOP_LINT_NOT_OBJECT: {tag} must be an object")
            continue
        for field in sorted(STEP_REQUIRED):
            if field not in step or step[field] in (None, ""):
                errors.append(f"SOP_LINT_MISSING_FIELD: {tag}.{field}")
        if step.get("no") != index + 1:
            errors.append(
                f"SOP_LINT_BAD_ORDER: {tag}.no must be {index + 1}, got {step.get('no')!r}"
            )
        deadline = step.get("deadline")
        if isinstance(deadline, dict):
            value, unit = deadline.get("value"), deadline.get("unit")
            if not _is_int(value) or value <= 0:
                errors.append(
                    f"SOP_LINT_BAD_DEADLINE: {tag}.deadline.value must be a positive integer"
                )
            if unit not in ALLOWED_UNITS:
                errors.append(
                    f"SOP_LINT_BAD_DEADLINE: {tag}.deadline.unit must be one of {sorted(ALLOWED_UNITS)}"
                )
        elif "deadline" in step:
            errors.append(f"SOP_LINT_BAD_DEADLINE: {tag}.deadline must be an object")
        guidance = step.get("guidance")
        if isinstance(guidance, str):
            for token in ("{", "}"):
                if guidance.count(token) % 2 != 0:
                    errors.append(f"SOP_LINT_BAD_VARIABLE: {tag}.guidance has unbalanced braces")
            import re

            for var in re.findall(r"\{[^}]*\}", guidance):
                if var not in ALLOWED_VARIABLES:
                    errors.append(
                        f"SOP_LINT_BAD_VARIABLE: {tag}.guidance uses unknown variable {var}"
                    )
        if step.get("skippable") and not step.get("skip_reason_required"):
            errors.append(
                f"SOP_LINT_SKIP_NO_REASON: {tag} is skippable but skip_reason_required is not set"
            )
        checks = step.get("checks")
        if checks is not None and (not isinstance(checks, list) or not checks):
            errors.append(f"SOP_LINT_BAD_CHECKS: {tag}.checks must be a non-empty list")
    return errors


def load_template(path: str | Path) -> dict:
    """读模板 JSON 并做 lint；不通过时抛 ValueError（附全部错误）。"""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    errors = lint_template(data)
    if errors:
        raise ValueError("sop-lint failed:\n" + "\n".join(errors))
    return data


def import_template(path: str | Path) -> dict:
    """导入并发布：lint 通过即返回可发布结果；不通过时抛 ValueError。"""
    data = load_template(path)
    return {"publishable": True, "code": data["code"], "steps": len(data["steps"])}
