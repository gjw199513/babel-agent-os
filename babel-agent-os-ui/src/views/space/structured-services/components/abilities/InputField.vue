<template>
  <div :class="[$style.formField, animationClass]" :data-field-name="input.name">
    <!-- Object/List[Object] 使用预先定义的属性结构填写；JSON 保留自由 JSON 编辑 -->
    <div v-if="isSchemaObjectInput">
      <label :class="$style.formLabel" class="block mb-1 font-medium">
        {{ config.label }}
        <span v-if="config.required" class="text-red-500">*</span>
      </label>
      <StructuredValueEditor :field="input" v-model="inputValue" />
      <div v-if="error" class="mt-1">
        <span class="text-xs text-red-500">{{ error }}</span>
      </div>
    </div>
    <!-- 文本输入框 -->
    <div v-if="['text', 'email', 'phone', 'url', 'password', 'regex'].includes(config.componentType)">
      <label :class="$style.formLabel" class="block mb-1 font-medium">
        {{ config.label }}
        <span v-if="config.required" class="text-red-500">*</span>
      </label>
      <a-input-password v-if="config.componentType === 'password'" v-model="inputValue" :class="[
        $style.formInput,
        inputStyleClass,
        { 'border-red-500 bg-red-50': error },
      ]" size="medium" :placeholder="config.placeholder" :style="{ width: widthStyle }" />
      <a-input v-else v-model="inputValue" :class="[
        $style.formInput,
        inputStyleClass,
        { 'border-red-500 bg-red-50': error },
      ]" size="medium" type="text" :placeholder="config.placeholder" :style="{ width: widthStyle }" />
      <div v-if="textValidationHint" class="mt-1 text-xs text-gray-500">
        {{ textValidationHint }}
      </div>
      <div v-if="error" class="mt-1">
        <span class="text-xs text-red-500">{{ error }}</span>
      </div>
    </div>

    <!-- 数字输入框 -->
    <div v-else-if="config.componentType === 'number'">
      <label :class="$style.formLabel" class="block mb-1 font-medium">
        {{ config.label }}
        <span v-if="config.required" class="text-red-500">*</span>
      </label>
      <a-input-number v-model="inputValue" :class="[
        $style.formInput,
        inputStyleClass,
        { 'border-red-500 bg-red-50': error },
      ]" size="medium" :placeholder="config.placeholder" :precision="config.precision" :step="config.step || 1"
        :min="config.min" :max="config.max" :allow-clear="config.allowClear !== false" :style="{ width: widthStyle }" />
      <div v-if="error" class="mt-1">
        <span class="text-xs text-red-500">{{ error }}</span>
      </div>
    </div>

    <!-- 日期选择器 -->
    <div v-else-if="config.componentType === 'date'">
      <label :class="$style.formLabel" class="block mb-1 font-medium">
        {{ config.label }}
        <span v-if="config.required" class="text-red-500">*</span>
      </label>
      <a-date-picker v-model="inputValue" :class="[
        $style.formInput,
        inputStyleClass,
        { 'border-red-500 bg-red-50': error },
      ]" size="medium" :placeholder="config.placeholder" :format="config.dateFormat || 'YYYY-MM-DD'" :multiple="input.type.toLowerCase().includes('list') &&
        config.multiple
        " :allow-clear="config.allowClear !== false" :style="{ width: widthStyle }" />
      <!-- 非列表类型但设置了多选时显示警告 -->
      <div v-if="
        !input.type.toLowerCase().includes('list') &&
        config.multiple
      " class="text-xs text-amber-500 mt-1">
        <icon-exclamation-circle class="mr-1" />
        非列表类型不支持多选，将被忽略
      </div>
      <div v-if="error" class="mt-1">
        <span class="text-xs text-red-500">{{ error }}</span>
      </div>
    </div>

    <!-- 日期时间选择器 -->
    <div v-else-if="config.componentType === 'datetime'">
      <label :class="$style.formLabel" class="block mb-1 font-medium">
        {{ config.label }}
        <span v-if="config.required" class="text-red-500">*</span>
      </label>
      <a-date-picker v-model="inputValue" :class="[
        $style.formInput,
        inputStyleClass,
        { 'border-red-500 bg-red-50': error },
      ]" size="medium" :placeholder="config.placeholder" show-time :format="config.dateFormat || 'YYYY-MM-DD HH:mm:ss'"
        :multiple="input.type.toLowerCase().includes('list') &&
          config.multiple
          " :allow-clear="config.allowClear !== false" :style="{ width: widthStyle }" />
      <!-- 非列表类型但设置了多选时显示警告 -->
      <div v-if="
        !input.type.toLowerCase().includes('list') &&
        config.multiple
      " class="text-xs text-amber-500 mt-1">
        <icon-exclamation-circle class="mr-1" />
        非列表类型不支持多选，将被忽略
      </div>
      <div v-if="error" class="mt-1">
        <span class="text-xs text-red-500">{{ error }}</span>
      </div>
    </div>

    <!-- 多行文本框 -->
    <div v-else-if="config.componentType === 'textarea'">
      <label :class="$style.formLabel" class="block mb-1 font-medium">
        {{ config.label }}
        <span v-if="config.required" class="text-red-500">*</span>
      </label>
      <a-textarea v-model="inputValue" :class="[
        $style.formTextarea,
        getTextareaStyleClass(),
        { 'border-red-500 bg-red-50': error },
      ]" size="medium" :auto-size="{
        minRows: typeof config.minRows === 'number' ? config.minRows : 3,
        maxRows: typeof config.maxRows === 'number' ? config.maxRows : 6,
      }" :placeholder="config.placeholder" :style="{ width: widthStyle }" />
      <div v-if="structuredTextHint" class="mt-1 text-xs text-gray-500">
        {{ structuredTextHint }}
      </div>
      <div v-if="error" class="mt-1">
        <span class="text-xs text-red-500">{{ error }}</span>
      </div>
    </div>

    <!-- 代码输入框 -->
    <div v-else-if="config.componentType === 'code'">
      <label :class="$style.formLabel" class="block mb-1 font-medium">
        {{ config.label }}
        <span v-if="config.required" class="text-red-500">*</span>
      </label>
      <div class="mb-2">
        <a-select
          v-model="selectedCodeLanguage"
          size="small"
          placeholder="选择代码语言"
          :options="codeLanguageOptions"
          :allow-create="true"
          :allow-clear="false"
          :style="{ width: widthStyle }"
        />
      </div>
      <a-textarea v-model="inputValue" :class="[
        $style.formTextarea,
        getTextareaStyleClass(),
        { 'border-red-500 bg-red-50': error },
      ]" size="medium" :auto-size="{
        minRows: typeof config.minRows === 'number' ? config.minRows : 6,
        maxRows: typeof config.maxRows === 'number' ? config.maxRows : 14,
      }" :placeholder="config.placeholder || '请输入代码'" :style="{ width: widthStyle }" />
      <div class="mt-1 text-xs text-gray-500">
        语言: {{ selectedCodeLanguage || 'text' }}
      </div>
      <div v-if="error" class="mt-1">
        <span class="text-xs text-red-500">{{ error }}</span>
      </div>
    </div>

    <!-- 下拉选择框 -->
    <div v-else-if="config.componentType === 'select' || config.componentType === 'multiselect'">
      <label :class="$style.formLabel" class="block mb-1 font-medium">
        {{ config.label }}
        <span v-if="config.required" class="text-red-500">*</span>
      </label>
      <a-select v-if="isBooleanList(input.type)" v-model="inputValue" :class="[
        $style.formSelect,
        getSelectStyleClass(),
        { 'border-red-500 bg-red-50': error },
      ]" size="medium" :placeholder="config.placeholder || '请选择是/否'" :multiple="true" :options="booleanSelectOptions"
        :value-key="'value'" :allow-clear="config.allowClear !== false" :style="{ width: widthStyle }">
        <template #tag="{ option, closable, onClose }">
          <a-tag :closable="closable" @close="onClose" :key="option.value + '_' + Math.random()">
            {{ option.value === true ? '是' : '否' }}
          </a-tag>
        </template>
      </a-select>
      <a-select v-else v-model="inputValue" :class="[
        $style.formSelect,
        getSelectStyleClass(),
        { 'border-red-500 bg-red-50': error },
      ]" size="medium" :placeholder="config.placeholder" :multiple="isMultiSelectField"
        :allow-create="false" :allow-clear="config.allowClear !== false" :options="selectOptions"
        :style="{ width: widthStyle }" />
      <div v-if="
        !input.type.toLowerCase().includes('list') &&
        isMultiSelectField
      " class="text-xs text-amber-500 mt-1">
        <icon-exclamation-circle class="mr-1" />
        非列表类型字段若错误配置了多选，可能导致非预期行为。
      </div>
      <div v-if="!isBooleanList(input.type) && !hasOptions()" class="text-xs text-amber-500 mt-1">
        <icon-exclamation-circle class="mr-1" />
        未配置下拉选项。
      </div>
      <div v-if="error" class="mt-1">
        <span class="text-xs text-red-500">{{ error }}</span>
      </div>
    </div>

    <!-- 文件上传 -->
    <div v-else-if="config.componentType === 'upload'">
      <label :class="$style.formLabel" class="block mb-1 font-medium">
        {{ config.label }}
        <span v-if="config.required" class="text-red-500">*</span>
      </label>
      <FileUpload :class="[
        $style.formUpload,
        getFileStyleClass(),
        { 'border-red-500 bg-red-50': error },
      ]" :multiple="config.multiple" :accept="config.fileTypes" @onChange="handleFileChange">
        <FileUploadGrid />
      </FileUpload>
      <div v-if="error" class="mt-1">
        <span class="text-xs text-red-500">{{ error }}</span>
      </div>
    </div>

    <!-- 输入标签 -->
    <div v-else-if="config.componentType === 'input-tag'">
      <label :class="$style.formLabel" class="block mb-1 font-medium">
        {{ config.label }}
        <span v-if="config.required" class="text-red-500">*</span>
      </label>

      <div v-if="isBooleanList(input.type)">
        <a-input-tag ref="inputTagRef" v-model="inputValue" :class="[
          $style.formInput,
          inputStyleClass,
          { 'border-red-500 bg-red-50': error },
        ]" size="medium" :placeholder="config.placeholder || '点击下方按钮添加标签'" :style="{ width: widthStyle }" allow-clear
          :format-tag="(tagData: any) => formatBooleanTag(tagData.value)" />
        <div class="mt-2 flex gap-2">
          <a-button size="small" type="primary" ghost @click="() => addBooleanTag(true)">添加"是"
          </a-button>
          <a-button size="small" type="primary" ghost @click="() => addBooleanTag(false)">添加"否"
          </a-button>
        </div>
      </div>

      <div v-else>
        <a-input-tag ref="inputTagRef" v-model="inputValue" :class="[
          $style.formInput,
          inputStyleClass,
          { 'border-red-500 bg-red-50': error },
        ]" size="medium" :placeholder="config.placeholder" :style="{ width: widthStyle }" allow-clear
          @press-enter="validateInputTagOnEnter" @press-keyboard-confirm="validateInputTagOnEnter"
          @change="validateInputTagOnChange" @blur="handleInputTagBlur" />
        <div class="text-xs text-gray-500 mt-1">
          {{ getInputTypeHint() }}
        </div>
      </div>

      <div v-if="error" class="mt-1">
        <span class="text-xs text-red-500">{{ error }}</span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { FileUpload, FileUploadGrid } from '@/components/ui/file-upload'
