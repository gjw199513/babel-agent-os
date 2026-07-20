<template>
  <div class="border-l border-r flex flex-col h-full">
    <!-- 顶部标题 -->
    <div class="flex items-center h-16 border-b p-4">
      <div class="text-lg text-gray-700">显示配置</div>
    </div>
    <!-- 使用绝对定位的容器来确保滚动条正常工作 -->
    <div class="relative flex-1">
      <div class="absolute inset-0 config-scroll-container">
        <!-- 结构化服务信息配置 -->
        <div class="mb-5">
          <div class="mb-3 text-sm font-medium text-gray-700">结构化服务信息</div>
          <div class="bg-gray-50 p-4 rounded-lg">
            <div class="mb-3">
              <div class="mb-1 text-xs text-gray-600">结构化服务名称</div>
              <a-input
                size="small"
                :model-value="assistantConfig.name"
                @update:model-value="updateStructuredServiceName"
                placeholder="请输入结构化服务名称"
                class="w-full"
              />
            </div>
            <div>
              <div class="mb-1 text-xs text-gray-600">结构化服务描述</div>
              <a-textarea
                size="small"
                :model-value="assistantConfig.description"
                @update:model-value="updateStructuredServiceDesc"
                placeholder="请输入结构化服务描述"
                :auto-size="{ minRows: 2, maxRows: 4 }"
                class="w-full"
              />
            </div>
          </div>
        </div>

        <!-- 表单样式 -->
        <a-collapse :bordered="false" :default-active-key="['style', 'settings']">
          <template #expand-icon="{ active }">
            <icon-down v-if="active" />
            <icon-right v-else />
          </template>

          <!-- 统一样式配置 -->
          <a-collapse-item key="style" header="界面样式">
            <div class="bg-gray-50 p-4 rounded-lg">
              <div class="mb-4">
                <div class="mb-2 text-xs font-medium text-gray-600">基础模板</div>
                <a-radio-group
                  :model-value="formConfig.template"
                  @update:model-value="updateFormTemplate"
                  size="small"
                >
                  <a-radio value="standard">标准模板</a-radio>
                  <a-radio value="professional">专业模板</a-radio>
                  <a-radio value="creative">创意模板</a-radio>
                  <a-radio value="educational">教育模板</a-radio>
                </a-radio-group>
              </div>

              <div class="mb-4">
                <div class="mb-2 text-xs font-medium text-gray-600">主题色</div>
                <a-radio-group
                  :model-value="formConfig.theme"
                  @update:model-value="updateTheme"
                  size="small"
                >
                  <a-radio value="blue">蓝色</a-radio>
                  <a-radio value="green">绿色</a-radio>
                  <a-radio value="orange">橙色</a-radio>
                </a-radio-group>
              </div>

              <div class="mb-4">
                <div class="mb-2 text-xs font-medium text-gray-600">背景样式</div>
                <a-select
                  size="small"
                  class="w-full"
                  :model-value="selectedBackgroundType"
                  @update:model-value="updateBackgroundTypeForAll"
                  placeholder="请选择背景样式"
                >
                  <template v-for="option in backgroundOptions" :key="option.value">
                    <a-option :value="option.value">{{ option.label }}</a-option>
                  </template>
                </a-select>
              </div>

              <!-- 背景预览和参数配置面板 -->
              <div v-if="selectedBackgroundType" class="mb-4">
                <div class="mb-2 text-xs font-medium text-gray-600">背景参数配置</div>
                <div class="bg-white border border-gray-100 rounded-lg">
                  <!-- 参数配置面板 -->
                  <BackgroundConfigPanel
                    :component-type="selectedBackgroundType"
                    :config="mergedBackgroundConfig"
                    @update:config="updateBackgroundConfigForAll"
                    @upload:file="handleBackgroundFileUpload"
                  />
                </div>
              </div>

              <div class="mb-4">
                <div class="mb-2 text-xs font-medium text-gray-600">表单布局</div>
                <a-radio-group
                  :model-value="formConfig.layout"
                  @update:model-value="updateFormLayout"
                  size="small"
                >
                  <a-radio value="single">单列</a-radio>
                  <a-radio value="double">双列</a-radio>
                </a-radio-group>
              </div>

              <div class="mb-4">
                <div class="mb-2 text-xs font-medium text-gray-600">按钮样式</div>
                <a-select
                  size="small"
                  class="w-full"
                  :model-value="formConfig.button_style || getDefaultButtonStyle(formConfig.theme)"
                  @update:model-value="updateButtonStyle"
                  placeholder="请选择按钮样式"
                >
                  <a-option value="gradient-button">渐变按钮</a-option>
                  <a-option value="rainbow-button">彩虹按钮</a-option>
                  <a-option value="ripple-button">波纹按钮</a-option>
                  <a-option value="shimmer-button">闪光按钮</a-option>
                  <a-option value="interactive-hover-button">交互悬停按钮</a-option>
                </a-select>
              </div>

              <div class="mb-4">
                <div class="mb-2 text-xs font-medium text-gray-600">文本效果</div>
                <a-select
                  size="small"
                  class="w-full mb-2"
                  :model-value="displayConfig.text_effects?.title || 'text-highlight'"
                  @update:model-value="updateOutputTextEffect('title', String($event))"
                  placeholder="请选择标题文本效果"
                >
                  <a-option value="3d-text">3D文本</a-option>
                  <a-option value="colourful-text">彩色文本</a-option>
                  <a-option value="sparkles-text">闪光文本</a-option>
                  <a-option value="text-generate-effect">文本生成效果</a-option>
                  <a-option value="line-shadow-text">线影文本</a-option>
                  <a-option value="text-highlight">文本高亮</a-option>
                </a-select>

                <a-select
                  size="small"
                  class="w-full"
                  :model-value="displayConfig.text_effects?.generation || 'text-generate-effect'"
                  @update:model-value="updateOutputTextEffect('generation', String($event))"
                  placeholder="请选择生成内容文本效果"
                >
                  <a-option value="3d-text">3D文本</a-option>
                  <a-option value="colourful-text">彩色文本</a-option>
                  <a-option value="sparkles-text">闪光文本</a-option>
                  <a-option value="text-generate-effect">文本生成效果</a-option>
                  <a-option value="line-shadow-text">线影文本</a-option>
                  <a-option value="text-highlight">文本高亮</a-option>
                </a-select>
              </div>

              <div class="mb-4">
                <div class="mb-2 text-xs font-medium text-gray-600">输出组件样式</div>
                <a-select
                  size="small"
                  class="w-full"
                  :model-value="displayConfig.result_component?.type || '3d-card-effect'"
                  @update:model-value="updateOutputComponentType"
                  placeholder="请选择输出组件样式"
                >
                  <a-option value="3d-card-effect">3D卡片效果</a-option>
                  <a-option value="card-spotlight">聚光卡片</a-option>
                  <a-option value="flip-card">翻转卡片</a-option>
                  <a-option value="glare-card">炫光卡片</a-option>
                </a-select>
              </div>
            </div>
          </a-collapse-item>

          <!-- 高级设置 -->
          <a-collapse-item key="settings" header="高级设置">
            <div class="bg-gray-50 p-4 rounded-lg">
              <div class="mb-3">
                <a-checkbox
                  :model-value="settingsConfig.require_login"
                  @update:model-value="updateRequireLogin"
                >
                  需要登录
                </a-checkbox>
              </div>

              <div class="mb-3">
                <a-checkbox
                  :model-value="settingsConfig.collect_statistics"
                  @update:model-value="updateCollectStatistics"
                >
                  收集使用统计
                </a-checkbox>
              </div>

              <div>
                <div class="mb-1 text-xs font-medium text-gray-600">最大执行时间(秒)</div>
                <a-input-number
                  :model-value="settingsConfig.max_execution_time"
                  @update:model-value="updateMaxExecutionTime"
                  :min="1"
                  :max="3600"
                  size="small"
                  class="w-32"
                />
              </div>
            </div>
          </a-collapse-item>
        </a-collapse>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import BackgroundConfigPanel from './BackgroundConfigPanel.vue'
