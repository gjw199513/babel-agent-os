<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { Message, Modal } from '@arco-design/web-vue'
import { useGetUserRuntimeConfigs } from '@/hooks/use-runtime-config'
import {
  applyWorkflowModelComparisonDefault,
  getWorkflowModelComparisons,
  runWorkflowModelComparison,
} from '@/services/workflow'
import type { WorkflowModelComparison } from '@/models/workflow'
import { useAccountStore } from '@/stores/account'
import { localCache, LocalCacheNamespace } from '@/utils/local-cache'

const props = defineProps<{
  workflow_id: string
  visible: boolean
  nodes: Record<string, any>[]
}>()

const emits = defineEmits(['update:visible', 'default-applied'])

interface ModelComparisonDraft {
  selectedNodeId: string
  selectedRuntimeConfigIds: string[]
  inputContextText: string
  temperature: number
  maxTokens: number
  fullscreen: boolean
}

const accountStore = useAccountStore()
const { loading: configsLoading, configs, loadConfigs } = useGetUserRuntimeConfigs()
const selectedNodeId = ref('')
const selectedRuntimeConfigIds = ref<string[]>([])
const inputContextText = ref('{\n  "query": ""\n}')
const temperature = ref(0.7)
const maxTokens = ref(1024)
const loading = ref(false)
const historyLoading = ref(false)
const comparison = ref<WorkflowModelComparison | null>(null)
const histories = ref<WorkflowModelComparison[]>([])
const fullscreen = ref(false)
const hydratedDraft = ref(false)
const pinnedComparisonIds = ref<string[]>([])
// 该表单仅用于承载布局，字段值由组件自己的 refs 管理；Arco Form 仍要求提供 model。
const formModel = {}

const chatConfigs = computed(() => configs.value.filter((config) => config.config_type === 'chat_model'))
const llmNodes = computed(() => {
  return props.nodes.filter((node) => {
    const data = node.data || node
    return node.type === 'llm' || node.node_type === 'llm' || data.node_type === 'llm'
  })
})
const currentNode = computed(() => llmNodes.value.find((node) => node.id === selectedNodeId.value))
const canRun = computed(() => selectedNodeId.value && selectedRuntimeConfigIds.value.length >= 2 && selectedRuntimeConfigIds.value.length <= 3)
const currentRuntimeConfigId = computed(() => {
  const data = currentNode.value?.data || currentNode.value || {}
  return data.language_model_config?.runtime_config_id || data.model_config?.runtime_config_id || ''
})

const cacheScope = computed(() => {
  return localCache.createScope({
    accountId: accountStore.account.id || 'anonymous',
    workflowId: props.workflow_id || 'unknown',
  })
})

const cacheKey = computed(() => {
  return localCache.createKey({
    accountId: accountStore.account.id || 'anonymous',
    workflowId: props.workflow_id || 'unknown',
    resourceType: 'model-comparison-draft',
  })
})

const comparisonSummary = computed(() => {
  if (!comparison.value) return null
  const succeeded = comparison.value.results.filter((item) => item.status === 'succeeded').length
  const fastest = comparison.value.results
    .filter((item) => item.status === 'succeeded')
    .sort((a, b) => a.latency - b.latency)[0]
  return {
    succeeded,
    total: comparison.value.results.length,
    fastest: fastest?.display_name || '-',
  }
})

const pinnedComparisonCount = computed(() => pinnedComparisonIds.value.length)

const withLocalPin = (item: WorkflowModelComparison): WorkflowModelComparison => ({
  ...item,
  is_pinned: item.is_pinned || pinnedComparisonIds.value.includes(item.id),
})

const close = () => {
  emits('update:visible', false)
}

const parseInputContext = () => {
  try {
    const value = JSON.parse(inputContextText.value || '{}')
    if (!value || Array.isArray(value) || typeof value !== 'object') {
      Message.error('输入上下文必须是 JSON 对象')
      return null
    }
    return value
  } catch (error) {
    Message.error('输入上下文 JSON 格式错误')
    return null
  }
}

const buildInputContextFromNode = () => {
  const data = currentNode.value?.data || currentNode.value || {}
  const context: Record<string, any> = {}
  for (const input of data.inputs || []) {
    if (input.value?.type === 'literal') {
      context[input.name] = input.value.content ?? ''
    } else {
      context[input.name] = ''
    }
  }
  if (Object.keys(context).length === 0) {
    context.query = ''
  }
  inputContextText.value = JSON.stringify(context, null, 2)
}

const saveDraft = async () => {
  if (!props.workflow_id || !props.visible || !hydratedDraft.value) return
  await localCache.set<ModelComparisonDraft>(
    LocalCacheNamespace.modelComparison,
    cacheKey.value,
    {
      selectedNodeId: selectedNodeId.value,
      selectedRuntimeConfigIds: selectedRuntimeConfigIds.value,
      inputContextText: inputContextText.value,
      temperature: temperature.value,
      maxTokens: maxTokens.value,
      fullscreen: fullscreen.value,
    },
    {
      scope: cacheScope.value,
      schemaVersion: 1,
    },
  )
}

