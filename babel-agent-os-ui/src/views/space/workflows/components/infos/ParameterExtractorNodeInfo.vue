<script setup lang="ts">
import WorkflowHoverHint from '@/components/WorkflowHoverHint.vue'
import { computed, ref, watch } from 'vue'
import { useVueFlow } from '@vue-flow/core'
import { cloneDeep } from 'lodash'
import { Message, type ValidatedError } from '@arco-design/web-vue'
import { IconClose, IconFilter, IconQuestionCircle } from '@arco-design/web-vue/es/icon'
import { getReferencedVariables } from '@/utils/helper'
import CompactVariableRow from '@/components/CompactVariableRow.vue'
import VariableBatchEditor from '@/components/VariableBatchEditor.vue'
import VariableReferenceTextarea from '@/components/VariableReferenceTextarea.vue'
import ModelConfig from './components/ModelConfig.vue'
import { createWorkflowInputReferenceOptions } from '@/utils/workflow-reference-options'

const props = defineProps({
  visible: { type: Boolean, required: true },
  node: { type: Object as any, required: true },
  loading: { type: Boolean, required: true },
})
const emits = defineEmits(['update:visible', 'updateNode'])
const { nodes, edges } = useVueFlow()
const form = ref<Record<string, any>>({})

const localVisible = computed({
  get: () => props.visible,
  set: (value) => emits('update:visible', value),
})
const parameterTypes = [
  { label: 'STRING', value: 'string' },
  { label: 'NUMBER', value: 'number' },
  { label: 'BOOLEAN', value: 'bool' },
  { label: 'SELECT', value: 'select' },
  { label: 'ARRAY[STRING]', value: 'array[string]' },
  { label: 'ARRAY[NUMBER]', value: 'array[number]' },
  { label: 'ARRAY[OBJECT]', value: 'array[object]' },
]
const inputRefOptions = computed(() => {
  if (!props.node?.id) return []
  return getReferencedVariables(cloneDeep(nodes.value), cloneDeep(edges.value), props.node.id)
})
const instructionReferenceOptions = computed(() =>
  createWorkflowInputReferenceOptions(form.value.inputs || []),
)

const removeParameter = (index: number) => form.value.parameters.splice(index, 1)
const toggleParameterDetails = (parameter: Record<string, any>) => {
  parameter._expanded = !parameter._expanded
}

const onSubmit = ({ errors }: { errors: Record<string, ValidatedError> | undefined }) => {
  if (errors) return
  const input = form.value.inputs?.[0]
  const outputs = (form.value.parameters || []).map((parameter: any) => ({
    name: parameter.name,
    type:
      parameter.type === 'number'
        ? 'float'
        : parameter.type === 'bool'
          ? 'boolean'
          : parameter.type,
    required: false,
    value: { type: 'generated', content: null },
  }))
  emits('updateNode', {
    id: props.node.id,
    title: form.value.title,
    description: form.value.description,
    instruction: form.value.instruction,
    parameters: cloneDeep(form.value.parameters).map((parameter: Record<string, any>) => {
      const normalizedParameter = { ...parameter }
      delete normalizedParameter._expanded
      return normalizedParameter
    }),
    language_model_config: cloneDeep(form.value.language_model_config),
    inputs: [
      {
        name: 'query',
        type: 'string',
        required: true,
        value: {
          type: input?.valueType === 'ref' ? 'ref' : 'literal',
          content:
            input?.valueType === 'ref'
              ? { ref_node_id: input.ref.split('/')[0], ref_var_name: input.ref.split('/')[1] }
              : input?.content || '',
        },
      },
    ],
    outputs,
  })
  Message.success('参数提取器配置已保存')
}

const autoSave = () => onSubmit({ errors: undefined })
defineExpose({ autoSave })

watch(
  () => props.node,
  (node) => {
    const input = node?.data?.inputs?.[0]
    form.value = {
      title: node?.data?.title || '参数提取器',
      description: node?.data?.description || '从自然语言中提取结构化字段',
      instruction: node?.data?.instruction || '',
      language_model_config: cloneDeep(
        node?.data?.language_model_config || node?.data?.model_config || {},
      ),
      inputs: [
        {
          name: 'query',
          type: 'string',
          valueType: input?.value?.type || 'literal',
          ref:
            input?.value?.type === 'ref'
              ? `${input.value.content.ref_node_id}/${input.value.content.ref_var_name}`
              : '',
          content: input?.value?.type === 'literal' ? input.value.content : '',
        },
      ],
      parameters: cloneDeep(node?.data?.parameters || []).map((parameter: Record<string, any>) => ({
        ...parameter,
        _expanded: false,
      })),
    }
  },
  { immediate: true },
)
</script>

