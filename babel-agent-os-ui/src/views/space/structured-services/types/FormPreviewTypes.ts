// FormPreview组件的类型定义

// 输入字段接口
export interface InputField {
  name: string
  type: string
  description?: string
  required: boolean
  value?: any
  properties?: Record<string, InputField>
  meta?: Record<string, any>
}

// 输出字段接口
export interface OutputField {
  name: string
  type: string
  description?: string
  value?: any
  properties?: Record<string, OutputField>
  meta?: Record<string, any>
}

// 工作流节点接口
export interface WorkflowNode {
  id: string
  node_type: string
  title?: string
  description?: string
  inputs?: InputField[]
  outputs?: OutputField[]
}

// 输入配置接口
export interface InputConfig {
  componentType: string
  label: string
  placeholder: string
  required: boolean
  // 文件上传组件特有配置
  fileTypes?: string
  multiple?: boolean
  width?: number
  minRows?: number
  maxRows?: number
  options?: any[]
  values?: any[] // 标签值数组
  // 新增额外字段
  precision?: number // 数字精度
  inputType?: string // 输入标签类型
  isBooleanSelect?: boolean // 是否为布尔选择
  step?: number
  min?: number
  max?: number
  allowClear?: boolean
  dateFormat?: string
  validationType?: 'none' | 'email' | 'phone' | 'url' | 'password' | 'regex'
  validationPattern?: string
  validationMessage?: string
  codeLanguage?: string
  codeLanguages?: string[]
  // 样式相关
  input_styles?: {
    textarea?: string
    select?: string
    file?: string
  }
  // Mermaid相关
  mermaid_theme?: string
  mermaid_show_copy_button?: boolean
}

// 输出配置接口
export interface OutputConfig {
  componentType?: string
  label?: string
  show_copy_button?: boolean
  // 显示格式
  displayFormat?: 'text' | 'markdown' | 'html' | 'json' | 'code' | 'mermaid' | 'image' | 'video' | 'file' | 'document'
  // 自动复制
  auto_copy?: boolean
  // HTML相关
  html_show_copy_button?: boolean
  html_show_download_button?: boolean
  html_show_export_image_button?: boolean
  // 语法高亮
  syntax_highlight?: boolean
  // Mermaid相关
  mermaid_theme?: string
  mermaid_show_copy_button?: boolean
  mermaid_show_download_button?: boolean
  mermaid_show_export_image_button?: boolean
  mermaid_max_width?: number
  mermaid_auto_render?: boolean
  // 代码相关
  code_language?: string
  code_show_copy_button?: boolean
  // 日期时间相关
  dateFormat?: string
  datetimeFormat?: string
  // 图片相关
  image_max_width?: number
  image_max_height?: number
  image_show_download_button?: boolean
}

// 结构化服务配置类型
export interface StructuredServiceConfigType {
  // 基本信息
  name?: string
  description?: string
  workflow_id?: string
  // 表单配置
  form_title?: string
  form_description?: string
  form_button_text?: string
  form_button_loading_text?: string
  form_animation?: string
  form_entry_animation?: string
  form_success_animation?: string
  form_error_animation?: string
  output_animation?: string
  // 样式配置
  input_styles?: {
    text?: string
    textarea?: string
    select?: string
    file?: string
  }
  button_styles?: {
    submit?: string
    reset?: string
    small?: string
  }
  // 配置对象
  config?: {
    form: {
      theme: string
      template: string
      layout?: string
      button_style?: string
      background?: {
        type: string
        config?: Record<string, any>
      }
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
    display_config?: {
      result_component?: {
        type: string
      }
      text_effects?: {
        title?: string
        generation?: string
        important?: string
      }
      background?: {
        type: string
        config?: Record<string, any>
      }
    }
  }
  // 配置记录
  input_configs?: Record<string, InputConfig>
  output_configs?: Record<string, OutputConfig>
}

// 工作流输出类型
export interface WorkflowOutput {
  [key: string]: any
}

// 表单状态类型
export interface FormState {
  isSubmitting: boolean
  isSuccess: boolean
  isError: boolean
  errorMessage: string
  workflowOutput: WorkflowOutput | null
}
