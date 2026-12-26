<!-- Hallmark · pre-emit critique: P5 H5 E4 S5 R5 V5 -->

# Babel Agent OS UI 五款主题专业化升级 Spec

## 0. 文档信息

- 文档状态：设计规格，已按批准版本实施；隔离临时账号已完成工作台路由几何复核，真实业务数据态仍需补齐
- 日期：2026-08-01
- 目标仓库：`babel-agent-os-ui`
- 设计方法：Hallmark v1.1.0，多页面应用 redesign
- 设计类型：现有产品主题系统升级，不是营销页换肤
- 设计语境：modern-minimal
- 设计基调：technical + austere
- 核心受众：构建、配置、调试和发布 Agent / Workflow 的专业用户
- 核心任务：在高信息密度界面中持续完成创建、配置、调试、阅读和运行判断
- 实施边界：本文件先定义改造范围，后续已按用户确认执行生产代码、开发服务与浏览器视觉验收；不提交、不推送。

## 1. 结论先行

当前正式注册并可由用户选择的是 **5 款应用主题**，不是 4 款：

1. `babel-professional`
2. `agent-console`
3. `local-lab`
4. `workflow-grid`
5. `quiet-analyst`

五款主题的定位本身是成立的，不需要重命名，也不需要新增第六款。现在显得简单的根因不是颜色数量不足，而是：

- 主题目前主要只覆盖颜色和圆角，缺少各自的排版语气、材质、边界、层级、图表、代码、画布和动效语言。
- 只有 `workflow-grid` 和 `local-lab` 存在少量主题专属样式，其余三款基本是同一套组件的颜色替换。
- 大量页面仍依赖 Tailwind 中性色和字面量颜色，全局覆盖只能“补救”，不能形成完整设计系统。
- 暗色类、Mermaid、CodeMirror、Vue Flow、ECharts、Markdown/代码高亮等渲染层没有统一跟随应用主题。
- 当前主题选择器只展示四色方块，无法让用户在选择前理解主题的真实材质和工作场景。

本次升级应当保留五款主题的原始 DNA，并把它们从“配色预设”升级成“同一产品系统下的五种专业工作氛围”。

## 2. Hallmark Pre-flight

### 2.1 已发现的项目基础

- 框架：Vue 3 + Vite 5，见 `package.json:58-64, 93-95`。
- 组件系统：Arco Design Vue，见 `package.json:67`。
- 样式系统：Tailwind CSS 3 + shadcn 风格 HSL 变量，见 `tailwind.config.js:5-60`。
- 主题入口：`src/theme/registry.ts`、`src/theme/apply-theme.ts`、`src/assets/styles/theme.css`。
- 当前字体：系统 UI 栈；Mermaid 仍固定使用 Arial，见 `src/assets/styles/theme.css:57-58`、`src/main.ts:25-35`。
- 动效能力：项目已安装并注册 `@vueuse/motion`，见 `package.json:38-39`、`src/main.ts:6,48`。
- 主题持久化：localStorage key 为 `babel-agent-os.theme`，见 `src/stores/preference.ts:10-12,30-47`。
- 设计系统文件：当前没有项目级 `design.md`、`tokens.css` 或 `.hallmark/log.json`。
- 响应式现状：`html/body` 被固定为 `min-width: 1200px`，见 `src/assets/styles/main.css:87-90`。

### 2.2 保留与引入

Hallmark 必须保留：

- 五款主题 ID、用户已保存的主题偏好和默认主题 ID。
- Vue 3、Vite、Arco、Tailwind 的现有技术边界。
- 现有路由、页面归属、业务逻辑、表单行为和数据接口。
- 当前五款主题的名称、适用场景和核心色彩方向。
- 本地优先，不依赖远程字体 CDN。

Hallmark 将引入：

- 项目级锁定设计系统与统一语义 token 契约。
- 五款主题各自可辨识的材质、排版、边界、层级和动效指纹。
- 完整的交互状态、对比度、暗色同步和第三方渲染器适配规则。
- 可执行的迁移顺序、文件级变更清单和视觉验收矩阵。
- 对纯黑纯白、随手写颜色、`transition-all`、默认 `ease`、暗色发光和装饰性渐变的硬性禁用。

## 3. 当前实现事实

### 3.1 五款主题清单

| 主题               | 模式  | 当前原始 DNA                           | 代码依据              |
| ------------------ | ----- | -------------------------------------- | --------------------- |
| Babel Professional | Light | 奶油纸面、白色表面、钴蓝、企业感       | `registry.ts:23-65`   |
| Agent Console      | Dark  | 近黑控制台、电光绿、工程调试           | `registry.ts:68-110`  |
| Local Lab          | Light | 白纸、黑色主操作、钴蓝网格、本地实验室 | `registry.ts:113-155` |
| Workflow Grid      | Light | 暖纸、黑墨、荧光黄、高密度网格         | `registry.ts:158-200` |
| Quiet Analyst      | Dark  | 近黑/炭灰、薰衣草紫蓝、低眩光阅读      | `registry.ts:203-245` |

`ThemeId` 联合类型也只包含以上五个值，见 `registry.ts:1-6`。旧规划中的另外 15 个候选主题没有进入当前注册表，不属于本次升级范围。

### 3.2 不要混淆的“其他主题”

以下概念不是本 Spec 所说的五款应用主题：

- Mermaid 自带的 `default / dark / forest / neutral`。
- 结构化服务表单预览中的 `light / dark / blue / green / warm / purple`。
- 用户内容、HTML iframe、代码块或可视化组件的局部渲染主题。

本次只要求这些区域的“应用外壳”跟随五款应用主题；用户内容区仍可保持隔离和自己的呈现语义。

### 3.3 当前静态审计基线

2026-08-01 执行 `npm run audit:theme` 的结果：

| 指标                           | 当前值 | 说明                               |
| ------------------------------ | -----: | ---------------------------------- |
| 扫描 Vue 文件                  |    236 | 当前实际代码基线                   |
| 使用 Arco 的文件               |    149 | 主业务控件已有统一基础             |
| 含待审原生控件的文件           |     39 | 需逐项判断，不能盲目替换           |
| 含中性色 Tailwind 硬编码的文件 |    133 | 主题漂移的最大来源                 |
| 含字面量颜色的文件             |     83 | 预览、编辑器、画布和复杂表单最集中 |

