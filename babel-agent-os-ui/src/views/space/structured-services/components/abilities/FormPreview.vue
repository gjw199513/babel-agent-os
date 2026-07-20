<template>
  <!-- 测试指示器已移除 -->

  <div class="min-w-[404px] w-full flex flex-col">
    <!-- 头部信息 -->
    <div class="flex items-center justify-between h-16 border-b p-4">
      <div class="text-lg text-gray-700">表单预览</div>
      <div class="flex items-center gap-2">
        <!-- 移除测试按钮 -->
        <a-button size="mini" class="rounded-lg px-2" @click="$emit('updateInputConfig')">
          重新加载
        </a-button>
      </div>
    </div>
    <!-- 预览区域 -->
    <div class="p-4 h-[calc(100vh-141px)] overflow-auto">
      <!-- 表单渲染 -->
      <div
        :class="[
          $style.formContainer,
          $style[`theme-${assistantConfig?.config?.form?.theme || 'light'}`],
          $style[`template-${assistantConfig?.config?.form?.template || 'standard'}`],
        ]"
        class="rounded-lg border mb-4 relative overflow-hidden min-h-[500px]"
      >
        <!-- 表单背景效果 -->
        <div
          class="absolute inset-0 -z-10 w-full h-full bg-transparent overflow-hidden"
          v-if="formBackgroundType !== 'none'"
        >
          <BackgroundRenderer
            :background-type="formBackgroundType"
            :background-props="getBackgroundProps(formConfig.background?.config)"
            :opacity="0.7"
          />
        </div>

        <!-- 表单头部 -->
        <div :class="[$style.formHeader, getTextEffectClass('title')]" class="mb-4 relative">
          <h2 :class="$style.formTitle">{{ assistantConfig?.name || '未命名结构化服务' }}</h2>
          <p :class="$style.formDescription">{{ assistantConfig?.description || '暂无描述' }}</p>
        </div>

        <!-- 根据配置渲染的表单 -->
        <div class="mb-4">
          <!-- 开始节点字段渲染 -->
          <div
            :class="[$style.formFields, getAnimationClass('form_entry')]"
            v-if="displayInputs.length > 0"
          >
            <div
              v-for="input in displayInputs"
              :key="input.name"
              :class="getAnimationClass('field_transition')"
            >
              <InputField
                :input="input"
                :config="getInputConfig(input.name)"
                v-model="formValues[input.name]"
                :error="formErrors[input.name]"
                :animationClass="getAnimationClass('field_transition')"
                :inputStyleClass="
                  getInputStyleClass(
                    getInputConfig(input.name)?.componentType === 'textarea'
                      ? 'textarea'
                      : getInputConfig(input.name)?.componentType === 'select'
                        ? 'select'
                        : getInputConfig(input.name)?.componentType === 'file'
                          ? 'file'
                          : 'text',
                  )
                "
                @validate="validateField"
              />
            </div>
          </div>

          <!-- 空状态 -->
          <div
            v-else
            :class="$style.formEmpty"
            class="text-center py-8 border border-dashed rounded-lg"
          >
            <div v-if="!assistantConfig.workflow_id">请先选择工作流以加载输入字段</div>
            <div v-else-if="!startNode">未找到有效的开始节点数据</div>
            <div v-else>开始节点未定义输入字段</div>
          </div>
        </div>

        <!-- 提交按钮 -->
        <div :class="$style.formFooter" class="flex justify-end relative">
          <div class="relative">
            <a-button
              :class="[$style.formSubmit, 'submit-button', getButtonStyleClass()]"
              type="primary"
              size="medium"
              class="px-5 relative"
              :loading="isSubmitting"
              @click="handleSubmit"
            >
              提交
              <div class="absolute inset-0 pointer-events-none z-10">
                <Ripple v-if="showRipple" />
              </div>
            </a-button>
          </div>
        </div>

        <!-- Separator with "输出结果" text -->
        <div class="relative z-10 my-6 flex items-center">
          <div class="flex-grow border-t border-gray-300"></div>
          <div
            class="flex-shrink mx-4 px-6 py-1 bg-gradient-to-r from-blue-50/90 via-blue-100/90 to-blue-50/90 backdrop-blur-sm rounded-full text-blue-600 text-sm flex items-center shadow-sm border border-blue-100/40"
          >
            <icon-arrow-down class="mr-2" />
            输出结果
          </div>
          <div class="flex-grow border-t border-gray-300"></div>
        </div>

        <!-- Wrapper for Output Content -->
        <div :class="[getOutputComponentClass()]" class="mt-6">
          <div class="flex items-center justify-between mb-3">
            <div
              :class="[$style.outputTitle, getTextEffectClass('output_title')]"
              class="font-medium"
            >
              输出预览
            </div>

            <!-- 运行时间显示 -->
            <div v-if="workflowRunning" class="text-sm text-green-600">
              运行时间: {{ executionTime }}秒
            </div>
          </div>

          <!-- 工作流运行状态 -->
          <div
            v-if="workflowRunning"
            class="mb-4 p-3 bg-green-50 border border-green-200 rounded-lg"
          >
            <div class="flex items-center gap-2 text-green-600 mb-2">
              <div
                class="flex-shrink-0 h-4 w-4 rounded-full border-2 border-green-600 border-t-transparent animate-spin"
              ></div>
              <span class="font-medium">工作流运行中</span>
            </div>
            <div class="text-sm text-gray-600">
              正在执行工作流，请勿关闭或刷新页面。已处理 {{ nodeResults.length }} 个节点。
            </div>
            <div v-if="nodeResults.length > 0" class="text-sm text-gray-600 mt-1">
              最近处理：{{ nodeResults[nodeResults.length - 1]?.node_data?.title || '处理中...' }}
            </div>
          </div>

          <!-- 工作流错误显示 -->
          <div v-if="workflowError" class="mb-4 p-3 bg-red-50 border border-red-200 rounded-lg">
            <div class="flex items-center gap-2 text-red-600 mb-2">
              <svg
                xmlns="http://www.w3.org/2000/svg"
                class="h-5 w-5"
                viewBox="0 0 20 20"
                fill="currentColor"
              >
                <path
                  fill-rule="evenodd"
                  d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z"
                  clip-rule="evenodd"
                />
              </svg>
              <span class="font-medium">工作流执行失败</span>
            </div>
            <div class="text-sm text-gray-700">{{ workflowError }}</div>
          </div>

          <!-- 工作流执行结果 -->
          <div v-if="workflowOutput" class="mb-4">
            <div class="flex items-center justify-between mb-2">
              <div class="font-medium text-green-600">工作流执行成功</div>
              <a-button
                size="mini"
                type="text"
                class="text-blue-500"
                @click="copyToClipboard(workflowOutput)"
              >
                复制结果
              </a-button>
            </div>
          </div>

          <!-- 无输出字段时的提示 -->
          <div
            v-if="!hasEndOutputs && !workflowOutput"
            :class="$style.outputEmpty"
            class="text-center py-4"
          >
            未定义输出字段
          </div>

          <!-- 输出字段预览/执行结果：固定渲染器实例，提交时只替换数据，避免复杂输出组件卸载竞态 -->
          <StructuredOutputRenderer
            v-else-if="hasEndOutputs"
            :outputs="endNode.outputs"
            :output-data="activeOutputData"
            :output-configs="assistantConfig.config.outputs"
            compact
          />

          <!-- 如果没有定义输出字段但有输出内容，则显示JSON -->
          <div v-else-if="workflowOutput" class="bg-gray-800 rounded-lg p-3 overflow-x-auto">
            <pre class="hljs json text-sm">
        <code v-html="formatAndHighlightJSON(workflowOutput)"></code>
      </pre>
          </div>
        </div>
      </div>

      <!-- 提示信息 -->
      <div
        :class="$style.infoBar"
        class="flex justify-between items-center text-xs bg-gray-50 p-2 rounded"
      >
        <div>
          <icon-check-circle class="text-green-500 mr-1" />
          <span>{{ loading ? '加载中...' : '准备就绪' }}</span>
        </div>
        <div>
          {{
            Math.ceil(
              ((assistantConfig?.name?.length || 0) + (assistantConfig?.description?.length || 0)) *
                1.5,
            )
          }}
          Tokens
        </div>
      </div>
    </div>
  </div>

  <!-- 移除测试组件 -->
  <!--
  <div v-if="showMermaidTest" class="mt-6 border-t pt-4">
    <div class="text-lg font-medium mb-2">Mermaid测试组件</div>
    <MermaidOutput :value="mermaidTestData" type="string" id="test-mermaid" :max-width="800" :show-copy-button="true"
      :show-download-button="true" :text-effect-class="getTextEffectClass('output_mermaid')"
      :button-style-class="getButtonStyleClass('small')" theme="default" />
  </div>
  -->
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import BackgroundRenderer from './BackgroundRenderer.vue'
import InputField from './InputField.vue'
import StructuredOutputRenderer from '../StructuredOutputRenderer.vue'
import { Ripple } from '@/components/ui/backgrounds'
import { CORS_ENABLED_SAMPLE_PDF_URL } from '@/utils/file-preview-url'
import {
  CodeOutput,
  HtmlOutput,
  JsonOutput,
  MarkdownOutput,
  TextOutput,
} from '@/components/preview'
// 暂时注释掉MermaidOutput导入
// import { MermaidOutput } from '@/components/preview'
import { Message } from '@arco-design/web-vue'
import { validateStructuredValue } from '@/utils/structured-value'
import { useDebugWorkflow } from '@/hooks/use-workflow'
import hljs from 'highlight.js/lib/core'
import json from 'highlight.js/lib/languages/json'
import 'highlight.js/styles/atom-one-dark.css'
import mermaid from 'mermaid'
// 导入类型定义
import type {
  StructuredServiceConfigType,
  InputConfig,
  InputField as InputFieldType,
  OutputConfig,
  OutputField,
  WorkflowNode,
} from '../../types/FormPreviewTypes'

// 初始化mermaid - 实际初始化将在onMounted中进行
// 这里只是声明引入

// 为window添加全局属性和方法的类型声明
declare global {
  interface Window {
    _htmlContents: Record<string, string>
    copyHtmlContent: (id: string) => void
    downloadHtmlFile: (id: string) => void
    exportHtmlAsImage: (id: string) => void
  }
}

// 注册JSON语言支持
hljs.registerLanguage('json', json)

// 定义props
const props = defineProps<{
  assistantConfig: StructuredServiceConfigType
  workflowLoading: boolean
  startNode: WorkflowNode | null
  endNode: WorkflowNode | null
  loading: boolean
}>()

// 定义emit
const emit = defineEmits(['updateInputConfig', 'executed'])

// 提交状态
const isSubmitting = ref(false)
const workflowRunning = ref(false)
const workflowError = ref('')
const workflowOutput = ref<Record<string, any> | null>(null)
const nodeResults = ref<Record<string, any>[]>([])
const executionTime = ref(0)
const executionStartTime = ref(0)
const currentHtmlContent = ref('')
const { handleDebugWorkflow } = useDebugWorkflow()

const flattenWorkflowInputs = (
  inputs: InputFieldType[],
  parentPath = '',
): InputFieldType[] => {
  // Object/List[Object] 作为完整字段交给 InputField，内部属性不能被展平。
  return inputs.map((input) => ({
    ...input,
    name: parentPath ? `${parentPath}.${input.name}` : input.name,
    required: Boolean(input.required),
  }))
}

const displayInputs = computed(() => flattenWorkflowInputs(props.startNode?.inputs || []))

const sampleOutputValue = (output: OutputField) => {
  const config = getOutputConfig(output.name)
  const displayFormat = config.displayFormat || config.componentType || ''
  const type = (output.type || '').toLowerCase()
  const label = config.label || output.description || output.name

  if (output.value?.content !== undefined) return output.value.content
  if (displayFormat === 'html') {
    return `<!doctype html>
<html>
  <body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; margin: 0; padding: 20px; background: #f7f8ff;">
    <section style="border: 1px solid #d7ddff; border-radius: 12px; padding: 18px; background: white;">
      <h2 style="margin: 0 0 10px; color: #1d4ed8;">${label}</h2>
      <p style="margin: 0; color: #334155;">这是 HTML 输出预览，会在隔离容器中渲染。</p>
    </section>
  </body>
</html>`
  }
  if (displayFormat === 'markdown') {
    return `## ${label}\n\n- 已识别结构化输入\n- 已生成渲染结果\n- 可直接复制或继续编辑`
  }
  if (displayFormat === 'json' || ['json', 'object', 'map'].includes(type)) {
    return {
      title: label,
      status: 'ready',
      metrics: { score: 92, items: 3 },
    }
  }
  if (displayFormat === 'code') {
    return `def render_result(payload):\n    return {\n        "title": "${label}",\n        "status": "ready"\n    }`
  }
  if (displayFormat === 'mermaid') {
    return `flowchart TD\n  A[提交表单] --> B[执行工作流]\n  B --> C[结构化输出]\n  C --> D[${label}]`
  }
  if (displayFormat === 'image') {
    return 'https://upload.wikimedia.org/wikipedia/commons/3/3f/Fronalpstock_big.jpg'
  }
  if (displayFormat === 'video') {
    return {
      name: '结构化服务视频预览.mp4',
      type: 'video/mp4',
      url: 'https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4',
    }
  }
  if (displayFormat === 'document' || displayFormat === 'file' || type.includes('file')) {
    return CORS_ENABLED_SAMPLE_PDF_URL
  }
  if (type === 'date') return '2026-07-09'
  if (type === 'datetime') return '2026-07-09 15:34:00'
  if (type.includes('list')) return [`${label} A`, `${label} B`]
  if (type === 'boolean') return true
  if (type === 'int' || type === 'integer') return 12
  if (type === 'float' || type === 'number') return 12.6

  return `${label} 的文本预览内容`
}

