<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useVueFlow } from '@vue-flow/core'
import { cloneDeep } from 'lodash'
import { type ValidatedError } from '@arco-design/web-vue'
import { getReferencedVariables } from '@/utils/helper'

// 1.定义自定义组件所需数据
const props = defineProps({
  visible: { type: Boolean, required: true, default: false },
  node: {
    type: Object,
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

// 2.定义节点可引用的变量选项
const inputRefOptions = computed(() => {
  // 过滤出可能的文件类型变量（包括'file'和'list[file]'类型）
  const options = getReferencedVariables(cloneDeep(nodes.value), cloneDeep(edges.value), props.node.id)

  // 构建文件类型的选项组
  const fileOptions = options.map(group => {
    // 创建新的选项组
    const newGroup = { ...group }
    // 过滤选项，增强提示
    newGroup.options = group.options.map(option => {
      const parts = option.value.split('/')
      const nodeId = parts[0]
      const varName = parts[1]

      // 查找原始节点和变量
      const sourceNode = nodes.value.find(n => n.id === nodeId)
      if (sourceNode) {
        const variable = sourceNode.data?.inputs?.find((v: any) => v.name === varName)
        if (variable && (variable.type === 'file' || variable.type === 'list[file]')) {
          // 为文件类型添加标记
          return {
            ...option,
            label: `${option.label} (${variable.type === 'file' ? '单文件' : '多文件'})`,
            isFileType: true,
            fileType: variable.type
          }
        }
      }
      return option
    })
    return newGroup
  })

  return fileOptions
})

// 是否启用多文件模式
const isMultiFileMode = computed(() => {
  if (form.value && form.value.inputs && form.value.inputs.length > 0) {
    const filesInput = form.value.inputs[0]
    if (filesInput.ref) {
      // 查找引用的变量
      for (const group of inputRefOptions.value) {
        for (const option of group.options) {
          if (option.value === filesInput.ref && option.isFileType) {
            // 如果引用的是list[file]类型，则启用多文件模式
            return option.fileType === 'list[file]'
          }
        }
      }
    }
  }
  return form.value?.is_array_file || false
})

// 5.定义表单提交函数
const onSubmit = async ({ errors }: { errors: Record<string, ValidatedError> | undefined }) => {
  // 5.1 检查表单是否出现错误，如果出现错误则直接结束
  if (errors) return

  // 5.2 深度拷贝表单数据内容
  const cloneInputs = cloneDeep(form.value.inputs || [])

  // 5.3 数据校验通过，通过事件触发数据更新
  emits('updateNode', {
    id: props.node.id,
    title: form.value.title || '',
    description: form.value.description || '',
    is_array_file: isMultiFileMode.value,
    inputs: cloneInputs.map((input: any) => {
      return {
        name: input.name,
        description: '',
        required: true,
        type: input.type === 'ref' ? 'string' : input.type || 'string',
        value: {
          type: input.type === 'ref' ? 'ref' : 'literal',
          content:
            input.type === 'ref'
              ? {
                  ref_node_id: (input.ref || '').split('/')[0] || '',
                  ref_var_name: (input.ref || '').split('/')[1] || '',
                }
              : input.content || '',
        },
        meta: {},
      }
    }),
    outputs: cloneDeep(form.value.outputs || []),
  })
}

// 6.监听数据，将数据映射到表单模型上
watch(
  () => props.node,
  (newNode) => {
    const cloneInputs = cloneDeep(newNode.data?.inputs || [])
    // 确保至少有一个输入参数，并且名称为files
    if (cloneInputs.length === 0) {
      cloneInputs.push({
        name: 'files',
        type: 'ref',
        description: '',
        required: true,
        value: {
          type: 'literal',
          content: '',
        },
      })
    } else if (cloneInputs[0].name !== 'files') {
      cloneInputs[0].name = 'files'
    }

    form.value = {
      id: newNode.id,
      type: newNode.type,
      title: newNode.data?.title || '',
      description: newNode.data?.description || '',
      is_array_file: newNode.data?.is_array_file || false,
      inputs: cloneInputs.map((input: any) => {
        // 6.1 计算引用的变量值信息
        const ref =
          input.value?.type === 'ref'
            ? `${input.value.content?.ref_node_id || ''}/${input.value.content?.ref_var_name || ''}`
            : ''

        // 6.2 判断引用的变量值信息是否存在，如果不存在则设置为空
        let refExists = false
        if (input.value?.type === 'ref') {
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
          name: 'files', // 强制变量名为files
          type: 'ref', // 强制类型为引用
          content: input.value?.type === 'literal' ? input.value.content : '', // 变量值内容
          ref: input.value?.type === 'ref' && refExists ? ref : '', // 变量引用信息，存储引用节点id+引用变量名
        }
      }),
      outputs: [
        { name: 'contents', type: 'list[string]', value: { type: 'generated', content: '' } },
      ],
    }
  },
  { immediate: true },
)
</script>

<template>
  <div
    v-if="props.visible"
    id="document-extractor-node-info"
    class="absolute top-0 right-0 bottom-0 w-[400px] border-l z-50 bg-white overflow-scroll scrollbar-w-none p-3"
  >
    <!-- 顶部标题信息 -->
    <div class="flex items-center justify-between gap-3 mb-2">
      <!-- 左侧标题 -->
      <div class="flex items-center gap-1 flex-1">
        <a-avatar :size="30" shape="square" class="bg-orange-500 rounded-lg flex-shrink-0">
          <icon-file />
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
      <!-- 输入参数 -->
      <div class="flex flex-col gap-2">
        <!-- 标题&操作按钮 -->
        <div class="flex items-center justify-between">
          <!-- 左侧标题 -->
          <div class="flex items-center gap-2 text-gray-700 font-semibold">
            <div class="">输入数据</div>
            <a-tooltip content="选择要处理的文件来源，可以引用开始节点上传的文件">
              <icon-question-circle />
            </a-tooltip>
          </div>
        </div>
        <!-- 字段名 -->
        <div class="flex items-center gap-1 text-xs text-gray-500 mb-2">
          <div class="w-[20%]">参数名</div>
          <div class="w-[25%]">类型</div>
          <div class="w-[55%]">值</div>
        </div>
        <!-- 循环遍历字段列表 -->
        <div v-for="(input, idx) in form?.inputs" :key="idx" class="flex items-center gap-1">
          <div class="w-[20%] flex-shrink-0">
            <div class="text-xs text-gray-500">{{ input.name }}</div>
          </div>
          <div class="w-[25%] flex-shrink-0">
            <a-select
              size="mini"
              v-model="input.type"
              class="px-2"
              :options="[{ label: '引用', value: 'ref' }]"
              disabled
            />
          </div>
          <div class="w-[55%] flex-shrink-0 flex items-center gap-1">
            <a-input
              v-if="input.type !== 'ref'"
              size="mini"
              v-model="input.content"
              placeholder="请输入参数值"
            />
            <a-select
              v-else
              placeholder="请选择引用变量"
              size="mini"
              tag-nowrap
              v-model="input.ref"
              :options="inputRefOptions"
              allow-clear
            />
          </div>
        </div>

        <!-- 文件处理模式提示 -->
        <!-- 删除蓝色信息框 -->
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

      <!-- 表单操作按钮 -->
      <div class="mt-4 flex justify-end">
        <a-button
          type="primary"
          html-type="submit"
          :loading="props.loading"
          size="small"
          long
          class="rounded-lg"
          >保存
        </a-button>
      </div>
    </a-form>
  </div>
</template>