import StructuredValueEditor from '@/components/StructuredValueEditor.vue'
import { Message } from '@arco-design/web-vue'
import type { InputField as InputFieldType, InputConfig } from '../../types/FormPreviewTypes'

// 定义props
const props = defineProps<{
  input: InputFieldType
  config: InputConfig
  modelValue: any
  error?: string
  animationClass?: string
  inputStyleClass?: string
}>()

// 定义emit
const emit = defineEmits(['update:modelValue', 'validate'])

// 创建本地响应式值
const inputValue = computed({
  get: () => props.modelValue,
  set: (value) => {
    emit('update:modelValue', value)
    // 清除错误
    if (props.error) {
      emit('validate', props.input.name)
    }
  }
})

const selectedCodeLanguage = computed({
  get: () => props.config.codeLanguage || 'python',
  set: (value) => {
    // 该配置对象来自结构化服务的响应式配置树，需要保留现有的即时配置行为。
    // eslint-disable-next-line vue/no-mutating-props
    props.config.codeLanguage = value || 'text'
  }
})

// 输入标签引用
const inputTagRef = ref<any>(null)

// 布尔选择选项
const booleanSelectOptions = [
  { label: '是', value: true },
  { label: '否', value: false },
]

// 计算属性
const widthStyle = computed(() => {
  if (!props.config.width || props.config.width >= 24) return '100%'
  return `${(props.config.width / 24) * 100}%`
})

