<script setup lang="ts">
import { computed } from 'vue'

defineOptions({ inheritAttrs: false })

const props = withDefaults(
  defineProps<{
    modelValue?: unknown
    size?: 'mini' | 'small' | 'medium' | 'large'
  }>(),
  { size: 'small' },
)

const emit = defineEmits<{ (event: 'update:modelValue', value: boolean): void }>()

const options = [
  { label: 'true', value: true },
  { label: 'false', value: false },
]

const normalizedValue = computed(() => props.modelValue === true || props.modelValue === 'true')

const updateValue = (value: unknown) => {
  emit('update:modelValue', value === true || value === 'true')
}
</script>

<template>
  <a-select
    v-bind="$attrs"
    :model-value="normalizedValue"
    :options="options"
    :size="size"
    @update:model-value="updateValue"
  />
</template>
