<script setup lang="ts">
import { Handle, type NodeProps, Position } from '@vue-flow/core'
import { computed } from 'vue'
import { useWorkflowDebugResults } from '../../hooks/use-workflow-debug-results'
import WorkflowNodeDebugResult from './WorkflowNodeDebugResult.vue'

// 1.定义自定义组件所需数据
const props = defineProps<NodeProps>()
const { nodeDebugResults } = useWorkflowDebugResults()
const debugResult = computed(() => nodeDebugResults.value[props.id])

// Define ConditionConfig interface within the script
// This should match the one in IfElseNodeInfo.vue
interface ConditionConfig {
  variable_name: string;
  condition_type: string;
  value: string;
  operator: string;
  branch_type: string;
  group_index?: number;
  source_handle_id?: string; // Make sure this matches
}

// Computed property for IF conditions
const ifClasses = computed((): ConditionConfig[] => {
  // Ensure props.data.classes is treated as an array of ConditionConfig
  const classes = props.data?.classes as ConditionConfig[] | undefined;
  return classes?.filter((c) => c.branch_type === 'if') || [];
});

// Computed property for ELIF conditions
const elifClasses = computed((): ConditionConfig[] => {
  // Ensure props.data.classes is treated as an array of ConditionConfig
  const classes = props.data?.classes as ConditionConfig[] | undefined;
  return classes?.filter((c) => c.branch_type === 'elif') || [];
});

// Re-calculate ELIF groups based on classes and group_index for branch handles
const elifConditionGroups = computed(() => {
  const elifs = elifClasses.value; // Use the computed property
  if (!elifs || elifs.length === 0) {
    return [];
  }

  const groups: Record<string, ConditionConfig[]> = {};
  elifs.forEach((cond) => {
    // Use 0 as default group index if undefined, though info panel should assign one
    const groupIndex = String(cond.group_index ?? 0);
    if (!groups[groupIndex]) {
      groups[groupIndex] = [];
    }
    groups[groupIndex].push(cond);
  });

  // Return sorted groups, including the first condition's handle ID and display index
  return Object.entries(groups)
    .sort(([a], [b]) => parseInt(a) - parseInt(b))
    .map(([groupIndex, conditions], displayIndex) => ({
      key: `elif_group_${groupIndex}`, // Stable key based on original group index
      display_index: displayIndex, // Sequential index for display/labeling
      // Get the source_handle_id of the *first* condition in the group
      source_handle_id: conditions[0]?.source_handle_id,
      // Store the original group index if needed later
      original_group_index: parseInt(groupIndex)
    }));
});
</script>

<template>
  <div
    class="ifelse-node flex flex-col gap-3 rounded-2xl p-3 bg-white border-[2px] border-transparent shadow-sm hover:shadow-md selected-border transition-all w-[240px] relative">
    <!-- 节点标题信息 -->
    <div class="flex items-center gap-2">
      <a-avatar shape="square" :size="24" class="bg-blue-700 rounded-lg flex-shrink-0">
        <icon-branch :size="16" />
      </a-avatar>
      <div class="text-gray-700 font-semibold">{{ props.data?.title }}</div>
    </div>

    <!-- 条件分支信息 -->
    <!-- IF Branch Handle -->
    <div v-if="ifClasses.length > 0"
      class="bg-blue-100 rounded-lg px-3 py-1.5 text-xs font-bold relative flex items-center justify-between">
      <p>IF 条件</p>
      <handle v-if="ifClasses[0]?.source_handle_id" type="source" :id="ifClasses[0].source_handle_id"
        :position="Position.Right"
        class="branch-handle !w-4 !h-4 !rounded-full !bg-blue-700 !text-white flex items-center justify-center">
        <icon-plus :size="12" class="pointer-events-none" />
      </handle>
    </div>

    <!-- ELIF Branch Handles (Grouped) -->
    <div v-for="group in elifConditionGroups" :key="group.key"
      class="bg-purple-100 rounded-lg px-3 py-1.5 text-xs font-bold relative flex items-center justify-between">
      <p>ELIF 条件组 {{ group.display_index + 1 }}</p>
      <handle v-if="group.source_handle_id" type="source" :id="group.source_handle_id" :position="Position.Right"
        class="branch-handle !w-4 !h-4 !rounded-full !bg-purple-700 !text-white flex items-center justify-center">
        <icon-plus :size="12" class="pointer-events-none" />
      </handle>
    </div>

    <!-- ELSE分支 -->
    <div v-if="props.data.else_source_handle_id"
      class="bg-gray-100 rounded-lg px-3 py-1.5 text-xs font-bold relative flex items-center justify-between">
      <p>ELSE</p>
      <!-- Use dynamic ID from props.data -->
      <handle type="source" :id="props.data.else_source_handle_id" :position="Position.Right"
        class="branch-handle !w-4 !h-4 !rounded-full !bg-gray-500 !text-white flex items-center justify-center">
        <icon-plus :size="12" class="pointer-events-none" />
      </handle>
    </div>

    <!-- 空数据展示 -->
    <div v-if="!props.data?.classes?.length" class="text-gray-700 bg-gray-100 rounded-lg p-3 text-xs">
      该节点暂未添加条件信息
    </div>

    <!-- 节点输入句柄 - 左侧 -->
    <handle type="target" :position="Position.Left"
      class="!w-4 !h-4 !rounded-full !bg-blue-700 !text-white flex items-center justify-center">
      <icon-plus :size="12" class="pointer-events-none" />
    </handle>
    <workflow-node-debug-result :node-id="props.id" :result="debugResult" />
</div>
</template>

<style scoped>
.ifelse-node:deep(.vue-flow__handle) {
  transition: all 0.15s ease-in-out; /* Add transition for smooth hover (can keep this if desired, or remove too) */
}

/* Hover effect removed
.ifelse-node:deep(.vue-flow__handle.branch-handle:hover) {
  transform: scale(1.2);
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.2);
}
*/

.selected {
  .selected-border {
    @apply border-blue-700;
  }
}
</style>