const isMultiSelectField = computed(() => {
  return props.config.componentType === 'multiselect' || props.input.type.toLowerCase().includes('list')
})

const textValidationHint = computed(() => {
  if (props.config.componentType === 'email') return '请输入邮箱地址'
  if (props.config.componentType === 'phone') return '请输入手机号或电话号'
  if (props.config.componentType === 'url') return '请输入 URL'
  if (props.config.componentType === 'regex' && props.config.validationPattern) {
    return props.config.validationMessage || `需匹配正则: ${props.config.validationPattern}`
  }
  return ''
})

const structuredTextHint = computed(() => {
  const type = props.input.type.toLowerCase()
  if (type === 'map') return 'Map 需要填写 JSON 对象，例如 {"key": "value"}'
  if (type === 'object') return 'Object 需要填写符合字段结构的 JSON 对象'
  if (type === 'json') return 'JSON 可填写对象、数组、字符串、数字、布尔值等合法 JSON'
  return ''
})

const isSchemaObjectInput = computed(() => {
  const type = props.input.type.toLowerCase()
  return type === 'object' || type === 'list[object]'
})

const defaultCodeLanguages = [
  'python',
  'javascript',
  'typescript',
  'java',
  'go',
  'rust',
  'c',
  'cpp',
  'csharp',
  'php',
  'ruby',
  'swift',
  'kotlin',
  'scala',
  'sql',
  'shell',
  'html',
  'css',
  'json',
  'yaml',
  'markdown',
]

