<template>
  <div ref="root" class="variable-type-picker">
    <button
      type="button"
      class="variable-type-picker__trigger"
      :disabled="disabled"
      :aria-expanded="open"
      @click.stop="toggle"
    >
      <span class="variable-type-picker__label">{{ selectedLabel }}</span>
      <span class="variable-type-picker__chevron" aria-hidden="true">⌄</span>
    </button>

    <Teleport to="body">
      <div
        v-if="open"
        ref="menu"
        class="variable-type-picker__menu"
        :class="{
          'is-upward': menuPlacement === 'up',
          'has-secondary': listOpen && listOptions.length,
        }"
        :style="menuStyle"
        @click.stop
      >
        <div class="variable-type-picker__primary">
          <button
            v-for="option in directOptions"
            :key="String(option.value)"
            type="button"
            class="variable-type-picker__option"
            :class="{ 'is-selected': String(option.value) === currentValue }"
            @click="select(String(option.value))"
          >
            <span>{{ getVariableTypeLabel(option.value, option.label) }}</span>
          </button>
          <button
            v-if="listOptions.length"
            type="button"
            class="variable-type-picker__option variable-type-picker__option--parent"
            :class="{ 'is-selected': isListValue, 'is-open': listOpen }"
            @click="listOpen = true"
          >
            <span>List</span>
            <span aria-hidden="true">›</span>
          </button>
        </div>
        <div v-if="listOpen && listOptions.length" class="variable-type-picker__secondary">
          <div class="variable-type-picker__secondary-title">List Generic</div>
          <button
            v-for="option in listOptions"
            :key="String(option.value)"
            type="button"
            class="variable-type-picker__option"
            :class="{ 'is-selected': String(option.value) === currentValue }"
            @click="select(String(option.value))"
          >
            <span>{{ listChildLabel(option) }}</span>
          </button>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { getVariableTypeLabel } from '@/utils/helper'

const props = withDefaults(
  defineProps<{
    modelValue?: string | number | boolean
    options?: Array<Record<string, any>>
    disabled?: boolean
  }>(),
  { modelValue: '', options: () => [], disabled: false },
)
const emit = defineEmits<{ (event: 'update:modelValue', value: string): void }>()
const root = ref<HTMLElement | null>(null)
const menu = ref<HTMLElement | null>(null)
const open = ref(false)
const listOpen = ref(false)
const menuPlacement = ref<'down' | 'up'>('down')
const menuPosition = ref({ top: 0, left: 0 })
const currentValue = computed(() => String(props.modelValue || ''))
const directOptions = computed(() => props.options.filter((option) => !isList(option.value)))
const listOptions = computed(() => props.options.filter((option) => isList(option.value)))
const isListValue = computed(() => currentValue.value.startsWith('list['))

const isList = (value: any) => String(value || '').toLowerCase().startsWith('list[')
const listChildLabel = (option: Record<string, any>) => {
  const value = String(option.value || '')
  const inner = value.slice(5, -1)
  return getVariableTypeLabel(inner, option.label)
}
const selectedLabel = computed(() => {
  const selected = props.options.find((option) => String(option.value) === currentValue.value)
  if (selected) {
    if (isList(selected.value)) return `List · ${listChildLabel(selected)}`
    return getVariableTypeLabel(selected.value, selected.label)
  }
  if (isListValue.value) return getVariableTypeLabel(currentValue.value)
  return getVariableTypeLabel(currentValue.value, 'Select type') || 'Select type'
})

const menuStyle = computed(() => ({
  top: `${menuPosition.value.top}px`,
  left: `${menuPosition.value.left}px`,
}))

