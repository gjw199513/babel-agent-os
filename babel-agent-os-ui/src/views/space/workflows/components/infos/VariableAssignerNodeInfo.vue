<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useVueFlow } from '@vue-flow/core'
import { cloneDeep } from 'lodash'
import { Message, type ValidatedError } from '@arco-design/web-vue'
import { getReferencedVariables } from '@/utils/helper'
import CompactVariableRow from '@/components/CompactVariableRow.vue'
import VariableBatchEditor from '@/components/VariableBatchEditor.vue'
import ObjectSchemaEditor from '@/components/ObjectSchemaEditor.vue'
import WorkflowHoverHint from '@/components/WorkflowHoverHint.vue'

const props = defineProps({
  visible: { type: Boolean, required: true, default: false },
  node: { type: Object as any, required: true, default: () => ({}) },
  loading: { type: Boolean, required: true, default: false },
})
const emits = defineEmits(['update:visible', 'updateNode'])
const { nodes, edges } = useVueFlow()
const form = ref<Record<string, any>>({ assignments: [] })
const inputRefOptions = computed(() =>
  getReferencedVariables(cloneDeep(nodes.value), cloneDeep(edges.value), props.node.id),
)
const typeOptions = [
  { label: 'String', value: 'string' },
  { label: 'Int', value: 'int' },
  { label: 'Float', value: 'float' },
  { label: 'Boolean', value: 'boolean' },
  { label: 'JSON', value: 'json' },
  { label: 'Object', value: 'object' },
  { label: 'List Object', value: 'list[object]' },
]

const removeAssignment = (index: number) => form.value.assignments.splice(index, 1)
const onSubmit = async ({ errors }: { errors: Record<string, ValidatedError> | undefined }) => {
  if (errors) return
  const assignments = form.value.assignments.map((assignment: any) => ({
    name: assignment.name,
    description: '',
    required: false,
    type: assignment.type,
    properties: assignment.properties || {},
    value:
      assignment.valueType === 'ref'
        ? {
            type: 'ref',
            content: {
              ref_node_id: assignment.ref.split('/', 2)[0] || '',
              ref_var_name: assignment.ref.split('/', 2)[1] || '',
            },
          }
        : { type: 'literal', content: assignment.literal },
    meta: {},
  }))
  const outputs = assignments.map((assignment: any) => ({
    name: assignment.name,
    description: assignment.description,
    required: false,
    type: assignment.type,
    value: { type: 'generated', content: null },
    meta: {},
  }))
  emits('updateNode', {
    id: props.node.id,
    title: form.value.title,
    description: form.value.description,
    assignments,
    inputs: assignments,
    outputs,
  })
  Message.success('变量赋值节点配置已保存')
}

const autoSave = () => onSubmit({ errors: undefined })
defineExpose({ autoSave })

watch(
  () => props.node,
  (newNode) => {
    form.value = {
      title: newNode.data?.title || '',
      description: newNode.data?.description || '',
      assignments: (cloneDeep(newNode.data?.assignments || []) as any[]).map((assignment) => ({
        name: assignment.name,
        type: assignment.type || 'string',
        valueType: assignment.value?.type || 'literal',
        literal: assignment.value?.type === 'ref' ? '' : (assignment.value?.content ?? ''),
        ref:
          assignment.value?.type === 'ref'
            ? `${assignment.value.content?.ref_node_id || ''}/${assignment.value.content?.ref_var_name || ''}`
            : '',
        properties: cloneDeep(assignment.properties || {}),
      })),
    }
  },
  { immediate: true, deep: true },
)
</script>

<template>
  <div
    v-if="props.visible"
    id="variable-assigner-node-info"
    class="absolute top-0 right-0 bottom-0 w-[400px] border-l z-50 bg-white overflow-y-auto overflow-x-hidden scrollbar-w-none p-3"
  >
    <div class="flex items-center justify-between gap-3 mb-2">
      <div class="flex items-center gap-1 flex-1 min-w-0">
        <a-avatar :size="30" shape="square" class="bg-amber-500 rounded-lg flex-shrink-0">
          <icon-edit />
        </a-avatar>
        <a-input
          v-model="form.title"
          placeholder="请输入标题"
          class="!bg-white text-gray-700 font-semibold px-2"
        />
      </div>
      <a-button
        type="text"
        size="mini"
        html-type="button"
        class="!text-gray-700 flex-shrink-0"
        aria-label="关闭节点设置"
        @click="emits('update:visible', false)"
      >
        <template #icon><icon-close /></template>
      </a-button>
    </div>
    <a-textarea
      v-model="form.description"
      :auto-size="{ minRows: 3, maxRows: 5 }"
      class="rounded-lg text-gray-700 !text-xs"
      placeholder="输入描述..."
    />
    <a-divider class="my-2" />
    <a-form :model="form" size="mini" layout="vertical" @submit="onSubmit">
      <div class="flex items-center justify-between mb-2">
        <div class="flex items-center gap-2 text-gray-700 font-semibold">
          <span>变量赋值</span>
          <WorkflowHoverHint content="将字面值或上游变量写入新的工作流变量">
            <icon-question-circle />
          </WorkflowHoverHint>
        </div>
        <VariableBatchEditor
          v-model:fields="form.assignments"
          :type-options="typeOptions"
          :reference-options="inputRefOptions"
          mode-field="valueType"
          literal-field="literal"
          ref-field="ref"
          :field-template="{ name: '', type: 'string', valueType: 'literal', literal: '', ref: '', properties: {} }"
          add-label="添加输入"
          batch-label="批量编辑"
        >
          <template #field-extra="{ field }">
            <ObjectSchemaEditor
              v-if="['object', 'list[object]'].includes(String(field.type).toLowerCase())"
              v-model="field.properties"
            />
          </template>
        </VariableBatchEditor>
      </div>
      <div
        v-for="(assignment, index) in form.assignments"
        :key="index"
        class="border-b border-gray-100"
      >
        <CompactVariableRow
          v-model="form.assignments[index]"
          :type-options="typeOptions"
          :reference-options="inputRefOptions"
          mode-field="valueType"
          literal-field="literal"
          ref-field="ref"
          @remove="removeAssignment(index)"
        >
          <template #modal-extra="{ model }">
            <ObjectSchemaEditor
              v-if="['object', 'list[object]'].includes(String(model.type).toLowerCase())"
              v-model="model.properties"
            />
          </template>
        </CompactVariableRow>
      </div>
      <a-empty v-if="!form.assignments.length" description="暂无赋值变量" />
      <a-button html-type="submit" type="primary" long class="rounded-lg mt-5" :loading="loading">
        保存
      </a-button>
    </a-form>
  </div>
</template>