const codeLanguageOptions = computed(() => {
  const languages = props.config.codeLanguages?.length
    ? props.config.codeLanguages
    : defaultCodeLanguages
  return [...new Set(languages)].map((language) => ({
    label: language,
    value: language,
  }))
})

// 检查是否为布尔列表类型
const isBooleanList = (inputType: string): boolean => {
  const typeLower = inputType.toLowerCase()
  return typeLower === 'list[boolean]'
}

const isBooleanType = (inputType: string): boolean => {
  return inputType.toLowerCase() === 'boolean'
}

// 获取选择框选项
const selectOptions = computed(() => {
  if (isBooleanType(props.input.type) || isBooleanList(props.input.type)) {
    return booleanSelectOptions
  }
  if (props.config && props.config.options && Array.isArray(props.config.options)) {
    return props.config.options.map((opt) => {
      if (typeof opt === 'boolean') {
        return { label: opt ? '是' : '否', value: opt }
      }
      if (typeof opt === 'string') {
        return { label: opt, value: opt }
      }
      return opt
    })
  }
  return []
})

const isSelectField = computed(() => {
  return props.config.componentType === 'select' || props.config.componentType === 'multiselect'
})

const selectOptionValues = computed(() => selectOptions.value.map((option: any) => option?.value))

const isSameSelectValue = (left: any, right: any) => {
  return left === right || String(left) === String(right)
}

const isValueInSelectOptions = (value: any) => {
  return selectOptionValues.value.some((optionValue) => isSameSelectValue(optionValue, value))
}

const sanitizeSelectValue = () => {
  if (!isSelectField.value || selectOptionValues.value.length === 0) return

  if (isMultiSelectField.value) {
    const values = Array.isArray(props.modelValue)
      ? props.modelValue
      : props.modelValue === undefined || props.modelValue === null || props.modelValue === ''
        ? []
        : [props.modelValue]
    const nextValues = values.filter(isValueInSelectOptions)
    if (nextValues.length !== values.length || !Array.isArray(props.modelValue)) {
      emit('update:modelValue', nextValues)
      emit('validate', props.input.name)
    }
    return
  }

  const currentValue = props.modelValue
  if (
    currentValue !== undefined &&
    currentValue !== null &&
    currentValue !== '' &&
    !isValueInSelectOptions(currentValue)
  ) {
    emit('update:modelValue', undefined)
    emit('validate', props.input.name)
  }
}

watch(
  () => [props.config.componentType, props.config.options, props.modelValue, props.input.type],
  sanitizeSelectValue,
  { immediate: true, deep: true },
)

// 检查是否有选项
const hasOptions = (): boolean => {
  return !!(props.config && props.config.options && props.config.options.length > 0)
}

// 获取文本区域样式类
const getTextareaStyleClass = () => {
  return props.config.input_styles?.textarea || 'standard-input'
}

// 获取选择框样式类
const getSelectStyleClass = () => {
  return props.config.input_styles?.select || 'standard-input'
}

// 获取文件上传样式类
const getFileStyleClass = () => {
  return props.config.input_styles?.file || 'standard-input'
}

