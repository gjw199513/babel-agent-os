<script setup lang="ts">
import WorkflowHoverHint from '@/components/WorkflowHoverHint.vue'
import { computed, ref, watch } from 'vue'
import { useVueFlow } from '@vue-flow/core'
import { cloneDeep } from 'lodash'
import { getReferencedVariables } from '@/utils/helper'
import { Message, type ValidatedError } from '@arco-design/web-vue'
import IconMerge from '@/components/icons/IconMerge.vue'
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

// 2.定义输入变量引用选项
const inputRefOptions = computed(() => {
  return getReferencedVariables(cloneDeep(nodes.value), cloneDeep(edges.value), props.node.id)
})

// 4.定义移除表单字段函数
const removeFormInputField = (idx: number) => {
  form.value?.inputs?.splice(idx, 1)
}

// 5.处理分组相关函数
// 5.1.添加分组
const addGroup = () => {
  if (!form.value.groups) {
    form.value.groups = []
  }
  const groupCount = form.value.groups.length
  form.value.groups.push({
    name: `聚合组 ${groupCount + 1}`,
    inputs: [],
    output: {
      name: `output_${groupCount + 1}`,
      type: 'string',
    },
  })
  Message.success('新增聚合分组成功')
}

// 5.2.删除分组
const removeGroup = (idx: number) => {
  form.value?.groups?.splice(idx, 1)
  Message.success('删除聚合分组成功')
}

// 5.4.移除分组输入字段
const removeGroupInputField = (groupIdx: number, inputIdx: number) => {
  form.value?.groups[groupIdx].inputs?.splice(inputIdx, 1)
}

// 6.切换启用分组状态
const toggleGrouping = (value: boolean) => {
  form.value.enable_grouping = value
  if (value && (!form.value.groups || form.value.groups.length === 0)) {
    // 如果启用分组但没有分组，添加一个默认分组
    addGroup()
  }
}

// 7.定义表单提交函数
const onSubmit = async ({ errors }: { errors: Record<string, ValidatedError> | undefined }) => {
  // 7.1 检查表单是否出现错误，如果出现错误则直接结束
  if (errors) return

  // 7.2 深度拷贝表单数据内容
  const cloneInputs = cloneDeep(form.value.inputs)
  const cloneGroups = form.value.enable_grouping ? cloneDeep(form.value.groups) : []

  // 7.3 处理常规输入
  const processedInputs = cloneInputs.map((input: Record<string, any>) => {
    return {
      name: input.name,
      description: '',
      required: true,
      type: 'string', // 对于聚合器节点，统一使用string类型
      value: {
        type: 'ref', // 只使用引用类型
        content: {
          ref_node_id: input.ref.split('/', 2)[0] || '',
          ref_var_name: input.ref.split('/', 2)[1] || '',
        },
      },
      meta: {},
    }
  })

  // 7.4 处理分组输入
  const processedGroups = cloneGroups.map((group: Record<string, any>) => {
    return {
      name: group.name,
      inputs: group.inputs.map((input: Record<string, any>) => {
        return {
          name: input.name,
          description: '',
          required: true,
          type: 'string', // 统一使用string类型
          value: {
            type: 'ref', // 只使用引用类型
            content: {
              ref_node_id: input.ref.split('/', 2)[0] || '',
              ref_var_name: input.ref.split('/', 2)[1] || '',
            },
          },
          meta: {},
        }
      }),
      output: {
        name: group.output.name,
        description: '',
        required: true,
        type: 'string',
        value: {
          type: 'generated',
          content: '',
        },
        meta: {},
      },
    }
  })

  // 7.5 确定输出
  let outputs = []
  if (form.value.enable_grouping) {
    // 聚合分组启用，则输出是每个分组的输出
    outputs = processedGroups.map((group: any) => group.output)
  } else {
    // 未启用分组，则使用默认输出
    outputs = [
      {
        name: 'output',
        description: '',
        required: true,
        type: 'string',
        value: {
          type: 'generated',
          content: '',
        },
        meta: {},
      },
    ]
  }

  // 7.6 数据校验通过，通过事件触发数据更新
  emits('updateNode', {
    id: props.node.id,
    title: form.value.title,
    description: form.value.description,
    enable_grouping: form.value.enable_grouping,
    inputs: processedInputs,
    groups: processedGroups,
    outputs: outputs,
  })
}

const autoSave = () => onSubmit({ errors: undefined })
defineExpose({ autoSave })