import * as BackgroundComponents from '@/components/ui/backgrounds'

// 自动保存相关变量
const autoSaveTimer = ref<NodeJS.Timeout | null>(null)
const autoSaveDelay = 1500 // 1.5秒延迟，防止频繁保存
const autoSaveInProgress = ref(false)

// 背景选项数据
const backgroundOptions = [
  { value: 'none', label: '无背景' },
  { value: 'aurora-background', label: '极光背景' },
  { value: 'black-hole-background', label: '黑洞背景' },
  { value: 'bubbles-background', label: '气泡背景' },
  { value: 'falling-stars-background', label: '流星背景' },
  { value: 'flickering-grid', label: '闪烁网格' },
  { value: 'image-background', label: '图片背景' },
  { value: 'interactive-grid-pattern', label: '交互网格' },
  { value: 'lamp-effect', label: '灯光效果' },
  { value: 'liquid-background', label: '液体背景' },
  { value: 'particle-whirlpool', label: '粒子旋涡' },
  { value: 'particles-background', label: '粒子背景' },
  { value: 'pattern-background', label: '图案背景' },
  { value: 'ripple', label: '水波纹' },
  { value: 'sparkles', label: '闪光粒子' },
  { value: 'tetris', label: '俄罗斯方块' },
  { value: 'vortex-background', label: '旋涡背景' },
  { value: 'warp-background', label: '扭曲背景' },
  { value: 'wavy-background', label: '波浪背景' },
]

