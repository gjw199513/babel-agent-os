# Babel AgentOS 页面端到端测试最终报告

## 1. 最终结论

本次按测试用例 README 执行了 4 轮浏览器回归，没有执行到第 10 轮：第四轮已经达到功能退出条件，当前没有需要留到“第十轮后再解决”的功能性问题。

最终状态：

- 当前可达页面第四轮全量路由：47/47 到达预期页面或预期错误页，页面错误 0。
- README 的 11 个功能模块均通过页面入口、页面操作和跨页结果进行覆盖；247 条唯一用例按模块映射执行，未用 API 或数据库写入替代用户操作。
- 工作流、知识库、数据资产、工具、运行配置、结构化服务、Code First、Graph Copilot、多 Agent、Prompt、Skill、商店、OpenAPI、API Key 和资源包页面均保留了执行证据。
- 本轮创建的测试对象和单条测试数据均保留，便于继续复查；没有删除用户已有对象。

## 2. 轮次结果

| 轮次 | 全量路由回归 | 主要工作 | 轮次结论 |
| --- | ---: | --- | --- |
| 第一轮 | 22 条基线入口 | 页面基线、核心孤立功能、Gemma 对话、项目和结构化服务入口 | 发现 F-001、F-002 |
| 第二轮 | 第一轮全部页面及关联链路 | 修复匿名 Web Chat、结构化发布主按钮；复测项目/分类/账户/公开会话 | F-001 关闭；发现 F-003 |
| 第三轮 | 44 条 | 工作流、知识库、工具、结构化执行历史、Code First、Graph Copilot、多 Agent、Skill、商店和 OpenAPI 主链 | 关闭 F-003、F-004 |
| 第四轮 | 47 条，4 个短批次 | 所有路由、必填/非法输入、取消无副作用、节点增删、工作流→结构化服务上下游 | 关闭 F-005；无剩余功能性问题 |

每一轮的逐项记录：

- [第一轮](round-01.md)
- [第二轮](round-02.md)
- [第三轮](round-03.md)
- [第四轮](round-04.md)

## 3. 模块覆盖与结果

| 模块 | 已验证功能 | 结果证据 |
| --- | --- | --- |
| 认证、账户与全局导航 | 登录拦截、注册/第三方登录预期重定向、403/404、侧栏和页面导航 | [第四轮路由结果](round-04/evidence/route-smoke.md) |
| 工作台、项目、分类与收藏 | 创建项目、项目详情、资产关联、收藏、分类创建和列表刷新 | [第二轮证据](round-02/evidence/) |
| 对话服务、发布与 Web Chat | Gemma 服务创建/调试/发布、分析入口、匿名公开会话发送和回答 | [匿名 Web Chat](round-02/evidence/public-web-chat.dom.md) |
| 工作流编辑、调试与版本 | Start 必填、节点参数、调试、Trace、发布、节点添加/删除和再次发布 | [工作流边界证据](round-04/evidence/workflow-required-input-blocked.dom.md) |
| Code First、Graph Copilot、多 Agent | 多轮澄清、系统验收、生成工作流、patch 预览/拒绝、编排运行与商店克隆 | [第三轮证据](round-03/evidence/) |
| 知识库、文档与数据资产 | 文档上传、分段、召回命中/无命中/空查询、字段新增、行编辑和空字段校验 | [知识库空查询](round-04/evidence/kb-empty-query-blocked.dom.md)、[数据资产修复](round-04/evidence/data-asset-empty-field-fixed.dom.md) |
| 工具、运行配置与 CLI 权限 | OpenAPI/CLI 创建与非法 manifest 阻断、运行配置、空表单和取消无副作用 | [运行配置证据](round-04/evidence/runtime-config-empty-blocked.dom.md) |
| 结构化服务 | 创建绑定、发布/取消/再发布、有效/空提交、执行历史、详情、统计分析和下游回归 | [下游回归](round-04/evidence/structured-downstream-after-workflow-change.dom.md) |
| Prompt 与 Skill 资产 | Prompt 详情/版本差异、Skill 上传、文件树、扫描、版本和静态扫描 | [第三轮证据](round-03/evidence/) |
| 资产目录、内置商店、OpenAPI 与 API Key | 资产详情、工具/聊天/工作流/多 Agent 商店添加、OpenAPI 页面、API Key 创建 | [第四轮路由结果](round-04/evidence/route-smoke.md) |
| 官方资源包兑换 | 兑换页、空状态和无效输入提示 | [资源包证据](round-03/evidence/packages-redeem.dom.md) |

当前 README 明确排除的未路由 SpecToGraphView/SopImportView、开发验证页和 Spec 尚未实现的未来能力，不作为本次页面通过项伪造结论。

## 4. 已修复的功能性问题

| 缺陷 | 首次发现 | 修复与回归 |
| --- | --- | --- |
| F-001 公开 Web Chat 匿名链路 | 第一轮 | UI 放行公开路由并持久化匿名访客标识；API 补齐访客、所属账号和模型配置上下文。第二轮匿名浏览器发送 Gemma 消息通过。 |
| F-002 结构化服务主按钮无法发布 | 第一轮 | 绑定“更新发布”主按钮、发布中状态和取消发布动作。第二轮及第三轮发布/取消/再次发布通过。 |
| F-003 结构化服务发布状态缓存滞后 | 第二轮 | 发布状态刷新前清理请求缓存；第三轮发布→提交→取消→立即再发布→再次提交通过，第四轮下游继续通过。 |
| F-004 Code First 澄清态详情加载风险 | 第三轮 | 澄清态不再触发不适用的旧系统验收回填；新项目完成 5 轮澄清、验收、JSON 边界和工作流生成通过。 |
| F-005 数据资产空字段名无反馈 | 第四轮 | 新增页面级必填提示及中英文翻译；空保存被阻断且没有新增空字段，第四轮全量路由回归通过。 |

