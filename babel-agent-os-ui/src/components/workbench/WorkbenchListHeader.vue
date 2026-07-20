<script setup lang="ts">
import type { Component } from 'vue'

withDefaults(defineProps<{
  title: string
  description?: string
  eyebrow?: string
  icon?: Component | string
}>(), {
  description: '',
  eyebrow: '',
  icon: undefined,
})
</script>

<template>
  <header class="workbench-list-header">
    <div class="workbench-list-header__main">
      <div v-if="$slots.leading" class="workbench-list-header__leading">
        <slot name="leading" />
      </div>
      <div class="workbench-list-heading">
        <div class="workbench-list-heading__identity">
          <a-avatar v-if="icon" :size="40" class="workbench-list-heading__icon">
            <component :is="icon" :size="20" />
          </a-avatar>
          <div class="workbench-list-heading__copy">
            <div v-if="eyebrow" class="workbench-list-heading__eyebrow">{{ eyebrow }}</div>
            <h1 class="workbench-list-heading__title">{{ title }}</h1>
            <p v-if="description" class="workbench-list-heading__description">{{ description }}</p>
          </div>
        </div>
      </div>
    </div>
    <div class="workbench-list-header__actions">
      <slot name="actions" />
    </div>
  </header>
</template>