高风险文件包括：

- `src/views/space/workflows/SpecToGraphView.vue`
- `src/views/skills/ListView.vue`
- `src/views/space/structured-services/components/abilities/NodeConfig.vue`
- `src/views/space/workflows/MultiAgentDetailView.vue`
- `src/views/space/workflows/DetailView.vue`
- `src/views/space/structured-services/components/abilities/FormPreview.vue`
- `src/views/space/chat-services/components/PresetPromptTextarea.vue`
- `src/views/space/workflows/GraphCopilotView.vue`

## 4. 问题定义与优先级

### P0-1：五款主题只有配色差异，没有完整设计指纹

证据：`theme.css` 中只有两组明确的主题专属选择器：

- `workflow-grid` 为卡片和面板统一加 4px 偏移阴影，见 `theme.css:457-460`。
- `local-lab` 为 body 和 shell 加 32px 网格，见 `theme.css:462-468`。

`babel-professional`、`agent-console`、`quiet-analyst` 没有独立的组件材质规则。最终体验自然接近“同一界面换颜色”。

### P0-2：存在两套颜色真相

`registry.ts` 同时维护：

- `--app-*` 的 hex / rgba 变量。
- `--background / --primary / --muted` 等 HSL 数值变量。

`main.css` 又声明了一套默认 light/dark HSL 值，`tailwind.config.js` 再用 `hsl(var(...))` 消费。三处都能改变结果，后续一定会漂移。

目标：只允许一份 OKLCH 主题源，Tailwind、Arco 和其他渲染器都从它派生兼容桥，不允许人工维护三套近似值。

### P0-3：应用暗色状态没有完整同步

`applyTheme()` 只设置 `data-theme`、`data-theme-mode` 和内联变量，见 `apply-theme.ts:21-43`。Tailwind 配置却使用 class/selector 暗色模式，见 `tailwind.config.js:6-7`。当前代码中的 `dark:*` 类不能保证随 `agent-console` 或 `quiet-analyst` 激活。

目标：主题切换必须原子同步 `data-theme`、`data-theme-mode`、`.dark`、`color-scheme` 和浏览器 `theme-color`。

### P0-4：主题外壳与渲染器割裂

- Mermaid 全局固定为 `theme: 'default'` 和 Arial，见 `main.ts:25-35`。
- Python CodeMirror 无条件加载 `oneDark`。
- Vue Flow 直接引入默认主题 CSS，应用主题只覆盖了部分背景。
- ECharts、Markdown、高亮、用户预览和 WebGL 背景没有统一 adapter 契约。

目标：建立主题 adapter 层；不是让用户内容强行继承应用颜色，而是让工具栏、容器、画布、控件和可读性保持一致。

### P0-5：应用级 token 存在缺口

代码使用了未完整定义的：

- `--app-text-secondary`
- `--app-text-tertiary`

部分位置依赖 fallback，部分位置没有 fallback。主题结果会因浏览器继承关系而变化。

目标：编译期检查所有 `var(--app-*)` 均属于主题契约，未知 token 直接让测试失败。

### P0-6：字面量颜色和全局补丁掩盖了真实问题

`theme.css` 仍包含纯白、纯黑和固定暗色输入框，例如 `theme.css:234-235,278,399-407,688-748`。这会导致：

- 浅色主题出现突然的黑色输入区。
- 暗色主题出现突然的白色区域。
- 五款主题在复杂表单中被同一个 `#111/#fff` 补丁覆盖。

目标：应用 chrome 和业务控件中 100% 使用语义 token；只有被明确隔离的用户内容渲染区允许自己的配色。

### P1-1：辅助文字对比度不足

当前 WCAG 静态计算中：

- Babel Professional 的 subtle text 对白色表面约为 3.45:1。
- Workflow Grid 的 subtle text 对暖纸表面约为 3.15:1。

如果这些颜色用于 placeholder、帮助文字或次要正文，则未达到 4.5:1。目标 palette 必须将辅助正文、placeholder 和表单帮助文字全部提升到至少 4.5:1。

### P1-2：主题首次加载会闪烁，且切换可能重复应用

偏好设置在 `App.vue` 的 `onMounted` 后初始化，保存过暗色主题的用户可能先看到默认浅色。与此同时，`setTheme()` 自己执行应用，`App.vue` 又 watch 主题并再次调用 `setTheme()`，见 `App.vue:10-17`。

目标：挂载前读取并应用主题；一次状态变化只执行一次主题事务；不出现混合主题帧。

### P1-3：主题选择器无法表达真实风格

设置弹窗同时展示主题下拉和五张主题卡，卡片只含 2×2 色块、名称和两行描述，见 `SettingModal.vue:262-290,299-355`。这既重复，又无法预览表面、文字、边界和主操作效果。

目标：设置弹窗只保留主题卡式单选；紧凑场景可继续使用下拉。主题卡展示真实 token 生成的微型 specimen，但不绘制假浏览器、假手机或假 IDE 外壳。

### P1-4：当前不是 Hallmark 响应式闭环

`html/body` 固定 `min-width: 1200px`。因此即使主题视觉升级完成，也不能声称通过 Hallmark 的 320 / 375 / 414 / 768px 硬门槛。

目标：把“桌面主题闭环”和“全 Hallmark 响应式闭环”分为两个明确里程碑；前者不能冒充后者。

## 5. 设计系统总则

### 5.1 一个应用系统，五种人格

五款主题必须共享：

- 路由、信息架构、侧边栏结构和页面所有权。
- 控件尺寸、表单布局、表格列逻辑和画布行为。
- 组件状态、键盘操作、焦点规则和错误结构。
- 字体文件、图标家族、4pt 间距比例和动效曲线。

五款主题可以差异化：

- 纸面与表面色温。
- 主强调色与使用位置。
- 圆角观感、边界重量、表面层级和纹理密度。
- 标题/标签使用 body 或 mono 的比例。
- 动效时长倍率和“静/快/缓”的节奏。
- 画布网格、节点选中、表格表头、代码面板和数据可视化色盘。

