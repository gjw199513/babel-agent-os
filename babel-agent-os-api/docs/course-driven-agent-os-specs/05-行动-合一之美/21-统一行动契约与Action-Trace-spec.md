# 21｜统一行动契约与 Action Trace - 课程驱动 Spec

> Spec ID：`CDOS-05-21`  
> 状态：`candidate`  
> 课程状态：`published`  
> 当前实现基线：`partial`  
> 最后更新：2026-08-22

## 1. 一句话命题

任何改变外部世界的动作，只有同时满足目标一致、范围授权、状态新鲜、策略准入、效果幂等和证据完整，才可被 Babel 标记为正确行动。

## 2. 课程定位

- 骨架课：`21｜行动模块导论：把任务安全地做好` → `额外的副作用从哪来？`、`什么才算一次正确行动`、`工作台里的四个运行平面`、`四个模式怎样把边界补回来`、`ActionTrace：状态账之外要有动作账`。
- 原文：[21-行动模块导论](<../../Agent 设计模式之美/21-行动模块导论-把任务安全地做好.md>)。
- 补充课：`08｜TAO & ReAct` → `Action 是调用工具，但也不仅是调用工具`、`Observation：解释数据比存储数据更加重要`、六个出口 `Continue/Finish/Clarify/Retry/Replan/Error`。

## 3. 问题定义

### 要解决的问题

Babel 能通过 Workflow、Tool、HTTP、CLI、Code 和 Agent Runtime 执行动作，但不同入口对状态、授权、幂等、外部确认和结果收据的表达不统一。

### 非目标

- 不把工具返回值或 HTTP 200 直接等同于业务成功。
- 不在本 Spec 定义每种工具的协议细节。
- 不让自然语言 Action Trace 替代机械状态账。

## 4. 当前 Babel 基线

- Workflow 节点、API/MCP/CLI/HTTP/Code 工具与 Agent Runtime 具备动作执行入口（E2）。
- `WorkflowResult`、`WorkflowNodeDebugRecord` 与 Run Trace 记录部分结果（E2）。
- 尚无统一 Action Runtime、State Ledger、Action Ledger 和 Action Receipt，故为 `partial`。

## 5. 需求（Requirements）

- `FR-1`：Action Contract 声明 GoalRef、主体、对象、请求参数、前置状态、权限、风险、副作用、幂等键和完成条件。
- `FR-2`：决策、控制、效果、证据四平面分开；模型选择不能绕过策略执行点。
- `FR-3`：动作状态至少区分 requested、admitted、started、effect-unknown、effect-confirmed、rejected、failed、compensating、compensated。
- `FR-4`：Action Receipt 记录实际参数、工具版本、状态快照、返回、外部回读、证据与错误。
- `FR-5`：Observation 对原始结果做业务解释，空结果/异步受理/待确认不得标成功。
- `FR-6`：所有入口共享不降低的权限与审计语义。

## 6. 约束（Constraints）

- 凭据不写入 Receipt 正文。
- 副作用未确认时默认 `effect-unknown`，不能乐观完成。
- 幂等与外部回读优先由程序实现，不靠 prompt。

## 7. 决策（Decisions）

| 决策点 | 当前选择 | 理由 | 可逆性 |
| --- | --- | --- | --- |
| 正确行动 | 六条件联合 | 工具成功不足以代表业务正确 | 低 |
| 未知效果 | 独立状态 | 支持重启与回读 | 低 |
| 统一层 | Action Contract/Receipt | 允许多协议适配 | 中 |

## 8. 验收标准（Acceptance Criteria）

- `AC-1`：HTTP 200 但业务空结果时不得标记 effect-confirmed（目标 E4）。
- `AC-2`：外部写入后进程崩溃，恢复时先回读而非盲目重试（目标 E4）。
- `AC-3`：同一幂等键重复请求不产生重复副作用（目标 E4/E5）。

## 9. 课程实践与讲解任务

- 审计一个现有工具调用，逐项判断六个正确性条件及当前证据。
- 回答“Action、Tool Call、Observation、Business Outcome 有什么区别”。

## 10. 迭代槽位与待定项

- 可加入统一 Action 模型、适配器、Receipt 存储、外部回读和运行 UI。
- 待定：首个副作用主线、Receipt 事务边界、未知效果默认处理。

## 11. 变更记录

| 日期 | 触发源 | 变更 | 状态影响 |
| --- | --- | --- | --- |
| 2026-08-22 | 第 21 讲 + 面试 08 | 初始化 | candidate |