// 结构化服务配置接口 - 支持多工作流
interface WorkflowConfig {
  id: string
  title?: string
  description?: string
  inputs: Record<string, InputConfig>
  outputs: Record<string, OutputConfig>
  config: {
    order: number
    is_default: boolean
    condition?: string
  }
}

interface InputConfig {
  componentType: string
  label: string
  placeholder: string
  required: boolean
}

interface OutputConfig {
  componentType: string
  label: string
  syntax_highlight: boolean
  auto_copy: boolean
}

// 结构化服务配置接口
interface StructuredServiceConfigType {
  name: string
  description: string
  workflow_id: string
  config: {
    prompt: string
    form: {
      template: string
      theme: string
      layout: string
      background?: {
        type: string
        config?: Record<string, any>
      }
      button_style?: string
      input_styles?: {
        text?: string
        textarea?: string
        select?: string
        file?: string
      }
      animations?: {
        form_entry?: string
        field_transition?: string
      }
    }
    inputs?: Record<string, InputConfig>
    outputs?: Record<string, OutputConfig>
    workflows?: WorkflowConfig[]
    display_config: {
      merge_strategy?: 'sequential' | 'tabbed' | 'conditional'
      background?: {
        type: string
        config?: Record<string, any>
      }
      text_effects?: {
        title?: string
        generation?: string
        important?: string
      }
      result_component?: {
        type: string
        alternatives?: string[]
      }
      settings?: {
        require_login: boolean
        collect_statistics: boolean
        max_execution_time: number
      }
    }
    settings: {
      require_login: boolean
      collect_statistics: boolean
      max_execution_time: number
    }
  }
}

// 声明props
const props = defineProps<{
  assistantConfig: StructuredServiceConfigType
  structuredServiceId?: string
}>()

// 声明事件
const emit = defineEmits<{
  (e: 'update:assistantConfig', value: StructuredServiceConfigType): void
}>()

// 计算属性 - 获取表单配置
const formConfig = computed(() => props.assistantConfig.config.form)

// 计算属性 - 获取设置配置
const settingsConfig = computed(() => props.assistantConfig.config.display_config.settings)

// 计算属性 - 获取输出配置
const displayConfig = computed(() => props.assistantConfig.config.display_config)

// 计算属性 - 获取统一背景类型
const selectedBackgroundType = computed(() => {
  // 优先使用表单背景类型，如果没有则使用输出背景类型，如果都没有则使用默认类型
  return (
    formConfig.value.background?.type ||
    displayConfig.value.background?.type ||
    getDefaultBackground(formConfig.value.theme || 'blue')
  )
})

// 计算属性 - 合并背景配置
const mergedBackgroundConfig = computed(() => {
  // 获取当前背景类型的默认配置
  const currentType = selectedBackgroundType.value
  const defaultConfig = getDefaultBackgroundConfig(currentType)

  // 获取表单和输出背景配置
  const formBgConfig = formConfig.value.background?.config || {}
  const outputBgConfig = displayConfig.value.background?.config || {}

  // 合并配置，优先使用表单配置
  return { ...defaultConfig, ...outputBgConfig, ...formBgConfig }
})

// 获取背景组件
const getBackgroundComponent = (type: string) => {
  const componentMap: Record<string, any> = {
    'aurora-background': BackgroundComponents.AuroraBackground,
    'black-hole-background': BackgroundComponents.BlackHoleBackground,
    'bubbles-background': BackgroundComponents.BubblesBackground,
    'falling-stars-background': BackgroundComponents.FallingStarsBackground,
    'flickering-grid': BackgroundComponents.FlickeringGrid,
    'image-background': BackgroundComponents.ImageBackground,
    'interactive-grid-pattern': BackgroundComponents.InteractiveGridPattern,
    'lamp-effect': BackgroundComponents.LampEffect,
    'liquid-background': BackgroundComponents.LiquidBackground,
    'particle-whirlpool': BackgroundComponents.ParticleWhirlpool,
    'particles-background': BackgroundComponents.ParticlesBackground,
    'pattern-background': BackgroundComponents.PatternBackground,
    ripple: BackgroundComponents.Ripple,
    sparkles: BackgroundComponents.Sparkles,
    tetris: BackgroundComponents.Tetris,
    'vortex-background': BackgroundComponents.VortexBackground,
    'warp-background': BackgroundComponents.WarpBackground,
    'wavy-background': BackgroundComponents.WavyBackground,
    none: null,
  }

  return componentMap[type] || null
}