主题切换不得改变业务内容顺序、控件高度或核心网格宽度，不得造成可感知布局跳动。主题的“密度差异”由边界、字重、色阶和留白感知产生，不靠改变 DOM 几何。

### 5.2 Hallmark 页面形态映射

这不是把每个路由做成不同营销页。页面结构按业务类型映射到以下 Hallmark 家族：

| 页面类型                    | Hallmark 结构纪律          | 应用方式                               |
| --------------------------- | -------------------------- | -------------------------------------- |
| 首页、项目工作台、常规列表  | Workbench                  | 操作和真实数据优先，不做营销 Hero      |
| 工具/服务/模板发现页        | Ecosystem Index            | 多入口检索、分类和状态清晰             |
| Workflow / Multi-Agent 画布 | Map / Diagram              | 空间关系优先，配置面板服从画布         |
| Analysis / 文档 /长输出     | Long Document              | 阅读宽度、层级和连续性优先             |
| 设置与复杂表单              | Component/State discipline | 不使用页面 Hero，不做装饰性 enrichment |

现有侧边栏属于 app side-rail，保留；应用内没有营销型 footer，不新增。

### 5.3 色彩纪律

- 所有主题源颜色统一使用 OKLCH。
- 禁止纯 `#000000` 和纯 `#ffffff`。
- 每款主题只有一个主强调色；辅助状态色只表达状态，不参与装饰。
- 强调色在单一视口中目标占比不超过 3%，上限 5%。
- 暗色主题用“表面越高、亮度越高”表达层级，不使用彩色外发光。
- 禁止紫蓝渐变、紫青渐变、橙粉渐变、三色渐变和渐变文字。
- 任何深色背景规则必须同时声明对应文字 token，不能依赖继承。
- 状态不能只靠红/绿或颜色变化，必须同时有图标、文字或形态差异。

### 5.4 排版纪律

推荐共享字体方案：

- Body / UI：本地打包 `Geist`，中文 fallback 为 `Noto Sans SC / PingFang SC / Microsoft YaHei`。
- Mono / Code：本地打包 `Geist Mono` 或 `JetBrains Mono`，中文 fallback 为等宽可用字体。
- Display：默认复用 Geist 的明确高字重；只有控制台标签、代码标题和数据编号使用 mono。

要求：

- 不从远程 CDN 加载字体。
- 全应用最多两套正文可见字体家族，代码算 mono 第二套；不引入第三、第四套装饰字体。
- 正文不小于 14px，主要说明文字目标 16px。
- 表格、指标、日期、时长和版本号统一启用 tabular numbers。
- 标题保持 roman，不使用斜体标题或标题中的斜体强调词。
- 不再固定使用 Arial 作为 Mermaid 字体。
- 主题之间可调整字重、字距和 mono 使用角色，但不得更换会引起明显宽度跳动的 body 字体。

### 5.5 间距、边界与层级

- 使用 4pt 基础的命名间距：2 / 4 / 8 / 12 / 16 / 24 / 40 / 64。
- 禁止在主题层随手写 10px、18px、22px 等独立节奏；光学校正必须说明用途。
- 输入框和相邻按钮高度保持一致。
- 表单焦点、错误、禁用状态的 border-width 恒定，不得产生布局位移。
- 亮色主题最多使用一个 whisper shadow；暗色主题优先不用 shadow。
- `z-index` 使用命名层级，不出现 `9999`。
- 禁止 card-in-card；复杂编辑器必须明确哪一层负责边界。

## 6. 统一 Token Contract

### 6.1 主题源与兼容桥

唯一设计源：`ThemeDefinition` 中的 OKLCH 语义 token。

派生消费层：

1. `--app-*`：应用业务和 Arco 覆盖使用。
2. Tailwind/shadcn 变量：由 `--app-*` 映射，不再单独手填一套 HSL。
3. Arco RGB tuple：仅作为第三方兼容产物，由工具生成，不手工维护。
4. Mermaid / CodeMirror / Vue Flow / ECharts：由 adapter 从同一主题定义读取。
5. `tokens.css` 与 `design.md` exports：由主题源生成或同步校验。

### 6.2 必备语义 token

| 类别      | 必备 token                                                                                                        |
| --------- | ----------------------------------------------------------------------------------------------------------------- |
| Canvas    | `--app-bg`、`--app-bg-muted`、`--app-canvas-grid`                                                                 |
| Surface   | `--app-surface`、`--app-surface-muted`、`--app-surface-elevated`、`--app-overlay`                                 |
| Text      | `--app-text`、`--app-text-secondary`、`--app-text-tertiary`、`--app-text-disabled`、`--app-text-inverse`          |
| Accent    | `--app-primary`、`--app-primary-hover`、`--app-primary-pressed`、`--app-primary-soft`、`--app-primary-foreground` |
| Rule      | `--app-border`、`--app-border-strong`、`--app-divider`                                                            |
| Focus     | `--app-focus`、`--app-focus-gap`、`--app-focus-on-accent`                                                         |
| Status    | success / warning / danger / info 的 base、soft、foreground 三元组                                                |
| Data      | `--app-chart-1` 至 `--app-chart-6`，每款主题单独验证                                                              |
| Graph     | node、node-selected、edge、edge-active、handle、minimap、selection                                                |
| Code      | code-bg、code-text、code-muted、keyword、string、number、comment、error                                           |
| Type      | font-body、font-mono、weight-body、weight-heading、tracking-label、line-height-body                               |
| Geometry  | radius-xs/sm/md/lg、control-height、row-height、rule-width                                                        |
| Motion    | ease-out/in/in-out、dur-micro/short/long、theme-motion-scale                                                      |
| Elevation | shadow-whisper、shadow-raised；暗色主题允许值为 `none`                                                            |

迁移期间可保留：

- `--app-text-muted: var(--app-text-secondary)`
- `--app-text-subtle: var(--app-text-tertiary)`

新代码不得继续使用旧别名。

### 6.3 颜色候选基线

以下数值锁定每款主题的色温、亮度和强调方向。实现阶段可为 APCA/WCAG 微调 L/C，但不得改变主题的核心 hue 和明暗身份。

