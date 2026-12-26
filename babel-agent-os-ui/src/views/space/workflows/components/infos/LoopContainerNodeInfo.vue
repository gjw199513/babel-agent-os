<script setup lang="ts">
import { useVueFlow } from '@vue-flow/core'
import { cloneDeep } from 'lodash'
import { computed, ref, watch } from 'vue'
import { Message } from '@arco-design/web-vue'
import CompactVariableRow from '@/components/CompactVariableRow.vue'
import { getReferencedVariables } from '@/utils/helper'

const props = defineProps({
  visible: { type: Boolean, required: true },
  node: { type: Object as any, required: true },
  loading: { type: Boolean, required: true },
})
const emits = defineEmits(['update:visible', 'updateNode'])
const form = ref<Record<string, any>>({})
const { nodes, edges } = useVueFlow()
const isIteration = computed(() => props.node?.type === 'iteration_container')
const bodyLabel = computed(() => (isIteration.value ? '迭代体' : '循环体'))

const arrayTypeOptions = [
  { label: 'LIST[OBJECT]', value: 'list[object]' },
  { label: 'LIST[STRING]', value: 'list[string]' },
  { label: 'LIST[INT]', value: 'list[int]' },
  { label: 'LIST[FLOAT]', value: 'list[float]' },
  { label: 'LIST[BOOLEAN]', value: 'list[boolean]' },
]

const arrayReferenceOptions = computed(() =>
  getReferencedVariables(cloneDeep(nodes.value), cloneDeep(edges.value), props.node.id)
    .map((group: any) => ({
      ...group,
      options: (group.options || []).filter((option: any) =>
        String(option.type || '').toLowerCase().startsWith('list['),
      ),
    }))
    .filter((group: any) => group.options.length),
)

const normalizeIterationInput = (input: any) => {
  const value = input?.value || {}
  if (value.type === 'ref') {
    return {
      name: 'items',
      type: 'ref',
      original_type: String(input?.type || 'list[object]'),
      content: '',
      ref: `${value.content?.ref_node_id || ''}/${value.content?.ref_var_name || ''}`,
    }
  }
  const type = String(input?.type || 'list[object]').toLowerCase()
  return {
    name: 'items',
    type: type.startsWith('list[') ? type : 'list[object]',
    content: Array.isArray(value.content) ? cloneDeep(value.content) : [],
    ref: '',
  }
}

const serializeIterationInput = (input: any) => {
  const isReference = input?.type === 'ref'
  const reference = String(input?.ref || '')
  if (isReference && !reference.includes('/')) {
    Message.warning('请先选择一个上游列表作为迭代数组')
    return null
  }
  const referenceOption = isReference
    ? arrayReferenceOptions.value
        .flatMap((group: any) => group.options || [])
        .find((option: any) => option.value === reference)
    : undefined
  const sourceType = String(referenceOption?.type || input?.type || 'list[object]').toLowerCase()
  const type = sourceType.startsWith('list[') ? sourceType : 'list[object]'
  const [refNodeId, refVarName] = reference.split('/')
  return {
    name: 'items',
    type,
    required: true,
    value: isReference
      ? {
          type: 'ref',
          content: { ref_node_id: refNodeId || '', ref_var_name: refVarName || '' },
        }
      : { type: 'literal', content: Array.isArray(input?.content) ? cloneDeep(input.content) : [] },
    meta: {},
  }
}

const submit = () => {
  const iterationInput = isIteration.value
    ? serializeIterationInput(form.value.inputs?.[0])
    : undefined
  if (isIteration.value && !iterationInput) return

  emits('updateNode', {
    id: props.node.id,
    node_type: isIteration.value ? 'iteration_container' : 'loop_container',
    title: form.value.title,
    description: form.value.description,
    ...(isIteration.value
      ? { parallelism: 1, flatten_output: Boolean(form.value.flatten_output) }
      : {
          repeat_count: Number(form.value.repeat_count),
          selection_mode: form.value.selection_mode,
          score_path: form.value.score_path,
        }),
    body_steps: cloneDeep(form.value.body_steps || []),
    inputs: isIteration.value ? [iterationInput] : cloneDeep(form.value.inputs),
    outputs: cloneDeep(form.value.outputs),
  })
}

