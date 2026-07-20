<script setup lang="ts">
import WorkbenchAssetVisual from './WorkbenchAssetVisual.vue'

type WorkbenchAssetCardOpenMode = 'manual' | 'new-tab' | 'current' | 'drawer'

const props = withDefaults(defineProps<{
  name: string
  description?: string
  meta?: string
  image?: string | null
  status?: string
  statusColor?: string
  visualSize?: number
  openMode?: WorkbenchAssetCardOpenMode
}>(), {
  description: '',
  meta: '',
  image: '',
  status: '',
  statusColor: 'blue',
  visualSize: 44,
  openMode: 'manual',
})

const emit = defineEmits<{
  click: [event: MouseEvent]
  open: [mode: WorkbenchAssetCardOpenMode, event: MouseEvent]
}>()

const handleOpen = (event: MouseEvent) => {
  if (props.openMode === 'manual') {
    emit('click', event)
    return
  }
  emit('open', props.openMode, event)
}
</script>

<template>
  <a-card hoverable class="workbench-list-card workbench-asset-card cursor-pointer" @click="handleOpen">
    <div class="workbench-list-card__body">
      <div class="workbench-list-card__top">
        <div class="workbench-list-card__identity">
          <WorkbenchAssetVisual :name="name" :image="image" :size="visualSize" />
          <div class="workbench-list-card__identity-copy">
            <div class="workbench-list-card__name" :title="name">{{ name }}</div>
            <div v-if="meta" class="workbench-list-card__meta" :title="meta">{{ meta }}</div>
          </div>
        </div>
        <slot name="actions" />
        <a-tag v-if="status" :color="statusColor" size="small">{{ status }}</a-tag>
        <slot name="status" />
      </div>

      <div class="workbench-list-card__description" :title="description">
        <slot name="description">{{ description || '暂无描述' }}</slot>
      </div>

      <div class="workbench-list-card__footer">
        <slot name="footer" />
        <div v-if="$slots['footer-action']" class="workbench-list-card__footer-action-slot">
          <slot name="footer-action" />
        </div>
      </div>
    </div>
  </a-card>
</template>