| 主题               | Paper                    | Surface                  | Ink                    | Secondary              | Rule                   | Accent                 | Accent Ink             |
| ------------------ | ------------------------ | ------------------------ | ---------------------- | ---------------------- | ---------------------- | ---------------------- | ---------------------- |
| Babel Professional | `oklch(97.5% 0.018 95)`  | `oklch(99.2% 0.008 95)`  | `oklch(19% 0.018 260)` | `oklch(44% 0.020 260)` | `oklch(84% 0.032 260)` | `oklch(52% 0.240 265)` | `oklch(98% 0.008 95)`  |
| Agent Console      | `oklch(13.5% 0.012 160)` | `oklch(17.5% 0.014 160)` | `oklch(94% 0.008 160)` | `oklch(72% 0.012 160)` | `oklch(30% 0.015 160)` | `oklch(74% 0.180 158)` | `oklch(15% 0.012 160)` |
| Local Lab          | `oklch(97.5% 0.006 260)` | `oklch(99.2% 0.004 260)` | `oklch(17% 0.012 260)` | `oklch(42% 0.018 260)` | `oklch(86% 0.018 260)` | `oklch(49% 0.220 265)` | `oklch(98% 0.006 260)` |
| Workflow Grid      | `oklch(92.5% 0.018 95)`  | `oklch(96% 0.022 95)`    | `oklch(16% 0.014 95)`  | `oklch(42% 0.016 95)`  | `oklch(25% 0.014 95)`  | `oklch(90% 0.210 112)` | `oklch(16% 0.014 95)`  |
| Quiet Analyst      | `oklch(11.5% 0.010 275)` | `oklch(15.5% 0.012 275)` | `oklch(93% 0.010 275)` | `oklch(73% 0.016 275)` | `oklch(29% 0.018 275)` | `oklch(68% 0.150 280)` | `oklch(12% 0.010 275)` |

初步 WCAG 计算中，上表的 Ink/Paper、Secondary/Paper 和 Accent Ink/Accent 均达到正文目标。最终验收仍必须计算实际渲染的每一种文字/背景组合，不能只测 token 表。

焦点采用上下文双层环：`focus-gap` 负责与控件表面分离，外层 `focus` 或 `focus-on-accent` 负责与页面分离。不得假设同一色值能同时在纸面和强调色按钮上达到 3:1。

## 7. 五款主题的专业化设计规格

### 7.1 Babel Professional

#### 保留的 DNA

- 奶油纸面与干净表面的温差。
- 钴蓝主操作。
- 企业、可信、日常可用，不做“科技炫光”。

#### 目标指纹

- 观感：成熟的企业工作台，而不是默认 SaaS 模板。
- 表面：暖纸 canvas、轻暖 surface、偏冷的墨色文字，形成克制的温差。
- 边界：1px 冷钴灰 hairline；强调只出现在焦点、主操作、选中和链接。
- 层级：卡片默认无明显 shadow；弹层仅使用 whisper shadow。
- 排版：Geist body；标题 650–700；数据使用 tabular nums；mono 只用于 ID、版本、API 和代码。
- 动效：1.0× 基准时长；hover 只做背景或边界变化，不统一抬升所有卡片。

#### 重点优化

- 侧边栏 active 状态从“通用浅蓝底”升级为清晰的钴蓝定位点 + 稳定文字权重。
- 表格表头用暖纸和细规则区分，不用大面积蓝底。
- 设置、API、运行配置页减少卡片套卡片，以分组规则和留白建立层级。
- 主按钮允许小面积钴蓝 fill；次按钮采用墨色文字 + hairline，不做同色软底泛滥。

#### 禁止

- 蓝紫渐变、巨大蓝色 Hero、玻璃拟态、彩色阴影。
- 页面每个区块都出现蓝色背景。
- 用“企业感”作为增加边框和卡片数量的理由。

### 7.2 Agent Console

#### 保留的 DNA

- 近黑工程控制台。
- 电光绿用于可执行、在线、通过和运行中。
- 蓝/黄只做信息与警告状态。

#### 目标指纹

- 观感：真实工程工具，不是 Matrix 或游戏 HUD。
- 表面：深绿偏黑 canvas；高一层表面只提高 3–4% lightness。
- 边界：细、低对比、无发光；选中时用绿色文字/小标记而不是绿色大块。
- 排版：正文仍用 Geist；路径、命令、时间戳、trace ID 使用 mono。
- 画布：只在空白工作区使用极稀疏工程网格；表单、弹窗和阅读区不铺纹理。
- 动效：0.85×；运行状态可有功能性进度，禁止装饰性扫描线和循环闪烁。

#### 重点优化

- 为 Workflow 调试、MCP/插件、运行 trace、代码编辑器建立同一 dark surface 阶梯。
- CodeMirror 由主题 adapter 控制，不再把 oneDark 当作所有主题的唯一编辑器主题。
- 成功状态使用绿色 + check/文字；运行中使用进度或动词，不靠绿点闪烁。
- hover/active 采用 lightness 变化，暗色卡片不做 glow shadow。

#### 禁止

- 发光文字、绿色外发光、霓虹边框、假终端窗口红黄绿圆点。
- 整页 mono；正文必须保持长时间可读。
- 独立闪烁光标；只有真实可输入命令行内可使用 caret。

### 7.3 Local Lab

#### 保留的 DNA

- 本地优先、Ollama、本地模型和实验配置语境。
- 近白纸面、黑墨主操作、钴蓝网格与标记。
- 实验室/工作台的精确感。

#### 目标指纹

- 观感：实验记录纸 + 精密软件，不是纯白默认后台。
- 表面：带极轻冷色的纸白，禁止纯白；黑色主操作使用 tinted ink。
- 网格：32px 主网格仅用于 shell 空白或画布，可增加更淡的 8px 次级节奏；内容卡片保持干净。
- 边界：1px 中性冷灰；几乎不使用 shadow。
- 排版：正文与 Babel Professional 共享；实验参数、模型名、端口、路径使用 mono。
- 动效：0.8×，快速、直接；不做弹簧和漂浮。

#### 重点优化