## 5. 测试数据与证据保留

以下对象均由浏览器页面创建或操作，未通过数据库直接插入；本目录的 DOM/JSON/截图和 fixture 保留作为可复查证据：

- 项目：E2E-R01-项目-工作台联动（ID：019fa7ec-22c6-74b5-9ecc-b0c39a14ffc9）。
- 对话服务：E2E-R01-对话服务-Gemma（ID：019fa7ed-9b4e-7a88-80df-a0f7b842f204）。
- Prompt：E2E-R01-Prompt-Gemma（ID：019fa7f0-572f-74fa-b53e-26b5ada97cd9）。
- 分类：E2E-R02-分类-项目资产-二。
- 工作流：E2E-R03-工作流-上下游回归（ID：019fa814-f46a-7f52-ab22-0799a00a9f1c）。
- 知识库与文档：E2E-R03-知识库-文档检索（ID：019fa81a-55db-7c32-98f6-25489031be60）及 E2E-R03-知识库文档.md（ID：019fa81b-f15b-798c-8990-a9361ee70758）。
- 数据资产：在已有“验收：客户线索”上通过 UI 新增 e2e_note 字段、编辑后恢复一行记录；未删除该已有资产。
- 工具与配置：E2E-R03-OpenAPI-工具、E2E-R03-CLI-只读搜索、E2E-R03-Gemma-本地配置。
- 结构化服务：E2E-R03-结构化服务-工作流提交（ID：019fa825-4ea1-7a14-9ae3-164df681cab3）。
- Code First：E2E-R03-CodeFirst-平均值、E2E-R03-CodeFirst-平均值-回归2；生成资产和工作流均保留。
- Skill：E2E-R03 Browser Skill（ID：019fa840-8c9e-73d9-a442-a0616f692cc5）。
- 多 Agent、商店添加的对话服务和工作流均保留；API Key 只验证创建成功，密钥值不写入报告。

每个本轮生成的中间 fixture 也保留在 [fixtures](fixtures/)；没有清理执行数据，方便用户继续从 UI 检查。

## 6. 代码变更与验证

功能修复涉及：

- API 公开 Web Chat 访客上下文、所属账号模型解析和会话命名：
  [middleware.py](/Users/guojingwei/develop/ai-project/babel-agent-os/babel-agent-os-api/internal/middleware/middleware.py)、[web_chat_service_service.py](/Users/guojingwei/develop/ai-project/babel-agent-os/babel-agent-os-api/internal/service/web_chat_service_service.py)、[conversation_service.py](/Users/guojingwei/develop/ai-project/babel-agent-os/babel-agent-os-api/internal/service/conversation_service.py)、[ai_service.py](/Users/guojingwei/develop/ai-project/babel-agent-os/babel-agent-os-api/internal/service/ai_service.py)。
- UI 公开路由和访客请求头：
  [router/index.ts](/Users/guojingwei/develop/ai-project/babel-agent-os/babel-agent-os-ui/src/router/index.ts)、[request.ts](/Users/guojingwei/develop/ai-project/babel-agent-os/babel-agent-os-ui/src/utils/request.ts)、[IndexView.vue](/Users/guojingwei/develop/ai-project/babel-agent-os/babel-agent-os-ui/src/views/web-chat-services/IndexView.vue)。
- 结构化服务发布/取消和缓存刷新：
  [StructuredServiceLayoutView.vue](/Users/guojingwei/develop/ai-project/babel-agent-os/babel-agent-os-ui/src/views/space/structured-services/StructuredServiceLayoutView.vue)、[use-structured-service.ts](/Users/guojingwei/develop/ai-project/babel-agent-os/babel-agent-os-ui/src/hooks/use-structured-service.ts)。
- Code First 澄清态详情：
  [code_first_project_service.py](/Users/guojingwei/develop/ai-project/babel-agent-os/babel-agent-os-api/internal/service/code_first_project_service.py)。
- 数据资产空字段提示：
  [ListView.vue](/Users/guojingwei/develop/ai-project/babel-agent-os/babel-agent-os-ui/src/views/space/data-assets/ListView.vue)、[zh-CN.ts](/Users/guojingwei/develop/ai-project/babel-agent-os/babel-agent-os-ui/src/i18n/locales/zh-CN.ts)、[en-US.ts](/Users/guojingwei/develop/ai-project/babel-agent-os/babel-agent-os-ui/src/i18n/locales/en-US.ts)。

验证结果：

- Python 修改文件通过 python3 -m py_compile。
- UI 针对修改文件的 ESLint 通过。
- UI yarn -s type-check 通过。
- 修改文件范围的 git diff --check 通过。
- Chrome 页面复测及 DOM/截图/JSON 证据已保留。

工作区中另有既存的 babel-agent-os-api/internal/handler/chat_service_skill_handler.py 修改；本次没有改动或覆盖它。

## 7. 十轮上限与遗留项

本次在第 4 轮达到退出条件，因此没有“第 10 轮后仍未解决”的功能性缺陷。遗留项为 0。

以下内容不列为本轮遗留功能缺陷：主观样式偏好、未路由页面、Spec 明确尚未实现的能力，以及 Chrome 测试驱动在热更新/长批次下发生的工具超时。后者通过拆分浏览器批次完成了同一轮页面复测，不是产品页面错误。

