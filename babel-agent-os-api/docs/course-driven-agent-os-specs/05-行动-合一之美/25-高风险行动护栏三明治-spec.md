# 25｜高风险行动护栏三明治 - 课程驱动 Spec

> Spec ID：`CDOS-05-25`  
> 状态：`candidate`  
> 课程状态：`published`  
> 当前实现基线：`partial`  
> 最后更新：2026-08-22

## 1. 一句话命题

高风险动作采用 PRE → TOOL → POST 三段受控协议，并显式处理组合绕行、契约漂移、未知效果和补偿；前置允许与工具成功都不能替代后置业务确认。

## 2. 课程定位

- 骨架课：`25｜护栏三明治：高风险行动的前中后防线`。原文无二级 Markdown 小节，建议搜索定位词：`护栏三明治的基本结构`、`前置守卫`、`受控执行`、`后置守卫`、`组合绕行`、`契约漂移`、`补偿幻觉`。
- 原文：[25-护栏三明治](<../../Agent 设计模式之美/25-护栏三明治-高风险行动的前中后防线.md>)。
- 补充课：`09｜TAO 工具选择` → `Action 权限控制`、`前置检查`；`10｜面试场景设计` → `权限确认`、`Action 执行失败`、`回溯和 Replan`。

## 3. 问题定义与非目标

问题：Babel 的 `review_config`、工具错误中间件、凭据脱敏和局部安全案例提供若干护栏，但 API/MCP/CLI/HTTP/Code 的风险控制不统一，也没有完整 PreGuard/RuntimeGuard/PostGuard/Compensation/Human Gate。

非目标：不把关键词拦截叫企业审批；不把 `rollback_marked` 叫补偿成功；不只保护单工具而忽略多个低风险动作组合后的高风险效果。

## 4. 当前 Babel 基线

- `review_config`、`_ToolErrorMiddleware`、工具状态、渠道凭据脱敏、`security_guardian.py` 和 Code-first acceptance 是局部 E2 入口。
- 当前无法证明统一护栏覆盖所有执行协议，且 review 机制与治理等价存在潜在冲突，故为 `partial` / `conflict-to-review`。

## 5. 需求（Requirements）

- `FR-1`：PRE 检查主体、权限、对象、请求参数、状态新鲜度、风险、配额、审批和幂等。
- `FR-2`：TOOL 阶段冻结 effective args、设置 timeout/隔离、捕获未知效果并记录原始结果。
- `FR-3`：POST 回读外部状态、校验业务不变量、脱敏/发布输出并生成 Action Receipt。
- `FR-4`：任一阶段失败进入结构化拒绝、Replan、人工确认或补偿状态，不静默放行。
- `FR-5`：Guard Contract 与 Tool Contract 版本绑定；新增参数/动作类型时旧守卫默认失效或 fail-closed。
- `FR-6`：分析多动作组合绕行，风险按完整路径而非单工具评分。
- `FR-7`：补偿经历 requested/started/effect-unknown/confirmed/failed，只有外部证据确认后才标完成。

## 6. 约束（Constraints）

- 高风险默认 fail-closed；低风险新规则可先 shadow 观察。
- 守卫不记录秘密，拒绝理由对用户可理解但不泄露策略细节。
- 审批必须绑定动作 digest 和时效。

## 7. 决策（Decisions）

| 决策点 | 当前选择 | 理由 | 可逆性 |
| --- | --- | --- | --- |
| 保护范围 | 完整路径 | 防组合绕行 | 低 |
| 合同漂移 | 旧守卫不默认兼容 | 防新增字段逃逸 | 低 |
| 补偿成功 | 外部确认 | 标记不等于恢复 | 低 |

## 8. 验收标准（Acceptance Criteria）

- `AC-1`：审批后请求参数变化，旧审批失效（目标 E4）。
- `AC-2`：两个单独低风险动作组合成高风险路径时被整体策略识别（目标 E4）。
- `AC-3`：补偿调用返回成功但外部状态未恢复时仍为未完成（目标 E4/E5）。

## 9. 课程实践与讲解任务

- 为一个外部写操作设计 PRE/TOOL/POST/COMPENSATE，并注入参数漂移。
- 回答“ReviewConfig、Guardrail、Approval Gate、Governance 的差别”。

## 10. 迭代槽位与待定项

- 可加入 Guard Registry、审批、shadow、组合风险图、补偿编排和治理课程。
- 待定：首个高风险动作、风险分级、Guard/Tool 版本绑定和补偿责任人。

## 11. 变更记录

| 日期 | 触发源 | 变更 | 状态影响 |
| --- | --- | --- | --- |
| 2026-08-22 | 第 25 讲 + 面试 09/10 | 初始化 | candidate |

