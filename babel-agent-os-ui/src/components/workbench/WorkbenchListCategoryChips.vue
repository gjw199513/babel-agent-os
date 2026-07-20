<script setup lang="ts">
withDefaults(defineProps<{
  items: Array<{ id: string; name: string }>
  modelValue?: string
  allLabel?: string
}>(), {
  modelValue: 'all',
  allLabel: '全部',
})

const emit = defineEmits<{ 'update:modelValue': [value: string] }>()
</script>

<template>
  <div class="category-bar">
    <button
      type="button"
      :class="['category-chip', { active: modelValue === 'all' }]"
      @click="emit('update:modelValue', 'all')"
    >
      {{ allLabel }}
    </button>
    <button
      v-for="item in items"
      :key="item.id"
      type="button"
      :class="['category-chip', { active: modelValue === item.id }]"
      @click="emit('update:modelValue', item.id)"
    >
      {{ item.name }}
    </button>
  </div>
</template>
