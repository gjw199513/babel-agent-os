<script setup lang="ts">
import WorkflowHoverHint from '@/components/WorkflowHoverHint.vue'
import { computed, ref, watch } from 'vue'
import { useVueFlow } from '@vue-flow/core'
import { cloneDeep } from 'lodash'
import { getReferencedVariables } from '@/utils/helper'
import { type ValidatedError } from '@arco-design/web-vue'
import CompactVariableRow from '@/components/CompactVariableRow.vue'
import VariableBatchEditor from '@/components/VariableBatchEditor.vue'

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
  { label: 'INT', value: 'int' },
  { label: 'FLOAT', value: 'float' },
  { label: 'BOOLEAN', value: 'boolean' },
  { label: 'DATE', value: 'date' },
  { label: 'DATETIME', value: 'datetime' },
  { label: 'LIST[STRING]', value: 'list[string]' },
  { label: 'LIST[INT]', value: 'list[int]' },
  { label: 'LIST[FLOAT]', value: 'list[float]' },
  { label: 'LIST[BOOLEAN]', value: 'list[boolean]' },
]
const literalVariableTypes = variableTypes.filter((option) => option.value !== 'ref')

// 2.定义输入变量引用选项
const inputRefOptions = computed(() => {
  return getReferencedVariables(cloneDeep(nodes.value), cloneDeep(edges.value), props.node.id)
})

// 3.定义移除表单字段函数
const removeFormInputField = (meta_type: string, idx: number) => {
  if (meta_type === 'params') {
    form.value?.paramsInputs.splice(idx, 1)
  } else if (meta_type === 'headers') {
    form.value?.headersInputs.splice(idx, 1)
  } else if (meta_type === 'body') {
    form.value?.bodyInputs.splice(idx, 1)
  }
}

// 4.定义表单提交函数
const onSubmit = async ({ errors }: { errors: Record<string, ValidatedError> | undefined }) => {
  // 4.1 检查表单是否出现错误，如果出现错误则直接结束
  if (errors) return

  // 4.2 深度拷贝表单数据内容
  const cloneInputs = [
    ...cloneDeep(form.value.headersInputs),
    ...cloneDeep(form.value.paramsInputs),
    ...cloneDeep(form.value.bodyInputs),
  ]

  // 4.3 数据校验通过，通过事件触发数据更新
  emits('updateNode', {
    id: props.node.id,
    title: form.value.title,
    description: form.value.description,
    method: form.value.method,
    url: form.value.url,
    inputs: cloneInputs.map((input) => {
      return {
        name: input.name,
        description: '',
        required: true,
        type: input.type === 'ref' ? 'string' : input.type,
        value: {
          type: input.type === 'ref' ? 'ref' : 'literal',
          content:
            input.type === 'ref'
              ? {
                  ref_node_id: input.ref.split('/')[0] || '',
                  ref_var_name: input.ref.split('/')[1] || '',
                }
              : input.content,
        },
        meta: {
          type: input.meta_type,
        },
      }
    }),
    outputs: cloneDeep(form.value.outputs),
  })
}

const autoSave = () => onSubmit({ errors: undefined })
defineExpose({ autoSave })

