# 23｜全局计划、局部恢复与幂等账 - 课程驱动 Spec

> Spec ID：`CDOS-05-23`  
> 状态：`candidate`  
> 课程状态：`published`  
> 当前实现基线：`partial`  
> 最后更新：2026-08-22

## 1. 一句话命题

复杂执行使用版本化 Plan DAG 约束全局目标，失败时只重排受影响区域；稳定 Step ID、机械状态、检查点和幂等账保证已完成动作不被重写或重复。

## 2. 课程定位

- 骨架课：`23｜规划执行：用全局计划约束局部恢复` → `三步清单为什么还不够`、`状态让“做过”成为事实`、`局部重排到底局部在哪里`、`全局目标怎样控制局部噪声`、`一张计划背后的五个角色`、`计划时决定对象，执行时读取真值`、`检查点和幂等账要一起设计`。
- 原文：[23-规划执行](<../../Agent 设计模式之美/23-规划执行-用全局计划约束局部恢复.md>)。
- 补充课：`05｜Plan G4C` → Goal/Context/Choice/Checkpoint/Correction；`06–07｜Replan` → 触发、粒度、四个点与可信状态。

## 3. 问题定义与非目标

问题：Spec-to-Graph 有计划生成和持久化任务，但这不是所有运行的通用 Plan Asset；普通 Workflow 的跨进程恢复、局部补丁、幂等与外部完成语义仍需统一。

非目标：不把固定 Workflow 与 Agent Plan 混为一物；不让 Replan 重写已确认步骤；不把全局重生成当默认恢复。

## 4. 当前 Babel 基线

- `SpecToGraphService.preflight/build_preview/confirm_preview`、`SpecToGraphTask` 和 SolutionAssetVersion 提供计划/任务/版本基础（E2）。
- Workflow 图与运行 Trace 提供步骤/依赖/事件基础（E2）。
- 缺少通用版本化运行 Plan、局部重排、幂等执行、Resume Cursor 和业务验收，故为 `partial`。

## 5. 需求（Requirements）

- `FR-1`：Plan 声明 G4C、DAG、稳定 Step ID、依赖、工具/权限、检查点、完成条件和版本。
- `FR-2`：计划时绑定业务对象引用；执行时回读当前机械状态，不沿用过期自然语言快照。
- `FR-3`：步骤状态至少支持 pending/ready/running/succeeded/failed/unknown/verifying/dirty/skipped。
- `FR-4`：Replan 先分类 Retry/Clarify/Refresh/Replan/Rollback/Stop，并区分 Failure/RootCause/Rollback/ReplanStart。
- `FR-5`：Plan Patch 只改受影响子图，保留已确认步骤、依赖和变更理由。
- `FR-6`：Checkpoint 与幂等账共同记录外部动作，恢复先验证未知效果。

## 6. 约束（Constraints）

- DAG 循环、依赖断裂和权限缺失由代码校验。
- 用户新增硬约束优先于旧 Plan，受影响结果标 Dirty。
- TCC 只用于高失败成本/副作用场景，不默认套用。

## 7. 决策（Decisions）

| 决策点 | 当前选择 | 理由 | 可逆性 |
| --- | --- | --- | --- |
| Plan | 版本化运行资产 | 支持差异、恢复、审计 | 中 |
| Replan | 局部 Patch 优先 | 减少重复与副作用 | 低 |
| 未知效果 | verifying 后再决定 | 避免盲重试 | 低 |

## 8. 验收标准（Acceptance Criteria）

- `AC-1`：第二步超时后可判定 retry/verify/replan，而不是重跑全图（目标 E4）。
- `AC-2`：局部 Patch 不改变已完成 Step ID 与收据（目标 E4）。
- `AC-3`：恢复时同一幂等键不产生重复外部动作（目标 E4/E5）。

## 9. 课程实践与讲解任务

- 为一个现有复杂 Workflow 写 G4C 和 Plan 状态迁移，再注入步骤超时。
- 回答“为什么有 DAG 还不等于有 Plan-and-Execute”。

## 10. 迭代槽位与待定项

- 可添加 Planner、Verifier、Executor、Monitor、Replanner、Patch 和恢复 UI。
- 待定：首个 durable run、Plan/Workflow 关系、检查点与 Receipt 事务顺序。

## 11. 变更记录

| 日期 | 触发源 | 变更 | 状态影响 |
| --- | --- | --- | --- |
| 2026-08-22 | 第 23 讲 + 面试 05–07 | 初始化 | candidate |