// 获取背景类型的默认配置
const getDefaultBackgroundConfig = (type: string): Record<string, any> => {
  switch (type) {
    case 'none':
      return {}
    case 'aurora-background':
      return { opacity: 80, blur: 8, animationDuration: 12 }
    case 'black-hole-background':
      return {
        background: 'radial-gradient(circle at center, #000022, #000)',
        density: 300,
        speed: 0.5,
        holeRadius: 120,
        particleSize: 2,
        particleColor: '#ffffff',
      }
    case 'bubbles-background':
      return {
        background: 'linear-gradient(to bottom, #2980b9, #6dd5fa)',
        bubbleCount: 50,
        maxSize: 60,
        minSize: 10,
        speed: 2,
        colors: ['#ffffff', '#f0f0f0', '#e0e0e0'],
        opacity: 0.6,
      }
    case 'falling-stars-background':
      return {
        count: 50,
        color: '#ffffff',
      }
    case 'flickering-grid':
      return {
        squareSize: 4,
        gridGap: 6,
        flickerChance: 0.3,
        color: 'rgb(0, 0, 0)',
        maxOpacity: 0.2,
      }
    case 'image-background':
      return {
        src: '',
        blur: 0,
        opacity: 1,
      }
    case 'interactive-grid-pattern':
      return {
        width: 40,
        height: 40,
        horizontalSquares: 24,
        verticalSquares: 24,
        gridColor: '#cccccc',
        squareColor: '#165dff',
        opacity: 0.15,
      }
    case 'lamp-effect':
      return {
        intensity: 0.7,
        color: '#00CCFF',
        delay: 0.5,
        duration: 0.8,
        className: '',
      }
    case 'liquid-background':
      return {}
    case 'particle-whirlpool':
      return {
        blur: 0,
        particleCount: 2000,
        particleColor: '#0099ff',
        isRainbow: false,
      }
    case 'particles-background':
      return {
        color: '#FFF',
        quantity: 100,
        staticity: 50,
        ease: 50,
      }
    case 'pattern-background':
      return {
        animate: false,
        direction: 'top',
        variant: 'grid', // 可选值: 'grid', 'dot', 'big-dot'
        size: 'md',
        mask: 'ellipse',
        speed: 10000,
      }
    case 'ripple':
      return {
        baseCircleSize: 210,
        baseCircleOpacity: 0.24,
        circleOpacityDowngradeRatio: 0.03,
        waveSpeed: 80,
        spaceBetweenCircle: 70,
        numberOfCircles: 7,
        circleClass: '',
        color: 'primary',
        customColor: '#0099ff',
      }
    case 'snowfall-background':
      return {
        color: '#FFF',
        quantity: 100,
        speed: 1,
        maxRadius: 3,
        minRadius: 1,
        class: '',
      }
    case 'sparkles':
      return {
        background: '#0d47a1',
        particleColor: '#ffffff',
        minSize: 1,
        maxSize: 3,
        speed: 4,
        particleDensity: 120,
      }
    case 'tetris':
      return {
        class: '',
        base: 10,
        'square-color': '#165dff',
      }
    case 'video-text':
      return { src: '/videos/sample.mp4', fontSize: 20, fontWeight: 'bold', defaultText: 'BABEL_AGENT_OS' }
    case 'vortex-background':
      return {
        background: '#000',
        layers: 6,
        rotationSpeed: 0.005,
        colors: ['#ff0055', '#0099ff', '#22cc88', '#ffaa00', '#9900ff', '#ff0088'],
      }
    case 'warp-background':
      return { gridColor: 'rgba(100, 100, 100, 0.3)', perspective: 1200, beamSize: 25 }
    case 'wavy-background':
      return {
        colors: ['#38bdf8', '#818cf8', '#c084fc', '#e879f9', '#22d3ee'],
        waveWidth: 50,
        backgroundFill: 'black',
        blur: 10,
        speed: 'fast',
        waveOpacity: 0.5,
      }
    default:
      return {}
  }
}

// 本地提示词
const prompt = ref('')

