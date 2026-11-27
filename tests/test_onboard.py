"""新会员入会引导 SOP 模板的集成测试：逐条对照平台验收标准。

AC1 sop-lint 检查通过，导入后可以成功发布
AC2 发送虚构的 membership.activated 事件后生成实例，第一步待办派给企业的负责会员经理
AC3 6 个步骤的截止时间计算结果与本单列表一致（测试）
AC4 发送 membership.terminated 事件后实例被取消（测试）
只用虚构测试数据。
"""

from __future__ import annotations

import copy
import json
from datetime import date
from pathlib import Path

import pytest

from conftest import (
    COMPANY,
    EXPECTED_DUE_DATES,
    TEMPLATE_PATH,
    TRIGGER_FRIDAY,
    TRIGGER_MONDAY,
)
from src.onboard import (
    add_business_days,
    compute_due_date,
    handle_event,
    instantiate,
    render_guidance,
)
from src.sop_lint import import_template, lint_template, load_template


@pytest.fixture(scope="module")
def template():
    return load_template(TEMPLATE_PATH)


@pytest.fixture(scope="module")
def raw_template():
    return json.loads(Path(TEMPLATE_PATH).read_text(encoding="utf-8"))


@pytest.fixture()
def instance(template):
    return instantiate(template, copy.deepcopy(COMPANY), TRIGGER_MONDAY)


# ---- AC1：sop-lint 检查通过，导入后可以成功发布 ----


def test_ac1_sop_lint_passes(raw_template):
    assert lint_template(raw_template) == []


def test_ac1_import_publishable():
    result = import_template(TEMPLATE_PATH)
    assert result == {"publishable": True, "code": "onboard", "steps": 6}


def test_ac1_template_trigger_and_cancel(template):
    assert template["trigger_event"] == "membership.activated"
    assert template["cancel_on"] == "membership.terminated"
    assert template["bind_object"] == "company"
    assert template["owner_role"] == "会员经理"


def test_ac1_lint_rejects_bad_template(raw_template):
    bad = copy.deepcopy(raw_template)
    bad["steps"][0]["deadline"]["unit"] = "hour"
    assert lint_template(bad)
    bad2 = copy.deepcopy(raw_template)
    bad2["steps"][4]["skip_reason_required"] = False
    assert any("SKIP_NO_REASON" in e for e in lint_template(bad2))
    bad3 = copy.deepcopy(raw_template)
    bad3["steps"][0]["guidance"] = "联系{未知变量}处理"
    assert any("BAD_VARIABLE" in e for e in lint_template(bad3))
    bad4 = copy.deepcopy(raw_template)
    bad4["steps"][1]["no"] = 9
    assert any("BAD_ORDER" in e for e in lint_template(bad4))


def test_ac1_load_template_raises_on_bad_template(raw_template, tmp_path):
    bad = copy.deepcopy(raw_template)
    bad["steps"][0]["deadline"]["unit"] = "hour"
    bad_path = tmp_path / "bad.json"
    bad_path.write_text(json.dumps(bad, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(ValueError, match="sop-lint failed"):
        load_template(bad_path)


# ---- AC2：membership.activated 后生成实例，第一步待办派给负责会员经理 ----


def test_ac2_instance_created_on_activated(instance):
    assert instance["status"] == "active"
    assert instance["trigger_event"] == "membership.activated"
    assert instance["company_id"] == COMPANY["id"]
    assert len(instance["steps"]) == 6


def test_ac2_first_todo_assigned_to_manager(instance):
    first = instance["steps"][0]
    assert first["no"] == 1
    assert first["name"] == "欢迎礼包与入群"
    assert first["status"] == "todo"
    assert first["assignee"] == COMPANY["manager"]["id"]
    assert first["assignee_name"] == COMPANY["manager"]["name"]


def test_ac2_all_steps_assigned_to_manager(instance):
    for step in instance["steps"]:
        assert step["assignee"] == COMPANY["manager"]["id"]


def test_ac2_guidance_variables_rendered(instance):
    first = instance["steps"][0]
    assert "{企业名称}" not in first["guidance"]
    assert "{联系人}" not in first["guidance"]
    assert COMPANY["name"] in first["guidance"]
    assert COMPANY["contact_person"] in first["guidance"]


def test_ac2_step1_checks_present(instance):
    first = instance["steps"][0]
    assert first["checks"] == ["礼包已发放", "已邀请进入会员群"]


# ---- AC3：6 个步骤的截止时间计算结果与本单列表一致 ----


def test_ac3_all_six_due_dates_match_list(instance):
    due = {s["no"]: s["due_date"] for s in instance["steps"]}
    assert due == EXPECTED_DUE_DATES


def test_ac3_each_step_due_date_individually(instance):
    for step in instance["steps"]:
        assert step["due_date"] == EXPECTED_DUE_DATES[step["no"]]


def test_ac3_business_day_skips_weekend():
    # 2026-11-06 是星期五，+1 工作日应为星期一 2026-11-09，不是星期六。
    assert add_business_days(TRIGGER_FRIDAY, 1) == date(2026, 11, 9)
    assert add_business_days(TRIGGER_FRIDAY, 3) == date(2026, 11, 11)


def test_ac3_calendar_day_counts_weekend():
    assert compute_due_date(TRIGGER_FRIDAY, {"value": 2, "unit": "calendar_day"}) == date(
        2026, 11, 8
    )


def test_ac3_step5_skippable_with_reason(template):
    step5 = template["steps"][4]
    assert step5["skippable"] is True
    assert step5["skip_reason_required"] is True
    assert step5["deadline"] == {"unit": "calendar_day", "value": 14}


def test_ac3_step_outputs_match_spec(template):
    by_no = {s["no"]: s for s in template["steps"]}
    assert by_no[2]["outputs"] == ["资料完整度百分比", "能力卡草稿是否已建"]
    assert by_no[3]["outputs"] == ["访谈日期", "参与人", "需求要点", "是否发布需求卡"]
    assert by_no[4]["outputs"] == ["推荐的供需条目或企业，至少 1 条"]
    assert by_no[6]["outputs"] == ["满意度 1–5", "问题与建议", "是否需要主管介入"]


def test_ac3_deadline_units_match_spec(template):
    by_no = {s["no"]: s for s in template["steps"]}
    assert [by_no[n]["deadline"]["unit"] for n in range(1, 7)] == [
        "business_day",
        "business_day",
        "business_day",
        "business_day",
        "calendar_day",
        "calendar_day",
    ]
    assert [by_no[n]["deadline"]["value"] for n in range(1, 7)] == [1, 3, 7, 10, 14, 30]


# ---- AC4：membership.terminated 后实例被取消 ----


def test_ac4_terminated_cancels_instance(instance, template):
    result = handle_event(instance, template, "membership.terminated")
    assert result["status"] == "cancelled"
    assert all(s["status"] == "cancelled" for s in result["steps"])


def test_ac4_unrelated_event_does_not_cancel(instance, template):
    result = handle_event(instance, template, "membership.renewed")
    assert result["status"] == "active"
    assert all(s["status"] == "todo" for s in result["steps"])


def test_ac4_wrong_trigger_event_rejected(template):
    bad = copy.deepcopy(template)
    bad["trigger_event"] = "membership.renewed"
    with pytest.raises(ValueError):
        instantiate(bad, copy.deepcopy(COMPANY), TRIGGER_MONDAY)


def test_render_guidance_keeps_unknown_text():
    rendered = render_guidance("欢迎{企业名称}，联系人{联系人}。", COMPANY)
    assert rendered == "欢迎虚构示例科技有限公司，联系人虚构联系人张三。"
