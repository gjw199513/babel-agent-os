<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useVueFlow } from '@vue-flow/core'
import { cloneDeep } from 'lodash'
import { Message, type ValidatedError } from '@arco-design/web-vue'
import { getReferencedVariables } from '@/utils/helper'

const props = defineProps({
  visible: { type: Boolean, required: true, default: false },
  node: { type: Object as any, required: true, default: () => ({}) },
  loading: { type: Boolean, required: true, default: false },
})
const emits = defineEmits(['update:visible', 'updateNode'])
const { nodes, edges } = useVueFlow()
const form = ref<Record<string, any>>({ assignments: [] })
const inputRefOptions = computed(() => getReferencedVariables(cloneDeep(nodes.value), cloneDeep(edges.value), props.node.id))
const typeOptions = [
  { label: '字符串', value: 'string' },
  { label: '整数', value: 'int' },
  { label: '浮点数', value: 'float' },
  { label: '布尔值', value: 'boolean' },
  { label: 'JSON', value: 'json' },
]

const addAssignment = () => {
  form.value.assignments.push({ name: `variable_${form.value.assignments.length + 1}`, type: 'string', valueType: 'literal', literal: '', ref: '' })
}
const removeAssignment = (index: number) => form.value.assignments.splice(index, 1)
const onSubmit = async ({ errors }: { errors: Record<string, ValidatedError> | undefined }) => {
  if (errors) return
  const assignments = form.value.assignments.map((assignment: any) => ({
    name: assignment.name,
    description: '',
    required: false,
    type: assignment.type,
    value: assignment.valueType === 'ref'
      ? { type: 'ref', content: { ref_node_id: assignment.ref.split('/', 2)[0] || '', ref_var_name: assignment.ref.split('/', 2)[1] || '' } }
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
  emits('updateNode', { id: props.node.id, title: form.value.title, description: form.value.description, assignments, inputs: assignments, outputs })
  Message.success('变量赋值节点配置已保存')
}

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
        literal: assignment.value?.type === 'ref' ? '' : assignment.value?.content ?? '',
        ref: assignment.value?.type === 'ref'
          ? `${assignment.value.content?.ref_node_id || ''}/${assignment.value.content?.ref_var_name || ''}`
          : '',
      })),
    }
  },
  { immediate: true, deep: true },
)
</script>

<template>
  <a-drawer :visible="visible" width="520px" unmount-on-close @cancel="emits('update:visible', false)">
    <template #title>变量赋值</template>
    <a-form :model="form" layout="vertical" @submit="onSubmit">
      <a-form-item field="title" label="节点名称" :rules="[{ required: true, message: '请输入节点名称' }]">
        <a-input v-model="form.title" />
      </a-form-item>
      <a-form-item field="description" label="描述">
        <a-textarea v-model="form.description" />
      </a-form-item>
      <div class="flex items-center justify-between mb-2">
        <div class="font-semibold text-gray-700">赋值列表</div>
        <a-button size="small" type="outline" @click="addAssignment">新增变量</a-button>
      </div>
      <div v-for="(assignment, index) in form.assignments" :key="index" class="border rounded-lg p-3 mb-3">
        <div class="flex gap-2 mb-2">
          <a-input v-model="assignment.name" placeholder="变量名" />
          <a-select v-model="assignment.type" :options="typeOptions" class="w-32" />
          <a-button status="danger" type="text" @click="removeAssignment(index)">删除</a-button>
        </div>
        <a-radio-group v-model="assignment.valueType" class="mb-2">
          <a-radio value="literal">字面值</a-radio>
          <a-radio value="ref">引用变量</a-radio>
        </a-radio-group>
        <a-input v-if="assignment.valueType === 'literal'" v-model="assignment.literal" placeholder="要写入的值" />
        <a-select v-else v-model="assignment.ref" :options="inputRefOptions" placeholder="选择上游变量" />
      </div>
      <a-empty v-if="!form.assignments.length" description="暂无赋值变量" />
      <div class="flex justify-end gap-2 mt-5">
        <a-button @click="emits('update:visible', false)">取消</a-button>
        <a-button html-type="submit" type="primary" :loading="loading">保存</a-button>
      </div>
    </a-form>
  </a-drawer>
</template>
