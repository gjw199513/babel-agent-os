# 背景组件

本目录保存 Babel AgentOS UI 的动态、图案、图片和视频背景组件。主导出入口为 `index.ts`。

## 公共导出

| 组件 | 类型 |
| --- | --- |
| `AuroraBackground` | 极光渐变 |
| `BlackHoleBackground` | 黑洞动效 |
| `BubblesBackground` | 气泡动效 |
| `FallingStarsBackground` | 流星动效 |
| `FlickeringGrid` | 闪烁网格 |
| `ImageBackground` | 图片背景 |
| `InteractiveGridPattern` | 交互网格 |
| `LampEffect` | 灯光效果 |
| `LiquidBackground` | 液体动效 |
| `ParticleWhirlpool` | 粒子旋涡 |
| `ParticlesBackground` | 粒子背景 |
| `PatternBackground` | 静态图案 |
| `Ripple` | 水波纹 |
| `Sparkles` | 闪光粒子 |
| `Tetris` | 俄罗斯方块动效 |
| `VortexBackground` | 旋涡动效 |
| `WarpBackground` / `Beam` | 空间扭曲与光束 |
| `WavyBackground` | 波浪动效 |

`SnowfallBackground` 和 `VideoText` 保留在各自子目录中，但当前没有从主 `index.ts` 导出。需要单独使用时从对应子目录导入，并先确认当前页面的性能和资源配置。

## 基本用法

```vue
<template>
  <div class="relative min-h-64 overflow-hidden">
    <AuroraBackground class="absolute inset-0" />
    <div class="relative z-10">Content</div>
  </div>
</template>

<script setup lang="ts">
import { AuroraBackground } from '@/components/ui/backgrounds'
</script>
```

组件 Props 不统一。新增调用前直接检查目标组件的 `defineProps` 或类型定义，不要假设所有背景都支持相同的透明度、速度、颜色或尺寸参数。

## 结构化服务集成

结构化服务的背景选择与参数编辑位于：

```text
src/views/space/structured-services/components/abilities/
├── FormConfig.vue
├── BackgroundConfigPanel.vue
└── BackgroundRenderer.vue
```

新增背景类型时需要同步更新：

1. 背景组件及其子目录 `index.ts`。
2. 本目录主 `index.ts` 的导出。
3. 结构化服务的组件映射、默认配置和配置项。
4. 中英文界面文案。
5. 主题兼容、性能与构建检查。

## 资源与性能

- 图片和视频背景使用受控 URL，不把 Base64 大资源写入组件源码。
- `VideoText` 的默认资源为 `/videos/sample.mp4`；资源要求见 `public/videos/README.md`。
- 动画组件需要遵循容器尺寸，页面卸载时清理计时器、事件监听器和 WebGL/Canvas 资源。
- 列表页与低性能设备优先使用 `PatternBackground`、`FlickeringGrid` 等轻量背景。
- 文本和主要控件必须保持足够对比度，并兼容亮色与暗色主题。

## 验证

```bash
yarn type-check
yarn audit:theme
yarn build
```

涉及动效、上传资源或响应式布局时，还需要检查桌面端、移动端、亮色主题、暗色主题和 `prefers-reduced-motion` 状态。
