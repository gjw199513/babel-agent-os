<script setup lang="ts">
import { useUpdateDraftChatServiceConfig } from '@/hooks/use-chat-service'
import { useOptimizePrompt } from '@/hooks/use-ai'
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { Message } from '@arco-design/web-vue'
import { getPromptVersions } from '@/services/prompt'
import { usePrompts } from '@/hooks/use-prompt'
import type { PromptReference, PromptVersion } from '@/models/prompt'
import { LocalCacheNamespace, localCache } from '@/utils/local-cache'

// 1.定义自定义组件所需数据
const props = defineProps({
  chat_service_id: { type: String, required: true },
  preset_prompt: { type: String, default: '', required: true },
  prompt_reference: { type: Object, default: () => ({ enabled: false, prompt_id: '', version_id: '' }) },
})
const emits = defineEmits(['update:preset_prompt', 'update:prompt_reference'])
const optimizeTriggerVisible = ref(false)
const referenceModalVisible = ref(false)
const origin_prompt = ref('')
const selectedPromptId = ref('')
const selectedPromptVersions = ref<PromptVersion[]>([])
const undoStack = ref<PromptHistoryState[]>([])
const redoStack = ref<PromptHistoryState[]>([])
const { t } = useI18n()
const { handleUpdateDraftChatServiceConfig } = useUpdateDraftChatServiceConfig()
const { loading, optimize_prompt, handleOptimizePrompt } = useOptimizePrompt()
const { prompts, loadPrompts } = usePrompts()

type PromptHistoryState = {
  preset_prompt: string
  prompt_reference: PromptReference
}

type PromptHistoryCache = {
  undoStack: PromptHistoryState[]
  redoStack: PromptHistoryState[]
}

const HISTORY_LIMIT = 80
const historyCacheKey = computed(() => `chat-service:${props.chat_service_id}:preset-prompt-history`)

const availablePrompts = computed(() =>
  prompts.value.filter((prompt) => prompt.status !== 'archived' && prompt.default_version_id),
)

const selectedPrompt = computed(() =>
  availablePrompts.value.find((prompt) => prompt.id === selectedPromptId.value),
)

const selectedDefaultVersion = computed(() =>
  selectedPromptVersions.value.find((version) => version.is_default),
)

const currentReferenceName = computed(() => {
  if (!props.prompt_reference?.enabled) return ''
  return props.prompt_reference?.prompt_name || selectedPrompt.value?.name || t('prompt.selectedPrompt')
})

const currentHistoryState = (): PromptHistoryState => ({
  preset_prompt: props.preset_prompt,
  prompt_reference: { ...(props.prompt_reference || { enabled: false, prompt_id: '', version_id: '' }) } as PromptReference,
})

const isSameHistoryState = (a?: PromptHistoryState, b?: PromptHistoryState) => {
  if (!a || !b) return false
  return (
    a.preset_prompt === b.preset_prompt &&
    JSON.stringify(a.prompt_reference || {}) === JSON.stringify(b.prompt_reference || {})
  )
}

const persistPromptHistory = async () => {
  await localCache.set<PromptHistoryCache>(
    LocalCacheNamespace.uiState,
    historyCacheKey.value,
    {
      undoStack: undoStack.value,
      redoStack: redoStack.value,
    },
    {
      scope: `chat-service:${props.chat_service_id}`,
      schemaVersion: 1,
    },
  )
}

const restorePromptHistory = async () => {
  const cache = await localCache.get<PromptHistoryCache>(LocalCacheNamespace.uiState, historyCacheKey.value)
  undoStack.value = cache?.undoStack || []
  redoStack.value = cache?.redoStack || []
}

const pushPromptHistoryState = (state = currentHistoryState()) => {
  if (isSameHistoryState(undoStack.value[undoStack.value.length - 1], state)) return
  undoStack.value = [...undoStack.value, state].slice(-HISTORY_LIMIT)
  redoStack.value = []
  void persistPromptHistory()
}

