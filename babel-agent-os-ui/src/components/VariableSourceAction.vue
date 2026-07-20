<template>
  <div class="variable-source-action" role="group" aria-label="值来源">
    <button
      type="button"
      class="variable-source-action__option"
      :class="{ 'is-active': mode === 'ref' }"
      :aria-pressed="mode === 'ref'"
      @click="$emit('change', 'ref')"
    >
      <icon-link :size="13" />
      <span>{{ referenceLabel }}</span>
    </button>
    <button
      type="button"
      class="variable-source-action__option"
      :class="{ 'is-active': mode === 'literal' }"
      :aria-pressed="mode === 'literal'"
      @click="$emit('change', 'literal')"
    >
      <icon-edit :size="13" />
      <span>{{ literalLabel }}</span>
    </button>
  </div>
</template>

<script setup lang="ts">
withDefaults(
  defineProps<{
    mode: 'literal' | 'ref'
    literalLabel?: string
    referenceLabel?: string
  }>(),
  {
    literalLabel: '引入常量',
    referenceLabel: '引用变量',
  },
)

defineEmits<{ (event: 'change', mode: 'literal' | 'ref'): void }>()
</script>

<style scoped>
.variable-source-action {
  box-sizing: border-box;
  display: inline-flex;
  align-items: center;
  gap: 2px;
  flex: 0 0 104px;
  width: 104px;
  height: 26px;
  min-height: 26px;
  max-height: 26px;
  align-self: flex-start;
  justify-self: start;
  padding: 2px;
  border: 1px solid var(--color-border-2);
  border-radius: 7px;
  background: var(--color-fill-2);
  white-space: nowrap;
}

.variable-source-action__option {
  box-sizing: border-box;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: 1 1 0;
  min-width: 0;
  gap: 3px;
  min-height: 22px;
  padding: 0;
  border: 0;
  border-radius: 5px;
  background: transparent;
  color: var(--color-text-3);
  cursor: pointer;
  font-size: 11px;
  line-height: 1;
  transition:
    color 0.16s ease,
    background 0.16s ease,
    box-shadow 0.16s ease;
}

.variable-source-action__option:hover {
  color: rgb(var(--primary-6));
}

.variable-source-action__option.is-active {
  color: rgb(var(--primary-6));
  background: var(--color-bg-2);
  box-shadow: 0 1px 3px rgba(31, 35, 41, 0.12);
}
</style>
