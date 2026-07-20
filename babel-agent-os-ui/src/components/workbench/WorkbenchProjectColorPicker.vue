<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { WORKBENCH_PROJECT_COLOR_PRESETS } from './project-color-presets'

const props = withDefaults(defineProps<{
  modelValue: string
  presets?: readonly string[]
}>(), {
  presets: () => WORKBENCH_PROJECT_COLOR_PRESETS,
})

const emit = defineEmits<{ 'update:modelValue': [value: string] }>()
const customColor = ref(props.modelValue || props.presets[0])

watch(() => props.modelValue, (value) => {
  if (value) customColor.value = value
})

const isCustomColor = computed(() => !props.presets.includes(props.modelValue))

const selectPreset = (color: string) => emit('update:modelValue', color)
const selectCustomColor = (color: string) => {
  customColor.value = color
  emit('update:modelValue', color)
}
</script>

<template>
  <div class="workbench-project-color-picker" role="radiogroup" aria-label="项目颜色">
    <button
      v-for="color in presets"
      :key="color"
      type="button"
      class="workbench-project-color-picker__swatch"
      :class="{ selected: modelValue === color }"
      :style="{ backgroundColor: color }"
      :aria-label="`选择颜色 ${color}`"
      :aria-checked="modelValue === color"
      role="radio"
      @click="selectPreset(color)"
    />

    <a-color-picker
      v-model="customColor"
      format="hex"
      :disabled-alpha="true"
      :show-text="false"
      :trigger-props="{ popupTranslate: [0, 0] }"
      @change="selectCustomColor"
    >
      <button
        type="button"
        class="workbench-project-color-picker__custom"
        :class="{ selected: isCustomColor }"
        :style="isCustomColor ? { background: modelValue } : undefined"
        :aria-label="isCustomColor ? `当前自定义颜色 ${modelValue}` : '自定义项目颜色'"
        :title="isCustomColor ? `当前颜色 ${modelValue}` : '自定义项目颜色'"
        :aria-checked="isCustomColor"
        role="radio"
      >
        <icon-plus v-if="!isCustomColor" :size="14" />
      </button>
    </a-color-picker>
  </div>
</template>

<style scoped>
.workbench-project-color-picker {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}

.workbench-project-color-picker__swatch,
.workbench-project-color-picker__custom {
  position: relative;
  display: inline-flex;
  width: 28px;
  height: 28px;
  flex: 0 0 auto;
  align-items: center;
  justify-content: center;
  border: 0;
  border-radius: 50%;
  color: var(--app-primary);
  cursor: pointer;
  outline: none;
  transition: transform 160ms ease, box-shadow 160ms ease;
}

.workbench-project-color-picker__swatch::after,
.workbench-project-color-picker__custom::after {
  position: absolute;
  inset: -3px;
  border: 3px solid transparent;
  border-radius: inherit;
  content: '';
  pointer-events: none;
  transition: border-color 160ms ease;
}

.workbench-project-color-picker__swatch:hover,
.workbench-project-color-picker__custom:hover {
  transform: translateY(-1px) scale(1.03);
}

.workbench-project-color-picker__swatch.selected::after,
.workbench-project-color-picker__custom.selected::after,
.workbench-project-color-picker__swatch:focus-visible::after,
.workbench-project-color-picker__custom:focus-visible::after {
  border-color: var(--app-text);
}

.workbench-project-color-picker__swatch.selected,
.workbench-project-color-picker__custom.selected {
  box-shadow: 0 0 0 3px var(--app-surface), 0 0 0 5px var(--app-text);
}

.workbench-project-color-picker__custom {
  border: 1px dashed var(--app-border-strong);
  background:
    linear-gradient(135deg, var(--app-surface) 0 48%, var(--app-primary-soft) 48% 52%, var(--app-surface) 52% 100%);
  color: var(--app-primary);
}

.workbench-project-color-picker__custom.selected {
  border: 0;
}
</style>
