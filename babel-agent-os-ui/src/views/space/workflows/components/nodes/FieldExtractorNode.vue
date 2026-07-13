<script setup lang="ts">
import { Handle, type NodeProps, Position } from '@vue-flow/core'
import { computed } from 'vue'
import { useWorkflowDebugResults } from '../../hooks/use-workflow-debug-results'
import WorkflowNodeDebugResult from './WorkflowNodeDebugResult.vue'
import { IconPlus } from '@arco-design/web-vue/es/icon'

// 1.定义自定义组件所需数据
const props = defineProps<NodeProps>()
const { nodeDebugResults } = useWorkflowDebugResults()
const debugResult = computed(() => nodeDebugResults.value[props.id])
</script>

<template>
  <div
    class="flex flex-col gap-3 rounded-2xl p-3 bg-white border-[2px] border-transparent shadow-sm hover:shadow-md selected-border w-[360px]">
    <!-- 节点标题信息 -->
    <div class="flex items-center gap-2">
      <a-avatar shape="square" :size="24" class="bg-teal-600 rounded-lg flex-shrink-0">
        <icon-filter :size="16" />
      </a-avatar>
      <div class="text-gray-700 font-semibold">{{ props.data?.title }}</div>
    </div>

    <!-- 输入变量列表 -->
    <div class="flex flex-col items-start bg-gray-100 rounded-lg p-3">
      <!-- 标题(分成左右两部分) -->
      <div class="w-full flex items-center gap-2 mb-2 text-gray-700 text-xs">
        <!-- 左侧变量名 -->
        <div class="w-[180px] flex-shrink-0 flex items-center gap-2 text-gray-700">
          <icon-caret-down />
          <div class="font-semibold">输入数据</div>
        </div>
        <!-- 右侧值信息 -->
        <div class="flex-1">值</div>
      </div>
      <!-- 输入变量列表 -->
      <div class="w-full flex flex-col gap-2">
        <div v-for="input in props.data?.inputs" :key="input.name" class="w-full flex items-center text-xs gap-2">
          <!-- 左侧变量信息 -->
          <div class="w-[180px] flex-shrink-0 flex items-center gap-2">
            <div class="flex items-center gap-1">
              <div class="text-gray-700 line-clamp-1 break-all">{{ input.name }}</div>
              <div v-if="input.required" class="text-red-700 flex-shrink-0">*</div>
            </div>
            <div class="text-gray-500 bg-gray-200 px-1 py-0.5 rounded flex-shrink-0">
              {{ input.type || 'string' }}
            </div>
          </div>
          <!-- 右侧变量引用 -->
          <div class="flex-1 flex">
            <div v-if="input.value && input.value.type == 'ref'"
              class="bg-white line-clamp-1 break-all text-gray-500 border px-1 py-0.5 rounded">
              引用 / {{ input.value.content.ref_var_name || '-' }}
            </div>
            <div v-else class="text-gray-500 flex-1 px-1 py-0.5 line-clamp-1 break-all">
              {{ input.value?.content || '-' }}
            </div>
          </div>
        </div>
        <div v-if="!props.data?.inputs?.length" class="text-gray-500 text-xs px-0.5">-</div>
      </div>
    </div>

    <!-- 格式及路径信息 -->
    <div class="flex flex-col gap-2 bg-gray-100 rounded-lg p-3">
      <div class="flex items-center justify-between">
        <div class="flex items-center gap-2 text-xs font-semibold text-gray-700">
          <icon-caret-down />
          <div>提取配置</div>
        </div>
        <a-tag size="small" color="green">{{ props.data?.input_format || 'JSON' }}</a-tag>
      </div>
      <div class="flex items-center gap-2 text-xs bg-white p-2 rounded border">
        <span class="text-gray-600 font-medium">路径:</span>
        <span class="text-gray-800 line-clamp-1 break-all flex-1">
          {{ props.data?.extraction_path || '-' }}
        </span>
      </div>
      <div v-if="props.data?.default_value" class="flex items-center gap-2 text-xs">
        <span class="text-gray-600 font-medium">默认值:</span>
        <span class="text-gray-800 line-clamp-1 break-all">
          {{ props.data?.default_value }}
        </span>
      </div>
      <div class="flex items-center gap-2 text-xs">
        <span class="text-gray-600 font-medium">数组处理:</span>
        <span class="text-gray-800 line-clamp-1 break-all">
          {{
            props.data?.array_handling === 'all' ? '所有元素' :
              props.data?.array_handling === 'first' ? '第一个元素' :
                props.data?.array_handling === 'last' ? '最后一个元素' :
                  props.data?.array_handling === 'join' ? '连接为字符串' : '所有元素'
          }}
        </span>
      </div>
    </div>

    <!-- 输入句柄 -->
    <handle type="target" :position="Position.Left"
      class="!w-4 !h-4 !bg-blue-700 !text-white flex items-center justify-center">
      <icon-plus :size="12" class="pointer-events-none" />
    </handle>

    <!-- 输出句柄 -->
    <handle type="source" :position="Position.Right"
      class="!w-4 !h-4 !bg-blue-700 !text-white flex items-center justify-center">
      <icon-plus :size="12" class="pointer-events-none" />
    </handle>
    <workflow-node-debug-result :node-id="props.id" :result="debugResult" />
</div>
</template>

<style scoped>
.selected {
  .selected-border {
    @apply border-blue-700;
  }
}
</style>