const autoSave = () => submit()
defineExpose({ autoSave })

watch(
  () => props.node,
  (node: any) => {
    if (!node?.data) return
    form.value = {
      title: node.data.title,
      description: node.data.description,
      repeat_count: node.data.repeat_count || 1,
      selection_mode: node.data.selection_mode || 'all',
      score_path: node.data.score_path || 'score',
      flatten_output: Boolean(node.data.flatten_output),
      body_steps: cloneDeep(node.data.body_steps || []),
      inputs: isIteration.value
        ? [normalizeIterationInput(node.data.inputs?.[0])]
        : cloneDeep(node.data.inputs || []),
      outputs: cloneDeep(node.data.outputs || []),
    }
  },
  { immediate: true },
)
</script>

<template>
  <div
    v-if="visible"
    class="absolute top-0 right-0 bottom-0 w-[400px] border-l z-50 bg-white overflow-auto p-3"
  >
    <div class="flex items-center gap-2 mb-2">
      <a-avatar :size="30" shape="square" class="bg-cyan-600 rounded-lg"><icon-loop /></a-avatar
      ><a-input v-model="form.title" /><a-button type="text" @click="emits('update:visible', false)"
        ><icon-close
      /></a-button>
    </div>
    <a-textarea
      v-model="form.description"
      :auto-size="{ minRows: 2, maxRows: 4 }"
      :placeholder="`${bodyLabel}说明`"
    />
    <a-alert class="mt-3" type="info" :show-icon="true"
      >概览节点只表达主流程接口；下方
      {{ bodyLabel }} 才是可编辑的本地子画布。子画布不能再嵌套循环或迭代节点。</a-alert
    >
    <a-form :model="form" layout="vertical" size="mini" class="mt-3" @submit="submit">
      <template v-if="isIteration">
        <div class="mb-4 flex flex-col gap-2">
          <div class="flex items-center gap-2 font-semibold text-gray-700">
            <span>迭代数组</span>
            <span class="text-xs font-normal text-gray-400">items</span>
          </div>
          <CompactVariableRow
            v-if="form.inputs?.[0]"
            v-model="form.inputs[0]"
            :type-options="arrayTypeOptions"
            :reference-options="arrayReferenceOptions"
            mode-field="type"
            type-field="type"
            literal-field="content"
            ref-field="ref"
            :editable-name="false"
            :show-delete="false"
          />
          <a-alert type="info" :show-icon="true">
            数组中的每一项会注入迭代体内部节点的 <code>item</code>，同时提供 <code>index</code>；执行完成后聚合为 <code>outputs</code>。
          </a-alert>
        </div>
        <a-form-item label="执行方式"
          ><a-input model-value="按输入列表逐项串行执行（MVP 固定）" disabled
        /></a-form-item>
        <a-form-item label="输出扁平化"><a-switch v-model="form.flatten_output" /></a-form-item>
      </template>
      <template v-else>
        <a-form-item label="循环次数"
          ><a-input-number v-model="form.repeat_count" :min="1" :max="100"
        /></a-form-item>
        <a-form-item label="结果选择"
          ><a-select
            v-model="form.selection_mode"
            :options="[
              { label: '保留全部', value: 'all' },
              { label: '首个结果', value: 'first' },
              { label: '最后结果', value: 'last' },
              { label: '最高评分', value: 'max_score' },
              { label: '最低评分', value: 'min_score' },
            ]"
        /></a-form-item>
        <a-form-item
          v-if="['max_score', 'min_score'].includes(form.selection_mode)"
          label="评分字段路径"
          ><a-input v-model="form.score_path" placeholder="result.score"
        /></a-form-item>
      </template>
      <a-alert class="mb-3" type="info" :show-icon="true">
        循环体会根据内部节点自动调整大小，无需手动设置画布尺寸。
      </a-alert>
      <a-button html-type="submit" type="primary" long>保存{{ bodyLabel }}设置</a-button>
    </a-form>
  </div>
</template>
