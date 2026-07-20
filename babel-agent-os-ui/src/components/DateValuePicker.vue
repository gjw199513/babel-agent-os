<script setup lang="ts">
import dayjs from 'dayjs'
import { computed } from 'vue'

defineOptions({ inheritAttrs: false })

const props = withDefaults(
  defineProps<{
    modelValue?: unknown
    type?: 'date' | 'datetime'
    size?: 'mini' | 'small' | 'medium' | 'large'
  }>(),
  { type: 'date', size: 'small' },
)

const emit = defineEmits<{ (event: 'update:modelValue', value: string | undefined): void }>()

const isDateTime = computed(() => props.type === 'datetime')
const format = computed(() => (isDateTime.value ? 'YYYY-MM-DD HH:mm' : 'YYYY-MM-DD'))
const normalizedValue = computed(() => {
  if (props.modelValue === undefined || props.modelValue === null || props.modelValue === '') {
    return undefined
  }
  const parsed = dayjs(props.modelValue as string | number | Date)
  return parsed.isValid() ? parsed.format(format.value) : String(props.modelValue)
})

const updateValue = (value: unknown) => {
  if (!value) {
    emit('update:modelValue', undefined)
    return
  }
  const parsed = dayjs(value as string | number | Date)
  emit('update:modelValue', parsed.isValid() ? parsed.format(format.value) : String(value))
}
</script>

<template>
  <a-date-picker
    v-bind="$attrs"
    :model-value="normalizedValue"
    :format="format"
    :value-format="format"
    :show-time="isDateTime"
    :size="size"
    @update:model-value="updateValue"
  />
</template>
