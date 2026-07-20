<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Message } from '@arco-design/web-vue'
import { useI18n } from 'vue-i18n'
import { useHit } from '@/hooks/use-dataset'
import type { HitRequest } from '@/models/dataset'

type Strategy = 'semantic' | 'full_text' | 'hybrid'
type FlowStatus = 'pending' | 'running' | 'passed' | 'failed'

type FlowResult = {
  status: FlowStatus
  hits: Record<string, any>[]
}

const props = defineProps({
  visible: { type: Boolean, required: true },
  dataset_id: { type: String, required: true },
})

const emits = defineEmits(['update:visible'])
const { t } = useI18n()
const { loading: hitLoading, hits, handleHit } = useHit()

const strategies: Strategy[] = ['semantic', 'full_text', 'hybrid']
const query = ref('')
const running = ref(false)

const createInitialResults = (): Record<Strategy, FlowResult> => ({
  semantic: { status: 'pending', hits: [] },
  full_text: { status: 'pending', hits: [] },
  hybrid: { status: 'pending', hits: [] },
})

const results = ref<Record<Strategy, FlowResult>>(createInitialResults())
const hasResults = computed(() => strategies.some((strategy) => results.value[strategy].status !== 'pending'))

const strategyLabel = (strategy: Strategy) => t(`space.ragStrategy.${strategy}`)

const statusLabel = (status: FlowStatus) => t(`space.ragFlowStatus.${status}`)

const statusColor = (status: FlowStatus) => {
  if (status === 'passed') return 'green'
  if (status === 'failed') return 'red'
  if (status === 'running') return 'arcoblue'
  return 'gray'
}

const topScore = (strategy: Strategy) => {
  const scores = results.value[strategy].hits
    .map((hit) => Number(hit.score))
    .filter((score) => Number.isFinite(score))
  return scores.length > 0 ? Math.max(...scores).toFixed(3) : '-'
}

const reset = () => {
  query.value = ''
  results.value = createInitialResults()
}

const close = () => emits('update:visible', false)

const run = async () => {
  const normalizedQuery = query.value.trim()
  if (!normalizedQuery) {
    Message.error(t('space.ragQueryRequired'))
    return
  }

  running.value = true
  results.value = createInitialResults()

  for (const strategy of strategies) {
    results.value[strategy].status = 'running'
    try {
      const request: HitRequest = {
        query: normalizedQuery,
        retrieval_strategy: strategy,
        k: 5,
        // The flow test checks whether each backend can return candidates;
        // the user's configured threshold remains available in the single
        // strategy recall test.
        score: 0,
      }
      await handleHit(props.dataset_id, request)
      results.value[strategy] = {
        status: 'passed',
        hits: [...hits.value],
      }
    } catch {
      results.value[strategy] = { status: 'failed', hits: [] }
    }
  }

  running.value = false
}

watch(
  () => props.visible,
  (visible) => {
    if (!visible) reset()
  },
)
</script>

<template>
  <a-modal
    :width="1100"
    :visible="props.visible"
    hide-title
    :footer="false"
    modal-class="rounded-xl h-3/4 overflow-auto scrollbar-w-none"
    @cancel="close"
  >
    <div class="flex items-center justify-between">
      <div>
        <div class="text-lg font-bold text-gray-700">{{ t('space.ragFlowTest') }}</div>
        <div class="text-gray-500 mt-1">{{ t('space.ragFlowTestDescription') }}</div>
      </div>
      <a-button type="text" class="!text-gray-700" size="small" @click="close">
        <template #icon><icon-close /></template>
      </a-button>
    </div>

    <div class="mt-5 border border-gray-200 rounded-lg p-4">
      <div class="flex items-center justify-between gap-4">
        <a-input
          v-model="query"
          :placeholder="t('space.ragQueryPlaceholder')"
          :max-length="200"
          allow-clear
          class="flex-1"
          @press-enter="run"
        />
        <a-button type="primary" :loading="running || hitLoading" @click="run">
          {{ t('space.ragRunTest') }}
        </a-button>
      </div>
      <div class="text-xs text-gray-500 mt-2">{{ query.length }}/200</div>
    </div>

    <div v-if="hasResults" class="mt-5 grid grid-cols-3 gap-4">
      <div
        v-for="strategy in strategies"
        :key="strategy"
        class="border border-gray-200 rounded-lg p-4 min-h-[250px]"
      >
        <div class="flex items-center justify-between mb-3">
          <div class="font-bold text-gray-700">{{ strategyLabel(strategy) }}</div>
          <a-tag size="small" :color="statusColor(results[strategy].status)">
            {{ statusLabel(results[strategy].status) }}
          </a-tag>
        </div>
        <div class="flex items-center gap-4 text-xs text-gray-500 mb-3">
          <span>{{ t('space.ragHitCount') }}: {{ results[strategy].hits.length }}</span>
          <span>{{ t('space.ragTopScore') }}: {{ topScore(strategy) }}</span>
        </div>
        <div v-if="results[strategy].hits.length" class="space-y-3">
          <div
            v-for="hit in results[strategy].hits"
            :key="hit.id"
            class="rounded-md bg-gray-50 p-3"
          >
            <div class="text-xs text-gray-500 mb-1 line-clamp-1">{{ hit.document?.name }}</div>
            <div class="text-sm text-gray-700 line-clamp-4 break-all">{{ hit.content }}</div>
            <div class="text-xs text-gray-400 mt-2">{{ Number(hit.score).toFixed(3) }}</div>
          </div>
        </div>
        <a-empty v-else :description="t('space.ragNoHits')" />
      </div>
    </div>
    <a-empty v-else class="mt-12" :description="t('space.ragFlowEmpty')" />
  </a-modal>
</template>
