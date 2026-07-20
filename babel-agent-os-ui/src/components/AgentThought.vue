<script setup lang="ts">
import { computed, type PropType, ref } from 'vue'
import { QueueEvent } from '@/config'

const props = defineProps({
  loading: { type: Boolean, default: false, required: true },
  agent_thoughts: {
    type: Array as PropType<Record<string, any>[]>,
    default: () => [],
    required: true,
  },
})

const visible = ref(false)
const expandedStepIds = ref<string[]>([])

// 回复内容已在消息气泡中呈现，因此这里只保留用户可理解、可追溯的实际执行动作。
const traceEventTypes = [
  QueueEvent.longTermMemoryRecall,
  QueueEvent.datasetRetrieval,
  QueueEvent.agentAction,
]

const traceItems = computed(() =>
  props.agent_thoughts.filter((item: any) => traceEventTypes.includes(item?.event)),
)

const flowStatus = computed(() => {
  if (props.loading) {
    return traceItems.value.length ? `执行中 · ${traceItems.value.length} 个动作` : '正在准备'
  }
  return traceItems.value.length ? `${traceItems.value.length} 个执行动作` : '本轮无外部调用'
})

const itemKey = (item: Record<string, any>, index: number) =>
  String(item.id || `${item.event}-${index}`)

const toolLabel = (tool: unknown) => {
  const value = String(tool || '').trim()
  if (!value) return '工具'
  const labels: Record<string, string> = {
    list_local_directory: '本地目录扫描',
    execute_code: '脚本执行',
    read_file: '文件读取',
    write_file: '文件写入',
  }
  return labels[value] || value.replaceAll('_', ' ')
}

const skillName = (item: Record<string, any>) => {
  const displayName = String(
    item.skill_usage?.skill_name || item.tool_input?.skill_name || '',
  ).trim()
  if (displayName) return displayName
  return '已移除的 Skill'
}

const getTraceTitle = (item: Record<string, any>) => {
  if (item.event === QueueEvent.longTermMemoryRecall) return '检索长期记忆 · 相关记录'
  if (item.event === QueueEvent.datasetRetrieval) return '检索知识库 · 已关联资料'
  if (hasSkillRecord(item.skill_usage) && item.skill_usage?.status === 'used') {
    return `读取 Skill · ${skillName(item)}`
  }
  if (hasSkillRecord(item.skill_usage) && item.skill_usage?.status === 'error') {
    return `未能读取 Skill · ${skillName(item)}`
  }
  return `调用工具 · ${toolLabel(item.tool)}`
}

const getTraceSummary = (item: Record<string, any>) => {
  if (item.event === QueueEvent.longTermMemoryRecall) return '查找与当前问题相关的长期记忆。'
  if (item.event === QueueEvent.datasetRetrieval) return '从已关联知识库中检索可用资料。'
  if (hasSkillRecord(item.skill_usage) && item.skill_usage?.status === 'used') {
    return '已加载执行指引，用于确定后续操作。'
  }
  if (hasSkillRecord(item.skill_usage) && item.skill_usage?.status === 'error') {
    return '未能读取执行指引，可展开查看原因。'
  }
  return `已调用「${toolLabel(item.tool)}」处理本次请求。`
}

const formatValue = (value: unknown) => {
  if (value === undefined || value === null || value === '') return '未记录'
  if (typeof value === 'string') return value
  try {
    return JSON.stringify(value, null, 2)
  } catch {
    return String(value)
  }
}

const hasDisplayValue = (value: unknown): boolean => {
  if (value === undefined || value === null) return false
  if (typeof value === 'string') return value.trim().length > 0
  if (Array.isArray(value)) return value.some(hasDisplayValue)
  if (typeof value === 'object') return Object.values(value).some(hasDisplayValue)
  return true
}

const hasSkillRecord = (value: unknown) => {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return false

  return Object.entries(value as Record<string, unknown>).some(
    ([key, item]) => key !== 'status' && hasDisplayValue(item),
  )
}

const getTraceDetails = (item: Record<string, any>) => {
  const details = [
    { label: '执行结果', value: item.observation },
    { label: '工具输入', value: item.tool_input },
    { label: '执行说明', value: item.thought },
  ].filter((detail) => hasDisplayValue(detail.value))

  if (hasSkillRecord(item.skill_usage))
    details.push({ label: 'Skill 记录', value: item.skill_usage })
  return details
}
</script>