// 8.监听数据，将数据映射到表单模型上
watch(
  () => props.node,
  (newNode) => {
    const cloneInputs = cloneDeep(newNode.data.inputs || [])
    const cloneGroups = cloneDeep(newNode.data.groups || [])

    // 8.1 处理常规输入字段
    const processedInputs = cloneInputs.map((input: any, index: number) => {
      // 计算引用的变量值信息
      const ref =
        input.value.type === 'ref'
          ? `${input.value.content.ref_node_id}/${input.value.content.ref_var_name}`
          : ''
      // 判断引用的变量值信息是否存在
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
        name: input.name || `input_${index + 1}`, // 变量名，如果为空则自动生成
        type: 'ref', // 只使用引用类型
        content: null, // 变量值内容
        ref: input.value.type === 'ref' && refExists ? ref : '', // 变量引用信息
      }
    })

    // 8.2 处理分组
    const processedGroups = cloneGroups.map((group: any, groupIndex: number) => {
      const groupInputs = group.inputs.map((input: any) => {
        // 计算引用的变量值信息
        const ref =
          input.value.type === 'ref'
            ? `${input.value.content.ref_node_id}/${input.value.content.ref_var_name}`
            : ''
        // 判断引用的变量值信息是否存在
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
          type: 'ref', // 只使用引用类型
          content: null, // 变量值内容
          ref: input.value.type === 'ref' && refExists ? ref : '', // 变量引用信息
        }
      })

      return {
        name: group.name || `聚合组 ${groupIndex + 1}`,
        inputs: groupInputs,
        output: {
          name: group.output?.name || `output_${groupIndex + 1}`,
          type: 'string',
        },
      }
    })

    // 8.3 构建表单数据
    form.value = {
      id: newNode.id,
      type: newNode.type,
      title: newNode.data.title,
      description: newNode.data.description,
      enable_grouping: newNode.data.enable_grouping || false,
      inputs: processedInputs,
      groups: processedGroups,
      outputs: newNode.data.outputs || [
        { name: 'output', type: 'string', value: { type: 'generated', content: '' } },
      ],
    }
  },
  { immediate: true },
)
</script>