// 初始化提示词
onMounted(() => {
  prompt.value = props.assistantConfig.config.prompt || ''
})

// 监听外部提示词变化
watch(
  () => props.assistantConfig.config.prompt,
  (newValue) => {
    if (newValue !== prompt.value) {
      prompt.value = newValue
    }
  },
)

// 更新结构化服务名称
const updateStructuredServiceName = (value: string) => {
  const newConfig = { ...props.assistantConfig }
  newConfig.name = value
  emit('update:assistantConfig', newConfig)
}

// 更新结构化服务描述
const updateStructuredServiceDesc = (value: string) => {
  const newConfig = { ...props.assistantConfig }
  newConfig.description = value
  emit('update:assistantConfig', newConfig)
}

// 更新表单模板
const updateFormTemplate = (value: string) => {
  const newConfig = { ...props.assistantConfig }
  newConfig.config = { ...newConfig.config }
  newConfig.config.form = { ...newConfig.config.form, template: value }
  emit('update:assistantConfig', newConfig)
}

// 更新主题 (同时更新表单和输出部分)
const updateTheme = (value: string) => {
  try {
    const newConfig = { ...props.assistantConfig }
    newConfig.config = { ...newConfig.config }

    // 更新表单主题
    newConfig.config.form = { ...newConfig.config.form, theme: value }

    // 根据主题设置默认背景
    const defaultBgType = getDefaultBackground(value)

    // 如果没有背景设置，为表单和输出都对话式服务默认背景
    if (!newConfig.config.form.background) {
      newConfig.config.form.background = { type: defaultBgType }
    } else if (value === 'green') {
      // 绿色主题时强制使用极光背景
      newConfig.config.form.background.type = 'aurora-background'
    }

    // 同样更新输出背景
    if (!newConfig.config.display_config) {
      newConfig.config.display_config = {
        background: { type: defaultBgType },
      }
    } else {
      newConfig.config.display_config = { ...newConfig.config.display_config }
    }

    if (!newConfig.config.display_config.background) {
      newConfig.config.display_config.background = { type: defaultBgType }
    } else if (value === 'green') {
      newConfig.config.display_config.background.type = 'aurora-background'
    }

    emit('update:assistantConfig', newConfig)
  } catch (e) {
    console.error('更新主题时出错:', e)
    // 在出错时，尝试进行更基本的更新
    try {
      // 创建一个最小但有效的配置对象
      const simpleConfig = {
        ...props.assistantConfig,
        name: props.assistantConfig?.name || 'Untitled',
        description: props.assistantConfig?.description || '',
        workflow_id: props.assistantConfig?.workflow_id || '',
        config: {
          prompt: props.assistantConfig?.config?.prompt || '',
          form: {
            template: props.assistantConfig?.config?.form?.template || 'standard',
            theme: value,
            layout: props.assistantConfig?.config?.form?.layout || 'single',
            background: {
              type: value,
              config: getDefaultBackgroundConfig(value),
            },
          },
          display_config: {
            background: {
              type: value,
              config: getDefaultBackgroundConfig(value),
            },
            // 保存settings到display_config中
            settings: {
              require_login: props.assistantConfig?.config?.settings?.require_login ?? false,
              collect_statistics:
                props.assistantConfig?.config?.settings?.collect_statistics ?? true,
              max_execution_time: props.assistantConfig?.config?.settings?.max_execution_time ?? 60,
            },
          },
          settings: {
            require_login: props.assistantConfig?.config?.settings?.require_login ?? false,
            collect_statistics: props.assistantConfig?.config?.settings?.collect_statistics ?? true,
            max_execution_time: props.assistantConfig?.config?.settings?.max_execution_time ?? 60,
          },
        },
      }
      emit('update:assistantConfig', simpleConfig)
    } catch (innerError) {
      console.error('后备更新也失败:', innerError)
    }
  }
}

// 根据主题获取默认背景
function getDefaultBackground(theme: string): string {
  switch (theme) {
    case 'blue':
      return 'liquid-background'
    case 'green':
      return 'aurora-background'
    case 'orange':
      return 'sparkles'
    default:
      return 'liquid-background'
  }
}

// 更新表单布局
const updateFormLayout = (value: string) => {
  const newConfig = { ...props.assistantConfig }
  newConfig.config = { ...newConfig.config }
  newConfig.config.form = { ...newConfig.config.form, layout: value }
  emit('update:assistantConfig', newConfig)
}

