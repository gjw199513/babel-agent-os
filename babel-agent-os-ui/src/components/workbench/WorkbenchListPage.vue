<script setup lang="ts">
import WorkbenchListHeader from './WorkbenchListHeader.vue'

withDefaults(defineProps<{
  title: string
  description?: string
  eyebrow?: string
  icon?: string
  showHeader?: boolean
  flush?: boolean
  compact?: boolean
}>(), {
  description: '',
  eyebrow: '',
  icon: undefined,
  showHeader: true,
  flush: false,
  compact: false,
})
</script>

<template>
  <section :class="['workbench-list-page', { 'workbench-list-page--compact': compact, 'workbench-list-page--flush': flush }]">
    <WorkbenchListHeader v-if="showHeader" :title="title" :description="description" :eyebrow="eyebrow" :icon="icon">
      <template #actions>
        <slot name="actions" />
      </template>
    </WorkbenchListHeader>

    <div v-if="$slots.toolbar" class="workbench-list-toolbar">
      <div class="workbench-list-toolbar__filters">
        <slot name="toolbar" />
      </div>
      <div class="workbench-list-toolbar__actions">
        <slot name="toolbar-actions" />
      </div>
    </div>

    <slot />
  </section>
</template>