const hydrateDraft = async () => {
  const draft = await localCache.get<ModelComparisonDraft>(
    LocalCacheNamespace.modelComparison,
    cacheKey.value,
  )
  if (!draft) {
    hydratedDraft.value = true
    return false
  }

  if (draft.selectedNodeId && llmNodes.value.some((node) => node.id === draft.selectedNodeId)) {
    selectedNodeId.value = draft.selectedNodeId
  }
  selectedRuntimeConfigIds.value = draft.selectedRuntimeConfigIds || []
  inputContextText.value = draft.inputContextText || inputContextText.value
  temperature.value = Number(draft.temperature ?? temperature.value)
  maxTokens.value = Number(draft.maxTokens ?? maxTokens.value)
  fullscreen.value = Boolean(draft.fullscreen)
  hydratedDraft.value = true
  return true
}

const selectDefaultRuntimeConfigs = () => {
  if (selectedRuntimeConfigIds.value.length > 0 || chatConfigs.value.length === 0) return
  const ids: string[] = []
  if (currentRuntimeConfigId.value) {
    ids.push(currentRuntimeConfigId.value)
  }
  for (const config of chatConfigs.value) {
    if (ids.length >= 2) break
    if (!ids.includes(config.id)) {
      ids.push(config.id)
    }
  }
  selectedRuntimeConfigIds.value = ids
}

const loadHistories = async () => {
  if (!props.workflow_id) return
  try {
    historyLoading.value = true
    const resp = await getWorkflowModelComparisons(props.workflow_id, {
      node_id: selectedNodeId.value || undefined,
      limit: 10,
    })
    histories.value = resp.data.map(withLocalPin)
  } finally {
    historyLoading.value = false
  }
}

const runComparison = async () => {
  const inputContext = parseInputContext()
  if (!inputContext || !canRun.value) return
  try {
    loading.value = true
    const resp = await runWorkflowModelComparison(props.workflow_id, selectedNodeId.value, {
      input_context: inputContext,
      runtime_config_ids: selectedRuntimeConfigIds.value,
      parameters: {
        temperature: temperature.value,
        max_tokens: maxTokens.value,
      },
      baseline_comparison_id: comparison.value?.id,
    })
    comparison.value = withLocalPin(resp.data)
    if (resp.data.condition_changed) {
      Message.warning(resp.data.change_warning || '提示词、输入或参数已变化，请以新记录为准')
    } else {
      Message.success('模型对比已完成')
    }
    await loadHistories()
  } finally {
    loading.value = false
  }
}

const pinComparison = async () => {
  if (!comparison.value) return
  const nextIds = Array.from(new Set([...pinnedComparisonIds.value, comparison.value.id]))
  pinnedComparisonIds.value = nextIds
  comparison.value = withLocalPin(comparison.value)
  await localCache.set<string[]>(
    LocalCacheNamespace.modelComparison,
    `${cacheKey.value}:pinned`,
    nextIds,
    {
      scope: cacheScope.value,
      schemaVersion: 1,
    },
  )
  Message.success(`已盯住对比记录，当前共 ${pinnedComparisonCount.value} 个`)
  await loadHistories()
}

const applyDefaultModel = (runtimeConfigId: string, displayName: string) => {
  if (!comparison.value) return
  Modal.warning({
    title: '设为当前节点默认模型',
    content: `将把“${displayName}”写入当前 LLM 节点草稿，并生成一条 Graph 版本记录。`,
    hideCancel: false,
    onOk: async () => {
      await applyWorkflowModelComparisonDefault(props.workflow_id, comparison.value!.id, runtimeConfigId)
      Message.success('默认模型已更新')
      emits('default-applied')
    },
  })
}

watch(
  () => props.visible,
  async (visible) => {
    if (!visible) return
    hydratedDraft.value = false
    if (!selectedNodeId.value && llmNodes.value.length > 0) {
      selectedNodeId.value = llmNodes.value[0].id
    }
    await loadConfigs('chat_model')
    const restored = await hydrateDraft()
    pinnedComparisonIds.value =
      (await localCache.get<string[]>(
        LocalCacheNamespace.modelComparison,
        `${cacheKey.value}:pinned`,
        [],
      )) || []
    if (!restored) {
      buildInputContextFromNode()
      selectDefaultRuntimeConfigs()
    }
    await loadHistories()
  },
)

watch(selectedNodeId, () => {
  if (!hydratedDraft.value) return
  comparison.value = null
  selectedRuntimeConfigIds.value = []
  buildInputContextFromNode()
  selectDefaultRuntimeConfigs()
  loadHistories()
  saveDraft()
})

