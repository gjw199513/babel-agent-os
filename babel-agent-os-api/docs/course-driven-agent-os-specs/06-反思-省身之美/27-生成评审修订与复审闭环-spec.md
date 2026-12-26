# 27｜生成、评审、修订与复审闭环 - 课程驱动 Spec

> Spec ID：`CDOS-06-27`  
> 状态：`candidate`  
> 课程状态：`published`  
> 当前实现基线：`partial`  
> 最后更新：2026-08-22

## 1. 一句话命题

Generator、Critic、Policy Gate 与 Reviser 分权；每个生成版本独立评审，意见绑定证据，修订稿回到未评审状态，直到通过、停止或人工裁决。

## 2. 课程定位

- 骨架课：`27｜生成评审：让每个版本独立接受审查`。原文无二级 Markdown 小节，建议搜索定位词：`四个角色`、`评审结论必须绑定具体版本`、`评审者没有放行权`、`证据闸`、`被挡住的意见不能从系统里消失`、`修订稿为什么必须保持未评审`、`ReviewReceipt`。
- 原文：[27-生成评审](<../../Agent 设计模式之美/27-生成评审-让每个版本独立接受审查.md>)。
- 补充课：直播 → `线下评估`、`线上抽样、反馈和实验`、`设计业务独有的指标`；加餐简历 → `评估与反馈闭环`、`可观测性建设`，只用于真实证据表达。

## 3. 问题定义与非目标

问题：模型比较、Skill 扫描和 Code-first quality gate 各有评估，但缺少通用 ReviewReport、AcceptancePolicy、版本绑定与复审语义。

非目标：不让 Critic 直接放行；不让修订稿继承旧分数；不丢弃无证据但可能重要的意见；不把 LLM-as-Judge 视为最终真值。

## 4. 当前 Babel 基线

- `WorkflowModelComparison`、Skill 静态/LLM scan、Code-first quality gate 提供局部评审（E2）。
- 未发现通用 ReviewReport/AcceptancePolicy/ReviewReceipt 和跨资产版本闭环，故为 `partial`。

## 5. 需求（Requirements）

- `FR-1`：Generator 产生带 digest 的 immutable revision；Critic 只能评审指定 digest。
- `FR-2`：Critique 包含 finding、severity、EvidenceRef、validator、scope 和 confidence_level。
- `FR-3`：Policy Gate 按独立规则决定 accept/revise/reject/manual-review，Critic 不直接放行。
- `FR-4`：无证据意见进入 ungrounded/dropped bucket，保留但不用于自动拒绝。
- `FR-5`：Reviser 只能修改允许范围，生成新 revision；新版本状态必为 unreviewed。
- `FR-6`：循环受 revision/成本/无进展预算限制，未解决项完整交给人工。
- `FR-7`：线下指标与线上业务结果分开记录，允许真实反馈修正评审器。

## 6. 约束（Constraints）

- 评审版本、策略版本和证据版本共同进入 Receipt。
- 生成器不能看见评审器私有测试答案以规避测试。
- 所有宣传/学习指标有样本、口径与证据，不用占位数字。

## 7. 决策（Decisions）

| 决策点 | 当前选择 | 理由 | 可逆性 |
| --- | --- | --- | --- |
| 角色 | 四角色逻辑分权 | 避免自评自放 | 中 |
| 修订 | 新 revision 重评 | 旧结论不适用于新内容 | 低 |
| 无证据意见 | 保留但不自动裁决 | 防止假安全与静默丢失 | 低 |

## 8. 验收标准（Acceptance Criteria）

- `AC-1`：revision 1 不能使用 revision 0 的 ReviewReceipt（目标 E4）。
- `AC-2`：Critic 给低分但无证据时 Policy Gate 标 inconclusive/人工而非自动拒绝（目标 E4）。
- `AC-3`：达到循环上限后保留全部未决 findings 和版本链（目标 E4）。

## 9. 课程实践与讲解任务

- 对一个 Babel 输出做两轮生成评审，验证每轮 digest 与 Receipt 绑定。
- 回答“模型对比、Critic 和 Acceptance Gate 为什么不是同一东西”。

## 10. 迭代槽位与待定项

- 可增加评审器、Policy、Golden Set、线上反馈、A/B 和 Review UI。
- 待定：首个通用资产、Critic 独立程度、人工裁决和线上反馈接入。

## 11. 变更记录

| 日期 | 触发源 | 变更 | 状态影响 |
| --- | --- | --- | --- |
| 2026-08-22 | 第 27 讲 | 初始化 | candidate |