<template>
  <div
    v-if="localVisible"
    class="absolute inset-0 z-50 min-w-0 overflow-y-auto overflow-x-hidden border-l bg-white p-3"
  >
    <div class="mb-2 flex items-center justify-between gap-3">
      <div class="flex min-w-0 flex-1 items-center gap-1">
        <a-avatar :size="30" shape="square" class="flex-shrink-0 rounded-lg bg-violet-700"
          ><icon-filter
        /></a-avatar>
        <a-input
          v-model="form.title"
          class="!bg-white px-2 font-semibold text-gray-700"
          placeholder="请输入标题"
        />
      </div>
      <a-button type="text" size="mini" class="flex-shrink-0" @click="localVisible = false"
        ><template #icon><icon-close /></template
      ></a-button>
    </div>
    <a-textarea
      v-model="form.description"
      :auto-size="{ minRows: 2, maxRows: 4 }"
      placeholder="输入描述..."
    />
    <a-form size="mini" :model="form" layout="vertical" class="mt-3" @submit="onSubmit">
      <a-divider class="my-2" />
      <div class="mb-3 flex items-center justify-between font-semibold text-gray-700">
        <span>模型配置</span>
        <model-config
          :model_config="form.language_model_config"
          @update:model_config="(value) => (form.language_model_config = value)"
        />
      </div>
      <div class="mb-4">
        <div class="mb-2 flex items-center gap-1 font-semibold text-gray-700">
          输入文本
          <WorkflowHoverHint content="引用上游文本、文档提取结果或模板结果"
            ><icon-question-circle class="text-gray-400"
          /></WorkflowHoverHint>
        </div>
        <CompactVariableRow
          v-model="form.inputs[0]"
          variant="binding"
          :type-options="[{ label: 'STRING', value: 'string' }]"
          :reference-options="inputRefOptions"
          :show-type="false"
          :show-delete="false"
          name-field="name"
          mode-field="valueType"
          type-field="type"
          literal-field="content"
          ref-field="ref"
        />
      </div>
      <a-form-item field="instruction" label="提取说明">
        <VariableReferenceTextarea
          v-model="form.instruction"
          :reference-options="instructionReferenceOptions"
          :min-rows="4"
          placeholder="例如：提取订单城市、优先级和联系人"
        />
      </a-form-item>
      <div class="mb-2 flex items-center justify-between font-semibold text-gray-700">
        <span>提取字段</span>
        <VariableBatchEditor
          v-model:fields="form.parameters"
          variant="declaration"
          :type-options="parameterTypes"
          :field-template="{ name: '', type: 'string', description: '', required: false, options: [] }"
          add-label="添加输入"
          batch-label="批量编辑"
        >
          <template #field-extra="{ field }">
            <a-input-tag
              v-if="field.type === 'select'"
              v-model="field.options"
              size="mini"
              placeholder="输入选项后回车"
            />
          </template>
        </VariableBatchEditor>
      </div>
      <div v-for="(parameter, index) in form.parameters" :key="index" class="mb-3">
        <CompactVariableRow
          v-model="form.parameters[index]"
          variant="declaration"
          :type-options="parameterTypes"
          :show-value="false"
          :show-required="true"
          :show-detail-toggle="true"
          :detail-expanded="Boolean(parameter._expanded)"
          name-field="name"
          type-field="type"
          required-field="required"
          name-placeholder="字段名"
          @toggle-detail="toggleParameterDetails(parameter)"
          @remove="removeParameter(index)"
        >
          <template #modal-extra="{ model }">
            <div class="parameter-extractor-detail flex flex-col gap-1 mt-1">
              <a-input-tag
                v-if="model.type === 'select'"
                v-model="model.options"
                size="mini"
                placeholder="输入选项后回车"
              />
            </div>
          </template>
        </CompactVariableRow>
      </div>
      <a-empty v-if="!form.parameters?.length" description="请至少添加一个提取字段" />
      <a-button :loading="loading" type="primary" html-type="submit" long class="mt-3 rounded-lg"
        >保存</a-button
      >
    </a-form>
  </div>
</template>