- 把本地运行状态、模型端点、路径、端口和日志做成统一的精确数据行。
- 黑色主操作与钴蓝信息强调分工明确：黑色负责执行，钴蓝负责链接、焦点和当前上下文。
- 空状态可使用结构性网格和短说明，不加装饰性插画。
- 交通灯色只表示真实状态，不能作为窗口装饰。

#### 禁止

- 纯 `#fff/#000`、假 macOS 窗口、大片钴蓝填充。
- 网格铺进每张卡、每个输入框和每个弹窗。
- 为“实验感”引入随机倾斜、胶带、手写体或不稳定布局。

### 7.4 Workflow Grid

#### 保留的 DNA

- 暖纸、黑墨、荧光黄。
- 网格、流程图、知识库和高信息密度。
- 稍具 neo-grid / 工业印刷感。

#### 目标指纹

- 观感：专业流程制图台，而不是卡通 brutalist 页面。
- 表面：偏灰暖纸，强墨色规则，荧光黄只用于选中、drop target、重点计数和警告提示。
- 边界：主结构 1px；画布节点选中可 2px，但尺寸必须预留，不能跳动。
- 阴影：取消“所有卡片统一 4px 硬阴影”；仅 raised、dragging、selected surface 可使用受控 2–4px offset。
- 圆角：2–4px，保持硬朗；弹窗仍要可读，不全部做直角。
- 排版：标题使用紧凑高字重；编号、节点类型和字段使用 mono。
- 动效：0.75×，拖放反馈最快；不做通用卡片 hover lift。

#### 重点优化

- Vue Flow 背景、节点、handle、edge、minimap、selection box 和 controls 全部走 graph token。
- 节点类型依靠图标/标签/连接语义区分，不能只靠不同颜色。
- 表格和知识库列表使用规则、对齐和 tabular nums 建立密度，不堆小卡片。
- chartreuse 必须配深色文字；不允许白字落在荧光黄上。

#### 禁止

- 黄色覆盖大面积背景、每张卡都带硬阴影、漫画式粗边框。
- 选中节点同时放大、旋转、变色和发光。
- 通过增加更多网格线来代替信息层级。

### 7.5 Quiet Analyst

#### 保留的 DNA

- 近黑/炭灰的低眩光阅读环境。
- 紫蓝/薰衣草色强调。
- 长时间分析、配置和阅读。

#### 目标指纹

- 观感：安静、可信、长时间不疲劳；与 Agent Console 明显不同。
- 表面：略带靛紫的深色阶；无网格、无扫描线、无工程绿。
- 层级：用 lightness 递增区分 surface，不用 shadow 和 glow。
- 排版：正文行高略舒展，但控件几何保持一致；标题不极粗；长文本限制阅读宽度。
- 数据：图表颜色降饱和，lavender 只标当前、选择和焦点；状态色保持可辨识。
- 动效：1.1×，以 crossfade 和极短位移为主；内容阅读区尽量静止。

#### 重点优化

- Analysis、运行结果、Markdown、长配置和对比视图优先校准。
- 次要文字必须仍满足 4.5:1，不能用“低眩光”掩盖低对比度。
- 主按钮可使用浅 lavender + 深色文字，避免白字在中亮紫色上勉强过线。
- Code/Markdown surface 比主 surface 稍亮或稍暗一个明确台阶，不使用纯黑。

#### 禁止

- 通用 Linear 复制感、蓝紫渐变、紫色光晕、玻璃面板。
- 将所有文字降低对比度来制造“安静”。
- 与 Agent Console 只剩“绿色换紫色”的区别。

## 8. 共享组件改造规格

### 8.1 应用 Shell 与侧边栏

目标文件：

- `src/views/layouts/DefaultLayout.vue`
- `src/views/layouts/components/LayoutSidebar.vue`
- `src/assets/styles/theme.css`

要求：

- 移除 `transition-all` 和默认 `ease`，使用命名 duration/easing token。
- 修复未定义的 `--app-text-secondary`。
- brand、nav、account、collapse button 使用同一 focus/hover/active 契约。
- active nav 同时有形态标记与文字权重，不靠颜色单独表达。
- collapsed/expanded 只动画 transform/opacity；当前 width 动画需评估布局成本，无法改造时明确保留例外。
- 五款主题保持相同导航几何，差异只来自材质和光学语气。

### 8.2 主题选择器

目标文件：

- `src/components/PreferenceControls.vue`
- `src/views/layouts/components/SettingModal.vue`
- `src/i18n/locales/zh-CN.ts`
- `src/i18n/locales/en-US.ts`

信息结构：

- 主题名称。
- 一句话工作场景，不使用“高级、现代、优雅”等空洞形容词。
- Light/Dark 模式 badge。
- 微型 specimen：paper、surface、ink、rule、accent、selected control 六种真实角色。
- 当前主题使用 check + “当前”文本 + 强边界三重表达。

交互：

- 设置弹窗使用 radio-card 语义，方向键可切换，Space/Enter 可选择。
- 默认、hover、focus-visible、active、disabled、applying、error、success 八种状态都有定义。
- focus ring 立即出现，不参与 transition。
- applying 只在主题 adapter 未完成时出现，成功后静默进入 selected。
- adapter 失败时回滚到上一主题并显示可操作错误，不保留半套主题。
- 设置弹窗不再同时显示主题下拉和主题卡；紧凑工具栏可保留下拉。
- 卡片不做 hover 放大，不画假浏览器或假窗口 chrome。

### 8.3 Arco 基础控件

覆盖：button、input、textarea、select、radio、checkbox、switch、slider、tabs、table、card、modal、drawer、dropdown、tooltip、tag、alert、empty。

要求：

- 每种控件覆盖完整八状态。
- hover 只在 `@media (hover: hover) and (pointer: fine)` 生效。
- focus-visible 2–3px，至少 3:1，立即显示。
- input/button 基准高度一致；错误和焦点不改变 border width。
- disabled 同时使用 opacity、cursor、aria 说明；不能只变灰。
- loading 延迟 150ms 显示；出现后最短可见 300ms，避免闪烁。
- success 默认静默；可见结果已经变化时不弹“成功” toast。

### 8.4 Workbench 列表、卡片和表格