const applyPromptHistoryState = async (state: PromptHistoryState) => {
  emits('update:preset_prompt', state.preset_prompt)
  emits('update:prompt_reference', state.prompt_reference)
  selectedPromptId.value = String(state.prompt_reference?.prompt_id || '')
  await handleUpdateDraftChatServiceConfig(props.chat_service_id, {
    preset_prompt: state.preset_prompt,
    prompt_reference: state.prompt_reference,
  })
}

const handleUndoPresetPrompt = async () => {
  const previous = undoStack.value[undoStack.value.length - 1]
  if (!previous) return

  const current = currentHistoryState()
  undoStack.value = undoStack.value.slice(0, -1)
  if (!isSameHistoryState(previous, current)) {
    redoStack.value = [...redoStack.value, current].slice(-HISTORY_LIMIT)
  }
  await applyPromptHistoryState(previous)
  await persistPromptHistory()
}

const handleRedoPresetPrompt = async () => {
  const next = redoStack.value[redoStack.value.length - 1]
  if (!next) return

  const current = currentHistoryState()
  redoStack.value = redoStack.value.slice(0, -1)
  if (!isSameHistoryState(next, current)) {
    undoStack.value = [...undoStack.value, current].slice(-HISTORY_LIMIT)
  }
  await applyPromptHistoryState(next)
  await persistPromptHistory()
}

const handlePresetPromptKeydown = async (event: KeyboardEvent) => {
  const isModifierPressed = event.metaKey || event.ctrlKey
  if (!isModifierPressed) return

  const key = event.key.toLowerCase()
  if (key === 'z' && event.shiftKey) {
    event.preventDefault()
    await handleRedoPresetPrompt()
    return
  }
  if (key === 'z') {
    event.preventDefault()
    await handleUndoPresetPrompt()
    return
  }
  if (key === 'y') {
    event.preventDefault()
    await handleRedoPresetPrompt()
  }
}

const handlePresetPromptInput = (value: string) => {
  if (value === props.preset_prompt) return
  pushPromptHistoryState()
  emits('update:preset_prompt', value)
}

const loadSelectedPromptVersions = async () => {
  selectedPromptVersions.value = []
  if (!selectedPromptId.value) return
  const versionResp = await getPromptVersions(selectedPromptId.value)
  selectedPromptVersions.value = versionResp.data
}

const openPromptReferenceModal = async () => {
  if (prompts.value.length === 0) {
    await loadPrompts({ status: 'published' })
  }
  selectedPromptId.value = String(props.prompt_reference?.prompt_id || selectedPromptId.value || availablePrompts.value[0]?.id || '')
  await loadSelectedPromptVersions()
  referenceModalVisible.value = true
}

const handleSelectPrompt = async (promptId: string) => {
  selectedPromptId.value = promptId
  await loadSelectedPromptVersions()
}

const handleUsePromptReference = async () => {
  if (!selectedPromptId.value) {
    Message.warning(t('prompt.selectPromptWarning'))
    return
  }
  const defaultVersion = selectedDefaultVersion.value
  if (!defaultVersion) {
    Message.warning(t('prompt.defaultVersionRequired'))
    return
  }
  pushPromptHistoryState()
  const promptReference = {
    enabled: true,
    prompt_id: selectedPromptId.value,
    version_id: defaultVersion.id,
    prompt_name: selectedPrompt.value?.name || '',
    version_number: defaultVersion.version_number,
  }
  emits('update:prompt_reference', promptReference)
  emits('update:preset_prompt', defaultVersion.content)
  await handleUpdateDraftChatServiceConfig(props.chat_service_id, {
    prompt_reference: promptReference,
    preset_prompt: defaultVersion.content,
  })
  referenceModalVisible.value = false
  Message.success(t('prompt.referenceApplied'))
}