const updateMenuPosition = () => {
  if (!open.value || !root.value || !menu.value) return
  const trigger = root.value.querySelector('.variable-type-picker__trigger') as HTMLElement | null
  if (!trigger) return

  const triggerRect = trigger.getBoundingClientRect()
  const menuRect = menu.value.getBoundingClientRect()
  const gap = 5
  const edge = 12
  const below = triggerRect.bottom + gap
  const above = triggerRect.top - menuRect.height - gap
  const canOpenDown = below + menuRect.height <= window.innerHeight - edge
  const canOpenUp = above >= edge
  menuPlacement.value = !canOpenDown && canOpenUp ? 'up' : 'down'
  const top = menuPlacement.value === 'up'
    ? above
    : Math.min(below, Math.max(edge, window.innerHeight - menuRect.height - edge))
  const left = Math.min(
    Math.max(edge, triggerRect.left),
    Math.max(edge, window.innerWidth - menuRect.width - edge),
  )
  menuPosition.value = { top, left }
}

const scheduleMenuPosition = () => { void nextTick(updateMenuPosition) }

const toggle = () => {
  open.value = !open.value
  if (open.value) {
    listOpen.value = isListValue.value
    scheduleMenuPosition()
  }
}
const select = (value: string) => {
  emit('update:modelValue', value)
  open.value = false
  listOpen.value = false
}
watch(listOpen, scheduleMenuPosition)
const onDocumentClick = (event: MouseEvent) => {
  if (root.value && !root.value.contains(event.target as Node)) {
    open.value = false
    listOpen.value = false
  }
}
onMounted(() => {
  document.addEventListener('click', onDocumentClick)
  window.addEventListener('resize', updateMenuPosition)
  window.addEventListener('scroll', updateMenuPosition, true)
})
onBeforeUnmount(() => {
  document.removeEventListener('click', onDocumentClick)
  window.removeEventListener('resize', updateMenuPosition)
  window.removeEventListener('scroll', updateMenuPosition, true)
})
</script>

<style scoped>
.variable-type-picker { position: relative; width: 100%; min-width: 0; }
.variable-type-picker__trigger {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  min-height: 30px;
  padding: 0 9px;
  border: 1px solid var(--color-border-2);
  border-radius: 6px;
  background: var(--color-bg-2);
  color: var(--color-text-1);
  cursor: pointer;
  font-size: 12px;
  text-align: left;
}
.variable-type-picker__trigger:hover,
.variable-type-picker__trigger:focus-visible { border-color: rgb(var(--primary-6)); outline: none; }
.variable-type-picker__trigger:disabled { cursor: not-allowed; opacity: .6; }
.variable-type-picker__label { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.variable-type-picker__chevron { margin-left: 8px; color: var(--color-text-3); font-size: 16px; line-height: 1; transform: translateY(-2px); }
.variable-type-picker__menu {
  box-sizing: border-box;
  position: fixed;
  z-index: 2000;
  display: flex;
  width: min(160px, calc(100vw - 24px));
  max-width: calc(100vw - 24px);
  max-height: min(420px, calc(100vh - 24px));
  overflow: hidden;
  border: 1px solid var(--color-border-2);
  border-radius: 8px;
  background: var(--color-bg-2);
  box-shadow: 0 10px 28px rgba(31, 35, 41, .16);
}
.variable-type-picker__menu.has-secondary { width: min(310px, calc(100vw - 24px)); }
.variable-type-picker__primary { box-sizing: border-box; flex: 1 1 auto; min-width: 0; padding: 5px; }
.variable-type-picker__secondary { box-sizing: border-box; flex: 0 0 145px; min-width: 145px; padding: 8px 5px 5px; border-left: 1px solid var(--color-border-2); background: var(--color-fill-1); }
.variable-type-picker__secondary-title { padding: 3px 9px 6px; color: var(--color-text-3); font-size: 11px; }
.variable-type-picker__option { display: flex; align-items: center; justify-content: space-between; width: 100%; min-height: 30px; padding: 0 9px; border: 0; border-radius: 5px; background: transparent; color: var(--color-text-1); cursor: pointer; font-size: 12px; text-align: left; }
.variable-type-picker__option:hover, .variable-type-picker__option.is-open { background: var(--color-fill-2); }
.variable-type-picker__option.is-selected { color: rgb(var(--primary-6)); background: rgba(var(--primary-6), .1); font-weight: 600; }
.variable-type-picker__option--parent { margin-top: 2px; }
</style>