<template>
  <div
    v-if="props.visible"
    id="variable-aggregator-node-info"
    class="absolute top-0 right-0 bottom-0 w-[400px] border-l z-50 bg-white overflow-scroll scrollbar-w-none p-3"
  >
    <!-- 顶部标题信息 -->
    <div class="flex items-center justify-between gap-3 mb-2">
      <!-- 左侧标题 -->
      <div class="flex items-center gap-1 flex-1">
        <a-avatar :size="30" shape="square" class="bg-emerald-400 rounded-lg flex-shrink-0">
          <IconMerge />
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
      <!-- 聚合分组开关 -->
      <a-form-item>
        <div class="flex items-center justify-between">
          <div class="flex items-center gap-2 text-gray-700 font-semibold">
            <div class="">启用聚合分组</div>
            <WorkflowHoverHint content="开启后可设置多组变量聚合，各组内要求同一种数据类型">
              <icon-question-circle />
            </WorkflowHoverHint>
          </div>
          <a-switch v-model="form.enable_grouping" @change="toggleGrouping" />
        </div>
      </a-form-item>

      <!-- 启用分组时的分组设置 -->
      <div v-if="form.enable_grouping" class="flex flex-col gap-4">
        <div class="flex items-center justify-between">
          <div class="flex items-center gap-2 text-gray-700 font-semibold">
            <div class="">聚合分组</div>
            <WorkflowHoverHint content="添加多个聚合分组，每组内聚合同类型变量">
              <icon-question-circle />
            </WorkflowHoverHint>
          </div>
          <a-button type="text" size="mini" class="!text-gray-700" @click="addGroup">
            <template #icon>
              <icon-plus />
            </template>
          </a-button>
        </div>

        <!-- 分组列表 -->
        <div
          v-for="(group, groupIdx) in form.groups"
          :key="groupIdx"
          class="border rounded-lg p-3 mt-2"
        >
          <!-- 分组标题和操作 -->
          <div class="flex items-center justify-between mb-3">
            <div class="flex items-center gap-2">
              <a-input v-model="group.name" size="mini" placeholder="分组名称" />
              <a-input
                v-model="group.output.name"
                size="mini"
                placeholder="输出名称"
                class="max-w-24"
                :max-length="20"
              />
            </div>
            <a-button
              type="text"
              size="mini"
              class="!text-red-500"
              @click="() => removeGroup(groupIdx)"
            >
              <template #icon>
                <icon-delete />
              </template>
            </a-button>
          </div>

          <!-- 分组内输入字段 -->
          <div class="flex items-center justify-between mb-2">
            <div class="text-xs text-gray-700">分组输入变量</div>
            <VariableBatchEditor
              v-model:fields="group.inputs"
              variant="reference-only"
              :reference-options="inputRefOptions"
              mode-field="type"
              type-field="type"
              ref-field="ref"
              :field-template="{ name: '', type: 'ref', ref: '' }"
              add-label="添加输入"
            />
          </div>

          <!-- 分组内字段标题 -->
          <div class="flex items-center gap-1 text-xs text-gray-500 mb-2">
            <div class="w-[40%]">引用名称</div>
            <div class="w-[52%]">选择引用</div>
            <div class="w-[8%]"></div>
          </div>

          <!-- 分组内字段列表 -->
          <div
            v-for="(input, inputIdx) in group.inputs"
            :key="inputIdx"
            class="border-b border-gray-100"
          >
            <CompactVariableRow
              v-model="group.inputs[inputIdx]"
              :reference-options="inputRefOptions"
              mode-field="type"
              type-field="type"
              ref-field="ref"
              :show-type="false"
              :show-mode="false"
              @remove="removeGroupInputField(groupIdx, inputIdx)"
            />
          </div>
          <a-empty v-if="group.inputs.length <= 0" class="my-2">该分组暂无输入数据</a-empty>
        </div>

        <a-empty v-if="!form.groups || form.groups.length <= 0" class="my-4">
          暂无聚合分组，请添加分组
        </a-empty>
      </div>

      <!-- 未启用分组时的输入参数 -->
      <div v-if="!form.enable_grouping" class="flex flex-col gap-2">
        <!-- 标题&操作按钮 -->
        <div class="flex items-center justify-between mb-2">
          <!-- 左侧标题 -->
          <div class="flex items-center gap-2 text-gray-700 font-semibold">
            <div class="">输入参数</div>
            <WorkflowHoverHint content="添加需要聚合的变量，聚合器会选择第一个非空的变量作为输出">
              <icon-question-circle />
            </WorkflowHoverHint>
          </div>
          <!-- 右侧新增字段按钮 -->
          <VariableBatchEditor
            v-model:fields="form.inputs"
            variant="reference-only"
            :reference-options="inputRefOptions"
            mode-field="type"
            type-field="type"
            ref-field="ref"
            :field-template="{ name: '', type: 'ref', ref: '' }"
          />
        </div>

        <!-- 字段标题 -->
        <div class="flex items-center gap-1 text-xs text-gray-500 mb-2">
          <div class="w-[92%]">选择引用变量</div>
          <div class="w-[8%]"></div>
        </div>

        <!-- 循环遍历字段列表 -->
        <div v-for="(input, idx) in form?.inputs" :key="idx" class="border-b border-gray-100">
          <CompactVariableRow
            v-model="form.inputs[idx]"
            :reference-options="inputRefOptions"
            mode-field="type"
            type-field="type"
            ref-field="ref"
            :show-type="false"
            :show-mode="false"
            :editable-name="false"
            @remove="removeFormInputField(idx)"
          />
        </div>

        <!-- 空数据状态 -->
        <a-empty v-if="!form.enable_grouping && form?.inputs.length <= 0" class="my-4">
          该节点暂无输入数据
        </a-empty>
      </div>

      <!-- 输出参数展示 -->
      <a-divider class="my-4" />
      <div class="flex flex-col gap-2">
        <!-- 输出标题 -->
        <div class="font-semibold text-gray-700">输出数据</div>
        <!-- 字段标题 -->
        <div class="text-gray-500 text-xs">参数名</div>

        <!-- 根据分组模式展示不同的输出 -->
        <div v-if="form.enable_grouping">
          <!-- 分组模式下的输出展示 -->
          <div v-for="(group, idx) in form.groups" :key="idx" class="flex flex-col gap-2 mb-2">
            <div class="flex items-center gap-2">
              <div class="text-gray-700">{{ group.output.name }}</div>
              <div class="text-gray-500 bg-gray-200 px-1 py-0.5 rounded">
                {{ group.output.type }}
              </div>
              <div class="text-xs text-gray-400">(来自 {{ group.name }})</div>
            </div>
          </div>
          <a-empty v-if="!form.groups || form.groups.length <= 0" class="my-2">
            暂无输出数据，请添加分组
          </a-empty>
        </div>
        <div v-else>
          <!-- 普通模式下的输出展示 -->
          <div v-for="(output, idx) in form?.outputs" :key="idx" class="flex flex-col gap-2">
            <div class="flex items-center gap-2">
              <div class="text-gray-700">{{ output.name }}</div>
              <div class="text-gray-500 bg-gray-200 px-1 py-0.5 rounded">{{ output.type }}</div>
            </div>
          </div>
        </div>
      </div>

      <!-- 提交按钮 -->
      <a-divider class="my-4" />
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

<style scoped>
.scrollbar-w-none {
  scrollbar-width: none;
}

.scrollbar-w-none::-webkit-scrollbar {
  display: none;
}
</style>