// 更新是否需要登录
const updateRequireLogin = (value: boolean) => {
  const newConfig = { ...props.assistantConfig }
  newConfig.config = { ...newConfig.config }
  newConfig.config.settings = { ...newConfig.config.settings, require_login: value }
  emit('update:assistantConfig', newConfig)
}

// 更新是否收集统计
const updateCollectStatistics = (value: boolean) => {
  const newConfig = { ...props.assistantConfig }
  newConfig.config = { ...newConfig.config }
  newConfig.config.settings = { ...newConfig.config.settings, collect_statistics: value }
  emit('update:assistantConfig', newConfig)
}

// 更新最大执行时间
const updateMaxExecutionTime = (value: number) => {
  const newConfig = { ...props.assistantConfig }
  newConfig.config = { ...newConfig.config }
  newConfig.config.settings = { ...newConfig.config.settings, max_execution_time: value }
  emit('update:assistantConfig', newConfig)
}

// 保存提示词到配置
const savePresetPrompt = () => {
  if (prompt.value !== props.assistantConfig.config.prompt) {
    const newConfig = { ...props.assistantConfig }
    newConfig.config = { ...newConfig.config, prompt: prompt.value }
    emit('update:assistantConfig', newConfig)
  }
}

// 获取或创建当前工作流配置
const getCurrentWorkflowConfig = () => {
  const config = props.assistantConfig.config

  // 如果已经有workflows数组
  if (config.workflows && config.workflows.length > 0) {
    // 查找当前工作流
    const currentWorkflow = config.workflows.find(
      (wf) => wf.id === props.assistantConfig.workflow_id,
    )
    if (currentWorkflow) {
      return currentWorkflow
    }

    // 如果没找到，返回第一个工作流
    return config.workflows[0]
  }

  // 如果没有workflows数组，使用旧结构的inputs和outputs
  return {
    id: props.assistantConfig.workflow_id,
    inputs: config.inputs || {},
    outputs: config.outputs || {},
    config: {
      order: 0,
      is_default: true,
    },
  }
}

// 迁移到新的数据结构 (在需要时调用)
const migrateToWorkflowsStructure = () => {
  // 如果已经使用新结构，不需要迁移
  if (props.assistantConfig.config.workflows) {
    return
  }

  const newConfig = { ...props.assistantConfig }
  newConfig.config = { ...newConfig.config }

  // 创建workflows数组
  newConfig.config.workflows = [
    {
      id: props.assistantConfig.workflow_id,
      inputs: newConfig.config.inputs || {},
      outputs: newConfig.config.outputs || {},
      config: {
        order: 0,
        is_default: true,
      },
    },
  ]

  // 移除旧字段（可选）
  // delete newConfig.config.inputs
  // delete newConfig.config.outputs

  emit('update:assistantConfig', newConfig)
}

// API适配 - 转换为API格式
const convertToApiFormat = (config: StructuredServiceConfigType): StructuredServiceConfigType => {
  // 如果没有使用新结构，直接返回
  if (!config.config.workflows) {
    return config
  }

  const apiConfig = { ...config }
  apiConfig.config = { ...apiConfig.config }

  // 查找当前工作流
  const currentWorkflow = getCurrentWorkflowConfig()

  // 兼容性处理 - 将当前工作流的inputs和outputs保存到旧结构位置
  apiConfig.config.inputs = currentWorkflow.inputs
  apiConfig.config.outputs = currentWorkflow.outputs

  return apiConfig
}

// API适配 - 从API格式转换
const convertFromApiFormat = (apiData: StructuredServiceConfigType): StructuredServiceConfigType => {
  // 如果已经有workflows结构，不需要转换
  if (apiData.config.workflows) {
    return apiData
  }

  const config = { ...apiData }
  config.config = { ...config.config }

  // 创建workflows数组
  config.config.workflows = [
    {
      id: config.workflow_id,
      inputs: config.config.inputs || {},
      outputs: config.config.outputs || {},
      config: {
        order: 0,
        is_default: true,
      },
    },
  ]

  return config
}

