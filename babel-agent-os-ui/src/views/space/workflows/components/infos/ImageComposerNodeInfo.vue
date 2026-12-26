<script setup lang="ts">
import { cloneDeep } from 'lodash'
import { computed, defineAsyncComponent, ref, watch } from 'vue'
import { useVueFlow } from '@vue-flow/core'
import { type ValidatedError } from '@arco-design/web-vue'
import { getReferencedVariables } from '@/utils/helper'

const ImageComposerEditor = defineAsyncComponent(() => import('../ImageComposerEditor.vue'))

const props = defineProps({
  visible: { type: Boolean, required: true, default: false },
  node: {
    type: Object as any,
    required: true,
    default: () => {
      return {}
    },
  },
  loading: { type: Boolean, required: true, default: false },
})
const emits = defineEmits(['update:visible', 'updateNode'])
const { nodes, edges } = useVueFlow()
const form = ref<Record<string, any>>({})
const composerVisible = ref(false)

const inputRefOptions = computed(() => {
  return getReferencedVariables(cloneDeep(nodes.value), cloneDeep(edges.value), props.node.id)
})

const boundElements = computed(() => {
  return (form.value.project?.elements ?? []).filter(
    (element: Record<string, any>) => element.bindingRef,
  )
})

const buildInputsFromProject = (project: Record<string, any>) => {
  return (project.elements ?? [])
    .filter((element: Record<string, any>) => element.bindingRef)
    .map((element: Record<string, any>) => {
      const [refNodeId = '', refVarName = ''] = String(element.bindingRef || '').split('/')
      return {
        name: element.name,
        description: '',
        required: true,
        type: element.role === 'image' ? 'file' : 'string',
        value: {
          type: 'ref',
          content: {
            ref_node_id: refNodeId,
            ref_var_name: refVarName,
          },
        },
        meta: {
          composer_element_id: element.id,
          composer_role: element.role,
        },
      }
    })
}

const emitUpdate = () => {
  const project = cloneDeep(form.value.project ?? {})
  emits('updateNode', {
    id: props.node.id,
    title: form.value.title,
    description: form.value.description,
    project,
    inputs: buildInputsFromProject(project),
    outputs: [{ name: 'data', type: 'file', value: { type: 'generated', content: '' } }],
  })
}

const onSubmit = async ({ errors }: { errors: Record<string, ValidatedError> | undefined }) => {
  if (errors) return
  emitUpdate()
}

const handleSaveProject = (project: Record<string, any>) => {
  form.value.project = cloneDeep(project)
  emitUpdate()
  composerVisible.value = false
}

const autoSave = () => onSubmit({ errors: undefined })
defineExpose({ autoSave })

watch(
  () => props.node,
  (newNode) => {
    form.value = {
      id: newNode.id,
      type: newNode.type,
      title: newNode.data.title,
      description: newNode.data.description,
      project: cloneDeep(newNode.data.project ?? {}),
      inputs: cloneDeep(newNode.data.inputs ?? []),
    }
  },
  { immediate: true },
)
</script>

<template>
  <div
    v-if="props.visible"
    id="image-composer-node-info"
    class="absolute top-0 right-0 bottom-0 w-[400px] border-l z-50 bg-white overflow-scroll scrollbar-w-none p-3"
  >
    <div class="flex items-center justify-between gap-3 mb-2">
      <div class="flex items-center gap-1 flex-1">
        <a-avatar :size="30" shape="square" class="bg-fuchsia-500 rounded-lg flex-shrink-0">
          <icon-image />
        </a-avatar>
        <a-input
          v-model:model-value="form.title"
          placeholder="请输入标题"
          class="!bg-white text-gray-700 font-semibold px-2"
        />
      </div>
      <a-button
        type="text"
        size="mini"
        class="!text-gray-700 flex-shrink-0"
        @click="() => emits('update:visible', false)"
      >
        <template #icon>
          <icon-close />
        </template>
      </a-button>
    </div>

    <a-textarea
      v-model="form.description"
      :auto-size="{ minRows: 3, maxRows: 5 }"
      class="rounded-lg text-gray-700 !text-xs"
      placeholder="输入描述..."
    />
    <a-divider class="my-3" />

    <a-form size="mini" :model="form" layout="vertical" @submit="onSubmit">
      <div class="flex flex-col gap-3">
        <div class="flex items-center justify-between">
          <div class="text-gray-700 font-semibold">画板工程</div>
          <a-tag color="magenta">特殊节点</a-tag>
        </div>
        <div class="rounded-lg border border-gray-200 bg-gray-50 p-3">
          <div class="flex items-start gap-3">
            <div
              class="w-12 h-16 rounded border border-gray-200 flex-shrink-0"
              :style="{ background: form.project?.background || '#050505' }"
            />
            <div class="min-w-0">
              <div class="text-xs text-gray-500 mb-1">当前工程</div>
              <div class="text-sm text-gray-700 font-semibold line-clamp-1">
                {{ form.project?.title || '未保存工程' }}
              </div>
              <div class="text-xs text-gray-500 mt-1">
                {{ form.project?.width || 720 }} x {{ form.project?.height || 1280 }}
              </div>
              <div class="text-xs text-gray-500 mt-1">
                已绑定 {{ boundElements.length }} 个上游参数
              </div>
            </div>
          </div>
        </div>
        <a-button type="primary" long @click="composerVisible = true">
          <template #icon>
            <icon-image />
          </template>
          打开画板
        </a-button>
      </div>

      <a-divider class="my-4" />
      <div class="flex flex-col gap-2">
        <div class="text-gray-700 font-semibold">元素参数</div>
        <div
          v-if="boundElements.length === 0"
          class="rounded-lg border border-gray-200 p-3 text-xs text-gray-500"
        >
          打开画板后，为文本或图片元素绑定上游变量。
        </div>
        <div
          v-for="element in boundElements"
          :key="element.id"
          class="rounded-lg border border-gray-200 p-3 text-xs text-gray-500"
        >
          <span class="text-gray-700 font-semibold">{{ element.name }}</span>
          <span class="ml-2 bg-gray-100 px-1 py-0.5 rounded">{{
            element.role === 'image' ? 'file' : 'string'
          }}</span>
          <div class="mt-1 truncate">引用 {{ element.bindingRef }}</div>
        </div>
      </div>

      <a-divider class="my-4" />
      <div class="flex flex-col gap-2">
        <div class="text-gray-700 font-semibold">输出参数</div>
        <div class="rounded-lg border border-gray-200 p-3 text-xs text-gray-500">
          <span class="text-gray-700 font-semibold">data</span>
          <span class="ml-2 bg-gray-100 px-1 py-0.5 rounded">image</span>
        </div>
      </div>

      <div class="mt-4">
        <a-button :loading="props.loading" type="primary" html-type="submit" long
          >保存配置</a-button
        >
      </div>
    </a-form>

    <a-modal
      v-model:visible="composerVisible"
      :width="'calc(100vw - 48px)'"
      :footer="false"
      title="图片排版画板"
      unmount-on-close
      modal-class="image-composer-workflow-modal"
    >
      <div class="h-[calc(100vh-150px)] min-h-[620px]">
        <image-composer-editor
          :initial-project="form.project"
          :variable-options="inputRefOptions"
          embedded
          @save="handleSaveProject"
        />
      </div>
    </a-modal>
  </div>
</template>