// 处理文件上传
const handleFileChange = (files: File[]) => {
  emit('update:modelValue', files)
  // 清除错误
  if (props.error) {
    emit('validate', props.input.name)
  }
}

// 布尔标签相关函数
const addBooleanTag = (value: boolean) => {
  if (!Array.isArray(inputValue.value)) {
    inputValue.value = []
  }
  inputValue.value = [...inputValue.value, value]
}

const formatBooleanTag = (value: any): string => {
  return value === true || String(value).toLowerCase() === 'true' ? '是' : '否'
}

// 输入标签验证
const validateInputTagOnEnter = (_value: string, event: KeyboardEvent) => {
  if (isBooleanList(props.input.type)) return true

  const target = event.target as HTMLInputElement | null
  if (!target) return true

  let value = target.value.trim()
  if (!value) {
    target.value = ''
    return true
  }

  const fieldTypeLower = props.input.type.toLowerCase()
  const precision = props.config?.precision ?? 2

  // 确保inputValue是数组
  if (!Array.isArray(inputValue.value)) {
    inputValue.value = []
  }

  if (fieldTypeLower.includes('list[int]')) {
    if (!/^-?\d+$/.test(value)) {
      event.preventDefault()
      Message.warning({ content: `输入值 "${value}" 不是一个有效的整数。`, duration: 2000 })
      target.value = ''
      return false
    }

    const numValue = parseInt(value, 10)
    target.value = String(numValue)
    inputValue.value = [...inputValue.value, numValue]
    return true
  }

  if (fieldTypeLower.includes('list[float]')) {
    if (!/^-?\d*\.?\d+$/.test(value) || value === '.' || (value.endsWith('.') && value.indexOf('.') === value.length - 1)) {
      if (value !== '.' && !isNaN(parseFloat(value)) && value.endsWith('.')) {
        // 处理类似"123."的情况
      } else {
        event.preventDefault()
        Message.warning({ content: `输入值 "${value}" 不是一个有效的数字。`, duration: 2000 })
        target.value = ''
        return false
      }
    }

    const numericValue = parseFloat(value)
    if (isNaN(numericValue)) {
      event.preventDefault()
      Message.warning({ content: `输入值 "${value}" 不是一个有效的数字。`, duration: 2000 })
      target.value = ''
      return false
    }

    const formattedValue = numericValue.toFixed(precision)
    const finalValue = parseFloat(formattedValue)
    inputValue.value = [...inputValue.value, finalValue]
    target.value = formattedValue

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

  // 其他列表类型(如string)
  inputValue.value = [...inputValue.value, value]
  return true
}

const validateInputTagOnChange = () => {
  if (isBooleanList(props.input.type)) return

  // 确保values已初始化
  if (!Array.isArray(inputValue.value)) {
    inputValue.value = []
    return
  }

  const fieldTypeLower = props.input.type.toLowerCase()
  const precision = props.config?.precision ?? 2

  if (!fieldTypeLower.includes('list')) {
    return
  }

  const originalValues = [...inputValue.value]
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
    inputValue.value = validValues
    if (originalValues.length > validValues.length) {
      const typeName = fieldTypeLower.includes('list[int]') ? '整数' : '浮点数'
      Message.warning({
        content: `已自动移除 ${originalValues.length - validValues.length} 个无效的${typeName}值。`,
        duration: 2500,
      })
    }
  }
}

const handleInputTagBlur = () => {
  // 延迟清除可能的错误提示
  setTimeout(() => {
    emit('validate', props.input.name)
  }, 1000)
}

// 根据输入标签类型获取验证信息
const getInputTypeHint = () => {
  const inputType = props.input.type.toLowerCase()

  if (inputType.includes('list[int]')) {
    return '只能输入整数值（如: 1, 42, -7）'
  } else if (inputType.includes('list[float]')) {
    return `只能输入数字，小数部分将保留 ${props.config.precision || 2} 位`
  } else if (isBooleanList(inputType)) {
    return "选择 '是' 或 '否', 可重复选择"
  } else if (inputType.includes('list')) {
    return '输入内容后按Enter添加'
  } else {
    return '输入内容后按Enter添加'
  }
}
</script>

<style module>
.formField {
  margin-bottom: 4px;
}

.formLabel {
  color: var(--label-color, #4e5969);
  font-weight: 500;
  margin-bottom: 8px;
}

.formInput,
.formTextarea,
.formSelect,
.formUpload {
  width: 100%;
}

.formField:hover {
  /* 移除浮动效果 */
  transform: none;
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
</style>