目标文件：

- `src/assets/styles/workbench-list.css`
- `src/components/workbench/*`
- 各 ListView 中仍使用中性色硬编码的区域

要求：

- 列表页优先使用对齐、分组、规则和负空间，不再给每个条目套一层同质卡片。
- 图标/资产 fallback 使用稳定色盘，但要区分“资产视觉色”与“应用主题色”。
- 表格数字列启用 tabular nums。
- 空状态包含：当前为空的对象、为什么重要、一个下一步操作。
- 任何可点击名称、tab、按钮在 320–1920px 范围不得换成两行。

### 8.5 Workflow / Multi-Agent 画布

目标文件：

- `src/views/space/workflows/DetailView.vue`
- `src/views/space/workflows/MultiAgentDetailView.vue`
- `src/views/space/workflows/GraphCopilotView.vue`
- `src/views/space/workflows/components/nodes/*`
- `src/views/space/workflows/components/infos/*`
- `src/views/space/workflows/components/WorkflowRunTracePanel.vue`

要求：

- 建立 graph token adapter，不再通过全局 `.bg-white/.text-gray-*` 补丁猜测节点颜色。
- canvas、node、selected、edge、active edge、handle、selection、minimap、controls 都有语义 token。
- 调试、运行、暂停、失败、取消状态都使用“图标 + 动词 + 色彩”。
- 右侧配置面板与画布之间只保留一个主要边界层，禁止 card-in-card。
- drag/selection 可以有物理反馈；普通 hover 不做规模化放大。
- 主题切换后现有节点位置、viewport、选中态和草稿数据完全不变。

### 8.6 代码、Markdown、Mermaid、图表与预览

目标文件：

- `src/main.ts`
- `src/components/PythonCodeEditor.vue`
- `src/components/preview/*`
- `src/views/space/structured-services/components/abilities/FormPreview.vue`
- 所有直接初始化 Mermaid/ECharts 的组件

要求：

- Mermaid 从 app theme adapter 获取背景、文字、线、节点和字体，不再全局固定 default/Arial。
- CodeMirror 用 compartment 动态切换 light/dark theme，不销毁 editor state。
- ECharts 使用每款主题的 6 色数据色盘；相邻序列不能只靠红绿区分。
- Markdown 和代码高亮的容器/工具栏跟随 app theme，用户正文区可隔离。
- HTML iframe、用户表单主题和用户生成内容不被 app theme 强制改写。
- 预览区与 app chrome 的边界必须明确，不能出现无法解释的纯白/纯黑块。

## 9. 主题应用事务

一次主题变化必须按以下原子流程执行：

1. 校验 ThemeId；无效值回退 `babel-professional`。
2. 在 Vue mount 前读取持久化值并应用，阻止浅/暗闪烁。
3. 同步 `data-theme`、`data-theme-mode`、`.dark`、`color-scheme`。
4. 应用完整 CSS custom properties。
5. 同步 Arco/Tailwind 兼容桥。
6. 通知 Mermaid、CodeMirror、Vue Flow、ECharts、highlight/Markdown adapter。
7. 更新 `meta[name='theme-color']`。
8. 成功后写入 localStorage；失败则回滚上一完整主题。
9. 通过 `storage` 事件同步同源其他标签页。

主题切换视觉只允许 100–150ms 的 opacity crossfade；不动画布局、宽高、边距和字体尺寸。`prefers-reduced-motion: reduce` 时直接切换或最多 150ms opacity。

## 10. 文件级实施计划

### 10.1 计划新增

| 文件                                   | 作用                                                   |
| -------------------------------------- | ------------------------------------------------------ |
| `design.md`                            | 项目级锁定设计系统；后续所有页面改造先读它             |
| `tokens.css`                           | Hallmark 统一 token export 与默认 fallback             |
| `src/theme/contract.ts`                | 主题必备 token、ThemeDefinition 类型和完整性校验       |
| `src/theme/adapters.ts`                | 第三方渲染器主题 adapter 注册与原子通知                |
| `src/theme/registry.spec.ts`           | 五款主题完整性、唯一性、模式和对比度单测               |
| `src/theme/apply-theme.spec.ts`        | class/data/color-scheme/回滚/持久化测试                |
| `src/assets/styles/theme-arco.css`     | Arco 控件统一八状态与主题桥                            |
| `src/assets/styles/theme-surfaces.css` | shell、workbench、graph、code 等语义表面规则           |
| `src/assets/styles/theme-compat.css`   | 临时兼容旧 Tailwind 硬编码；带清零清单，不允许无限增长 |

### 10.2 计划修改

| 文件/目录                                      | 修改方向                                                                 |
| ---------------------------------------------- | ------------------------------------------------------------------------ |
| `src/theme/registry.ts`                        | 保留五个 ID；升级为完整 OKLCH ThemeDefinition；去除双重手填颜色源        |
| `src/theme/apply-theme.ts`                     | 原子应用、dark class、adapter、回滚、meta theme-color                    |
| `src/stores/preference.ts`                     | 只负责状态/持久化；消除重复应用；跨标签页同步                            |
| `src/main.ts`                                  | mount 前初始化主题；移除固定 Mermaid default/Arial                       |
| `src/App.vue`                                  | 移除重复 watch/setTheme 链路                                             |
| `src/assets/styles/theme.css`                  | 作为主题入口；引入 token/arco/surface/compat 分层                        |
| `src/assets/styles/main.css`                   | 统一 OKLCH Tailwind bridge；移除重复 HSL 真相；加入 overflow-x 规则      |
| `tailwind.config.js`                           | 从 HSL 迁移为 OKLCH/完整 CSS 变量消费；保留主题兼容能力                  |
| `PreferenceControls.vue`                       | 紧凑选择器和可访问语义                                                   |
| `SettingModal.vue`                             | 主题 specimen radio cards；去除重复选择 UI                               |
| `zh-CN.ts`、`en-US.ts`                         | 更准确的主题说明、模式和状态文案                                         |
| `scripts/audit-ui-theme.mjs`                   | 增加未知 token、纯色、transition-all、默认 ease、focus、主题专属覆盖检查 |
| `DefaultLayout.vue`、`LayoutSidebar.vue`       | shell、导航、账号区的状态与 token 化                                     |
| `workbench-list.css`、`components/workbench/*` | 统一列表/卡片/空状态/数字排版                                            |
| Workflow / Multi-Agent 相关文件                | graph tokens、配置面板、调试状态、运行 trace                             |
| preview / editor / form preview 文件           | adapter、内容隔离、主题化 chrome                                         |