// 更新表单和输出的背景类型
const updateBackgroundTypeForAll = (value: string) => {
  try {
    const newConfig = { ...props.assistantConfig }
    newConfig.config = { ...newConfig.config }

    // 获取新背景类型的默认配置
    const defaultConfig = getDefaultBackgroundConfig(value)

    // 更新表单背景
    newConfig.config.form = { ...newConfig.config.form }
    if (!newConfig.config.form.background) {
      newConfig.config.form.background = {
        type: value,
        config: defaultConfig,
      }
    } else {
      // 先备份原配置
      const oldType = newConfig.config.form.background.type
      const oldConfig = newConfig.config.form.background.config || {}

      // 如果是相同类型，保留原配置；不同类型，则使用新类型的默认配置
      newConfig.config.form.background = {
        ...newConfig.config.form.background,
        type: value,
        config: oldType === value ? oldConfig : defaultConfig,
      }
    }

    // 同步更新输出背景
    newConfig.config.display_config = { ...newConfig.config.display_config }
    if (!newConfig.config.display_config.background) {
      newConfig.config.display_config.background = {
        type: value,
        config: defaultConfig,
      }
    } else {
      // 先备份原配置
      const oldType = newConfig.config.display_config.background.type
      const oldConfig = newConfig.config.display_config.background.config || {}

      // 如果是相同类型，保留原配置；不同类型，则使用新类型的默认配置
      newConfig.config.display_config.background = {
        ...newConfig.config.display_config.background,
        type: value,
        config: oldType === value ? oldConfig : defaultConfig,
      }
    }

    // 背景类型更新
    emit('update:assistantConfig', newConfig)
  } catch (e) {
    console.error('更新背景类型时出错:', e)
    // 在出错时，尝试进行更基本的更新
    try {
      // 创建一个最小但有效的配置对象
      const simpleConfig = {
        ...props.assistantConfig,
        name: props.assistantConfig?.name || 'Untitled',
        description: props.assistantConfig?.description || '',
        workflow_id: props.assistantConfig?.workflow_id || '',
        config: {
          prompt: props.assistantConfig?.config?.prompt || '',
          form: {
            template: props.assistantConfig?.config?.form?.template || 'standard',
            theme: props.assistantConfig?.config?.form?.theme || 'blue',
            layout: props.assistantConfig?.config?.form?.layout || 'single',
            background: {
              type: value,
              config: getDefaultBackgroundConfig(value),
            },
          },
          display_config: {
            background: {
              type: value,
              config: getDefaultBackgroundConfig(value),
            },
            // 保存settings到display_config中
            settings: {
              require_login: props.assistantConfig?.config?.settings?.require_login ?? false,
              collect_statistics:
                props.assistantConfig?.config?.settings?.collect_statistics ?? true,
              max_execution_time: props.assistantConfig?.config?.settings?.max_execution_time ?? 60,
            },
          },
          settings: {
            require_login: props.assistantConfig?.config?.settings?.require_login ?? false,
            collect_statistics: props.assistantConfig?.config?.settings?.collect_statistics ?? true,
            max_execution_time: props.assistantConfig?.config?.settings?.max_execution_time ?? 60,
          },
        },
      }
      emit('update:assistantConfig', simpleConfig)
    } catch (innerError) {
      console.error('后备更新也失败:', innerError)
    }
  }
}

// 更新表单和输出背景的完整配置
const updateBackgroundConfigForAll = (config: Record<string, any>) => {
  const newConfig = { ...props.assistantConfig }
  newConfig.config = { ...newConfig.config }

  // 获取当前选择的背景类型
  const currentBgType = selectedBackgroundType.value

  // 更新表单背景配置
  newConfig.config.form = { ...newConfig.config.form }
  if (!newConfig.config.form.background) {
    newConfig.config.form.background = {
      type: currentBgType,
      config: { ...config },
    }
  } else {
    newConfig.config.form.background = {
      ...newConfig.config.form.background,
      type: currentBgType, // 确保类型一致
      config: { ...(newConfig.config.form.background.config || {}), ...config }, // 合并配置
    }
  }

  // 同步更新输出背景配置
  newConfig.config.display_config = { ...newConfig.config.display_config }
  if (!newConfig.config.display_config.background) {
    newConfig.config.display_config.background = {
      type: currentBgType,
      config: { ...config },
    }
  } else {
    newConfig.config.display_config.background = {
      ...newConfig.config.display_config.background,
      type: currentBgType, // 确保类型一致
      config: { ...(newConfig.config.display_config.background.config || {}), ...config }, // 合并配置
    }
  }

  // 确保配置对象中的所有属性都被正确设置
  console.log('更新背景配置:', currentBgType, config)

  emit('update:assistantConfig', newConfig)
}

// 更新按钮样式
const updateButtonStyle = (value: string) => {
  const newConfig = { ...props.assistantConfig }
  newConfig.config = { ...newConfig.config }
  newConfig.config.form = { ...newConfig.config.form, button_style: value }
  emit('update:assistantConfig', newConfig)
}

