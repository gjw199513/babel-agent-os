<template>
  <CompactObjectSchemaEditor
    :model-value="modelValue"
    @update:model-value="emit('update:modelValue', $event)"
  />
</template>

<script setup lang="ts">
import CompactObjectSchemaEditor from './CompactObjectSchemaEditor.vue'

defineProps<{ modelValue: Record<string, any> }>()
const emit = defineEmits<{
  (event: 'update:modelValue', value: Record<string, any>): void
}>()
</script>