### 10.3 计划删除

无。

本次 redesign 不删除路由、页面、生产组件目录或旧业务逻辑。旧兼容规则只能在所有引用迁移并获得浏览器证据后逐条删除；删除需在实施计划中另行列明。

## 11. 实施阶段

### Phase 0：锁定系统

- 创建 `design.md` 和 token contract。
- 固化五款主题的 ID、mode、palette、字体、状态、动效和禁用规则。
- 增加 registry/apply-theme 单测。
- 不改业务页面。

### Phase 1：修复主题基础设施

- 统一 OKLCH 单一真相。
- 修复预挂载应用、dark class、color-scheme、重复 watch、未知 token。
- 建立 adapter 机制。
- 保持默认主题和用户已保存偏好向后兼容。

### Phase 2：共享 Chrome 与主题选择器

- 改造 shell、侧边栏、设置弹窗、主题卡和 Arco 基础组件。
- 建立完整八状态和 motion token。
- 先在五款主题下完成共享组件视觉对比。

### Phase 3：高风险业务表面

按顺序处理：

1. Workflow Detail + node info。
2. Multi-Agent + Graph Copilot。
3. Structured Service NodeConfig / FormConfig / FormPreview。
4. Prompt / Skill / Tool / Runtime Config 列表。
5. Preview、CodeMirror、Mermaid、ECharts、Markdown。

每完成一组就移除对应 compat 补丁，禁止把兼容层继续扩张当作完成。

### Phase 4：逐主题签名优化

- Babel Professional：暖纸 + 钴蓝 hairline。
- Agent Console：深色 lightness elevation + 工程 mono 角色。
- Local Lab：冷纸 + 黑墨执行 + 稀疏钴蓝网格。
- Workflow Grid：暖纸 + 强规则 + 受控 chartreuse。
- Quiet Analyst：靛黑 + 低眩光阅读 + lavender 选择。

每款主题必须用同一批页面做横向验证，不能只优化最适合自己的单一页面。

### Phase 5：Hallmark 响应式闭环

- 移除全局 `min-width: 1200px`。
- 侧边栏在窄屏变成可访问 sheet/disclosure。
- 复杂表格改为移动端可读结构或明确横向数据区域。
- Workflow 画布与配置面板在小屏使用分层切换，不把三栏强塞在 320px。
- 验证 320 / 375 / 414 / 768px。

在 Phase 5 完成前，只能表述为“桌面主题升级完成”，不能表述为“Hallmark 全门槛完成”。

## 12. 验收规格

### 12.1 静态与构建门槛

- `npm run type-check` 通过。
- `npm run build-only` 通过。
- 主题相关 Vitest 全部通过。
- `npm run audit:theme` 通过新增规则。
- `git diff --check` 通过。
- 生产主题代码中未知 `--app-*` token 数量为 0。
- 主题系统、app chrome 和业务控件中纯黑/纯白数量为 0。
- 主题相关文件中 `transition-all` 和默认 `ease` 数量为 0。
- App chrome 中中性色 Tailwind 硬编码数量为 0。
- 用户内容/可视化隔离区的字面量颜色必须进入明确 allowlist，并说明原因。

### 12.2 对比度与可访问性

- 正文：WCAG ≥ 4.5:1，目标 7:1。
- 大字、图标、边界和 focus ring：≥ 3:1。
- helper、placeholder：≥ 4.5:1。
- accent fill 必须使用经验证的 accent foreground。
- 每个可交互控件具有 default、hover、focus、active、disabled、loading、error、success。
- focus ring 立即显示，不动画。
- 错误、成功、运行和选中状态不依赖颜色单独表达。
- touch target 在触屏布局中至少 44×44px。
- `prefers-reduced-motion` 下空间动画归零或转为 ≤150ms opacity。

### 12.3 主题事务验收

每款主题验证：

- 首次选择。
- 刷新后保持。
- 新标签页读取一致。
- 两标签页切换同步。
- 非法 localStorage 值回退默认主题。
- light/dark class 与 data attribute 一致。
- 无默认浅色闪烁。
- 无一帧以上的混合主题。
- Mermaid、CodeMirror、Vue Flow、ECharts 和 Markdown chrome 同步更新。
- 切换主题不改变表单值、画布位置、节点选中、草稿或运行状态。

### 12.4 核心页面视觉矩阵

五款主题都必须覆盖以下代表性页面：

1. `/home`：shell、项目、收藏、空状态。
2. `/space/chat-services` 或同类工作台列表：搜索、分类、卡片、分页/加载。
3. `/space/workflows/:workflow_id`：画布、节点、右侧配置、调试。
4. `/space/agent-orchestration/:orchestration_id`：多 Agent、高密度状态和 trace。
5. `/space/structured-services/:structured_service_id`：复杂表单和预览隔离。
6. `/runtime-configs`：表单、表格、密钥和错误状态。
7. `/auth/login`：挂载前主题与暗色无闪烁。
8. 设置弹窗：五主题 specimen、键盘选择、失败回滚。

视觉验收使用现有测试数据，只读检查；不得删除、重置、truncate 或改写业务数据。若页面需要动态 ID，记录实际保留的 ID。

### 12.5 视口矩阵

桌面主题里程碑：

- 1200×800
- 1280×800
- 1440×900
- 1920×1080

Hallmark 完整里程碑：

- 320px
- 375px
- 414px
- 768px

所有视口要求：

- 无页面级横向滚动；`html/body` 使用 `overflow-x: clip`，不用 `hidden`。
- 点击文本不换两行。
- 图像/预览网格使用 `minmax(0, 1fr)`。
- 长标题和长英文 ID 可在容器内安全断行。
- 主题专属 section/surface 规则必须有相同移动端收敛规则。
- tab/radio 点击不引起滚动跳跃。