// 获取默认按钮样式
const getDefaultButtonStyle = (theme: string): string => {
  switch (theme) {
    case 'blue':
      return 'ripple-button'
    case 'green':
      return 'gradient-button'
    case 'orange':
      return 'shimmer-button'
    default:
      return 'ripple-button'
  }
}

// 更新输出文本效果
const updateOutputTextEffect = (key: string, value: string) => {
  const newConfig = { ...props.assistantConfig }
  newConfig.config = { ...newConfig.config }
  newConfig.config.display_config = { ...newConfig.config.display_config }

  // 初始化text_effects对象（如果不存在）
  if (!newConfig.config.display_config.text_effects) {
    newConfig.config.display_config.text_effects = { [key]: value }
  } else {
    newConfig.config.display_config.text_effects = {
      ...newConfig.config.display_config.text_effects,
      [key]: value,
    }
  }

  emit('update:assistantConfig', newConfig)
}

// 更新输出组件类型
const updateOutputComponentType = (value: string) => {
  const newConfig = { ...props.assistantConfig }
  newConfig.config = { ...newConfig.config }
  newConfig.config.display_config = { ...newConfig.config.display_config }

  // 初始化result_component对象（如果不存在）
  if (!newConfig.config.display_config.result_component) {
    newConfig.config.display_config.result_component = { type: value }
  } else {
    newConfig.config.display_config.result_component = {
      ...newConfig.config.display_config.result_component,
      type: value,
    }
  }

  emit('update:assistantConfig', newConfig)
}

// 处理背景文件上传
const handleBackgroundFileUpload = (fieldName: string, fileUrl: string) => {
  // 创建一个新的配置对象，将文件URL设置到对应的字段
  const config = { [fieldName]: fileUrl }
  // 更新背景配置
  updateBackgroundConfigForAll(config)
}

// 清理背景参数，移除组件不支持的参数
const cleanedBackgroundParams = computed(() => {
  const params = { ...mergedBackgroundConfig.value }

  // 移除一些组件不支持的特殊参数
  // 例如，文件上传相关的状态控制参数
  const paramsToRemove = ['uploading', 'fileList', 'progress']
  paramsToRemove.forEach((param) => {
    if (param in params) {
      delete params[param]
    }
  })

  return params
})

// 监听配置变化，自动保存
watch(
  () => props.assistantConfig.config,
  () => {
    // 检查structuredServiceId是否有效
    if (!props.structuredServiceId || props.structuredServiceId === 'undefined') return

    // 清除之前的定时器
    if (autoSaveTimer.value) {
      clearTimeout(autoSaveTimer.value)
    }

    // 直接触发事件通知父组件进行保存
    emit('update:assistantConfig', props.assistantConfig)
  },
  { deep: true },
)

// 组件卸载前清除定时器
onBeforeUnmount(() => {
  if (autoSaveTimer.value) {
    clearTimeout(autoSaveTimer.value)
    autoSaveTimer.value = null
  }
})
</script>

<style scoped>
/* 表单样式 */
:deep(.arco-collapse-header) {
  font-size: 14px;
  font-weight: 500;
}

:deep(.arco-collapse-content-box) {
  padding: 0 !important;
  max-height: none !important;
  overflow: visible !important;
}

:deep(.arco-radio-group) {
  display: flex;
  gap: 12px;
}

/* 配置区域滚动容器 */
.config-scroll-container {
  flex: 1 !important;
  height: calc(100vh - 141px) !important;
  overflow-y: scroll !important;
  padding: 16px !important;
  scrollbar-width: auto !important;
  scrollbar-color: #c9cdd4 #f2f3f5 !important;
  display: block !important;
}

/* 针对WebKit浏览器的滚动条样式 */
.config-scroll-container::-webkit-scrollbar {
  width: 10px !important;
  display: block !important;
}

.config-scroll-container::-webkit-scrollbar-track {
  background: #f2f3f5 !important;
}

.config-scroll-container::-webkit-scrollbar-thumb {
  background-color: #c9cdd4 !important;
  border-radius: 4px !important;
}

/* 禁用所有可能的嵌套滚动 */
:deep(.arco-collapse) {
  overflow: visible !important;
}

:deep(.arco-collapse-item) {
  overflow: visible !important;
}

:deep(.arco-collapse-content) {
  overflow: visible !important;
}

:deep(.bg-component-config-panel) {
  max-height: none !important;
  overflow: visible !important;
}

/* 文本阴影以便在预览背景上能更好地显示文字 */
.text-shadow {
  text-shadow:
    0 1px 3px rgba(0, 0, 0, 0.6),
    0 1px 2px rgba(0, 0, 0, 0.4);
}
</style>
