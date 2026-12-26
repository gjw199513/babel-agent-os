<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useVueFlow } from '@vue-flow/core'
import { cloneDeep } from 'lodash'
import { getReferencedVariables } from '@/utils/helper'
import { type ValidatedError } from '@arco-design/web-vue'
import ObjectSchemaEditor from '@/components/ObjectSchemaEditor.vue'
import CompactVariableRow from '@/components/CompactVariableRow.vue'
import VariableBatchEditor from '@/components/VariableBatchEditor.vue'
import WorkflowHoverHint from '@/components/WorkflowHoverHint.vue'

// 1.定义自定义组件所需数据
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
const variableTypes = [
  { label: '引用', value: 'ref' },
  { label: 'STRING', value: 'string' },
  { label: 'TEXT', value: 'text' },
  { label: 'INT', value: 'int' },
  { label: 'FLOAT', value: 'float' },
  { label: 'BOOLEAN', value: 'boolean' },
  { label: 'DATE', value: 'date' },
  { label: 'DATETIME', value: 'datetime' },
  { label: 'JSON', value: 'json' },
  { label: 'OBJECT', value: 'object' },
  { label: 'MAP', value: 'map' },
  { label: 'LIST[STRING]', value: 'list[string]' },
  { label: 'LIST[INT]', value: 'list[int]' },
  { label: 'LIST[FLOAT]', value: 'list[float]' },
  { label: 'LIST[BOOLEAN]', value: 'list[boolean]' },
  { label: 'LIST[OBJECT]', value: 'list[object]' },
  { label: 'FILE', value: 'file' },
  { label: 'LIST[FILE]', value: 'list[file]' },
]
const literalVariableTypes = variableTypes.filter((option) => option.value !== 'ref')

// 2.定义输出变量引用选项
const outputRefOptions = computed(() => {
  return getReferencedVariables(cloneDeep(nodes.value), cloneDeep(edges.value), props.node.id)
})

// 4.定义移除表单字段函数
const removeFormField = (idx: number) => {
  form.value?.outputs?.splice(idx, 1)
}

const schemaTypeOf = (output: Record<string, any>) =>
  output.type === 'ref' ? output.original_type : output.type
const isSchemaObjectType = (type?: string) => type === 'object' || type === 'list[object]'

// 5.定义表单提交函数
const onSubmit = async ({ errors }: { errors: Record<string, ValidatedError> | undefined }) => {
  // 5.1 检查表单是否出现错误，如果出现错误则直接结束
  if (errors) return

  // 5.2 深度拷贝表单数据内容
  const cloneOutputs = cloneDeep(form.value.outputs)

  emits('updateNode', {
    id: props.node.id,
    title: form.value.title,
    description: form.value.description,
    outputs: cloneOutputs.map((output: any) => {
      const baseOutput = cloneDeep(output)
      delete baseOutput.content
      delete baseOutput.ref
      delete baseOutput.original_type
      return {
        ...baseOutput,
        name: output.name,
        description: output.description || '',
        required: output.required ?? true,
        type: output.type === 'ref' ? output.original_type || 'string' : output.type,
        value: {
          type: output.type === 'ref' ? 'ref' : 'literal',
          content:
            output.type === 'ref'
              ? {
                  ref_node_id: output.ref.split('/', 2)[0] || '',
                  ref_var_name: output.ref.split('/', 2)[1] || '',
                }
              : output.content,
        },
        meta: output.meta || {},
        properties: output.properties || {},
      }
    }),
  })
}

const autoSave = () => onSubmit({ errors: undefined })
defineExpose({ autoSave })

// 6.监听数据，将数据映射到表单模型上
watch(
  () => props.node,
  (newNode) => {
    const cloneOutputs = cloneDeep(newNode.data.outputs)
    form.value = {
      id: newNode.id,
      type: newNode.type,
      title: newNode.data.title,
      description: newNode.data.description,
      outputs: cloneOutputs.map((output: any) => {
        // 6.1 计算引用的变量值信息
        const ref =
          output.value.type === 'ref'
            ? `${output.value.content.ref_node_id}/${output.value.content.ref_var_name}`
            : ''
        // 6.2 判断引用的变量值信息是否存在
        let refExists = false
        if (output.value.type === 'ref') {
          for (const outputRefOption of outputRefOptions.value) {
            for (const option of outputRefOption.options) {
              if (option.value === ref) {
                refExists = true
                break
              }
            }
          }
        }
        return {
          ...output,
          name: output.name, // 变量名
          original_type: output.type,
          type: output.value.type === 'literal' ? output.type : 'ref', // 数据类型(涵盖ref/string/int/float/boolean
          content: output.value.type === 'literal' ? output.value.content : null, // 变量值内容
          ref: output.value.type === 'ref' && refExists ? ref : '', // 变量引用信息，存储引用节点id+引用变量名
        }
      }),
    }
  },
  { immediate: true },
)
</script>

