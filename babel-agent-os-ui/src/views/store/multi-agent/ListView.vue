<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { Message } from '@arco-design/web-vue'
import { useRouter } from 'vue-router'
import {
  createMultiAgentOrchestrationFromTemplate,
  getMultiAgentTemplates,
} from '@/services/workflow'
import type { MultiAgentTemplate } from '@/models/workflow'

const { t } = useI18n()
const router = useRouter()
const loading = ref(false)
const creatingMode = ref('')
const category = ref('all')
const search_word = ref('')
const templates = ref<MultiAgentTemplate[]>([])

const modeMeta = computed<Record<string, { label: string; color: string; iconClass: string }>>(
  () => ({
    workflow: { label: '流水线', color: 'arcoblue', iconClass: 'bg-blue-600' },
    supervisor: { label: '主管调度', color: 'green', iconClass: 'bg-emerald-600' },
    hierarchical: { label: '分层协作', color: 'purple', iconClass: 'bg-violet-600' },
  }),
)

const categories = computed(() =>
  Object.entries(modeMeta.value).map(([mode, meta]) => ({
    category: mode,
    name: meta.label,
  })),
)

const filterTemplates = computed(() => {
  return templates.value.filter((item) => {
    const matchCategory = category.value === 'all' || item.mode === category.value
    const matchSearchWord =
      search_word.value === '' || item.name.toLowerCase().includes(search_word.value.toLowerCase())
    return matchCategory && matchSearchWord
  })
})

const loadTemplates = async () => {
  try {
    loading.value = true
    const resp = await getMultiAgentTemplates()
    templates.value = resp.data
  } finally {
    loading.value = false
  }
}

const createFromTemplate = async (template: MultiAgentTemplate) => {
  try {
    creatingMode.value = template.mode
    await createMultiAgentOrchestrationFromTemplate(template.mode, { name: template.name })
    Message.success('多 Agent 编排已创建')
    await router.push({ name: 'space-workflows-multi-agent' })
  } finally {
    creatingMode.value = ''
  }
}

onMounted(loadTemplates)
</script>

<template>
  <a-spin
    :loading="loading"
    class="store-page-scroll block h-full min-h-0 w-full overflow-y-auto"
  >
    <div class="flex min-h-full flex-col p-6">
      <div class="flex items-center justify-between mb-6">
        <div class="flex items-center gap-2">
          <a-avatar :size="32" class="bg-teal-600">
            <icon-mind-mapping :size="18" />
          </a-avatar>
          <div class="text-lg font-medium text-gray-900">{{ t('store.multiAgentStore') }}</div>
        </div>
      </div>

      <div class="flex items-center justify-between mb-6">
        <div class="flex items-center gap-2">
          <a-button
            :type="category === 'all' ? 'secondary' : 'text'"
            class="rounded-lg !text-gray-700 px-3"
            @click="category = 'all'"
          >
            {{ t('common.all') }}
          </a-button>
          <a-button
            v-for="item in categories"
            :key="item.category"
            :type="category === item.category ? 'secondary' : 'text'"
            class="rounded-lg !text-gray-700 px-3"
            @click="category = item.category"
          >
            {{ item.name }}
          </a-button>
        </div>
        <a-input-search
          v-model="search_word"
          :placeholder="t('store.searchMultiAgentTemplate')"
          class="w-[240px] bg-white rounded-lg border-gray-300"
          @press-enter="
            (event: KeyboardEvent) => (search_word = (event.target as HTMLInputElement).value)
          "
        />
      </div>

      <a-row :gutter="[20, 20]" class="flex-1">
        <a-col v-for="template in filterTemplates" :key="template.mode" :span="6">
          <a-card hoverable class="cursor-pointer rounded-lg">
            <div class="flex items-center gap-3 mb-3">
              <a-avatar
                :size="40"
                shape="square"
                :class="modeMeta[template.mode]?.iconClass || 'bg-gray-700'"
              >
                <icon-mind-mapping :size="24" />
              </a-avatar>
              <div class="flex flex-1 justify-between">
                <div class="flex min-w-0 flex-col">
                  <div class="text-base text-gray-900 font-bold line-clamp-1">
                    {{ template.name }}
                  </div>
                  <div class="text-xs text-gray-500 line-clamp-1">
                    {{ modeMeta[template.mode]?.label || template.mode }} ·
                    {{ template.agent_count }} 个 Agent
                  </div>
                </div>
                <a-dropdown position="br">
                  <a-button type="text" size="small" class="rounded-lg !text-gray-700">
                    <template #icon>
                      <icon-more />
                    </template>
                  </a-button>
                  <template #content>
                    <a-doption @click="() => createFromTemplate(template)">
                      {{ t('store.createOrchestration') }}
                    </a-doption>
                  </template>
                </a-dropdown>
              </div>
            </div>
            <div class="leading-[18px] text-gray-500 h-[72px] line-clamp-4 mb-2 break-all">
              {{ template.description }}
            </div>
            <div class="flex items-center gap-1.5">
              <a-avatar :size="18" class="bg-teal-600">
                <icon-user />
              </a-avatar>
              <div class="text-xs text-gray-400">
                {{ t('common.productName') }} · AgentOS · {{ template.agent_count }} 个 Agent
              </div>
            </div>
            <a-button
              type="primary"
              long
              class="mt-4 rounded-lg"
              :loading="creatingMode === template.mode"
              @click="() => createFromTemplate(template)"
            >
              <template #icon>
                <icon-plus />
              </template>
              {{ t('store.createOrchestration') }}
            </a-button>
          </a-card>
        </a-col>
        <a-col v-if="filterTemplates.length === 0" :span="24">
          <a-empty
            :description="t('store.emptyMultiAgentTemplates')"
            class="h-[400px] flex flex-col items-center justify-center"
          />
        </a-col>
      </a-row>
    </div>
  </a-spin>
</template>

<style scoped></style>