// 5.监听数据，将数据映射到表单模型上
watch(
  () => props.node,
  (newNode) => {
    const cloneInputs = cloneDeep(newNode.data.inputs).map((input: any) => {
      // 5.1 计算引用的变量值信息
      const ref =
        input.value.type === 'ref'
          ? `${input.value.content.ref_node_id}/${input.value.content.ref_var_name}`
          : ''
      // 5.2 判断引用的变量值信息是否存在
      let refExists = false
      if (input.value.type === 'ref') {
        for (const inputRefOption of inputRefOptions.value) {
          for (const option of inputRefOption.options) {
            if (option.value === ref) {
              refExists = true
              break
            }
          }
        }
      }
      return {
        name: input.name, // 变量名
        type: input.value.type === 'literal' ? input.type : 'ref', // 数据类型(涵盖ref/string/int/float/boolean
        content: input.value.type === 'literal' ? input.value.content : null, // 变量值内容
        ref: input.value.type === 'ref' && refExists ? ref : '', // 变量引用信息，存储引用节点id+引用变量名
        meta_type: input.meta.type,
      }
    })

    form.value = {
      id: newNode.id,
      type: newNode.type,
      title: newNode.data.title,
      description: newNode.data.description,
      method: newNode.data.method,
      url: newNode.data.url,
      paramsInputs: cloneInputs.filter((input: any) => input.meta_type === 'params'),
      headersInputs: cloneInputs.filter((input: any) => input.meta_type === 'headers'),
      bodyInputs: cloneInputs.filter((input: any) => input.meta_type === 'body'),
      outputs: [
        { name: 'status_code', type: 'int', value: { type: 'generated', content: 0 } },
        { name: 'text', type: 'string', value: { type: 'generated', content: '' } },
      ],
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
        <a-avatar :size="30" shape="square" class="bg-rose-500 rounded-lg flex-shrink-0">
          <icon-link />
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
      <!-- 请求基础信息 -->
      <div class="flex flex-col gap-2">
        <!-- 标题&操作按钮 -->
        <div class="flex items-center justify-between">
          <!-- 标题 -->
          <div class="flex items-center gap-2 text-gray-700 font-semibold">
            <div class="">基本信息</div>
            <WorkflowHoverHint content="配置请求的基础方法与基础URL地址">
              <icon-question-circle />
            </WorkflowHoverHint>
          </div>
        </div>
        <!-- 字段信息 -->
        <div class="flex items-center gap-2">
          <div class="w-[25%] flex-shrink-0">
            <a-select
              v-model="form.method"
              size="mini"
              default-value="get"
              :options="[
                { label: 'GET', value: 'get' },
                { label: 'POST', value: 'post' },
                { label: 'PUT', value: 'put' },
                { label: 'PATCH', value: 'patch' },
                { label: 'DELETE', value: 'delete' },
                { label: 'HEAD', value: 'head' },
                { label: 'OPTIONS', value: 'options' },
              ]"
              placeholder="请选择请求方法"
              class="px-2"
            />
          </div>
          <div class="w-[75%] flex-shrink-0">
            <a-input v-model="form.url" size="mini" placeholder="请填写请求URL" />
          </div>
        </div>
      </div>
      <a-divider class="my-4" />
      <!-- HEADERS参数 -->
      <div class="flex flex-col gap-2">
        <!-- 标题&操作按钮 -->
        <div class="flex items-center justify-between">
          <!-- 左侧标题 -->
          <div class="flex items-center gap-2 text-gray-700 font-semibold">
            <div class="">HEADERS参数</div>
            <WorkflowHoverHint content="附加到URL中headers的参数信息">
              <icon-question-circle />
            </WorkflowHoverHint>
          </div>
          <!-- 右侧新增字段按钮 -->
          <VariableBatchEditor
            v-model:fields="form.headersInputs"
            :type-options="literalVariableTypes"
            :reference-options="inputRefOptions"
            mode-field="type"
            type-field="type"
            literal-field="content"
            ref-field="ref"
            :field-template="{ name: '', type: 'string', content: null, ref: '', meta_type: 'headers' }"
          />
        </div>
        <div
          v-for="(input, idx) in form?.headersInputs"
          :key="idx"
          class="border-b border-gray-100"
        >
          <CompactVariableRow
            v-model="form.headersInputs[idx]"
            :type-options="literalVariableTypes"
            :reference-options="inputRefOptions"
            mode-field="type"
            type-field="type"
            literal-field="content"
            ref-field="ref"
            @remove="removeFormInputField('headers', idx)"
          />
        </div>
        <!-- 空数据状态 -->
        <a-empty v-if="form?.headersInputs.length <= 0" class="my-4">该节点暂无HEADERS参数</a-empty>
      </div>
      <a-divider class="my-4" />
      <!-- PARAMS参数 -->
      <div class="flex flex-col gap-2">
        <!-- 标题&操作按钮 -->
        <div class="flex items-center justify-between">
          <!-- 左侧标题 -->
          <div class="flex items-center gap-2 text-gray-700 font-semibold">
            <div class="">PARAMS参数</div>
            <WorkflowHoverHint content="附加到URL中query中的参数信息">
              <icon-question-circle />
            </WorkflowHoverHint>
          </div>
          <!-- 右侧新增字段按钮 -->
          <VariableBatchEditor
            v-model:fields="form.paramsInputs"
            :type-options="literalVariableTypes"
            :reference-options="inputRefOptions"
            mode-field="type"
            type-field="type"
            literal-field="content"
            ref-field="ref"
            :field-template="{ name: '', type: 'string', content: null, ref: '', meta_type: 'params' }"
          />
        </div>
        <div v-for="(input, idx) in form?.paramsInputs" :key="idx" class="border-b border-gray-100">
          <CompactVariableRow
            v-model="form.paramsInputs[idx]"
            :type-options="literalVariableTypes"
            :reference-options="inputRefOptions"
            mode-field="type"
            type-field="type"
            literal-field="content"
            ref-field="ref"
            @remove="removeFormInputField('params', idx)"
          />
        </div>
        <!-- 空数据状态 -->
        <a-empty v-if="form?.paramsInputs.length <= 0" class="my-4">该节点暂无PARAMS参数</a-empty>
      </div>
      <a-divider class="my-4" />
      <!-- BODY参数 -->
      <div class="flex flex-col gap-2">
        <!-- 标题&操作按钮 -->
        <div class="flex items-center justify-between">
          <!-- 左侧标题 -->
          <div class="flex items-center gap-2 text-gray-700 font-semibold">
            <div class="">BODY参数</div>
            <WorkflowHoverHint content="附加到URL中body的参数信息">
              <icon-question-circle />
            </WorkflowHoverHint>
          </div>
          <!-- 右侧新增字段按钮 -->
          <VariableBatchEditor
            v-model:fields="form.bodyInputs"
            :type-options="literalVariableTypes"
            :reference-options="inputRefOptions"
            mode-field="type"
            type-field="type"
            literal-field="content"
            ref-field="ref"
            :field-template="{ name: '', type: 'string', content: null, ref: '', meta_type: 'body' }"
          />
        </div>
        <div v-for="(input, idx) in form?.bodyInputs" :key="idx" class="border-b border-gray-100">
          <CompactVariableRow
            v-model="form.bodyInputs[idx]"
            :type-options="literalVariableTypes"
            :reference-options="inputRefOptions"
            mode-field="type"
            type-field="type"
            literal-field="content"
            ref-field="ref"
            @remove="removeFormInputField('body', idx)"
          />
        </div>
        <!-- 空数据状态 -->
        <a-empty v-if="form?.bodyInputs.length <= 0" class="my-4">该节点暂无BODY参数</a-empty>
      </div>
      <a-divider class="my-4" />
      <!-- 输出参数 -->
      <div class="flex flex-col gap-2">
        <!-- 输出标题 -->
        <div class="font-semibold text-gray-700">输出数据</div>
        <!-- 字段标题 -->
        <div class="text-gray-500 text-xs">参数名</div>
        <!-- 输出参数列表 -->
        <div v-for="(output, idx) in form?.outputs" :key="idx" class="flex flex-col gap-2">
          <div class="flex items-center gap-2">
            <div class="text-gray-700">{{ output.name }}</div>
            <div class="text-gray-500 bg-gray-200 px-1 py-0.5 rounded">{{ output.type }}</div>
          </div>
        </div>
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

<style scoped></style>