<template>
  <div
    v-if="props.visible"
    id="llm-node-info"
    class="absolute top-0 right-0 bottom-0 w-[400px] border-l z-50 bg-white overflow-scroll scrollbar-w-none p-3"
  >
    <!-- 顶部标题信息 -->
    <div class="flex items-center justify-between gap-3 mb-2">
      <!-- 左侧标题 -->
      <div class="flex items-center gap-1 flex-1">
        <a-avatar :size="30" shape="square" class="bg-red-700 rounded-lg flex-shrink-0">
          <icon-filter />
        </a-avatar>
        <a-input
          v-model:model-value="form.title"
          placeholder="请输入标题"
          class="!bg-white text-gray-700 font-semibold px-2"
        />
      </div>
      <!-- 右侧关闭按钮 -->
      <a-button
        type="text"
        size="mini"
        class="!text-gray700 flex-shrink-0"
        @click="() => emits('update:visible', false)"
      >
        <template #icon>
          <icon-close />
        </template>
      </a-button>
    </div>
    <!-- 描述信息 -->
    <a-textarea
      :auto-size="{ minRows: 3, maxRows: 5 }"
      v-model="form.description"
      class="rounded-lg text-gray-700 !text-xs"
      placeholder="输入描述..."
    />
    <!-- 分隔符 -->
    <a-divider class="my-2" />
    <!-- 表单信息 -->
    <a-form size="mini" :model="form" layout="vertical" @submit="onSubmit">
      <!-- 输出参数 -->
      <div class="flex flex-col gap-2">
        <!-- 标题&操作按钮 -->
        <div class="flex items-center justify-between">
          <!-- 左侧标题 -->
          <div class="flex items-center gap-2 text-gray-700 font-semibold">
            <div class="">输出参数</div>
            <WorkflowHoverHint content="组件运行完成后的最终输出。">
              <icon-question-circle />
            </WorkflowHoverHint>
          </div>
          <VariableBatchEditor
            v-model:fields="form.outputs"
            :type-options="literalVariableTypes"
            :reference-options="outputRefOptions"
            mode-field="type"
            type-field="type"
            literal-field="content"
            ref-field="ref"
            :field-template="{
              name: '',
              type: 'string',
              content: null,
              ref: '',
              properties: {},
            }"
            add-label="添加输入"
            batch-label="批量编辑"
          >
            <template #field-extra="{ field }">
              <div v-if="isSchemaObjectType(schemaTypeOf(field))" class="pl-7">
                <ObjectSchemaEditor v-model="field.properties" />
              </div>
            </template>
          </VariableBatchEditor>
        </div>
        <div v-for="(output, idx) in form?.outputs" :key="idx" class="border-b border-gray-100">
          <CompactVariableRow
            v-model="form.outputs[idx]"
            :type-options="literalVariableTypes"
            :reference-options="outputRefOptions"
            mode-field="type"
            type-field="type"
            literal-field="content"
            ref-field="ref"
            @remove="removeFormField(idx)"
          >
            <template #modal-extra="{ model }">
              <div v-if="isSchemaObjectType(schemaTypeOf(model))" class="pl-7">
                <ObjectSchemaEditor v-model="model.properties" />
              </div>
            </template>
          </CompactVariableRow>
        </div>
        <!-- 空数据状态 -->
        <a-empty v-if="form?.outputs.length <= 0" class="my-4">该节点暂无输入数据</a-empty>
      </div>
      <a-divider class="my-4" />
      <!-- 保存按钮 -->
      <a-button
        :loading="props.loading"
        type="primary"
        size="small"
        html-type="submit"
        long
        class="rounded-lg"
      >
        保存
      </a-button>
    </a-form>
  </div>
</template>

<style>
#llm-node-info {
  .arco-select-option-content {
    font-size: 12px !important;
  }
}
</style>