watch(chatConfigs, (items) => {
  if (items.length > 0) selectDefaultRuntimeConfigs()
})

watch(
  [selectedRuntimeConfigIds, inputContextText, temperature, maxTokens, fullscreen],
  () => {
    void saveDraft()
  },
  { deep: true },
)

onMounted(() => {
  loadConfigs('chat_model')
})
</script>

<template>
  <a-modal
    :visible="visible"
    :width="fullscreen ? '96vw' : 1120"
    :footer="false"
    modal-class="model-comparison-modal"
    @cancel="close"
  >
    <template #title>
      <div class="flex items-center justify-between pr-8">
        <span>多模型成本效果对比</span>
        <a-button type="text" size="mini" @click="fullscreen = !fullscreen">
          <template #icon>
            <icon-fullscreen-exit v-if="fullscreen" />
            <icon-fullscreen v-else />
          </template>
        </a-button>
      </div>
    </template>

    <div class="model-comparison">
      <div class="model-comparison__hero">
        <div>
          <div class="flex items-center gap-2">
            <a-avatar shape="square" :size="32" class="rounded-lg bg-sky-500">
              <icon-swap />
            </a-avatar>
            <div>
              <div class="font-semibold text-gray-900">模型效果与成本工作台</div>
              <div class="text-xs text-gray-500">锁定同一 LLM 节点、输入和参数，横向比较 2-3 个 Chat 模型。</div>
            </div>
          </div>
        </div>
        <div v-if="comparisonSummary" class="model-comparison__summary">
          <div>
            <span>成功</span>
            <strong>{{ comparisonSummary.succeeded }}/{{ comparisonSummary.total }}</strong>
          </div>
          <div>
            <span>最快</span>
            <strong>{{ comparisonSummary.fastest }}</strong>
          </div>
        </div>
      </div>

      <div class="model-comparison__config">
        <a-form :model="formModel" layout="vertical">
          <div class="model-comparison__grid">
            <a-form-item label="LLM 节点">
              <a-select v-model:model-value="selectedNodeId" placeholder="选择一个 LLM 节点">
                <a-option v-for="node in llmNodes" :key="node.id" :value="node.id">
                  {{ (node.data || node).title || node.id }}
                </a-option>
              </a-select>
            </a-form-item>

            <a-form-item label="候选模型">
              <a-select
                v-model:model-value="selectedRuntimeConfigIds"
                :loading="configsLoading"
                multiple
                :max-tag-count="3"
                placeholder="选择 2-3 个 Chat 模型"
              >
                <a-option v-for="config in chatConfigs" :key="config.id" :value="config.id">
                  {{ config.display_name }} · {{ config.model_name || '未填写模型 ID' }}
                </a-option>
              </a-select>
            </a-form-item>

            <a-form-item label="温度">
              <a-input-number v-model:model-value="temperature" :min="0" :max="2" :step="0.1" />
            </a-form-item>

            <a-form-item label="最大输出">
              <a-input-number v-model:model-value="maxTokens" :min="1" :max="8192" :step="128" />
            </a-form-item>
          </div>

          <a-form-item label="固定输入上下文">
            <a-textarea v-model:model-value="inputContextText" :auto-size="{ minRows: 4, maxRows: 8 }" />
          </a-form-item>
        </a-form>

        <div class="flex items-center justify-between">
          <div class="text-xs text-gray-500">
            {{ currentNode ? `当前节点：${(currentNode.data || currentNode).title || currentNode.id}` : '暂无可对比的 LLM 节点' }}
          </div>
          <a-space>
            <a-button :loading="historyLoading" @click="loadHistories">刷新记录</a-button>
            <a-button type="primary" :loading="loading" :disabled="!canRun" @click="runComparison">
              <template #icon>
                <icon-play-arrow />
              </template>
              运行对比
            </a-button>
          </a-space>
        </div>
        <div v-if="selectedRuntimeConfigIds.length > 3" class="mt-2 text-xs text-red-600">
          一次最多选择 3 个候选模型。
        </div>
      </div>

      <a-alert v-if="comparison?.condition_changed" type="warning" class="mt-4">
        {{ comparison.change_warning }}
      </a-alert>

      <div v-if="comparison" class="model-comparison__results">
        <div class="flex items-center justify-between mb-3">
          <div>
            <div class="font-semibold text-gray-800">{{ comparison.node_title || 'LLM 节点' }}</div>
            <div class="text-xs text-gray-500">固定条件 {{ comparison.condition_hash.slice(0, 10) }}</div>
          </div>
          <a-button :disabled="comparison.is_pinned" @click="pinComparison">
            <template #icon>
              <icon-pushpin />
            </template>
            {{ comparison.is_pinned ? '已盯住' : '盯住记录' }}
          </a-button>
        </div>

        <div class="model-comparison__cards">
          <a-card v-for="item in comparison.results" :key="item.runtime_config_id" :bordered="true" class="model-card">
            <template #title>
              <div class="min-w-0">
                <div class="truncate">{{ item.display_name }}</div>
                <div class="text-xs text-gray-500 font-normal truncate">{{ item.model_name }}</div>
              </div>
            </template>
            <template #extra>
              <a-tag :color="item.status === 'succeeded' ? 'green' : 'red'" size="small">
                {{ item.status === 'succeeded' ? '成功' : '失败' }}
              </a-tag>
            </template>

            <div class="model-card__output">
              <div v-if="item.error" class="text-red-600 text-sm">{{ item.error }}</div>
              <pre v-else>{{ item.output || '无输出' }}</pre>
            </div>

            <a-collapse :bordered="false" class="mt-3">
              <a-collapse-item header="详情" :key="item.runtime_config_id">
                <div class="model-card__details">
                  <div>耗时：{{ item.latency.toFixed(2) }}s</div>
                  <div>Prompt 字符：{{ item.usage?.prompt_chars ?? 0 }}</div>
                  <div>输出字符：{{ item.usage?.output_chars ?? 0 }}</div>
                  <div>参数：{{ JSON.stringify(item.parameters) }}</div>
                </div>
              </a-collapse-item>
            </a-collapse>

            <a-button long class="mt-3" @click="applyDefaultModel(item.runtime_config_id, item.display_name)">
              设为节点默认模型
            </a-button>
          </a-card>
        </div>
      </div>

      <div class="model-comparison__history">
        <div class="font-semibold text-gray-800 mb-2">最近记录</div>
        <a-empty v-if="histories.length === 0" class="my-4">暂无对比记录</a-empty>
        <a-list :bordered="false" :data="histories" size="small">
          <template #item="{ item }">
            <a-list-item>
              <div class="flex items-center justify-between w-full gap-3">
                <button class="history-item" type="button" @click="comparison = item">
                  <span>{{ item.node_title || item.node_id }}</span>
                  <span>{{ item.results.length }} 个模型 · {{ item.status }}</span>
                </button>
                <a-tag v-if="item.is_pinned" color="arcoblue" size="small">已盯住</a-tag>
              </div>
            </a-list-item>
          </template>
        </a-list>
      </div>
    </div>
  </a-modal>