### 12.6 Hallmark Anti-slop 门槛

不得出现：

- 主题之间只换 accent 的“颜色皮肤”。
- 紫蓝/紫青/橙粉渐变和渐变文字。
- 纯黑、纯白和零 chroma 灰作为主表面。
- 暗色卡片彩色发光。
- 每张卡都 hover 抬升或 scale。
- card-in-card、三等分图标卡模板。
- 假浏览器、假 IDE、假终端窗口 chrome。
- 标题斜体强调、每个 section 都有编号 eyebrow。
- invented metrics、假 logo、假用户证明。
- `transition-all`、bounce、parallax、cursor follower、装饰性无限循环。

## 13. 风险与回滚

### 风险 1：一次迁移 236 个 Vue 文件范围过大

缓解：先建立 token contract 和 compat 层，再按页面族迁移。compat 只允许减少，不允许在 Phase 3 后新增。

### 风险 2：OKLCH 与 Arco RGB tuple 不兼容

缓解：OKLCH 是唯一设计源，RGB tuple 作为生成产物；用测试保证每款主题的 Arco bridge 与源 token 同步。

### 风险 3：第三方渲染器重新主题化导致内容变化

缓解：adapter 只改变 visual config，不销毁 editor/graph 实例，不改变用户数据和布局 state。

### 风险 4：暗色修复影响用户自定义预览

缓解：为 iframe、HTML、表单预览、用户 Markdown 内容建立明确 isolation boundary；只主题化外壳和工具栏。

### 风险 5：响应式改造扩大到业务重构

缓解：Phase 5 单独验收。主题基础与桌面视觉先闭环，但状态报告必须明确“desktop complete / Hallmark responsive pending”。

### 回滚策略

- 保持五个 ThemeId 和 localStorage key 不变。
- 每个 Phase 独立功能提交，基础设施、共享 chrome、业务表面、响应式分开。
- 旧 compat 规则只有在对应页面完成浏览器验证后才删除。
- 不删除旧页面或路由；出现回归时可按 Phase 回退，不需要恢复用户数据。

## 14. 明确决策与待确认项

### 已在本 Spec 中作出的决策

- 保留并完整升级现有五款主题，不新增第六款。
- 主题切换不改变业务布局几何。
- 采用一套共享 body + mono 字体，主题通过角色和字重形成差异。
- 不使用远程字体 CDN；若引入 Geist/Geist Mono，必须本地打包并核验许可。
- 不把 Mermaid/form preview 的局部主题合并成应用主题。
- 不通过添加渐变、发光、3D 背景或无意义动效提升“高级感”。
- 不删除生产文件。

### 实施前仍需最终确认

1. 是否批准在仓库中本地打包 Geist + Geist Mono；若不批准，则继续使用系统字体，但专业化效果会弱一档。
2. Phase 5 的全应用移动端适配是否与主题升级一起实施，还是作为下一期；无论选择哪种，状态报告都必须如实区分。
3. 视觉回归是否允许新增 Playwright/截图基线工具；若不新增，则使用现有浏览器能力进行人工证据留存。

这些确认不影响 Phase 0–4 的 Spec 完整性，但会影响最终 Hallmark 完成声明。

## 15. Definition of Done

只有同时满足以下条件，才能宣布“五款主题专业化升级完成”：

- 五款主题保留原 ID，用户偏好兼容。
- 五款主题在同一页面上可一眼区分，区别不只来自 accent。
- palette、字体、空间、边界、状态、图表、画布、代码和 motion 都由统一 token contract 管理。
- 主题应用无闪烁、无重复事务、无半套回滚状态。
- App chrome、Arco、Tailwind、Mermaid、CodeMirror、Vue Flow、ECharts、Markdown chrome 同步。
- 核心页面完成 5 主题 × 8 代表页面的浏览器视觉证据。
- 对比度、键盘、焦点、八状态和 reduced motion 验收通过。
- 主题债务审计达到本 Spec 的静态门槛。
- Phase 5 未完成时，交付名称必须明确写“桌面主题升级”，不得声称完整 Hallmark 闭环。
- 实际实施文件、测试命令、未完成项和保留测试数据 ID 均写入交付报告。

## 16. 本轮实施与验证说明

本 Spec 初版先作为执行蓝图生成，随后已在用户确认后落地 Phase 0–4 的主题基础设施与代表性页面改造。当前状态如下：

已完成：

- 五款 ThemeId、偏好 key、路由与业务语义保持不变。
- OKLCH 语义 token contract、兼容变量、Arco RGB bridge、`tokens.css`、`design.md` 与主题应用事务已落地。
- App chrome、Tailwind、主题选择器、设置弹窗、登录/注册、Python CodeMirror 与 Mermaid adapter 已接入。
- `npm run type-check`、`npm run build-only`、Prettier 与主题 contract/编辑器相关测试通过。
- 开发服务浏览器已逐一检查五款主题登录面：主题身份、明暗模式、卡片排版、横向溢出与默认宽度均通过；另完成 320/375/414/768px 登录面响应式检查。

仍需保持为明确未完成项：

- 已用隔离临时 API 与临时账号完成五款主题 × 八条代表路由的工作台壳层几何检查（`html/body` 无页面级横向溢出），并逐一留存五款主题首页截图；由于临时库为空，Workflow/Preview/配置页的真实数据密度、动态 ID 页面和多角色权限状态仍未完成浏览器证据。
- `/home` 已在隔离登录态通过 320 / 375 / 414 / 768px 响应式检查；移动端自动收敛为紧凑侧栏和单列 Hero，但全应用各路由的完整响应式矩阵仍待补齐。
- `npm run audit:theme` 仍报告遗留页面的中性色 Tailwind 与字面量颜色债务，需按页面族继续迁移。
- 全量单测仍有一个既有 `LoopContainerNode.spec.ts` 布局断言失败，本轮未修改该文件；需单独修复后再宣称全量绿色。
- APCA 全页面计算、真实业务数据态的键盘与 reduced-motion 证据仍待补齐。

因此当前交付名称应写为“桌面五款主题专业化升级（基础设施、登录面与隔离工作台壳层已复核）”，不能写成完整 Hallmark 闭环。