// 2.定义替换预设prompt处理器
const handleReplacePresetPrompt = () => {
  // 2.1 检测优化prompt是否为空
  if (optimize_prompt.value.trim() === '') {
    Message.warning(t('prompt.emptyOptimizedPrompt'))
    return
  }

  pushPromptHistoryState()

  // 2.2 触发时间替换preset_prompt
  emits('update:preset_prompt', optimize_prompt.value)

  // 2.3 触发更新草稿配置函数
  handleUpdateDraftChatServiceConfig(props.chat_service_id, { preset_prompt: optimize_prompt.value })

  // 2.4 隐藏触发器
  optimizeTriggerVisible.value = false
}

// 3.提交优化prompt处理器
const handleSubmit = async () => {
  // 3.1 检测原始prompt是否为空
  if (origin_prompt.value.trim() === '') {
    Message.warning(t('prompt.emptyOriginPrompt'))
    return
  }

  // 3.2 发起请求获取数据
  await handleOptimizePrompt(origin_prompt.value)
}

onMounted(async () => {
  selectedPromptId.value = String(props.prompt_reference?.prompt_id || '')
  await loadPrompts({ status: 'published' })
  if (selectedPromptId.value) {
    await loadSelectedPromptVersions()
  }
  await restorePromptHistory()
})
</script>