</template>

<style scoped>
.model-comparison {
  max-height: 78vh;
  overflow: auto;
}

.model-comparison__hero {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 14px;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  background: #fff;
  padding: 14px;
}

.model-comparison__summary {
  display: grid;
  grid-template-columns: repeat(2, minmax(110px, 1fr));
  gap: 10px;
}

.model-comparison__summary div {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 2px;
  border-radius: 8px;
  background: #f8fafc;
  padding: 10px;
}

.model-comparison__summary span {
  color: #64748b;
  font-size: 12px;
}

.model-comparison__summary strong {
  overflow: hidden;
  color: #111827;
  font-size: 14px;
  font-weight: 700;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.model-comparison__config {
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  padding: 16px;
  background: #fbfdff;
}

.model-comparison__grid {
  display: grid;
  grid-template-columns: minmax(180px, 1.2fr) minmax(260px, 2fr) minmax(110px, 0.7fr) minmax(120px, 0.8fr);
  gap: 12px;
}

.model-comparison__results {
  margin-top: 16px;
}

.model-comparison__cards {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
  gap: 12px;
}

.model-card {
  border-radius: 8px;
  overflow: hidden;
}

.model-card__output {
  min-height: 180px;
  max-height: 300px;
  overflow: auto;
  padding: 12px;
  border-radius: 6px;
  background: #f8fafc;
}

.model-card__output pre {
  margin: 0;
  white-space: pre-wrap;
  word-break: break-word;
  font-family: inherit;
  font-size: 13px;
  line-height: 1.6;
}

.model-card__details {
  display: grid;
  gap: 6px;
  color: #4b5563;
  font-size: 12px;
}

.model-comparison__history {
  margin-top: 16px;
  border-top: 1px solid #e5e7eb;
  padding-top: 12px;
}

.history-item {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
  min-width: 0;
  border: 0;
  background: transparent;
  color: #374151;
  cursor: pointer;
  text-align: left;
}

.history-item span:first-child {
  font-weight: 600;
}

.history-item span:last-child {
  color: #6b7280;
  font-size: 12px;
}

@media (max-width: 900px) {
  .model-comparison__hero {
    align-items: stretch;
    flex-direction: column;
  }

  .model-comparison__summary {
    grid-template-columns: 1fr;
  }

  .model-comparison__grid {
    grid-template-columns: 1fr;
  }
}
</style>
