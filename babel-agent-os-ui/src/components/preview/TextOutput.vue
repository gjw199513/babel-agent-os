<template>
  <div :class="[$style.outputText, textEffectClass]" class="p-3 rounded">
    <p>{{ formattedText }}</p>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'

interface Props {
  // 输出值
  value: any
  // 输出类型
  type: string
  // 额外样式class名
  textEffectClass?: string
}

const props = defineProps<Props>()

const unwrapValue = (value: any): any => {
  if (Array.isArray(value)) return value.map(unwrapValue)
  if (!value || typeof value !== 'object') return value

  if ('content' in value) return unwrapValue(value.content)
  if ('value' in value) return unwrapValue(value.value)
  if ('data' in value && Object.keys(value).length <= 2) return unwrapValue(value.data)

  return value
}

const formatScalar = (value: any): string => {
  const unwrapped = unwrapValue(value)
  if (unwrapped === undefined || unwrapped === null) return '无数据'
  if (typeof unwrapped === 'boolean') return unwrapped ? '是' : '否'
  if (typeof unwrapped === 'string' || typeof unwrapped === 'number') return String(unwrapped)
  if (typeof unwrapped === 'object') {
    const label = unwrapped.name || unwrapped.filename || unwrapped.file_name || unwrapped.title || unwrapped.url
    if (label) return String(label)
    try {
      return JSON.stringify(unwrapped, null, 2)
    } catch {
      return String(unwrapped)
    }
  }
  return String(unwrapped)
}

// 格式化文本输出
const formattedText = computed(() => {
  const value = unwrapValue(props.value)
  if (value === undefined || value === null) {
    return '无数据'
  }

  // 根据类型格式化值
  if (props.type.toLowerCase().includes('list')) {
    if (Array.isArray(value)) {
      return value.map(formatScalar).join(', ')
    }
    return formatScalar(value)
  }

  if (props.type === 'boolean') {
    return value ? '是' : '否'
  }

  if (props.type === 'object' || typeof value === 'object') {
    try {
      return JSON.stringify(value, null, 2)
    } catch (e) {
      return String(value)
    }
  }

  // 默认直接转为字符串
  return String(value)
})
</script>

<style module>
.outputText {
  background-color: var(--color-bg-2);
  white-space: pre-wrap;
  word-break: break-word;
}
</style>