const previewOutputData = computed<Record<string, any>>(() => {
  const data: Record<string, any> = {}
  ;(props.endNode?.outputs || []).forEach((output) => {
    data[output.name] = sampleOutputValue(output)
  })
  return data
})

const hasEndOutputs = computed(() => Boolean(props.endNode?.outputs?.length))

const activeOutputData = computed<Record<string, any>>(() => workflowOutput.value || previewOutputData.value)

const setValueByPath = (target: Record<string, any>, path: string, value: any) => {
  const segments = path.split('.').filter(Boolean)
  if (segments.length === 0) return

  let current = target
  segments.slice(0, -1).forEach((segment) => {
    if (!current[segment] || typeof current[segment] !== 'object' || Array.isArray(current[segment])) {
      current[segment] = {}
    }
    current = current[segment]
  })
  current[segments[segments.length - 1]] = value
}

// 表单背景类型
const formBackgroundType = computed(() => {
  try {
    return (
      props.assistantConfig.config.form.background?.type ||
      getDefaultBackground(props.assistantConfig.config.form.theme)
    )
  } catch (e) {
    // 如果出现错误，返回一个安全的默认值
    return 'liquid-background'
  }
})

// 根据模板获取默认背景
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

// 获取默认按钮样式
function getDefaultButtonStyle(theme: string): string {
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

// 控制波纹效果
const showRipple = ref(false)

// 安全获取input配置
const getInputConfig = (name: string): InputConfig => {
  const inputs = props.assistantConfig.config.inputs || {}
  let config = inputs[name]

  if (!config) {
    // This fallback should ideally not be hit for fields actively using v-model,
    // as NodeConfig.vue should initialize them.
    // However, providing a structured default for safety.
    console.warn(
      `Input config for '${name}' not found in props, using temporary default for preview.`,
    )
    config = {
      componentType: 'text',
      label: name,
      placeholder: `请输入 ${name}...`,
      required: false,
      multiple: false,
      values: [], // Essential for v-model
      precision: 2, // Default precision
      width: 24,
      minRows: 3,
      maxRows: 6,
      options: [],
      inputType: 'string',
      isBooleanSelect: false,
      step: 1,
      allowClear: true,
      dateFormat: '',
      fileTypes: '',
      validationType: 'none',
      validationPattern: '',
      validationMessage: '',
      codeLanguage: 'python',
      codeLanguages: ['python', 'javascript', 'typescript', 'java', 'go', 'rust', 'sql', 'shell'],
    }
    // Do NOT try to assign this temporary config back to props.assistantConfig.config.inputs
    // as this component should not mutate props directly in this manner.
    return config as InputConfig
  }

  // Ensure essential properties for v-model and validation exist on the actual config from props
  if (!config.values) {
    // If the loaded config somehow misses 'values', initialize it.
    // This IS a direct modification of a nested prop property.
    // This is generally okay in Vue if the parent structure is reactive.
    config.values = []
  }
  if (typeof config.precision !== 'number') {
    config.precision = 2
  }
  const inputField = displayInputs.value.find((input) => input.name === name)
  if (inputField?.required) {
    config.required = true
  }
  if (config.validationType === undefined) {
    config.validationType = 'none'
  }
  if (config.validationPattern === undefined) {
    config.validationPattern = ''
  }
  if (config.validationMessage === undefined) {
    config.validationMessage = ''
  }
  if (config.codeLanguage === undefined) {
    config.codeLanguage = 'python'
  }
  if (!Array.isArray(config.codeLanguages)) {
    config.codeLanguages = ['python', 'javascript', 'typescript', 'java', 'go', 'rust', 'sql', 'shell']
  }
  return config
}

// 获取或创建指定输出字段的配置
const getOutputConfig = (name: string): OutputConfig => {
  // 使用本地变量而不是直接修改props
  const outputs = props.assistantConfig.config.outputs || {}

  if (!outputs[name]) {
    console.log(`字段 ${name} 未找到配置，使用默认配置`)
    // 这里我们只是返回一个默认配置，而不是修改props
    return {
      componentType: 'text',
      label: name,
      syntax_highlight: true,
      auto_copy: false,
      displayFormat: 'text', // 确保默认情况下有displayFormat
      // HTML特有配置
      html_show_copy_button: true,
      html_show_download_button: true,
      html_show_export_image_button: true,
      // Mermaid特有配置
      mermaid_show_copy_button: true,
      mermaid_show_download_button: true,
      mermaid_show_export_image_button: true,
      mermaid_theme: 'default',
      mermaid_max_width: 800,
    }
  }

  // 确保现有配置也包含所有必要属性
  const config = outputs[name]
  console.log(`字段 ${name} 配置:`, config)

  // 使用展开操作符创建新对象，不影响原对象
  // 确保displayFormat有值，这可能是问题所在
  if (!config.displayFormat) {
    console.log(`警告: 字段 ${name} 的 displayFormat 未设置，默认为 'text'`)
  }

  return {
    ...config,
    // 确保一定有displayFormat值
    displayFormat: config.displayFormat || 'text',
    // HTML特有配置
    html_show_copy_button: config.html_show_copy_button !== false,
    html_show_download_button: config.html_show_download_button !== false,
    html_show_export_image_button: config.html_show_export_image_button !== false,
    // Mermaid特有配置
    mermaid_show_copy_button: config.mermaid_show_copy_button !== false,
    mermaid_show_download_button: config.mermaid_show_download_button !== false,
    mermaid_show_export_image_button: config.mermaid_show_export_image_button !== false,
    mermaid_theme: config.mermaid_theme || 'default',
    mermaid_max_width: config.mermaid_max_width || 800,
  }
}

// 根据参数类型返回对应的颜色
const getTypeColor = (type: string): string => {
  if (type === 'string') return 'blue'
  if (type.includes('file')) return 'green'
  if (type.includes('list')) return 'orange'
  if (type === 'boolean') return 'purple'
  if (type.includes('int') || type.includes('float')) return 'cyan'
  if (type.includes('date')) return 'magenta'
  return 'gray'
}

// 模板配置计算属性
const formLayout = computed(() => {
  return props.assistantConfig.config.form.layout || 'single'
})

// 提交按钮事件 - 显示波纹效果
function handleSubmitHover() {
  showRipple.value = true
}

function handleSubmitLeave() {
  showRipple.value = false
}

// 获取按钮样式类名
const getButtonStyleClass = (size?: string): string => {
  const buttonStyle =
    props.assistantConfig.config.form.button_style ||
    getDefaultButtonStyle(props.assistantConfig.config.form.theme)

  if (size === 'small') {
    return `button-${buttonStyle}-small`
  }

  return `button-${buttonStyle}`
}

// 获取文本效果样式类名
const getTextEffectClass = (textType: string): string => {
  if (textType === 'title') {
    const titleEffect =
      props.assistantConfig.config.display_config.text_effects?.title || 'text-highlight'
    return `text-effect-${titleEffect}`
  }

  if (textType === 'output_title') {
    return 'text-effect-bold'
  }

  if (textType === 'output_text') {
    const textEffect =
      props.assistantConfig.config.display_config.text_effects?.generation || 'text-generate-effect'
    return `text-effect-${textEffect}`
  }

  if (textType === 'output_markdown') {
    const textEffect =
      props.assistantConfig.config.display_config.text_effects?.important || 'sparkles-text'
    return `text-effect-${textEffect}`
  }

  return ''
}

// 获取输入样式类名
const getInputStyleClass = (type: string): string => {
  try {
    const styles = props.assistantConfig?.config?.form?.input_styles || {}
    return styles[type as keyof typeof styles] || 'standard-input'
  } catch (e) {
    return 'standard-input'
  }
}

// 获取动画效果类名
const getAnimationClass = (animationType: string): string => {
  if (animationType === 'form_entry') {
    const entryAnimation =
      props.assistantConfig?.config?.form?.animations?.form_entry || 'animated-list'
    return `animation-${entryAnimation}`
  }

  if (animationType === 'field_transition') {
    const fieldAnimation =
      props.assistantConfig?.config?.form?.animations?.field_transition || 'morphing-tabs'
    return `animation-${fieldAnimation}`
  }

  return ''
}

// 获取输出组件样式类名
const getOutputComponentClass = (): string => {
  const componentType =
    props.assistantConfig.config.display_config.result_component?.type || '3d-card-effect'
  return `output-component-${componentType}`
}

// 计算属性 - 获取表单配置
const formConfig = computed(() => props.assistantConfig.config.form)

// 计算属性 - 获取输出配置
const outputConfig = computed(() => props.assistantConfig.config.display_config)

// 格式化参数值，便于展示
const formatValue = (value: any): string => {
  if (Array.isArray(value)) {
    return JSON.stringify(value)
  }
  if (typeof value === 'object' && value !== null) {
    return JSON.stringify(value)
  }
  return String(value)
}

// 获取背景组件的props
const getBackgroundProps = (config?: Record<string, any>) => {
  if (!config) return {}

  // 做一个浅拷贝，防止直接修改原对象
  const props = { ...config }

  // 为ripple组件处理颜色参数
  if (formBackgroundType.value === 'ripple') {
    props.baseCircleSize = Number(props.baseCircleSize || 210)
    props.baseCircleOpacity = Number(props.baseCircleOpacity || 0.24)
    props.circleOpacityDowngradeRatio = Number(props.circleOpacityDowngradeRatio || 0.03)
    props.waveSpeed = Number(props.waveSpeed || 80)
    props.spaceBetweenCircle = Number(props.spaceBetweenCircle || 70)
    props.numberOfCircles = Number(props.numberOfCircles || 7)
    props.color = props.color || 'primary'
    props.customColor = props.customColor || '#0099ff'
  }

  // 为tetris组件处理参数
  if (formBackgroundType.value === 'tetris') {
    props.base = Number(props.base || 10)
    // tetris组件使用square-color命名，而不是squareColor
    props['square-color'] = props['square-color'] || '#165dff'
  }

  // 粒子背景参数处理
  if (formBackgroundType.value === 'particles-background') {
    props.color = props.color || '#FFF'
    props.quantity = Number(props.quantity || 100)
    props.staticity = Number(props.staticity || 50)
    props.ease = Number(props.ease || 50)
  }

  // 图案背景处理
  if (formBackgroundType.value === 'pattern-background') {
    // 确保必要的属性存在
    props.animate = props.animate !== undefined ? Boolean(props.animate) : false
    // 确保variant是有效值：'grid', 'dot', 或 'big-dot'
    props.variant = ['grid', 'dot', 'big-dot'].includes(props.variant) ? props.variant : 'grid'
    props.size = props.size || 'md'
    props.direction = props.direction || 'top'
    props.mask = props.mask || 'ellipse'
    props.speed = Number(props.speed || 10000)
  }

  // 闪光粒子背景
  if (formBackgroundType.value === 'sparkles') {
    props.background = props.background || '#0d47a1'
    props.particleColor = props.particleColor || '#ffffff'
    props.minSize = Number(props.minSize || 1)
    props.maxSize = Number(props.maxSize || 3)
    props.speed = Number(props.speed || 4)
    props.particleDensity = Number(props.particleDensity || 120)
  }

  // 旋涡背景
  if (formBackgroundType.value === 'vortex-background') {
    props.background = props.background || '#000'
    props.layers = Number(props.layers || 6)
    props.rotationSpeed = Number(props.rotationSpeed || 0.005)
    if (!Array.isArray(props.colors)) {
      props.colors = props.colors
        ? String(props.colors).split(',')
        : ['#ff0055', '#0099ff', '#22cc88', '#ffaa00', '#9900ff', '#ff0088']
    }
  }

  // 扭曲背景
  if (formBackgroundType.value === 'warp-background') {
    props.gridColor = props.gridColor || 'rgba(100, 100, 100, 0.3)'
    props.perspective = Number(props.perspective || 1200)
    props.beamSize = Number(props.beamSize || 25)
  }

  // 灯光效果参数处理
  if (formBackgroundType.value === 'lamp-effect') {
    // 确保intensity是数字
    props.intensity = Number(props.intensity || 0.7)
    props.color = props.color || '#00CCFF'
    props.delay = Number(props.delay || 0.5)
    props.duration = Number(props.duration || 0.8)
    props.className = props.className || ''
  }

  return props
}

// 获取背景组件 - 现在使用BackgroundRenderer组件代替直接引用
const getBackgroundComponent = (type: string): any => {
  // 已经使用BackgroundRenderer组件，所以这里统一返回div
  return 'div'
}

// 刷新预览
const refreshPreview = () => {
  // 强制重新渲染背景组件
  const newFormConfig = { ...formConfig.value }
  const newOutputConfig = { ...outputConfig.value }

  // 如果有背景配置，尝试触发重新渲染
  if (newFormConfig.background?.config) {
    // 复制一份配置对象并设置回去，触发响应式更新
    newFormConfig.background.config = { ...newFormConfig.background.config }
  }

  if (newOutputConfig.background?.config) {
    // 复制一份配置对象并设置回去，触发响应式更新
    newOutputConfig.background.config = { ...newOutputConfig.background.config }
  }
}

// 表单值状态
const formValues = ref<Record<string, any>>({})

const hasWorkflowDefaultValue = (input: InputFieldType) => {
  return input.value?.type === 'literal' && input.value.content !== undefined && input.value.content !== null
}

const getWorkflowDefaultValue = (input: InputFieldType) => {
  if (!hasWorkflowDefaultValue(input)) return undefined
  const value = input.value.content
  if (Array.isArray(value) || (value && typeof value === 'object')) {
    return JSON.parse(JSON.stringify(value))
  }
  return value
}

const toFormDefaultValue = (input: InputFieldType, value: any) => {
  if (['json', 'map'].includes(input.type.toLowerCase()) && value !== undefined && value !== null) {
    return typeof value === 'string' ? value : JSON.stringify(value, null, 2)
  }
  return value
}

const optionValueOf = (option: any) => {
  if (option && typeof option === 'object' && 'value' in option) return option.value
  return option
}

const isSameOptionValue = (left: any, right: any) => {
  return left === right || String(left) === String(right)
}

const getConfigOptionValues = (config?: InputConfig) => {
  return (config?.options || []).map(optionValueOf)
}

const normalizeSelectFormValue = (config: InputConfig | undefined, value: any) => {
  if (!config || !['select', 'multiselect'].includes(config.componentType)) return value
  const optionValues = getConfigOptionValues(config)
  if (optionValues.length === 0) return config.componentType === 'multiselect' || config.multiple ? [] : undefined

  if (config.componentType === 'multiselect' || config.multiple) {
    const values = Array.isArray(value)
      ? value
      : value === undefined || value === null || value === ''
        ? []
        : [value]
    return values.filter((item) => optionValues.some((optionValue) => isSameOptionValue(optionValue, item)))
  }

  return optionValues.some((optionValue) => isSameOptionValue(optionValue, value)) ? value : undefined
}

const parseStructuredFormValue = (input: InputFieldType, value: any) => {
  if (!['json', 'object', 'map'].includes(input.type.toLowerCase())) return value
  if (value === undefined || value === null || value === '') return {}
  return typeof value === 'string' ? JSON.parse(value) : value
}

const isEmptyValue = (value: any) => value === undefined || value === null || value === '' || (Array.isArray(value) && value.length === 0)

const parseBooleanValue = (value: any) => {
  if (typeof value === 'string') return value.toLowerCase() === 'true'
  return Boolean(value)
}

const textValidationRule = (config: InputConfig) => {
  const componentType = config.componentType
  const validationType = componentType === 'regex' ? 'regex' : config.validationType
  if (componentType === 'email' || validationType === 'email') {
    return {
      pattern: /^[^\s@]+@[^\s@]+\.[^\s@]+$/,
      message: config.validationMessage || '请输入有效的邮箱地址',
    }
  }
  if (componentType === 'phone' || validationType === 'phone') {
    return {
      pattern: /^(\+?\d{1,4}[-\s]?)?(\d[-\s]?){6,14}\d$/,
      message: config.validationMessage || '请输入有效的电话号',
    }
  }
  if (componentType === 'url' || validationType === 'url') {
    return {
      pattern: /^https?:\/\/[^\s]+$/i,
      message: config.validationMessage || '请输入以 http:// 或 https:// 开头的 URL',
    }
  }
  if (validationType === 'regex' && config.validationPattern) {
    return {
      pattern: new RegExp(config.validationPattern),
      message: config.validationMessage || '输入内容不符合格式要求',
    }
  }
  return null
}

const parseListValue = (input: InputFieldType, value: any) => {
  const type = input.type.toLowerCase()
  if (!type.startsWith('list[')) return value
  const values = Array.isArray(value) ? value : value === undefined || value === null || value === '' ? [] : [value]
  if (type === 'list[int]') return values.map((item) => parseInt(item, 10)).filter((item) => !Number.isNaN(item))
  if (type === 'list[float]') return values.map((item) => parseFloat(item)).filter((item) => !Number.isNaN(item))
  if (type === 'list[boolean]') return values.map(parseBooleanValue)
  return values
}

// 初始化表单值
watch(
  displayInputs,
  (inputs) => {
    if (inputs.length > 0) {
      // 清空旧的表单错误
      formErrors.value = {}

      // 重新初始化表单值
      const newValues: Record<string, any> = {}

      inputs.forEach((input) => {
        const inputConfig = props.assistantConfig.config.inputs?.[input.name]
        const inputType = input.type.toLowerCase()
        const workflowDefaultValue = getWorkflowDefaultValue(input)

        // 根据字段类型设置合适的初始值
        if (workflowDefaultValue !== undefined) {
          newValues[input.name] = normalizeSelectFormValue(
            inputConfig,
            toFormDefaultValue(input, workflowDefaultValue),
          )
        } else if (
          inputType.includes('list') ||
          inputConfig?.componentType === 'upload' ||
          inputConfig?.componentType === 'input-tag'
        ) {
          // 列表类型、上传组件或标签组件使用数组
          const initialValues = inputConfig?.values || []
          newValues[input.name] = [...initialValues]
        } else if (inputType.includes('int') || inputType.includes('float')) {
          // 数字类型
          newValues[input.name] = null
        } else if (inputType === 'boolean') {
          // 布尔类型
          newValues[input.name] = false
        } else {
          // 默认为字符串类型
          newValues[input.name] = ''
        }
      })

      formValues.value = newValues
    }
  },
  { immediate: true },
)

// 格式化并高亮JSON
function formatAndHighlightJSON(jsonData: any): string {
  try {
    // 确保jsonData是字符串形式的JSON，使用2空格缩进确保换行
    let jsonString = typeof jsonData === 'string' ? jsonData : JSON.stringify(jsonData, null, 2)

    // 确保字符串格式的JSON被正确解析和重新格式化（包含换行）
    if (typeof jsonData === 'string') {
      try {
        // 尝试解析再重新格式化，确保标准的缩进格式
        const parsed = JSON.parse(jsonData)
        jsonString = JSON.stringify(parsed, null, 2)
      } catch (e) {
        // 解析失败，保持原样
        console.log('JSON解析失败，使用原始字符串')
      }
    }

    // 使用hljs高亮
    const highlighted = hljs.highlight(jsonString, { language: 'json' }).value

    // 确保换行符被转换为<br>标签
    const finalHighlighted = highlighted.replace(/\n/g, '<br>')
    return finalHighlighted
  } catch (error) {
    console.error('JSON格式化出错:', error)
    // 如果失败，尝试使用基本的格式化
    try {
      if (typeof jsonData === 'string') {
        // 尝试解析JSON字符串
        try {
          const parsedJson = JSON.parse(jsonData)
          const formatted = JSON.stringify(parsedJson, null, 2)
          // 确保换行符被转换为<br>标签
          return formatted.replace(/\n/g, '<br>')
        } catch (e) {
          // 解析失败，使用原始字符串并转换换行
          return jsonData.replace(/\n/g, '<br>')
        }
      }
      const formatted = JSON.stringify(jsonData, null, 2)
      // 确保换行符被转换为<br>标签
      return formatted.replace(/\n/g, '<br>')
    } catch (e) {
      // 都失败了，返回原始内容，也确保换行
      const str = String(jsonData)
      return str.replace(/\n/g, '<br>')
    }
  }
}

// 通过组件化已经移除了getFormattedJSONHTML函数

// 通用复制函数，保留用于其他用途
function copyToClipboard(data: any): void {
  try {
    let textToCopy = ''

    // 根据数据类型确定如何处理
    if (typeof data === 'string') {
      // 字符串直接复制
      textToCopy = data
    } else {
      // 对象或其他类型转为JSON
      textToCopy = JSON.stringify(data, null, 2)
    }

    navigator.clipboard
      .writeText(textToCopy)
      .then(() => {
        Message.success('已复制到剪贴板')
      })
      .catch((error) => {
        console.error('剪贴板API错误:', error)
        // 兼容方案：创建一个临时文本区域进行复制
        const textarea = document.createElement('textarea')
        textarea.value = textToCopy
        document.body.appendChild(textarea)
        textarea.select()
        document.execCommand('copy')
        document.body.removeChild(textarea)
        Message.success('已复制到剪贴板')
      })
  } catch (error) {
    console.error('复制失败:', error)
    Message.error('复制失败')
  }
}

// 替换handleSubmit函数
async function handleSubmit() {
  // 如果工作流正在运行，则显示提示并返回
  if (workflowRunning.value) {
    Message.warning('工作流正在执行中，请勿重复提交')
    return
  }

  // 清空表单错误和上一次的输出
  formErrors.value = {}
  workflowError.value = ''
  workflowOutput.value = null
  nodeResults.value = []

  // 开始提交
  isSubmitting.value = true
  workflowRunning.value = true
  executionStartTime.value = Date.now()

  // 开始定时更新执行时间
  const executionTimer = setInterval(() => {
    executionTime.value = Math.floor((Date.now() - executionStartTime.value) / 1000)
  }, 1000)

  try {
    // 校验必填项
    let isValid = true
    if (displayInputs.value.length > 0) {
      for (const input of displayInputs.value) {
        // 使用 getInputConfig 获取结构化服务表单级别的必填配置
        const inputConfig = getInputConfig(input.name)
        if (input.required || inputConfig?.required) {
          // <--- 修改此处的判断条件
          const value = formValues.value[input.name]
          const fieldType = input.type.toLowerCase()

          // 针对不同类型的字段判断是否为空
          let isEmpty = false

          if (fieldType.includes('list')) {
            // 列表类型，检查是否有有效元素
            isEmpty = !Array.isArray(value) || value.length === 0

            // 特殊处理列表类型 - 即使有值，也可能显示为空
            if (!isEmpty && typeof value[0] === 'string' && value[0].trim() === '') {
              isEmpty = true
            }
          } else if (typeof value === 'string') {
            // 字符串类型，检查是否为空字符串
            isEmpty = value.trim() === ''
          } else {
            // 其他类型，检查是否为null或undefined
            isEmpty = value === null || value === undefined
          }

          if (isEmpty) {
            const fieldLabel = inputConfig?.label || input.name
            formErrors.value[input.name] = `${fieldLabel}为必填项，请填写`
            console.error(`字段 ${input.name} (${fieldLabel}) 验证失败:`, { value, isEmpty })
            isValid = false
          }

          if (!isEmpty && (input.type === 'object' || input.type === 'list[object]')) {
            const structuredError = validateStructuredValue(input, value, inputConfig?.label || input.name)
            if (structuredError) {
              formErrors.value[input.name] = structuredError
              isValid = false
            }
          }
        }

        const value = formValues.value[input.name]
        const isEmpty =
          value === undefined ||
          value === null ||
          value === '' ||
          (Array.isArray(value) && value.length === 0)
        if (!isEmpty && typeof value === 'string') {
          try {
            const rule = textValidationRule(inputConfig)
            if (rule && !rule.pattern.test(value)) {
              formErrors.value[input.name] = rule.message
              isValid = false
            }
          } catch (error) {
            formErrors.value[input.name] = '正则表达式配置无效，请检查表单配置'
            isValid = false
          }
        }
      }
    }

    // 如果存在校验错误，提示并中断提交
    if (!isValid) {
      Message.error('请填写所有必填项后再提交')

      // 添加自动滚动到第一个错误的功能
      nextTick(() => {
        // 获取第一个错误字段的名称
        const firstErrorField = Object.keys(formErrors.value)[0]
        if (firstErrorField) {
          // 查找对应的DOM元素
          const errorElement = document.querySelector(`[data-field-name="${firstErrorField}"]`)
          if (errorElement) {
            // 平滑滚动到该元素
            errorElement.scrollIntoView({ behavior: 'smooth', block: 'center' })
          }
        }
      })

      isSubmitting.value = false
      workflowRunning.value = false
      clearInterval(executionTimer)
      return
    }

    // 检查工作流ID是否存在
    if (!props.assistantConfig.workflow_id) {
      Message.error('未选择工作流')
      isSubmitting.value = false
      workflowRunning.value = false
      clearInterval(executionTimer)
      return
    }

    // 预处理表单数据
    const processedFormData = preprocessFormData()

    // 调用工作流执行API
    await handleDebugWorkflow(
      props.assistantConfig.workflow_id,
      processedFormData,
      (event_response) => {
        // 收集节点执行结果
        nodeResults.value.push(event_response?.data)

        // 检查是否为结束节点，如果是则将输出保存到workflowOutput
        if (event_response?.data?.node_data?.node_type === 'end') {
          workflowOutput.value = event_response?.data?.outputs || {}

          // 确保清除消息并设置状态为已完成
          Message.clear()
          Message.success('工作流执行完成')

          // 明确设置工作流运行状态为false
          workflowRunning.value = false
          isSubmitting.value = false
        }
      },
    )
  } catch (error: any) {
    workflowError.value = error.message || '执行过程中发生错误'
    Message.clear()
    Message.error(workflowError.value)

    // 确保在出错时也设置状态为已完成
    workflowRunning.value = false
    isSubmitting.value = false
  } finally {
    clearInterval(executionTimer)
  }
}

// 添加预处理表单数据函数
function preprocessFormData(): Record<string, any> {
  const processedData: Record<string, any> = {}

  if (displayInputs.value.length > 0) {
    displayInputs.value.forEach((input: any) => {
      const value = formValues.value[input.name]
      let processedValue = value

      // 针对不同类型的数据进行预处理
      if (input.type === 'file' && value?.id) {
        processedValue = {
          type: 'file',
          id: value.id,
          name: value.name,
          key: value.key,
        }
      } else if (input.type === 'list[file]' && Array.isArray(value)) {
        processedValue = value.map((file: any) => ({
          type: 'file',
          id: file.id,
          name: file.name,
          key: file.key,
        }))
      } else if (input.type === 'int' && value !== undefined && value !== '') {
        // 处理整数类型
        processedValue = parseInt(value, 10)
      } else if (input.type === 'float' && value !== undefined && value !== '') {
        // 处理浮点数类型
        processedValue = parseFloat(value)
      } else if (input.type === 'boolean' && value !== undefined) {
        // 处理布尔类型
        processedValue = parseBooleanValue(value)
      } else if (input.type.toLowerCase().startsWith('list[')) {
        processedValue = parseListValue(input, value)
      } else if (input.type === 'date' && value) {
        // 处理日期类型，确保是YYYY-MM-DD格式
        const dateValue = value instanceof Date ? value : new Date(value)
        const dateStr = dateValue.toISOString().split('T')[0]
        processedValue = dateStr
      } else if (input.type === 'datetime' && value) {
        // 处理日期时间类型，确保是ISO格式
        const dateValue = value instanceof Date ? value : new Date(value)
        processedValue = dateValue.toISOString()
      } else if (['json', 'object', 'map'].includes(input.type)) {
        processedValue = parseStructuredFormValue(input, value)
      }

      setValueByPath(processedData, input.name, processedValue)
    })
  }

  return processedData
}

// 修改文件上传处理函数直接使用formValues
function handleFileChange(fieldName: string, files: File[]) {
  formValues.value[fieldName] = files

  // 清除该字段的错误信息（如果有）
  if (formErrors.value[fieldName]) {
    delete formErrors.value[fieldName]
  }
}

// 修改Boolean标签相关函数使用formValues
const addBooleanTag = (name: string, value: boolean) => {
  if (!formValues.value[name]) {
    formValues.value[name] = []
  }

  // 确保是数组类型
  if (!Array.isArray(formValues.value[name])) {
    formValues.value[name] = []
  }

  formValues.value[name] = [...formValues.value[name], value]

  // 清除该字段的错误信息（如果有）
  if (formErrors.value[name]) {
    delete formErrors.value[name]
  }
}

const handleBooleanTagRemove = (name: string, removedValue: boolean) => {
  if (!formValues.value[name] || !Array.isArray(formValues.value[name])) {
    return
  }

  const actualRemovedValue = removedValue === true || String(removedValue).toLowerCase() === 'true'
  const index = formValues.value[name].findIndex(
    (val) => (val === true || String(val).toLowerCase() === 'true') === actualRemovedValue,
  )

  if (index > -1) {
    const newValues = [...formValues.value[name]]
    newValues.splice(index, 1)
    formValues.value[name] = newValues
  }
}

const handleBooleanTagClear = (name: string) => {
  formValues.value[name] = []
}

// 表单提交按钮验证和输入处理
const validateInputTagOnEnter = (name: string, event: KeyboardEvent) => {
  const inputField = displayInputs.value.find((input) => input.name === name)
  if (!inputField || isBooleanList(inputField.type)) return true

  const target = event.target as HTMLInputElement | null
  if (!target) return true

  let value = target.value.trim()

  if (!value) {
    target.value = ''
    return true
  }

  const fieldTypeLower = inputField.type.toLowerCase()
  const config = getInputConfig(name) // 获取精度等配置

  // 确保formValues[name]是数组
  if (!Array.isArray(formValues.value[name])) {
    console.warn(`字段 ${name} 的值不是数组，初始化为空数组`)
    formValues.value[name] = []
  }

  if (fieldTypeLower.includes('list[int]')) {
    if (!/^-?\d+$/.test(value)) {
      // 无效的整数格式
      event.preventDefault() // 阻止a-input-tag添加这个无效值
      Message.warning({ content: `输入值 "${value}" 不是一个有效的整数。`, duration: 2000 })
      target.value = '' // 清空输入框
      return false // 表示输入已处理且无效
    }

    // 有效的整数格式，转换为数字并添加到数组
    const numValue = parseInt(value, 10)
    target.value = String(numValue)

    // 手动更新formValues，确保值被正确添加
    formValues.value[name] = [...formValues.value[name], numValue]

    // 清除错误
    if (formErrors.value[name]) {
      delete formErrors.value[name]
    }

    return true
  }

  if (fieldTypeLower.includes('list[float]')) {
    // 检查浮点数有效性
    if (
      !/^-?\d*\.?\d+$/.test(value) ||
      value === '.' ||
      (value.endsWith('.') && value.indexOf('.') === value.length - 1)
    ) {
      if (value !== '.' && !isNaN(parseFloat(value)) && value.endsWith('.')) {
        // 处理类似"123."的情况
      } else {
        event.preventDefault()
        Message.warning({ content: `输入值 "${value}" 不是一个有效的数字。`, duration: 2000 })
        target.value = ''
        return false
      }
    }

    const precision = config?.precision ?? 2
    const numericValue = parseFloat(value)

    if (isNaN(numericValue)) {
      event.preventDefault()
      Message.warning({ content: `输入值 "${value}" 不是一个有效的数字。`, duration: 2000 })
      target.value = ''
      return false
    }

    const formattedValue = numericValue.toFixed(precision)
    const finalValue = parseFloat(formattedValue)

    // 手动更新formValues，确保值被正确添加
    formValues.value[name] = [...formValues.value[name], finalValue]

    target.value = formattedValue

    // 清除错误
    if (formErrors.value[name]) {
      delete formErrors.value[name]
    }

    // 通知用户格式化情况
    const originalTrimmed = value.replace(/0+$/, '').replace(/\.$/, '')
    const formattedTrimmed = formattedValue.replace(/0+$/, '').replace(/\.$/, '')
    if (originalTrimmed !== formattedTrimmed && value !== formattedValue) {
      Message.info({
        content: `数字已按 ${precision} 位精度格式化为: ${formattedValue}`,
        duration: 2500,
      })
    }
    return true
  }

  // 其他列表类型(如string)，需要确保值被添加到数组
  formValues.value[name] = [...formValues.value[name], value]

  // 清除错误
  if (formErrors.value[name]) {
    delete formErrors.value[name]
  }

  return true
}

// 修改验证函数使用formValues
const validateInputTagOnChange = (name: string) => {
  const inputField = displayInputs.value.find((input) => input.name === name)
  if (!inputField || isBooleanList(inputField.type)) return

  // 确保values已初始化
  if (!formValues.value[name] || !Array.isArray(formValues.value[name])) {
    formValues.value[name] = []
    return
  }

  const fieldTypeLower = inputField.type.toLowerCase()
  const config = getInputConfig(name)
  const precision = config?.precision ?? 2

  if (!fieldTypeLower.includes('list')) {
    // 不是列表类型，不需要额外验证
    delete formErrors.value[name]
    return
  }

  const originalValues = [...formValues.value[name]]
  const validValues: (number | string)[] = []
  let changed = false

  originalValues.forEach((val) => {
    const strValue = String(val).trim()

    if (fieldTypeLower.includes('list[int]')) {
      if (/^-?\d+$/.test(strValue)) {
        const numVal = parseInt(strValue, 10)
        validValues.push(numVal)
        if (numVal !== val) changed = true
      } else {
        changed = true // 值将被移除
      }
    } else if (fieldTypeLower.includes('list[float]')) {
      if (/^-?\d*(\.\d+)?$/.test(strValue) && strValue !== '.') {
        const numVal = parseFloat(strValue)
        if (!isNaN(numVal)) {
          const formattedNum = parseFloat(numVal.toFixed(precision))
          validValues.push(formattedNum)
          if (formattedNum !== val) changed = true
        } else {
          changed = true
        }
      } else {
        changed = true
      }
    } else {
      validValues.push(val)
    }
  })

  if (changed || validValues.length !== originalValues.length) {
    formValues.value[name] = validValues
    if (originalValues.length > validValues.length) {
      const typeName = fieldTypeLower.includes('list[int]') ? '整数' : '浮点数'
      Message.warning({
        content: `已自动移除 ${originalValues.length - validValues.length} 个无效的${typeName}值。`,
        duration: 2500,
      })
    }
  }

  // 清除该字段的错误信息
  delete formErrors.value[name]
}

// 修改handleBooleanListSelect使用formValues
const handleBooleanListSelect = (name: string, selectedValue: boolean) => {
  if (!formValues.value[name]) {
    formValues.value[name] = []
  }

  // 确保selectedValue是布尔值
  const actualValue = selectedValue === true || String(selectedValue).toLowerCase() === 'true'
  formValues.value[name].push(actualValue)

  // 清除该字段的错误信息（如果有）
  if (formErrors.value[name]) {
    delete formErrors.value[name]
  }
}

const handleBooleanListRemove = (name: string, removedValue: boolean) => {
  if (!formValues.value[name] || !Array.isArray(formValues.value[name])) {
    return
  }

  // 确保removedValue是布尔值，以便准确比较
  const actualRemovedValue = removedValue === true || String(removedValue).toLowerCase() === 'true'
  const index = formValues.value[name].indexOf(actualRemovedValue)

  if (index > -1) {
    const newValues = [...formValues.value[name]]
    newValues.splice(index, 1)
    formValues.value[name] = newValues
  }
}

const handleBooleanListClear = (name: string) => {
  formValues.value[name] = []
}

// 根据输入标签类型获取验证信息
const getInputTypeHint = (inputType?: string, precision?: number) => {
  if (!inputType) return '输入内容后按Enter添加'
  const typeLower = inputType.toLowerCase()

  if (typeLower.includes('list[int]')) {
    return '只能输入整数值（如: 1, 42, -7）'
  } else if (typeLower.includes('list[float]')) {
    return `只能输入数字，小数部分将保留 ${precision || 2} 位`
  } else if (isBooleanList(typeLower)) {
    return "选择 '是' 或 '否', 可重复选择"
  } else if (typeLower.includes('list')) {
    return '输入内容后按Enter添加'
  } else {
    return '输入内容后按Enter添加'
  }
}

// 表单错误信息
const formErrors = ref<Record<string, string>>({})

// 输入标签引用
const inputTagRef = ref<any>(null)

// 存储渲染的HTML元素ID列表，用于按钮操作
// Mermaid 渲染相关
const mermaidRefs = ref<Record<string, any>>({})
const mermaidLoading = ref(false)
const mermaidRendered = ref<Record<string, boolean>>({})
const renderSuccess = ref(false)

// HTML元素相关变量已移至HtmlOutput组件

const formatBooleanTag = (value: any): string => {
  return value === true || String(value).toLowerCase() === 'true' ? '是' : '否'
}

const handleInputTagBlur = (name: string) => {
  // 延迟清除可能的错误提示
  setTimeout(() => {
    delete formErrors.value[name]
  }, 1000)
}

// 复制HTML内容函数
function copyHtmlContent(elementId: string): void {
  try {
    const htmlContent = window._htmlContents[elementId]
    if (!htmlContent) {
      console.warn('找不到对应ID的HTML内容:', elementId)
      // 尝试使用当前HTML内容
      if (currentHtmlContent.value) {
        navigator.clipboard
          .writeText(currentHtmlContent.value)
          .then(() => {
            Message.success('已复制HTML内容到剪贴板')
          })
          .catch((error) => {
            console.error('剪贴板API错误:', error)
            // 兼容方案
            const textarea = document.createElement('textarea')
            textarea.value = currentHtmlContent.value
            document.body.appendChild(textarea)
            textarea.select()
            document.execCommand('copy')
            document.body.removeChild(textarea)
            Message.success('已复制HTML内容到剪贴板')
          })
        return
      }
      Message.error('找不到HTML内容')
      return
    }

    navigator.clipboard
      .writeText(htmlContent)
      .then(() => {
        Message.success('已复制HTML内容到剪贴板')
      })
      .catch((error) => {
        console.error('剪贴板API错误:', error)
        // 兼容方案
        const textarea = document.createElement('textarea')
        textarea.value = htmlContent
        document.body.appendChild(textarea)
        textarea.select()
        document.execCommand('copy')
        document.body.removeChild(textarea)
        Message.success('已复制HTML内容到剪贴板')
      })
  } catch (error) {
    console.error('复制HTML内容失败:', error)
    Message.error('复制HTML内容失败')
  }
}

// 下载HTML文件函数
function downloadHtmlFile(elementId: string): void {
  try {
    let htmlContent = window._htmlContents[elementId]
    if (!htmlContent) {
      console.warn('找不到对应ID的HTML内容:', elementId)
      // 尝试使用当前HTML内容
      if (currentHtmlContent.value) {
        htmlContent = currentHtmlContent.value
      } else {
        Message.error('找不到HTML内容')
        return
      }
    }

    // 创建完整的HTML文档
    const fullHtmlContent = `<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>导出的HTML文档</title>
    <style>
        body {
            font-family: Arial, sans-serif;
            line-height: 1.6;
            margin: 0;
            padding: 20px;
            max-width: 800px;
            margin: 0 auto;
        }
        img {
            max-width: 100%;
            height: auto;
        }
        table {
            width: 100%;
            border-collapse: collapse;
        }
        table, th, td {
            border: 1px solid #ddd;
            padding: 8px;
        }
        pre {
            background-color: #f5f5f5;
            padding: 10px;
            border-radius: 4px;
            overflow-x: auto;
        }
        code {
            background-color: #f5f5f5;
            padding: 2px 4px;
            border-radius: 3px;
            font-family: monospace;
        }
    </style>
</head>
<body>
${htmlContent}
</body>
</html>`

    const blob = new Blob([fullHtmlContent], { type: 'text/html' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `exported-document-${Date.now()}.html`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)

    Message.success('HTML文件已下载')
  } catch (error) {
    console.error('下载HTML文件失败:', error)
    Message.error('下载HTML文件失败')
  }
}

// 导出HTML为图片函数已移除

// 检查是否有选项
const hasOptions = (name: string): boolean => {
  const config = getInputConfig(name)
  return !!(config && config.options && config.options.length > 0)
}

// 获取选项数组，避免可能的未定义错误
const getOptionsArray = (name: string): string[] => {
  const config = getInputConfig(name)
  return config && config.options ? config.options : []
}

// 检查标签是否有效
const isValidTag = (input: InputFieldType | null | undefined, tag: any): boolean => {
  if (!input || tag === undefined || tag === null) return false

  try {
    const tagStr = String(tag)
    const fieldType = input.type.toLowerCase()

    if (fieldType.includes('list[int]')) {
      // 整数列表只能是整数
      return /^-?\d+$/.test(tagStr)
    } else if (fieldType.includes('list[float]')) {
      // 浮点数列表只能是数字
      return /^-?\d*(\.\d+)?$/.test(tagStr)
    }
  } catch (error) {
    console.error('Error validating tag:', error)
    return false
  }

  // 其他类型默认有效
  return true
}

const isBooleanList = (inputType: string): boolean => {
  const typeLower = inputType.toLowerCase()
  return typeLower === 'list[boolean]'
}

const isBooleanType = (inputType: string): boolean => {
  return inputType.toLowerCase() === 'boolean'
}

const booleanSelectOptionsConst = [
  { label: '是', value: true },
  { label: '否', value: false },
]

// 为 select 组件获取选项的计算逻辑（或普通函数）
const getSelectOptions = (name: string, inputType: string) => {
  if (isBooleanType(inputType) || isBooleanList(inputType)) {
    return booleanSelectOptionsConst
  }
  const config = getInputConfig(name)
  if (config && config.options && Array.isArray(config.options)) {
    // 假设 options 是 { label: string, value: any }[] 或 string[]
    // 如果是 string[], 转换为 { label: string, value: string }[]
    return config.options.map((opt) => {
      if (typeof opt === 'boolean') {
        return { label: opt ? '是' : '否', value: opt }
      }
      if (typeof opt === 'string') {
        return { label: opt, value: opt }
      }
      return opt // 假设已经是 { label, value } 结构
    })
  }
  return []
}

const handleSelectChange = (name: string, inputType: string, currentValue: any) => {
  const config = getInputConfig(name)
  if (!isBooleanList(inputType)) {
    // For other selects, v-model handles it. This might be for additional processing.
    // config.values = currentValue; // This would be redundant with v-model
  }
}

// 获取宽度样式，处理undefined情况
const getWidthStyle = (width?: number): string => {
  if (!width || width >= 24) return '100%'
  return `${(width / 24) * 100}%`
}

// 定义加载状态变量
const loadingWorkflow = ref(false)
const hasLoadedInitialData = ref(false)

// 加载工作流数据的函数
async function loadWorkflowData() {
  if (!props.assistantConfig.workflow_id || loadingWorkflow.value) return

  loadingWorkflow.value = true
  try {
    // 这里可以调用API加载数据
    // 实际加载完成后设置hasLoadedInitialData为true
    hasLoadedInitialData.value = true
  } catch (error) {
    console.error('加载工作流数据失败:', error)
  } finally {
    loadingWorkflow.value = false
  }
}

// 监听工作流ID变化，加载节点数据
watch(
  () => props.assistantConfig.workflow_id,
  (newWorkflowId) => {
    // 只有当workflowId有值并且数据尚未加载或强制刷新时才加载数据
    if (newWorkflowId && (!hasLoadedInitialData.value || props.workflowLoading)) {
      loadWorkflowData()
    }
  },
  { immediate: true },
)

// 已移除旧的Mermaid渲染逻辑，现在使用MermaidOutput组件

// 已移除工作流输出变化监听，不再手动渲染mermaid图表，现在使用MermaidOutput组件

// 已移除endNode变化监听，不再手动初始化mermaid图表，现在使用MermaidOutput组件

// 这些HTML相关的函数已移至HtmlOutput组件

onMounted(() => {
  // 添加提交按钮的鼠标悬停事件
  const submitButton = document.querySelector('.submit-button')
  if (submitButton) {
    submitButton.addEventListener('mouseenter', handleSubmitHover)
    submitButton.addEventListener('mouseleave', handleSubmitLeave)
  }

  // HTML相关的初始化代码已移至HtmlOutput组件

  // 初始化 Mermaid 库
  try {
    // 确保mermaidRefs已初始化
    mermaidRefs.value = {}

    // 初始化mermaid渲染状态
    mermaidRendered.value = {}
    mermaidLoading.value = false
    renderSuccess.value = false

    mermaid.initialize({
      startOnLoad: false, // 关键设置：禁止自动渲染
      theme: 'default',
      securityLevel: 'loose',
      fontFamily: 'Arial, sans-serif',
      flowchart: {
        useMaxWidth: false,
        htmlLabels: true,
        curve: 'linear',
      },
      sequence: {
        diagramMarginX: 50,
        diagramMarginY: 10,
        boxTextMargin: 5,
        noteMargin: 10,
        messageMargin: 35,
      },
      er: {
        diagramPadding: 20,
      },
      gantt: {
        titleTopMargin: 25,
      },
      pie: {
        textPosition: 0.5,
      },
      logLevel: 5,
    })

    // 简单测试一下 Mermaid 是否可用
    try {
      const testCode = 'graph TD\nA[测试] --> B[成功]'
      const tempDiv = document.createElement('div')
      tempDiv.style.display = 'none'
      tempDiv.className = 'mermaid'
      tempDiv.textContent = testCode
      document.body.appendChild(tempDiv)

      // 先尝试使用render API
      mermaid
        .render('mermaid-test-' + Date.now(), testCode)
        .then(() => {
          document.body.removeChild(tempDiv)
        })
        .catch(() => {
          // 如果render API失败，尝试使用run方法
          mermaid
            .run({
              nodes: [tempDiv],
            })
            .finally(() => {
              document.body.removeChild(tempDiv)
            })
        })
    } catch (e) {
      // 测试失败，忽略错误
    }
  } catch (e) {
    // 初始化失败，忽略错误
  }

  // 绑定按钮点击事件委托
  document.addEventListener('click', function (event) {
    const target = event.target as HTMLElement

    // 查找最近的按钮元素
    const button = target.closest('button')
    if (!button) return

    // 复制HTML按钮
    if (button.classList.contains('copy-html-btn')) {
      const elementId = button.getAttribute('data-id')
      if (elementId) {
        copyHtmlContent(elementId)
      }
    }

    // 下载HTML按钮
    if (button.classList.contains('download-html-btn')) {
      const elementId = button.getAttribute('data-id')
      if (elementId) {
        downloadHtmlFile(elementId)
      }
    }
  })

  // 只在初始挂载时尝试一次加载，避免重复调用API
  if (props.assistantConfig.workflow_id && !hasLoadedInitialData.value) {
    loadWorkflowData()
  }
})

const renderMermaidChart = async (value: string, outputName: string) => {
  const renderElement = mermaidRefs.value[outputName] as HTMLElement | undefined
  if (!renderElement) {
    return
  }

  mermaidLoading.value = true
  mermaidRendered.value[outputName] = false

  try {
    const mermaidCode = stripLanguageIdentifier(value, 'mermaid')
    const uniqueId = `mermaid-${outputName}-${Date.now()}`
    const configuredTheme = getOutputConfig(outputName).mermaid_theme || 'default'
    const mermaidTheme = (
      ['default', 'base', 'dark', 'forest', 'neutral', 'null'].includes(configuredTheme)
        ? configuredTheme
        : 'default'
    ) as 'default' | 'base' | 'dark' | 'forest' | 'neutral' | 'null'
    mermaid.initialize({
      startOnLoad: false,
      theme: mermaidTheme,
      securityLevel: 'loose',
      fontFamily: 'Arial, sans-serif',
      flowchart: {
        htmlLabels: true,
        curve: 'linear',
        useMaxWidth: false,
      },
    })

    const { svg } = await mermaid.render(uniqueId, mermaidCode)
    renderElement.innerHTML = svg
    mermaidRendered.value[outputName] = true
    renderSuccess.value = true
  } catch (error) {
    console.error(`Mermaid 图表 ${outputName} 渲染失败:`, error)
    renderElement.innerHTML = `
      <div class="text-red-500 p-2 border border-red-300 rounded">
        <p class="font-medium">渲染错误</p>
        <p class="text-sm">${error instanceof Error ? error.message : '未知错误'}</p>
      </div>
    `
  } finally {
    mermaidLoading.value = false
  }
}

// 强制重新渲染指定名称的mermaid图表
const forceRenderMermaid = (outputName: string) => {
  try {
    // 获取元素
    const elementId = `mermaid-${outputName}`
    const element = document.getElementById(elementId)

    if (!element) {
      Message.warning('未找到图表元素')
      return
    }

    // 清除已处理标记
    element.removeAttribute('data-processed')

    // 确保元素有mermaid类
    if (!element.classList.contains('mermaid')) {
      element.classList.add('mermaid')
    }

    // 尝试重新渲染
    setTimeout(() => {
      try {
        mermaid
          .run({
            nodes: [element],
          })
          .catch(() => {
            // 尝试旧版API
            try {
              mermaid.init(undefined, element)
              Message.success('图表已刷新')
            } catch (e) {
              Message.error('渲染失败，请检查图表语法')
            }
          })
      } catch (e) {
        Message.error('渲染失败，请检查图表语法')
      }
    }, 100)
  } catch (error) {
    Message.error('图表渲染失败')
  }
}

// 处理工作流输出，渲染所有 Mermaid 图表
const processOutputAndRenderMermaid = async () => {
  // 如果输出为空，不需要处理
  if (!workflowOutput.value || !props.endNode?.outputs) {
    return
  }

  // 检查是否有 Mermaid 图表需要渲染
  const mermaidOutputs = props.endNode.outputs.filter((output) => {
    const config = getOutputConfig(output.name)
    return (
      config.displayFormat === 'mermaid' &&
      workflowOutput.value &&
      workflowOutput.value[output.name]
    )
  })

  if (mermaidOutputs.length === 0) {
    return
  }

  // 确保mermaid库已初始化
  try {
    // 使用默认主题，不再使用动态主题
    const defaultTheme = 'default'

    mermaid.initialize({
      startOnLoad: false,
      theme: defaultTheme,
      securityLevel: 'loose',
      fontFamily: 'Arial, sans-serif',
      flowchart: {
        htmlLabels: true,
        curve: 'linear',
        useMaxWidth: false,
      },
      sequence: {
        diagramMarginX: 50,
        diagramMarginY: 10,
        boxTextMargin: 5,
        noteMargin: 10,
        messageMargin: 35,
      },
      er: {
        diagramPadding: 20,
      },
      gantt: {
        titleTopMargin: 25,
      },
      pie: {
        textPosition: 0.5,
      },
      logLevel: 5,
    })
  } catch (e) {
    console.error('Mermaid初始化失败:', e)
    // 继续尝试渲染
  }

  // 确保mermaidRefs已初始化
  if (!mermaidRefs.value) {
    mermaidRefs.value = {}
  }

  // 等待DOM更新
  await nextTick()

  // 按顺序渲染各个图表
  let successCount = 0
  for (const output of mermaidOutputs) {
    try {
      // 检查DOM中是否存在渲染区域
      const elementId = `mermaid-${output.name}`
      const containerElement = document.getElementById(elementId)

      if (containerElement) {
        // 确保渲染区域存在
        let renderArea = containerElement.querySelector('.mermaid-render-area')
        if (!renderArea) {
          renderArea = document.createElement('div')
          renderArea.className = 'mermaid-render-area'
          containerElement.appendChild(renderArea)
        }

        // 更新ref
        mermaidRefs.value[output.name] = renderArea

        // 获取输出值并格式化
        const value = formatOutputValue(workflowOutput.value[output.name], output.type, output.name)

        // 确保值不为空
        if (value && value.trim()) {
          await renderMermaidChart(value, output.name)
          successCount++
        } else {
          console.warn(`Mermaid图表 ${output.name} 的内容为空`)
        }
      } else {
        console.warn(`找不到Mermaid图表容器: ${elementId}`)
      }
    } catch (error) {
      console.error(`渲染Mermaid图表 ${output.name} 失败:`, error)
      // 错误已在renderMermaidChart中处理
    }
  }

  // 如果没有成功渲染任何图表但有图表需要渲染，尝试使用备用方法
  if (successCount === 0 && mermaidOutputs.length > 0) {
    console.log('尝试使用备用方法渲染Mermaid图表')
    setTimeout(() => {
      try {
        // 尝试全局运行mermaid渲染
        mermaid.run()
      } catch (e) {
        console.error('备用渲染方法失败:', e)
      }
    }, 500)
  }
}

// 删除无用的手动渲染函数

// 渲染 Mermaid 图表
// const renderMermaidChart = async (value: string, outputName: string) => {
//   if (!value) return

//   mermaidLoading.value = true
//   mermaidRendered.value[outputName] = false

//   try {
//     // 获取渲染区域元素
//     const renderElement = mermaidRefs.value[outputName]

//     // 检查mermaidRefs是否正确初始化
//     if (!renderElement) {
//       // 尝试通过DOM查找元素
//       const elementId = `mermaid-${outputName}`
//       const domElement = document.getElementById(elementId)

//       if (domElement) {
//         // 找到了DOM元素，但ref没有正确绑定，手动更新ref
//         mermaidRefs.value[outputName] =
//           domElement.querySelector('.mermaid-render-area') || domElement
//       } else {
//         // 创建一个新的渲染区域
//         const containerElement = document.querySelector(`.mermaid-output[id="${elementId}"]`)
//         if (containerElement) {
//           // 找到容器，创建渲染区域
//           let renderArea = containerElement.querySelector('.mermaid-render-area')
//           if (!renderArea) {
//             renderArea = document.createElement('div')
//             renderArea.className = 'mermaid-render-area'
//             containerElement.appendChild(renderArea)
//           }
//           mermaidRefs.value[outputName] = renderArea
//         } else {
//           console.error(`找不到渲染区域: ${elementId}`)
//           return // 无法找到任何可用元素
//         }
//       }
//     }

//     // 重新获取渲染元素
//     const targetElement = mermaidRefs.value[outputName]
//     if (!targetElement) return

//     // 清空渲染区域
//     targetElement.innerHTML = ''

//     // 准备 Mermaid 代码
//     let mermaidCode = value

//     // 处理```mermaid标记的内容
//     if (mermaidCode.includes('```mermaid')) {
//       const mermaidMatch = mermaidCode.match(/```mermaid\s*([\s\S]*?)```/)
//       if (mermaidMatch && mermaidMatch[1]) {
//         mermaidCode = mermaidMatch[1].trim()
//       } else {
//         mermaidCode = mermaidCode.replace(/```mermaid\s*/g, '').replace(/```\s*$/g, '').trim()
//       }
//     } else {
//       // 移除可能的markdown代码块标记
//       mermaidCode = mermaidCode.replace(/```\s*\n?/g, '').replace(/```\s*$/g, '').trim()
//     }

//     // 如果代码包含在其他markdown代码块中，也要清理
//     if (mermaidCode.startsWith('```') && mermaidCode.endsWith('```')) {
//       mermaidCode = mermaidCode.substring(3, mermaidCode.length - 3).trim()
//     }

//     // 规范化换行符
//     mermaidCode = mermaidCode.replace(/\r\n/g, '\n').replace(/\r/g, '\n')

//     // 检测图表类型并确保正确声明
//     const graphTypePattern = /^(graph|flowchart|sequenceDiagram|classDiagram|stateDiagram|erDiagram|gantt|pie|journey|gitGraph)\b/i
//     const typeMatch = mermaidCode.match(graphTypePattern)

//     if (!typeMatch) {
//       // 无类型声明，默认添加graph TD
//       mermaidCode = 'graph TD\n' + mermaidCode
//     }

//     // 确保图表类型声明后有换行
//     const typeLines = {
//       'graph': /^graph\s+[A-Z]+/i,
//       'flowchart': /^flowchart\s+[A-Z]+/i,
//       'sequenceDiagram': /^sequenceDiagram/i,
//       'classDiagram': /^classDiagram/i,
//       'stateDiagram': /^stateDiagram(-v2)?/i,
//       'erDiagram': /^erDiagram/i,
//       'gantt': /^gantt/i,
//       'pie': /^pie/i,
//       'journey': /^journey/i,
//       'gitGraph': /^gitGraph/i
//     }

//     // 确保图表类型声明后有换行
//     for (const [type, pattern] of Object.entries(typeLines)) {
//       if (pattern.test(mermaidCode)) {
//         const matchResult = mermaidCode.match(pattern)
//         if (matchResult) {
//           const typeLine = matchResult[0]
//           mermaidCode = mermaidCode.replace(pattern, typeLine + '\n')
//         }
//         break
//       }
//     }

//     // 检查是否缺少换行符 - 针对无换行情况进行处理
//     const hasNewlines = (mermaidCode.match(/\n/g) || []).length > 2
//     if (!hasNewlines) {
//       // 在节点定义和连接处添加换行
//       mermaidCode = mermaidCode.replace(/(\[[^\]]+\])\s+/g, '$1\n')
//       mermaidCode = mermaidCode.replace(/(-->)/g, '\n$1')
//       mermaidCode = mermaidCode.replace(/(->>)/g, '\n$1')
//       mermaidCode = mermaidCode.replace(/(<\|--)/g, '\n$1')
//     }

//     // 存储原始代码用于复制
//     window._mermaidContents = window._mermaidContents || {}
//     window._mermaidContents[outputName || 'default'] = mermaidCode

//     // 配置Mermaid
//     // 使用默认主题，不再使用getSafeMermaidTheme函数
//     const theme = 'default'

//     // 确保mermaid已初始化
//     mermaid.initialize({
//       startOnLoad: false,
//       theme: theme,
//       securityLevel: 'loose',
//       fontFamily: 'Arial, sans-serif',
//       flowchart: {
//         useMaxWidth: false,
//         htmlLabels: true,
//         curve: 'linear',
//       },
//       sequence: {
//         diagramMarginX: 50,
//         diagramMarginY: 10,
//         boxTextMargin: 5,
//         noteMargin: 10,
//         messageMargin: 35,
//       },
//       logLevel: 5,
//     })

//     // 生成唯一ID
//     const id = `mermaid-${outputName}-${Date.now()}`

//     try {
//       // 使用render API直接渲染
//       const { svg } = await mermaid.render(id, mermaidCode)

//       if (svg) {
//         // 渲染SVG
//         targetElement.innerHTML = svg
//         mermaidRendered.value[outputName] = true
//         renderSuccess.value = true
//       } else {
//         throw new Error('未获取到SVG')
//       }
//     } catch (error) {
//       console.error('Mermaid API渲染错误:', error)

//       // 备用方法：使用DOM渲染
//       try {
//         // 创建临时div并添加mermaid类
//         const tempDiv = document.createElement('div')
//         tempDiv.className = 'mermaid'
//         tempDiv.textContent = mermaidCode

//         // 将临时div添加到渲染区域
//         targetElement.innerHTML = ''
//         targetElement.appendChild(tempDiv)

//         // 使用mermaid.run()方法渲染
//         await mermaid.run({
//           nodes: [tempDiv]
//         })

//         mermaidRendered.value[outputName] = true
//         renderSuccess.value = true
//       } catch (backupError) {
//         console.error(`备用渲染方法也失败:`, backupError)
//         targetElement.innerHTML = `
//           <div class="text-red-500 p-2 border border-red-300 rounded">
//             <p class="font-medium">渲染错误</p>
//             <p class="text-sm">{{ (backupError instanceof Error) ? backupError.message : '未知错误' }}</p>
//             <pre class="text-xs mt-2 bg-gray-50 p-1 overflow-auto">${mermaidCode}</pre>
//           </div>
//         `
//       }
//     }
//   } catch (error) {
//     console.error(`Mermaid 处理失败:`, error)
//     if (mermaidRefs.value[outputName]) {
//       mermaidRefs.value[outputName].innerHTML = `
//         <div class="text-red-500 p-2 border border-red-300 rounded">
//           <p class="font-medium">处理错误</p>
//           <p class="text-sm">{{ (error instanceof Error) ? error.message : '未知错误' }}</p>
//         </div>
//       `
//     }
//   } finally {
//     mermaidLoading.value = false
//   }
// }

// 组件卸载时清理事件监听器
onUnmounted(() => {
  // 清理提交按钮的事件监听器
  const submitButton = document.querySelector('.submit-button')
  if (submitButton) {
    submitButton.removeEventListener('mouseenter', handleSubmitHover)
    submitButton.removeEventListener('mouseleave', handleSubmitLeave)
  }

  // 移除事件委托
  document.removeEventListener('click', function (event) {
    // 移除时不需要实现函数体
  })

  // HTML相关的清理代码已移至HtmlOutput组件
})

function stripLanguageIdentifier(content: string, format: string): string {
  if (!content || !format) {
    return content || ''
  }

  const processedContent = content.trim()
  const lowerFormat = format.toLowerCase()
  const markdownRegex = new RegExp(
    `^\`\`\`${lowerFormat}(?:\\s*\\n)?([\\s\\S]*?)(?:\\n)?\`\`\`$`,
    'i',
  )
  const markdownMatch = processedContent.match(markdownRegex)

  if (markdownMatch?.[1]) {
    return markdownMatch[1].trim()
  }

  const htmlRegex = new RegExp(
    `<pre><code(?:\\s+class="language-${lowerFormat}")?>([\\s\\S]*?)</code></pre>`,
    'i',
  )
  const htmlMatch = processedContent.match(htmlRegex)

  if (htmlMatch?.[1]) {
    return htmlMatch[1].trim()
  }

  return processedContent
}

// formatOutputValue函数已被移动到各个预览组件中
function formatOutputValue(value: any, type: string, outputName?: string): string {
  if (value === undefined || value === null) {
    return '无数据'
  }

  // 检查是否有指定的输出格式
  const outputConfig = outputName ? getOutputConfig(outputName) : null
  const displayFormat = outputConfig?.displayFormat

  // HTML输出处理已移至HtmlOutput组件
  if (displayFormat === 'html') {
    const htmlContent = typeof value === 'string' ? value : String(value)
    currentHtmlContent.value = htmlContent
    return htmlContent
  }
  // else if (displayFormat === 'mermaid') {
  //   if (typeof value === 'string') {
  //     // 处理Mermaid图表代码
  //     let mermaidCode = value

  //     // 清理代码，移除可能的markdown代码块标记
  //     // 处理```mermaid标记的内容
  //     if (mermaidCode.includes('```mermaid')) {
  //       // 匹配```mermaid和```之间的内容
  //       const mermaidMatch = mermaidCode.match(/```mermaid\s*([\s\S]*?)```/)
  //       if (mermaidMatch && mermaidMatch[1]) {
  //         mermaidCode = mermaidMatch[1].trim()
  //       } else {
  //         // 如果没有匹配到结束标记，可能是格式不完整，尝试去掉开始标记
  //         mermaidCode = mermaidCode.replace(/```mermaid\s*/g, '').trim()
  //       }
  //     } else {
  //       // 清理其他可能的markdown代码块标记
  //       mermaidCode = mermaidCode.replace(/```\s*\n?/g, '').replace(/```\s*$/g, '')
  //     }

  //     // 如果代码包含在其他markdown代码块中，也要清理
  //     if (mermaidCode.startsWith('```') && mermaidCode.endsWith('```')) {
  //       mermaidCode = mermaidCode.substring(3, mermaidCode.length - 3).trim()
  //     }

  //     // 规范化换行符
  //     mermaidCode = mermaidCode.replace(/\r\n/g, '\n').replace(/\r/g, '\n')

  //     // 确保图表类型声明后有换行
  //     const graphTypePattern =
  //       /^(graph|flowchart|sequenceDiagram|classDiagram|stateDiagram|erDiagram|gantt|pie|journey|gitGraph)\b/i
  //     const typeMatch = mermaidCode.match(graphTypePattern)

  //     if (typeMatch) {
  //       // 处理图表类型声明行的格式
  //       const typeLines = {
  //         graph: /^graph\s+[A-Z]+/i,
  //         flowchart: /^flowchart\s+[A-Z]+/i,
  //         sequenceDiagram: /^sequenceDiagram/i,
  //         classDiagram: /^classDiagram/i,
  //         stateDiagram: /^stateDiagram(-v2)?/i,
  //         erDiagram: /^erDiagram/i,
  //         gantt: /^gantt/i,
  //         pie: /^pie/i,
  //         journey: /^journey/i,
  //         gitGraph: /^gitGraph/i,
  //       }

  //       // 确保图表类型声明后有换行
  //       for (const [type, pattern] of Object.entries(typeLines)) {
  //         if (pattern.test(mermaidCode)) {
  //           const matchResult = mermaidCode.match(pattern)
  //           if (matchResult && matchResult[0]) {
  //             const typeLine = matchResult[0]
  //             mermaidCode = mermaidCode.replace(pattern, typeLine + '\n')
  //           }
  //           break
  //         }
  //       }
  //     } else {
  //       // 无类型声明，默认添加graph TD
  //       mermaidCode = 'graph TD\n' + mermaidCode
  //     }

  //     // 检查是否缺少换行符 - 针对无换行情况进行处理
  //     const hasNewlines = (mermaidCode.match(/\n/g) || []).length > 2
  //     if (!hasNewlines) {
  //       // 在节点定义和连接处添加换行
  //       mermaidCode = mermaidCode.replace(/(\[[^\]]+\])\s+/g, '$1\n')
  //       mermaidCode = mermaidCode.replace(/(-->)/g, '\n$1')
  //       mermaidCode = mermaidCode.replace(/(->>)/g, '\n$1')
  //       mermaidCode = mermaidCode.replace(/(<\|--)/g, '\n$1')
  //     }

  //     // 存储原始代码用于复制
  //     window._mermaidContents = window._mermaidContents || {}
  //     window._mermaidContents[outputName || 'default'] = mermaidCode

  //     // 将代码添加到DOM元素，确保有class="mermaid"标识
  //     nextTick(() => {
  //       const outputId = `mermaid-${outputName || 'default'}`
  //       const renderElement = mermaidRefs.value[outputName || 'default']

  //       if (renderElement) {
  //         // 清空渲染区域
  //         renderElement.innerHTML = ''

  //         try {
  //           // 使用render API直接渲染
  //           mermaid
  //             .render(`mermaid-${outputName || 'default'}-${Date.now()}`, mermaidCode)
  //             .then((result) => {
  //               if (result && result.svg) {
  //                 renderElement.innerHTML = result.svg
  //                 if (outputName) {
  //                   mermaidRendered.value[outputName] = true
  //                 }
  //                 console.log(`图表 ${outputName || 'default'} 渲染成功`)
  //               }
  //             })
  //             .catch((error) => {
  //               console.error(`Mermaid 渲染失败:`, error)
  //               renderElement.innerHTML = `
  //                 <div class="text-red-500 p-2 border border-red-300 rounded">
  //                   <p class="font-medium">渲染错误</p>
  //                   <p class="text-sm">{{ (error instanceof Error) ? error.message : '未知错误' }}</p>
  //                 </div>
  //               `
  //             })
  //         } catch (error) {
  //           console.error(`Mermaid 处理失败:`, error)
  //           renderElement.innerHTML = `
  //             <div class="text-red-500 p-2 border border-red-300 rounded">
  //               <p class="font-medium">处理错误</p>
  //               <p class="text-sm">{{ (error instanceof Error) ? error.message : '未知错误' }}</p>
  //             </div>
  //           `
  //         }
  //       }
  //     })

  //     // 返回处理后的代码
  //     return mermaidCode
  //   }
  //   return String(value)
  // }
  else if (displayFormat === 'json') {
    if (typeof value === 'string') {
      try {
        // 尝试处理JSON字符串
        const cleanJson = stripLanguageIdentifier(value, displayFormat)

        // 尝试解析JSON以确保它是有效的
        JSON.parse(cleanJson)
        return cleanJson
      } catch (error) {
        // 如果JSON无效，返回原始内容，让前端渲染自己处理错误呈现
        return value
      }
    }

    // 如果不是字符串但是对象，尝试转为JSON字符串
    if (typeof value === 'object' && value !== null) {
      try {
        return JSON.stringify(value, null, 2)
      } catch (e) {
        return String(value)
      }
    }

    return String(value) // 确保返回字符串
  }

  // 根据类型格式化值
  if (type.toLowerCase().includes('list')) {
    if (Array.isArray(value)) {
      return value.join(', ')
    }
    return String(value)
  }

  if (type === 'boolean') {
    return value ? '是' : '否'
  }

  if (type === 'object' || typeof value === 'object') {
    try {
      return JSON.stringify(value, null, 2)
    } catch (e) {
      return String(value)
    }
  }

  // 默认直接转为字符串
  return String(value)
}

// 在适当的位置添加 renderSuccess 状态变量（在 data/ref 部分）
// 在 formValues 等变量旁边添加
// 注意：renderSuccess 已在前面定义，此处不再重复定义

// 删除无用的备用渲染和修复函数

// 修改 mermaid 图表组件模板：替换现有的 mermaid 部分
// 找到 <!-- Mermaid图表输出 -->
// 到下一个主要组件的部分
// 将整个区块替换为下面的代码（这部分比较复杂，可能需要手动替换）

// 删除无用的Mermaid主题类型保护函数

// 添加validateField函数，用于验证单个字段
function validateField(fieldName: string): boolean {
  // 如果没有开始节点，无法验证
  if (displayInputs.value.length === 0) return true

  // 查找对应的输入字段
  const input = displayInputs.value.find((input) => input.name === fieldName)
  if (!input) return true

  const value = formValues.value[fieldName]
  const inputConfig = getInputConfig(fieldName)
  let isValid = true

  // 清除现有错误
  if (formErrors.value[fieldName]) {
    delete formErrors.value[fieldName]
  }

  // 检查必填项
  if (inputConfig.required) {
    const fieldType = input.type.toLowerCase()
    let isEmpty = false

    if (fieldType.includes('list')) {
      // 列表类型，检查是否有有效元素
      isEmpty = !Array.isArray(value) || value.length === 0

      // 特殊处理列表类型 - 即使有值，也可能显示为空
      if (!isEmpty && typeof value[0] === 'string' && value[0].trim() === '') {
        isEmpty = true
      }
    } else if (typeof value === 'string') {
      // 字符串类型，检查是否为空字符串
      isEmpty = value.trim() === ''
    } else {
      // 其他类型，检查是否为null或undefined
      isEmpty = value === null || value === undefined
    }

    if (isEmpty) {
      const fieldLabel = inputConfig?.label || input.name
      formErrors.value[fieldName] = `${fieldLabel}为必填项，请填写`
      isValid = false
    }
  }

  if (!isEmptyValue(value) && (input.type === 'object' || input.type === 'list[object]')) {
    const structuredError = validateStructuredValue(input, value, inputConfig?.label || input.name)
    if (structuredError) {
      formErrors.value[fieldName] = structuredError
      isValid = false
    }
  }

  return isValid
}

// 移除测试相关代码
</script>

<style module>
/* 表单容器 */
.formContainer {
  --form-padding: 24px;
  --form-border-radius: 8px;
  --form-background: rgba(255, 255, 255, 0.85);
  --form-shadow: 0 2px 10px rgba(0, 0, 0, 0.08);
  --title-color: #1d2129;
  --description-color: #86909c;
  --label-color: #4e5969;
  --hint-color: #86909c;
  --input-border: #c9cdd4;
  --input-radius: 4px;
  --button-color: #165dff;
  --button-text: #ffffff;
  --empty-color: #c9cdd4;

  /* Moved CSS Variables for output from .outputContainer */
  --output-title-color: #1d2129;
  --output-field-color: #4e5969;
  --output-text-bg: rgba(242, 243, 245, 0.9);
  --output-code-bg: #17171a;
  --output-code-color: #f5f5f5;

  padding: var(--form-padding);
  border-radius: var(--form-border-radius);
  background-color: var(--form-background);
  box-shadow: var(--form-shadow);
  backdrop-filter: blur(8px);
  /* 移除过渡效果 */
}

/* 表单头部 */
.formTitle {
  font-size: 20px;
  font-weight: 600;
  color: var(--title-color);
  margin-bottom: 8px;
}

.formDescription {
  font-size: 14px;
  color: var(--description-color);
}

/* 表单字段 */
.formFields {
  display: grid;
  grid-template-columns: 1fr;
  gap: 20px;
}

.formField {
  margin-bottom: 4px;
}

.formField:hover {
  /* 移除浮动效果 */
  transform: none;
}

.formLabel {
  color: var(--label-color);
  font-weight: 500;
  margin-bottom: 8px;
}

.formHint {
  color: var(--hint-color);
}

/* 表单底部 */
.formFooter {
  margin-top: 24px;
}

/* 输出部分 - .outputContainer class is removed, styles for its children remain */
/* CSS variables formerly in .outputContainer are now in .formContainer */
/* 一些样式已被移动到对应的预览组件中 */
.outputTitle {
  color: var(--output-title-color);
}

.outputField {
  color: var(--output-field-color);
}

.outputHtml {
  background-color: #ffffff;
  width: 100%;
  max-width: 100%;
  /* 确保宽度充分利用 */
}

/* 完全移除悬停效果 */
.outputHtml:hover {
  transform: none;
  box-shadow: none;
}

/* Mermaid图表样式 */
.outputMermaid {
  background-color: #ffffff;
  width: 100%;
  max-width: 100%;
  padding: 15px;
  border-radius: 6px;
}

/* 移除悬停效果 */
.outputMermaid:hover {
  transform: none;
  box-shadow: none;
}

/* 全局样式，确保渲染的HTML内容正确显示 */
:global(.html-preview-container) {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
  line-height: 1.6;
  color: #1d2129;
  width: 100% !important;
  max-width: 100% !important;
  /* 强制宽度100% */
  overflow: visible !important;
  /* 防止出现滚动条 */
}

/* 添加全局样式确保空间利用 */
:global(.space-y-3) {
  width: 100% !important;
  display: flex;
  flex-direction: column;
}

/* 主题样式 */
.theme-light {
  --form-background: rgba(255, 255, 255, 0.85);
  --form-shadow: 0 2px 10px rgba(0, 0, 0, 0.08);
  --title-color: #1d2129;
  --description-color: #86909c;
  --label-color: #4e5969;
  --hint-color: #86909c;
  --input-border: #c9cdd4;
  --button-color: #165dff;
  --button-text: #ffffff;
  --empty-color: #c9cdd4;
  --output-title-color: #1d2129;
  --output-field-color: #4e5969;
  --output-text-bg: rgba(242, 243, 245, 0.9);
}

.theme-dark {
  --form-background: rgba(29, 33, 41, 0.85);
  --form-shadow: 0 2px 10px rgba(0, 0, 0, 0.2);
  --title-color: #ffffff;
  --description-color: #c9cdd4;
  --label-color: #e5e6eb;
  --hint-color: #c9cdd4;
  --input-border: #4e5969;
  --button-color: #3c7eff;
  --button-text: #ffffff;
  --empty-color: #4e5969;
  --output-title-color: #ffffff;
  --output-field-color: #e5e6eb;
  --output-text-bg: rgba(40, 44, 52, 0.9);
}

.theme-blue {
  --form-background: rgba(232, 243, 252, 0.85);
  --form-shadow: 0 2px 10px rgba(22, 93, 255, 0.1);
  --title-color: #0e42d2;
  --description-color: #4080ff;
  --label-color: #165dff;
  --hint-color: #4080ff;
  --input-border: #bedaff;
  --button-color: #0e42d2;
  --button-text: #ffffff;
  --empty-color: #bedaff;
  --output-title-color: #0e42d2;
  --output-field-color: #165dff;
  --output-text-bg: rgba(232, 243, 252, 0.9);
}

.theme-green {
  --form-background: rgba(227, 249, 237, 0.85);
  --form-shadow: 0 2px 10px rgba(0, 180, 42, 0.1);
  --title-color: #00805a;
  --description-color: #009a29;
  --label-color: #00b42a;
  --hint-color: #009a29;
  --input-border: #aff0b5;
  --button-color: #00805a;
  --button-text: #ffffff;
  --empty-color: #aff0b5;
  --output-title-color: #00805a;
  --output-field-color: #00b42a;
  --output-text-bg: rgba(227, 249, 237, 0.9);
}

.theme-warm {
  --form-background: rgba(255, 246, 232, 0.85);
  --form-shadow: 0 2px 10px rgba(255, 125, 0, 0.1);
  --title-color: #d25f00;
  --description-color: #ff9a2e;
  --label-color: #ff7d00;
  --hint-color: #ff9a2e;
  --input-border: #ffcf8b;
  --button-color: #d25f00;
  --button-text: #ffffff;
  --empty-color: #ffcf8b;
  --output-title-color: #d25f00;
  --output-field-color: #ff7d00;
  --output-text-bg: rgba(255, 246, 232, 0.9);
}

.theme-purple {
  --form-background: rgba(242, 232, 252, 0.85);
  --form-shadow: 0 2px 10px rgba(134, 31, 255, 0.1);
  --title-color: #6010be;
  --description-color: #8b51ff;
  --label-color: #722ed1;
  --hint-color: #8b51ff;
  --input-border: #d8b8ff;
  --button-color: #6010be;
  --button-text: #ffffff;
  --empty-color: #d8b8ff;
  --output-title-color: #6010be;
  --output-field-color: #722ed1;
  --output-text-bg: rgba(242, 232, 252, 0.9);
}

/* 模板样式 */
.template-standard {
  /* 标准模板样式 */
}

.template-modern {
  --form-border-radius: 16px;
  --input-radius: 8px;
}

.template-compact {
  --form-padding: 16px;
}

.template-elegant {
  --form-border-radius: 0;
  --input-radius: 0;
}

/* 按钮样式 */
.formSubmit {
  background-color: var(--button-color);
  color: var(--button-text);
  font-weight: 500;
  border: none;
  position: relative;
  overflow: hidden;
}

.formSubmit:hover {
  opacity: 0.9;
}

/* 移除按钮闪光效果 */
.formSubmit::before {
  content: none;
  display: none;
}

/* 移除按钮闪光效果 */
.formSubmit::after {
  content: none;
  display: none;
}

/* 文本效果 */
:global(.text-effect-3d-text) {
  text-shadow:
    0px 1px 0px #ccc,
    0px 2px 0px #ccc,
    0px 3px 0px #ccc,
    0px 4px 5px rgba(0, 0, 0, 0.15);
}

:global(.text-effect-sparkles-text) {
  background-image: linear-gradient(45deg, #ffdd00, #ffaa00, #ff6b00);
  background-size: 200% auto;
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  animation: sparkle 2s linear infinite;
}

:global(.text-effect-colourful-text) {
  background-image: linear-gradient(to right, #ff3366, #ff9933, #ffff66, #33cc66, #3399ff, #cc33ff);
  background-size: 200% auto;
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  animation: rainbow-text 6s linear infinite;
}

:global(.text-effect-text-highlight) {
  position: relative;
  display: inline-block;
}

:global(.text-effect-text-highlight::after) {
  content: '';
  position: absolute;
  bottom: 0;
  left: 0;
  width: 100%;
  height: 30%;
  background-color: var(--primary-light, rgba(22, 93, 255, 0.1));
  z-index: -1;
}

:global(.text-effect-line-shadow-text) {
  text-shadow: 1px 1px 0 rgba(0, 0, 0, 0.08);
}

:global(.text-effect-text-generate-effect) {
  display: inline-block;
  /* 移除生成动画效果 */
}

/* 输入样式 */
:global(.input-glow-border-input:focus),
:global(.input-glow-border-input:hover) {
  box-shadow: 0 0 0 2px rgba(var(--primary-6), 0.2);
  border-color: var(--button-color);
}

:global(.input-placeholders-and-vanish-input:focus),
:global(.input-placeholders-and-vanish-input:focus-within) {
  border-color: var(--button-color);
  background-color: rgba(255, 255, 255, 0.8);
  transition: all 0.3s ease;
}

/* 输出组件样式 */
:global(.output-component-3d-card-effect) {
  /* 移除3D效果 */
  transform-style: flat;
  perspective: none;
}

:global(.output-component-3d-card-effect:hover) {
  /* 移除旋转效果 */
  transform: none;
}

:global(.output-component-card-spotlight) {
  position: relative;
  overflow: hidden;
}

:global(.output-component-card-spotlight::before) {
  /* 移除光效 */
  content: none;
  display: none;
}

:global(.output-component-card-spotlight:hover::before) {
  opacity: 0;
}

:global(.output-component-flip-card) {
  /* 移除翻转卡片效果 */
  transition: none;
  transform-style: flat;
}

/* 背景样式 */
:global(.bg-pattern) {
  background-color: var(--pattern-bg-color, #f7f8fa);
  background-image: radial-gradient(rgba(0, 0, 0, 0.05) 1px, transparent 1px);
  background-size: 20px 20px;
}

:global(.bg-grid) {
  background-color: #ffffff;
  background-image:
    linear-gradient(rgba(0, 0, 0, 0.05) 1px, transparent 1px),
    linear-gradient(90deg, rgba(0, 0, 0, 0.05) 1px, transparent 1px);
  background-size: 20px 20px;
}

:global(.bg-flickering-grid) {
  background-color: #ffffff;
  background-image:
    linear-gradient(rgba(0, 0, 0, 0.03) 1px, transparent 1px),
    linear-gradient(90deg, rgba(0, 0, 0, 0.03) 1px, transparent 1px);
  background-size: 40px 40px;
  animation: flicker 4s infinite;
}

/* 动画效果 */
:global(.animation-animated-list) {
  animation: animated-list 0.6s ease-out;
}

:global(.animation-fade-in) {
  animation: fade-in 0.4s ease-out;
}

:global(.animation-slide-in) {
  animation: slide-in 0.4s ease-out;
}

/* 动画定义 */
/* 所有动画都简化为静态显示，不再有移动效果 */
@keyframes shimmer {
  100% {
    transform: none;
  }
}

@keyframes rainbow-button {
  0%,
  50%,
  100% {
    background-position: 0% 50%;
  }
}

@keyframes rainbow-text {
  0%,
  100% {
    background-position: 0% 50%;
  }
}

@keyframes sparkle {
  0%,
  100% {
    background-position: 0% 50%;
  }
}

@keyframes text-generate {
  0%,
  100% {
    opacity: 1;
    transform: none;
  }
}

@keyframes animated-list {
  0%,
  100% {
    opacity: 1;
    transform: none;
  }
}

@keyframes fade-in {
  0%,
  100% {
    opacity: 1;
  }
}

@keyframes slide-in {
  0%,
  100% {
    opacity: 1;
    transform: none;
  }
}

/* 移除闪烁效果 */
@keyframes flicker {
  0%,
  100% {
    opacity: 1;
  }
}
</style>

<style scoped>
.markdown-preview {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
}

.json-container {
  width: 100%;
  overflow-x: auto;
  white-space: pre-wrap !important;
  display: block !important;
}

.json-container pre {
  margin: 0;
  padding: 0;
  font-family: monospace;
  white-space: pre-wrap !important;
  word-break: normal;
  overflow-wrap: break-word;
  display: block !important;
}

.json-container code {
  white-space: pre-wrap !important;
  display: block !important;
}

/* 添加样式覆盖highlight.js可能带来的默认样式 */
pre.hljs {
  white-space: pre-wrap !important;
  word-break: normal !important;
  overflow-wrap: break-word !important;
}

code.hljs {
  white-space: pre-wrap !important;
  word-break: normal !important;
  overflow-wrap: break-word !important;
}

/* HTML内容的基本样式 */
.html-content {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
  line-height: 1.6;
}

.html-content :deep(h1),
.html-content :deep(h2),
.html-content :deep(h3),
.html-content :deep(h4),
.html-content :deep(h5),
.html-content :deep(h6),
.html-content-wrapper :deep(h1),
.html-content-wrapper :deep(h2),
.html-content-wrapper :deep(h3),
.html-content-wrapper :deep(h4),
.html-content-wrapper :deep(h5),
.html-content-wrapper :deep(h6),
.rendered-html :deep(h1),
.rendered-html :deep(h2),
.rendered-html :deep(h3),
.rendered-html :deep(h4),
.rendered-html :deep(h5),
.rendered-html :deep(h6) {
  color: #1d2129;
  font-weight: 600;
  margin-top: 1em;
  margin-bottom: 0.5em;
}

.html-content :deep(h1),
.html-content-wrapper :deep(h1),
.rendered-html :deep(h1) {
  font-size: 1.5em;
}

.html-content :deep(h2),
.html-content-wrapper :deep(h2),
.rendered-html :deep(h2) {
  font-size: 1.3em;
}

.html-content :deep(h3),
.html-content-wrapper :deep(h3),
.rendered-html :deep(h3) {
  font-size: 1.17em;
}

.html-content :deep(h4),
.html-content-wrapper :deep(h4),
.rendered-html :deep(h4) {
  font-size: 1.05em;
}

.html-content :deep(p),
.html-content-wrapper :deep(p),
.rendered-html :deep(p) {
  margin-bottom: 1em;
}

.html-content :deep(ul),
.html-content :deep(ol),
.html-content-wrapper :deep(ul),
.html-content-wrapper :deep(ol),
.rendered-html :deep(ul),
.rendered-html :deep(ol) {
  padding-left: 2em;
  margin-bottom: 1em;
}

.html-content :deep(li),
.html-content-wrapper :deep(li),
.rendered-html :deep(li) {
  margin-bottom: 0.5em;
}

.html-content :deep(pre),
.html-content-wrapper :deep(pre),
.rendered-html :deep(pre) {
  background-color: #f5f5f5;
  padding: 1em;
  border-radius: 4px;
  overflow-x: auto;
  font-family: monospace;
  font-size: 0.9em;
  margin: 1em 0;
}

.html-content :deep(code),
.html-content-wrapper :deep(code),
.rendered-html :deep(code) {
  background-color: #f5f5f5;
  padding: 0.2em 0.4em;
  border-radius: 3px;
  font-family: monospace;
  font-size: 0.9em;
}

/* 新增样式用于HTML输出容器 */
.html-output-container,
.html-fragment-container {
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.05);
  background-color: #ffffff;
}

.html-output-container:hover,
.html-fragment-container:hover {
  /* 保持一致的阴影，不改变 */
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.05);
}

/* 确保内容不溢出容器 */
.html-body-content,
.html-content-wrapper {
  max-width: 100%;
  width: 100%;
  overflow-x: auto;
}

/* 为HTML预览容器添加样式 */
.html-preview-container {
  width: 100%;
  box-sizing: border-box;
  background-color: #ffffff;
}

/* 处理HTML预览内部的表格 */
.html-preview-container :deep(table) {
  width: 100%;
  table-layout: fixed;
  word-break: break-word;
}

/* 处理HTML预览内部的图片 */
.html-preview-container :deep(img) {
  max-width: 100%;
  height: auto;
}

/* 处理HTML预览内部的div */
.html-preview-container :deep(div) {
  max-width: 100%;
  box-sizing: border-box;
}

/* 处理HTML预览内部的预格式化文本 */
.html-preview-container :deep(pre) {
  white-space: pre-wrap;
  word-wrap: break-word;
  width: 100%;
}

/* 为HTML内容容器添加样式 */
.html-direct-render,
.html-content-direct,
.html-content-scrollable {
  width: 100%;
  box-sizing: border-box;
  background-color: #ffffff;
}

/* iframe样式 - 自适应高度 */
.html-iframe {
  display: block;
  width: 100%;
  min-height: 100px;
  /* 减小最小高度 */
  border: none;
  transition: height 0.3s ease;
  overflow: visible;
}

/* 内容容器样式 - 自适应内容 */
.html-content-direct {
  border-radius: 4px;
  background-color: white;
  width: 100%;
  overflow: visible;
}

/* JSON格式化相关样式已移到JsonOutput组件中 */

/* Markdown预览相关样式已移到MarkdownOutput组件中 */

/* 添加文本阴影以提高可读性 */
.text-shadow {
  text-shadow:
    0 1px 3px rgba(0, 0, 0, 0.6),
    0 1px 2px rgba(0, 0, 0, 0.4);
}
</style>