<template>
  <div class="flex flex-col h-[calc(100vh-173px)]">
    <!-- 提示标题 -->
    <div class="prompt-preset-toolbar px-4">
      <div class="app-text prompt-preset-toolbar__title">{{ t('prompt.personaTitle') }}</div>
      <div class="prompt-preset-toolbar__actions">
        <a-tooltip :content="t('prompt.undoShortcut')">
          <a-button
            type="text"
            size="mini"
            shape="circle"
            class="prompt-icon-button"
            :disabled="undoStack.length === 0"
            @click="handleUndoPresetPrompt"
          >
            <template #icon>
              <icon-undo />
            </template>
          </a-button>
        </a-tooltip>
        <a-tooltip :content="t('prompt.redoShortcut')">
          <a-button
            type="text"
            size="mini"
            shape="circle"
            class="prompt-icon-button"
            :disabled="redoStack.length === 0"
            @click="handleRedoPresetPrompt"
          >
            <template #icon>
              <icon-redo />
            </template>
          </a-button>
        </a-tooltip>
        <a-button
          type="text"
          size="mini"
          class="prompt-reference-button"
          @click="openPromptReferenceModal"
        >
          <template #icon>
            <icon-link />
          </template>
          {{ t('prompt.referenceAsset') }}
        </a-button>
        <a-trigger
          v-model:popup-visible="optimizeTriggerVisible"
          :trigger="['click']"
          position="bl"
          :popup-translate="[0, 8]"
        >
          <a-tooltip :content="t('prompt.optimize')">
            <a-button type="text" size="mini" shape="circle" class="prompt-icon-button">
              <template #icon>
                <icon-sync />
              </template>
            </a-button>
          </a-tooltip>
          <template #content>
            <a-card class="rounded-lg w-[422px]">
              <div class="flex flex-col">
                <!-- 优化prompt -->
                <div v-if="optimize_prompt" class="mb-4 flex flex-col">
                  <div
                    class="max-h-[321px] overflow-scroll scrollbar-w-none mb-2 text-gray-700 whitespace-pre-line"
                  >
                    {{ optimize_prompt }}
                  </div>
                  <a-space v-if="!loading">
                    <a-button
                      size="small"
                      type="primary"
                      class="rounded-lg"
                      @click="handleReplacePresetPrompt"
                    >
                      {{ t('prompt.replace') }}
                    </a-button>
                    <a-button size="small" class="rounded-lg" @click="optimizeTriggerVisible = false">
                      {{ t('prompt.exit') }}
                    </a-button>
                  </a-space>
                </div>
                <!-- 底部输入框 -->
                <div class="">
                  <div
                    class="app-chat-composer h-[50px] flex items-center gap-2 px-4 flex-1 rounded-full"
                  >
                    <a-input
                      v-model="origin_prompt"
                      class="flex-1 app-chat-composer-input"
                      :placeholder="t('prompt.optimizePlaceholder')"
                      @press-enter="handleSubmit"
                    />
                    <a-button :loading="loading" type="text" shape="circle" @click="handleSubmit">
                      <template #icon>
                        <icon-send :size="16" class="!text-blue-700" />
                      </template>
                    </a-button>
                  </div>
                </div>
              </div>
            </a-card>
          </template>
        </a-trigger>
      </div>
    </div>
    <button
      v-if="props.prompt_reference?.enabled"
      type="button"
      class="prompt-reference-status mx-4 mt-2 mb-3"
      @click="openPromptReferenceModal"
    >
      <icon-link :size="14" />
      <span class="prompt-reference-status__label">{{ t('prompt.currentReference') }}</span>
      <span class="prompt-reference-status__name">{{ currentReferenceName }}</span>
    </button>
    <div v-else class="mb-3"></div>
    <!-- 输入框容器 -->
    <div class="flex-1">
      <a-textarea
        class="h-full resize-none !bg-transparent !border-0 text-gray-700 px-1 preset-prompt-textarea"
        :placeholder="t('prompt.presetPlaceholder')"
        :max-length="2000"
        show-word-limit
        :model-value="props.preset_prompt"
        @keydown="handlePresetPromptKeydown"
        @update:model-value="(value: any) => handlePresetPromptInput(String(value))"
        @blur="
          async () => {
            await handleUpdateDraftChatServiceConfig(props.chat_service_id, {
              preset_prompt: props.preset_prompt,
            })
          }
        "
      />
    </div>

    <a-modal
      v-model:visible="referenceModalVisible"
      :title="t('prompt.referenceAsset')"
      :width="860"
      :footer="false"
      modal-class="rounded-xl"
    >
      <div class="prompt-reference-picker">
        <aside class="prompt-reference-picker__list">
          <button
            v-for="prompt in availablePrompts"
            :key="prompt.id"
            type="button"
            class="prompt-reference-card"
            :class="{ 'is-active': prompt.id === selectedPromptId }"
            @click="handleSelectPrompt(prompt.id)"
          >
            <span class="prompt-reference-card__name">{{ prompt.name }}</span>
            <span class="prompt-reference-card__desc">
              {{ prompt.description || t('promptManager.noDescription') }}
            </span>
            <span class="prompt-reference-card__meta">
              {{ t('promptManager.versionCount', { count: prompt.version_count }) }}
            </span>
          </button>
          <a-empty
            v-if="availablePrompts.length === 0"
            :description="t('prompt.noPromptAssets')"
            class="py-10"
          />
        </aside>
        <section class="prompt-reference-picker__preview">
          <div class="mb-3 flex items-start justify-between gap-3">
            <div class="min-w-0">
              <div class="truncate text-base font-semibold text-gray-900">
                {{ selectedPrompt?.name || t('prompt.selectPromptAsset') }}
              </div>
              <div v-if="selectedDefaultVersion" class="mt-1 text-xs text-gray-500">
                {{ t('prompt.defaultVersion') }} v{{ selectedDefaultVersion.version_number }}
              </div>
            </div>
            <a-tag v-if="selectedDefaultVersion" color="green" size="small">
              {{ t('promptManager.defaultVersion') }}
            </a-tag>
          </div>
          <div v-if="selectedDefaultVersion" class="prompt-reference-preview-content">
            {{ selectedDefaultVersion.content }}
          </div>
          <a-empty
            v-else
            :description="t('prompt.defaultVersionRequired')"
            class="h-[360px] justify-center"
          />
        </section>
      </div>
      <div class="mt-5 flex justify-end gap-3">
        <a-button class="rounded-lg" @click="referenceModalVisible = false">
          {{ t('common.cancel') }}
        </a-button>
        <a-button
          type="primary"
          class="rounded-lg"
          :disabled="!selectedDefaultVersion"
          @click="handleUsePromptReference"
        >
          {{ t('prompt.applyReference') }}
        </a-button>
      </div>
    </a-modal>
  </div>
</template>

