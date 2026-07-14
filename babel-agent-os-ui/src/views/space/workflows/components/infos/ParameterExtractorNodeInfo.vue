<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useVueFlow } from '@vue-flow/core'
import { cloneDeep } from 'lodash'
import { Message, type ValidatedError } from '@arco-design/web-vue'
import { IconClose, IconFilter, IconMinusCircle, IconPlus, IconQuestionCircle } from '@arco-design/web-vue/es/icon'
import { getReferencedVariables } from '@/utils/helper'
import ModelConfig from './components/ModelConfig.vue'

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

const addParameter = () => {
  form.value.parameters.push({ name: '', type: 'string', description: '', required: false, options: [] })
}
const removeParameter = (index: number) => form.value.parameters.splice(index, 1)

const onSubmit = ({ errors }: { errors: Record<string, ValidatedError> | undefined }) => {
  if (errors) return
  const input = form.value.inputs?.[0]
  const outputs = (form.value.parameters || []).map((parameter: any) => ({
    name: parameter.name,
    type: parameter.type === 'number' ? 'float' : parameter.type === 'bool' ? 'boolean' : parameter.type,
    required: false,
    value: { type: 'generated', content: null },
  }))
  emits('updateNode', {
    id: props.node.id,
    title: form.value.title,
    description: form.value.description,
    instruction: form.value.instruction,
    parameters: cloneDeep(form.value.parameters),
    language_model_config: cloneDeep(form.value.language_model_config),
    inputs: [{
      name: 'query', type: 'string', required: true,
      value: {
        type: input?.ref ? 'ref' : 'literal',
        content: input?.ref
          ? { ref_node_id: input.ref.split('/')[0], ref_var_name: input.ref.split('/')[1] }
          : input?.content || '',
      },
    }],
    outputs,
  })
  Message.success('参数提取器配置已保存')
}

watch(() => props.node, (node) => {
  const input = node?.data?.inputs?.[0]
  form.value = {
    title: node?.data?.title || '参数提取器',
    description: node?.data?.description || '从自然语言中提取结构化字段',
    instruction: node?.data?.instruction || '',
    language_model_config: cloneDeep(node?.data?.language_model_config || node?.data?.model_config || {}),
    inputs: [{
      ref: input?.value?.type === 'ref'
        ? `${input.value.content.ref_node_id}/${input.value.content.ref_var_name}` : '',
      content: input?.value?.type === 'literal' ? input.value.content : '',
    }],
    parameters: cloneDeep(node?.data?.parameters || []),
  }
}, { immediate: true })
</script>

<template>
  <div v-if="localVisible" class="absolute bottom-0 right-0 top-0 z-50 w-[420px] overflow-scroll border-l bg-white p-3">
    <div class="mb-2 flex items-center justify-between gap-3">
      <div class="flex min-w-0 flex-1 items-center gap-1">
        <a-avatar :size="30" shape="square" class="flex-shrink-0 rounded-lg bg-violet-700"><icon-filter /></a-avatar>
        <a-input v-model="form.title" class="!bg-white px-2 font-semibold text-gray-700" placeholder="请输入标题" />
      </div>
      <a-button type="text" size="mini" class="flex-shrink-0" @click="localVisible = false"><template #icon><icon-close /></template></a-button>
    </div>
    <a-textarea v-model="form.description" :auto-size="{ minRows: 2, maxRows: 4 }" placeholder="输入描述..." />
    <a-form size="mini" :model="form" layout="vertical" class="mt-3" @submit="onSubmit">
      <a-divider class="my-2" />
      <div class="mb-3 flex items-center justify-between font-semibold text-gray-700">
        <span>模型配置</span>
        <model-config :model_config="form.language_model_config" @update:model_config="(value) => form.language_model_config = value" />
      </div>
      <div class="mb-4">
        <div class="mb-2 flex items-center gap-1 font-semibold text-gray-700">输入文本 <a-tooltip content="引用上游文本、文档提取结果或模板结果"><icon-question-circle class="text-gray-400" /></a-tooltip></div>
        <a-select v-model="form.inputs[0].ref" :options="inputRefOptions" placeholder="选择上游变量" allow-search />
      </div>
      <a-form-item field="instruction" label="提取说明">
        <a-textarea v-model="form.instruction" :auto-size="{ minRows: 3, maxRows: 5 }" placeholder="例如：提取订单城市、优先级和联系人" />
      </a-form-item>
      <div class="mb-2 flex items-center justify-between font-semibold text-gray-700">
        <span>提取字段</span>
        <a-button type="text" size="mini" @click="addParameter"><template #icon><icon-plus /></template></a-button>
      </div>
      <div v-for="(parameter, index) in form.parameters" :key="index" class="mb-3 rounded-lg border p-2">
        <div class="mb-2 flex items-center gap-1">
          <a-input v-model="parameter.name" class="flex-1" placeholder="字段名" />
          <a-select v-model="parameter.type" :options="parameterTypes" class="w-[140px]" />
          <icon-minus-circle class="cursor-pointer text-gray-500 hover:text-red-500" @click="removeParameter(index)" />
        </div>
        <a-input v-model="parameter.description" class="mb-2" placeholder="字段描述" />
        <a-input-tag v-if="parameter.type === 'select'" v-model="parameter.options" placeholder="输入选项后回车" />
        <a-checkbox v-model="parameter.required" class="mt-2">必填</a-checkbox>
      </div>
      <a-empty v-if="!form.parameters?.length" description="请至少添加一个提取字段" />
      <a-button :loading="loading" type="primary" html-type="submit" long class="mt-3 rounded-lg">保存</a-button>
    </a-form>
  </div>
</template>
