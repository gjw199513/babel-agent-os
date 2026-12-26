# 24｜提示链段间工件契约 - 课程驱动 Spec

> Spec ID：`CDOS-05-24`  
> 状态：`candidate`  
> 课程状态：`published`  
> 当前实现基线：`partial`  
> 最后更新：2026-08-22

## 1. 一句话命题

链式步骤只能通过版本化 Artifact Contract 交接，结构、语义、事实和来源四层闸门全部通过后才能解锁下游，避免“格式正确、事实错误”的工件继续传播。

## 2. 课程定位

- 骨架课：`24｜提示链：用段间契约阻断错误传播`。原文无二级 Markdown 小节，建议搜索定位词：`工件不是一段临时对话`、`段间闸门要检查四层东西`、`信息饥饿`、`重试必须带来新的信息`、`污染工件向后传递`。
- 原文：[24-提示链](<../../Agent 设计模式之美/24-提示链-用段间契约阻断错误传播.md>)。
- 补充课：`05｜Plan G4C` 的 Checkpoint/Correction；`08｜TAO & ReAct` 的 Observation 结构化解释。

## 3. 问题定义与非目标

问题：Prompt/LLM 节点、Spec-to-Graph 阶段和多 Agent 交接常以自由文本/JSON 传递；非空或 schema 合法不能证明事实、来源和完成条件正确。

非目标：不通过增加 LLM 次数制造“链”；不把 Pydantic/JSON 校验当全部验收；不允许下游读取未通过闸门的草稿。

## 4. 当前 Babel 基线

- Prompt/PromptVersion、Workflow LLM 节点、变量引用和 Spec-to-Graph 分阶段编排存在（E2）。
- 工作流节点输入输出已有部分结构化契约（E2）。
- 未找到跨场景通用 ArtifactContract、事实/来源闸门与下游解锁协议，故为 `partial`。

## 5. 需求（Requirements）

- `FR-1`：ChainStep 声明输入 Artifact 类型/版本、输出契约、允许来源、闸门、重试和解锁条件。
- `FR-2`：Artifact 保存内容、schema/version、producer、source refs、evidence、digest、status 与 revision。
- `FR-3`：闸门依次或并行检查结构、语义、事实和来源；低层通过不能覆盖高层失败。
- `FR-4`：未通过 Artifact 保留为 rejected/draft，不进入下游 context；修订产生新 revision。
- `FR-5`：重试必须带新证据、反馈、替代工具或约束；无增量重试被停止。
- `FR-6`：下游可按 Step ID 引用所需已验证工件，避免只拿相邻摘要造成信息饥饿。

## 6. 约束（Constraints）

- 工件版本与评审/准入凭据绑定，修改后旧凭据失效。
- 事实闸优先使用外部/机械证据。
- Artifact Store 遵守租户、项目和敏感数据隔离。

## 7. 决策（Decisions）

| 决策点 | 当前选择 | 理由 | 可逆性 |
| --- | --- | --- | --- |
| 交接单位 | Artifact，不是对话文本 | 可版本化和审计 | 低 |
| 闸门 | 四层分离 | 防止格式通过掩盖事实错误 | 低 |
| 重试 | 必须有新信息 | 避免无效循环 | 低 |

## 8. 验收标准（Acceptance Criteria）

- `AC-1`：构造字段齐全但总额错误的 Artifact，结构闸通过而事实闸拒绝，下游不解锁（目标 E4）。
- `AC-2`：Artifact 修订后旧 Gate Receipt 不可复用（目标 E4）。
- `AC-3`：下游可回到上游关键证据，不只看到摘要（目标 E4）。

## 9. 课程实践与讲解任务

- 为两个现有 Workflow 阶段设计一个 Artifact 和四层闸门。
- 回答“为什么 JSON Schema 通过仍可能污染整条 Agent 链”。

## 10. 迭代槽位与待定项

- 可增加 Artifact Registry、Gate plugin、版本/血缘、重试反馈和多 Agent handoff。
- 待定：首个工件类型、Gate Receipt 存储、下游解锁实现层。

## 11. 变更记录

| 日期 | 触发源 | 变更 | 状态影响 |
| --- | --- | --- | --- |
| 2026-08-22 | 第 24 讲 | 初始化 | candidate |