<style scoped>
.prompt-preset-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  min-width: 0;
}

.prompt-preset-toolbar__title {
  min-width: 0;
  flex: 1;
  white-space: nowrap;
  font-weight: 700;
  line-height: 1.25;
}

.prompt-preset-toolbar__actions {
  display: flex;
  min-width: 0;
  flex: 0 0 auto;
  align-items: center;
  justify-content: flex-end;
  gap: 4px;
}

.prompt-reference-status {
  display: inline-flex;
  width: calc(100% - 32px);
  align-items: center;
  gap: 5px;
  padding: 6px 9px;
  border: 0;
  border-radius: 8px;
  appearance: none;
  background: rgba(var(--primary-1), 0.5);
  color: var(--app-text-secondary, #6b7280);
  cursor: pointer;
  font: inherit;
  font-size: 12px;
  line-height: 1.4;
  text-align: left;
  transition:
    background-color 0.16s ease,
    color 0.16s ease;
}

.prompt-reference-status:hover {
  background: rgba(var(--primary-1), 0.82);
  color: var(--app-text, #111827);
}

.prompt-reference-status__label {
  flex: 0 0 auto;
}

.prompt-reference-status__name {
  min-width: 0;
  flex: 1;
  overflow: hidden;
  color: rgb(var(--primary-6));
  font-weight: 500;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.prompt-icon-button {
  flex: 0 0 auto;
  width: 30px;
  height: 30px;
  padding: 0;
  color: var(--app-text-secondary, #6b7280);
}

.prompt-icon-button:hover {
  background: var(--app-surface-muted, #f3f4f6);
  color: var(--app-text, #111827);
}

.prompt-reference-button {
  flex: 0 0 auto;
  height: 30px;
  padding: 0 9px;
  border-radius: 8px;
  color: var(--app-text, #111827);
  font-weight: 500;
}

.prompt-reference-button:hover {
  background: var(--app-surface-muted, #f3f4f6);
}

.preset-prompt-textarea {
  textarea {
    scrollbar-width: none;
  }
}

.prompt-reference-picker {
  display: grid;
  grid-template-columns: 280px minmax(0, 1fr);
  min-height: 440px;
  overflow: hidden;
  border: 1px solid var(--app-border, #e5e7eb);
  border-radius: 10px;
  background: var(--app-surface, #fff);
}

.prompt-reference-picker__list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 12px;
  overflow: auto;
  border-right: 1px solid var(--app-border, #e5e7eb);
  background: var(--app-surface-muted, #f8fafc);
}

.prompt-reference-card {
  display: flex;
  flex-direction: column;
  gap: 5px;
  width: 100%;
  padding: 12px;
  border: 1px solid transparent;
  border-radius: 8px;
  appearance: none;
  background: transparent;
  color: inherit;
  cursor: pointer;
  text-align: left;
  transition:
    border-color 0.16s ease,
    background-color 0.16s ease,
    box-shadow 0.16s ease;
}

.prompt-reference-card:hover,
.prompt-reference-card.is-active {
  border-color: rgb(var(--primary-5));
  background: var(--app-surface, #fff);
  box-shadow: 0 6px 16px rgba(46, 75, 180, 0.08);
}

.prompt-reference-card__name {
  overflow: hidden;
  color: var(--app-text, #111827);
  font-size: 14px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.prompt-reference-card__desc,
.prompt-reference-card__meta {
  overflow: hidden;
  color: var(--app-text-secondary, #6b7280);
  font-size: 12px;
  line-height: 1.4;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.prompt-reference-picker__preview {
  min-width: 0;
  padding: 18px;
  background: var(--app-surface, #fff);
}

.prompt-reference-preview-content {
  height: 364px;
  overflow: auto;
  padding: 14px;
  border: 1px solid var(--app-border, #e5e7eb);
  border-radius: 8px;
  background: var(--app-surface-muted, #f8fafc);
  color: var(--app-text, #111827);
  font-size: 13px;
  line-height: 1.7;
  white-space: pre-wrap;
}
</style>
