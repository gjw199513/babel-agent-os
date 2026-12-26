# 第四轮执行记录：边界输入、上下游回归与最终全量检查

执行日期：2026-07-28  
测试策略：先复测全量页面路由，再逐项验证必填/空结果/非法 schema/取消无副作用，以及工作流节点改动对结构化服务下游的影响。

## 全量路由回归

第四轮将当前测试 README 中的可达页面拆成 4 个短批次执行，共 47 条路由，错误数为 0。3 个结果是用例文档已经说明的预期重定向：

- /auth/register → /auth/login：当前本地 Bootstrap 状态不开放注册页。
- /auth/authorize/github → /auth/login：当前没有第三方登录会话。
- /space/workflows/spec-to-graph → /space/workflows：该入口按当前路由实现回到工作流列表。

完整逐路由结果：[route-smoke.md](round-04/evidence/route-smoke.md)，批次原始结果：[route-batch-01.json](round-04/evidence/route-batch-01.json)、[route-batch-02.json](round-04/evidence/route-batch-02.json)、[route-batch-03a.json](round-04/evidence/route-batch-03a.json)、[route-batch-03b.json](round-04/evidence/route-batch-03b.json)。

## 边界与上下游验证

| 功能 | 页面操作 | 结果 |
| --- | --- | --- |
| 工作流必填输入 | 清空 Start 节点默认值，直接运行 | 页面显示 input_text 为必填，弹出“请填写必填参数: input_text”，没有生成错误运行结果。 |
| 工作流正常运行与发布 | 恢复默认值，输入 E2E-R04-VALID，等待调试完成后发布 | 运行成功，发布成功；临时添加条件分支节点后再删除，画布显示“节点已删除”，重新调试后再次发布成功。 |
| 工作流→结构化服务下游 | 工作流节点增删后，在已发布结构化服务提交 E2E-R04-DOWNSTREAM | 提交成功，最新历史成功，耗时 0.53s；证明修改工作流后下游仍可用。 |
| 知识库无命中 | 查询 E2E-R04-KB-NO-HIT | 页面保持无数据状态，没有误报命中。 |
| 知识库空查询 | 清空召回源文本并执行 | 页面阻止提交并提示“检索源文本不能为空”。 |
| 结构化服务空输入 | 发布页清空回归测试输入文本后提交 | 页面阻止提交并提示“回归测试输入文本不能为空”。 |
| 结构化服务有效输入 | 输入 E2E-R04-SS-VALID 并提交 | 执行成功，历史记录保留；再次确认分析页和发布页可打开。 |
| 运行配置空表单/取消 | 打开新增配置，空名称保存，再取消 | 页面提示“配置名称不能为空”；取消后没有新增空配置。 |
| OpenAPI 非法 schema | 输入 { 并保存，再取消 | 页面提示数据不符合 OpenAPI 规范；取消后无非法工具残留。 |
| 数据资产空字段名 | 新增字段不填写名称并保存 | 原实现无反馈；补充页面警告“字段名称不能为空”，字段数和 3 条原有记录不变。 |

## 本轮修复

F-005：数据资产新增字段时空字段名直接 return，用户看不到任何原因。仅增加页面级必填提示和中英文翻译，没有改变字段创建接口或数据结构；修复后用浏览器重新操作确认提示出现，且无空字段副作用。

证据：[工作流必填](round-04/evidence/workflow-required-input-blocked.dom.md)、[节点增删](round-04/evidence/workflow-node-added-and-removed.dom.md)、[结构化下游回归](round-04/evidence/structured-downstream-after-workflow-change.dom.md)、[知识库空/无命中](round-04/evidence/kb-empty-query-blocked.dom.md)、[运行配置](round-04/evidence/runtime-config-empty-blocked.dom.md)、[OpenAPI](round-04/evidence/openapi-invalid-schema-blocked.dom.md)、[数据资产修复](round-04/evidence/data-asset-empty-field-fixed.dom.md)。

## 本轮结论

全量路由 47/47 无页面错误；新增和修复的边界功能、取消无副作用、工作流到结构化服务的上下游链路均通过。没有发现需要进入第五轮的功能性问题。