<template>
  <section
    class="agent-thought self-start w-full max-w-[560px] overflow-hidden rounded-xl border border-slate-200 bg-white shadow-[0_5px_18px_rgb(15_23_42/5%)]"
  >
    <button
      type="button"
      class="flex min-h-11 w-full items-center justify-between gap-3 bg-slate-50 px-3.5 py-2.5 text-left text-slate-700 transition-colors hover:bg-slate-100"
      :aria-expanded="visible"
      @click="visible = !visible"
    >
      <span class="flex min-w-0 items-center gap-2.5">
        <span
          class="flex h-6 w-6 flex-shrink-0 items-center justify-center rounded-md bg-blue-100 text-blue-700"
        >
          <icon-list />
        </span>
        <span class="whitespace-nowrap text-sm font-semibold">执行摘要</span>
      </span>
      <span class="flex min-w-0 items-center gap-2 text-xs text-slate-500">
        <icon-loading v-if="props.loading" class="flex-shrink-0" />
        <span class="truncate">{{ flowStatus }}</span>
        <icon-up v-if="visible" class="flex-shrink-0" />
        <icon-down v-else class="flex-shrink-0" />
      </span>
    </button>

    <div v-if="visible" class="border-t border-slate-100 bg-white px-3.5 py-3">
      <div
        v-if="traceItems.length"
        class="relative space-y-2.5 before:absolute before:bottom-4 before:left-[15px] before:top-4 before:w-px before:bg-slate-200"
      >
        <div
          v-for="(traceItem, index) in traceItems"
          :key="itemKey(traceItem, index)"
          class="relative flex gap-3"
        >
          <div
            class="z-10 flex h-[31px] w-[31px] flex-shrink-0 items-center justify-center rounded-full border border-blue-200 bg-white text-xs font-semibold text-blue-700 shadow-sm"
          >
            {{ index + 1 }}
          </div>
          <div class="min-w-0 flex-1 rounded-lg border border-slate-200 bg-slate-50/70 px-3 py-2.5">
            <div class="flex items-start justify-between gap-3">
              <div class="min-w-0">
                <div class="truncate text-sm font-semibold text-slate-700">
                  {{ getTraceTitle(traceItem) }}
                </div>
                <div class="mt-1 text-xs leading-5 text-slate-500">
                  {{ getTraceSummary(traceItem) }}
                </div>
              </div>
              <span class="flex-shrink-0 pt-0.5 text-xs tabular-nums text-slate-400">
                {{ Number(traceItem.latency || 0).toFixed(2) }}s
              </span>
            </div>

            <a-collapse
              v-if="getTraceDetails(traceItem).length"
              v-model:active-key="expandedStepIds"
              :bordered="false"
              class="agent-thought__detail-collapse"
            >
              <a-collapse-item :key="itemKey(traceItem, index)">
                <template #header>
                  <span class="text-xs font-medium text-blue-700">查看本步详情</span>
                </template>
                <div class="space-y-2 border-t border-slate-200 pt-2.5">
                  <div
                    v-for="detail in getTraceDetails(traceItem)"
                    :key="detail.label"
                    class="overflow-hidden rounded-md border border-slate-200 bg-white"
                  >
                    <div
                      class="border-b border-slate-100 bg-slate-50 px-2.5 py-1.5 text-[11px] font-semibold uppercase tracking-wide text-slate-500"
                    >
                      {{ detail.label }}
                    </div>
                    <pre class="agent-thought__detail-content">{{ formatValue(detail.value) }}</pre>
                  </div>
                </div>
              </a-collapse-item>
            </a-collapse>
          </div>
        </div>
      </div>

      <div
        v-else
        class="rounded-lg border border-dashed border-slate-200 bg-slate-50 px-3 py-3 text-xs leading-5 text-slate-500"
      >
        <template v-if="props.loading"> 正在等待工具、Skill、知识库或长期记忆调用。 </template>
        <template v-else> 本轮直接完成回复，未调用工具、Skill、知识库或长期记忆。 </template>
      </div>
    </div>
  </section>
</template>

<style scoped>
.agent-thought__detail-collapse {
  margin-top: 8px;
}

.agent-thought__detail-collapse :deep(.arco-collapse-item) {
  border: 0;
}

.agent-thought__detail-collapse :deep(.arco-collapse-item-header) {
  min-height: auto;
  padding: 0;
}

.agent-thought__detail-collapse :deep(.arco-collapse-item-content) {
  padding: 0;
}

.agent-thought__detail-collapse :deep(.arco-collapse-item-content-box) {
  padding: 8px 0 0;
}

.agent-thought__detail-content {
  max-height: 240px;
  margin: 0;
  overflow: auto;
  padding: 9px 10px;
  color: #475569;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 11px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-word;
}
</style>
