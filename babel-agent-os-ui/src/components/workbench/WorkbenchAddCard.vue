<script setup lang="ts">
withDefaults(defineProps<{
  title?: string
  description?: string
}>(), {
  title: '添加内容',
  description: '为当前分类添加内容',
})

const emit = defineEmits<{ click: [] }>()
</script>

<template>
  <button type="button" class="workbench-add-card workbench-list-card" @click="emit('click')">
    <span class="workbench-add-card__icon"><icon-plus :size="22" /></span>
    <strong>{{ title }}</strong>
    <span>{{ description }}</span>
  </button>
</template>
