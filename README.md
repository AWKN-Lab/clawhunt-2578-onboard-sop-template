# clawhunt-2578-onboard-sop-template

ClawHunt #2578 样品仓（任务编码 S3-SOP-029）：会员空间平台 · 首批 SOP 模板配置：新会员入会引导。

实现「新会员入会引导」模板配置文件 `src/templates/onboard.json`（通过自带 sop-lint）、模板 lint（`src/sop_lint.py`）与实例引擎（`src/onboard.py`）：收到虚构的 `membership.activated` 事件后生成实例，第一步待办派给企业的负责会员经理；收到 `membership.terminated` 事件后实例取消。只用虚构测试数据，不含任何真实个人信息、企业信息与客户名称。

## 模板：6 个步骤

触发 `membership.activated`，绑定对象 company，主责岗位会员经理，`cancel_on=membership.terminated`。度量口径：30 天首次对接率。

| 步骤 | 内容 | 截止 | 检查项 / 输出 |
|---|---|---|---|
| ① | 欢迎礼包与入群 | 触发后 1 个工作日 | 检查项：礼包已发放、已邀请进入会员群 |
| ② | 资料与标签补全 | 3 个工作日 | 输出：资料完整度百分比、能力卡草稿是否已建 |
| ③ | 首次需求访谈 | 7 个工作日 | 输出：访谈日期、参与人、需求要点、是否发布需求卡；关联访谈提纲话术 |
| ④ | 首次资源推荐 | 10 个工作日 | 输出：推荐的供需条目或企业，至少 1 条 |
| ⑤ | 首场活动邀约 | 14 个自然日 | 可跳过，如窗口期内没有合适活动，需填原因 |
| ⑥ | 30 天回访 | 触发后 30 个自然日 | 输出：满意度 1–5、问题与建议、是否需要主管介入 |

每步写明指引正文、检查项与话术（含 `{企业名称}`、`{联系人}` 变量）。

触发日 2026-11-02（星期一）时，6 个步骤的截止时间：① 2026-11-03、② 2026-11-05、③ 2026-11-11、④ 2026-11-16、⑤ 2026-11-16、⑥ 2026-12-02（工作日跳过周六周日，自然日直接加天数）。

## sop-lint 规则

- 必填：code、name、trigger_event、cancel_on、bind_object、owner_role、steps；
- 步骤编号连续，deadline 为正整数，单位只能是 `business_day` 或 `calendar_day`；
- 指引正文只允许 `{企业名称}`、`{联系人}` 两个变量；
- 可跳过步骤必须要求填跳过原因（`skip_reason_required`）；
- `cancel_on` 不得与 `trigger_event` 相同。

## 运行与测试

```bash
bash setup.sh
```

一键自测分三步：1/3 pytest、2/3 变异自证、3/3 MANIFEST 核验，全部通过输出 `SELFTEST: PASS`。

## 文件清单

- `src/templates/onboard.json`：新会员入会引导模板配置（6 步）
- `src/sop_lint.py`：sop-lint 校验与导入发布
- `src/onboard.py`：实例引擎（触发建实例、截止时间计算、取消）
- `tests/test_onboard.py`：集成测试，逐条对照平台 4 条验收标准
- `scripts/mutation_check.py`：变异自证（3 个变异）
- `evidence/`：pytest 与变异自证的实测日志

MANIFEST 进仓，清单不含 MANIFEST 自身与自测输出日志 `evidence/selftest-setup-sh-20261127.log`（后者是自测的输出文件，写入即改变自身哈希，无法列入清单自证）。

## 对接点（依赖 S1-SOP、S2-CRM，用接口桩先行）

- 模板草案来源 S1-SOP：本样品的 6 步内容按本单列表写死在 `onboard.json`；正式对接时以 S1-SOP 草案为准，改模板 JSON 即可，引擎与 lint 不用改。
- CRM 核心对象 S2-CRM：实例化时 `company`（企业 id、名称、联系人、负责会员经理）目前由调用方传入；正式对接时改为从 S2-CRM 按 `company_id` 查询，接口形态以 S2-CRM 为准。
- 事件总线：`membership.activated` / `membership.terminated` 目前由调用方直接传给 `instantiate` / `handle_event`；正式对接时接平台事件总线。
