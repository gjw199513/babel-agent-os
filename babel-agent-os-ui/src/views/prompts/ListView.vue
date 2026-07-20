<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import moment from 'moment'
import { Message, Modal, type FormInstance, type ValidatedError } from '@arco-design/web-vue'
import type { Prompt, PromptReferenceUsage, PromptRequest, PromptStatus, PromptVersion } from '@/models/prompt'
import { usePromptActions, usePromptDetail, usePrompts, useSavePrompt } from '@/hooks/use-prompt'
import WorkbenchListToolbar from '@/components/workbench/WorkbenchListToolbar.vue'
import WorkbenchAssetCard from '@/components/workbench/WorkbenchAssetCard.vue'
import WorkbenchAddCard from '@/components/workbench/WorkbenchAddCard.vue'
import WorkbenchListHeader from '@/components/workbench/WorkbenchListHeader.vue'
import { openRouteInNewTab } from '@/utils/open-in-new-tab'

type DiffStatus = 'added' | 'removed' | 'modified' | 'unchanged'

type MarkdownSection = {
  key: string
  title: string
  level: number
  content: string
  hasHeading: boolean
}

type VersionColumn = {
  version: PromptVersion
  sections: Map<string, MarkdownSection>
}

type DiffSectionRow = {
  key: string
  title: string
  level: number
  hasHeading: boolean
  cells: Array<{
    versionId: string
    content: string
    status: DiffStatus
  }>
}

const MAX_DIFF_VERSIONS = 4

const router = useRouter()
const route = useRoute()
const isDetailRoute = computed(() => Boolean(route.params.prompt_id))
const { t } = useI18n()
const { loading, prompts, loadPrompts } = usePrompts()
const { loading: detailLoading, prompt, versions, loadPrompt } = usePromptDetail()
const { loading: saveLoading, handleSavePrompt } = useSavePrompt()
const { loading: actionLoading, handleArchivePrompt, handleCommitVersion, handleSaveDraft, handleSetDefaultVersion } = usePromptActions()

const selectedPromptId = ref('')
const searchWord = ref('')
const editorContent = ref('')
const modalVisible = ref(false)
const diffDrawerVisible = ref(false)
const diffExpanded = ref(false)
const formRef = ref<FormInstance>()
const editingPromptId = ref('')
const tagsInput = ref('')
const commitMessage = ref('')
const selectedDiffVersionIds = ref<string[]>([])
const selectedCategoryId = ref('')
const toolbarRef = ref<InstanceType<typeof WorkbenchListToolbar>>()
const categoryAssetIds = ref<string[] | null>(null)
const visiblePrompts = computed(() => categoryAssetIds.value === null ? prompts.value : prompts.value.filter((item) => categoryAssetIds.value?.includes(item.id)))
const setCategoryFilter = (assetIds: string[] | null) => { categoryAssetIds.value = assetIds }
const openPromptInNewTab = (promptId: string) => openRouteInNewTab(router, {
  name: 'prompts-detail',
  params: { prompt_id: promptId },
})

const form = reactive<PromptRequest>({
  name: '',
  description: '',
  tags: [],
  draft_content: '',
  status: 'draft',
})

const currentPrompt = computed(() => prompt.value)
const defaultVersion = computed(() => versions.value.find((item) => item.is_default))
const promptReferences = computed(() => currentPrompt.value?.references || [])
const staleReferenceCount = computed(() =>
  promptReferences.value.filter((item) => item.is_latest_default === false).length,
)
const statusLabel = (status: PromptStatus) => {
  if (status === 'published') return t('promptManager.statusPublished')
  if (status === 'archived') return t('promptManager.statusArchived')
  return t('promptManager.statusDraft')
}

const statusColor = (status: PromptStatus) => {
  if (status === 'published') return 'green'
  if (status === 'archived') return 'gray'
  return 'blue'
}

const openReference = (reference: PromptReferenceUsage) => {
  if (reference.type === 'app') {
    openRouteInNewTab(router, {
      name: reference.scope === 'published' ? 'space-chat-services-published' : 'space-chat-services-detail',
      params: { chat_service_id: reference.id },
    })
    return
  }
  if (reference.type === 'workflow') {
    openRouteInNewTab(router, {
      name: 'space-workflows-detail',
      params: { workflow_id: reference.id },
      query: reference.node_id ? { node_id: reference.node_id } : undefined,
    })
  }
}

const parseMarkdownSections = (content: string): MarkdownSection[] => {
  const lines = content.split('\n')
  const sections: MarkdownSection[] = []
  const headingCounts = new Map<string, number>()
  let currentTitle = ''
  let currentLevel = 0
  let currentLines: string[] = []
  let currentHasHeading = false

  const pushSection = (force = false) => {
    const sectionContent = currentLines.join('\n').trim()
    if (!sectionContent && !force) return
    const baseKey = `${currentLevel}:${currentTitle || 'plain'}`
    const occurrence = (headingCounts.get(baseKey) || 0) + 1
    headingCounts.set(baseKey, occurrence)
    sections.push({
      key: `${baseKey}:${occurrence}`,
      title: currentTitle,
      level: currentLevel,
      content: sectionContent,
      hasHeading: currentHasHeading,
    })
  }

  lines.forEach((line) => {
    const heading = line.match(/^(#{1,6})\s+(.+?)\s*$/)
    if (heading) {
      pushSection()
      currentLevel = heading[1].length
      currentTitle = heading[2]
      currentLines = []
      currentHasHeading = true
      return
    }
    currentLines.push(line)
  })
  pushSection(currentHasHeading)

  if (sections.length === 0 && content.trim()) {
    sections.push({
      key: '0:plain:1',
      title: '',
      level: 0,
      content: content.trim(),
      hasHeading: false,
    })
  }

  return sections
}

const selectedDiffVersions = computed(() =>
  selectedDiffVersionIds.value
    .map((id) => versions.value.find((version) => version.id === id))
    .filter(Boolean) as PromptVersion[],
)

const diffColumns = computed<VersionColumn[]>(() =>
  selectedDiffVersions.value.map((version) => ({
    version,
    sections: new Map(parseMarkdownSections(version.content).map((section) => [section.key, section])),
  })),
)

const diffRows = computed<DiffSectionRow[]>(() => {
  const order: MarkdownSection[] = []
  const seen = new Set<string>()

  diffColumns.value.forEach((column) => {
    column.sections.forEach((section, key) => {
      if (seen.has(key)) return
      seen.add(key)
      order.push(section)
    })
  })

  return order.map((section) => ({
    key: section.key,
    title: section.title,
    level: section.level,
    hasHeading: section.hasHeading,
    cells: diffColumns.value.map((column, index) => {
      const current = column.sections.get(section.key)
      const previous = index > 0 ? diffColumns.value[index - 1].sections.get(section.key) : undefined
      let status: DiffStatus = 'unchanged'

      if (index > 0) {
        if (current && !previous) status = 'added'
        else if (!current && previous) status = 'removed'
        else if ((current?.content || '') !== (previous?.content || '')) status = 'modified'
      }

      return {
        versionId: column.version.id,
        content: current?.content || '',
        status,
      }
    }),
  }))
})

const diffSummary = computed(() =>
  diffRows.value.reduce(
    (summary, row) => {
      row.cells.forEach((cell) => {
        summary[cell.status] += 1
      })
      return summary
    },
    { added: 0, removed: 0, modified: 0, unchanged: 0 } as Record<DiffStatus, number>,
  ),
)

const diffDrawerWidth = computed(() => (diffExpanded.value ? 'calc(100vw - 32px)' : '1180px'))

const diffColumnGridStyle = computed(() => ({
  gridTemplateColumns: `repeat(${Math.max(selectedDiffVersions.value.length, 1)}, minmax(280px, 1fr))`,
}))

const diffCellClass = (status: DiffStatus) => {
  if (status === 'added') return 'border-emerald-200 bg-emerald-50 text-emerald-950'
  if (status === 'removed') return 'border-rose-200 bg-rose-50 text-rose-950'
  if (status === 'modified') return 'border-amber-200 bg-amber-50 text-amber-950'
  return 'border-gray-200 bg-white text-gray-800'
}

const addDiffVersion = () => {
  const candidate = versions.value.find((version) => !selectedDiffVersionIds.value.includes(version.id))
  if (!candidate) return
  if (selectedDiffVersionIds.value.length >= MAX_DIFF_VERSIONS) {
    Message.warning(t('promptManager.diffMaxVersions', { count: MAX_DIFF_VERSIONS }))
    return
  }
  selectedDiffVersionIds.value.push(candidate.id)
}

const removeDiffVersion = (index: number) => {
  if (selectedDiffVersionIds.value.length <= 2) {
    Message.warning(t('promptManager.diffMinVersions'))
    return
  }
  selectedDiffVersionIds.value.splice(index, 1)
}

const updateDiffVersion = (value: string, index: number) => {
  if (selectedDiffVersionIds.value.includes(value)) {
    Message.warning(t('promptManager.diffDuplicateVersion'))
    return
  }
  selectedDiffVersionIds.value[index] = value
}

const resetForm = () => {
  editingPromptId.value = ''
  tagsInput.value = ''
  form.name = ''
  form.description = ''
  form.tags = []
  form.draft_content = ''
  form.status = 'draft'
}

const openCreateModal = () => {
  resetForm()
  modalVisible.value = true
}

const openEditModal = (record: Prompt) => {
  editingPromptId.value = record.id
  form.name = record.name
  form.description = record.description
  form.tags = [...(record.tags || [])]
  form.draft_content = record.draft_content
  form.status = record.status
  tagsInput.value = (record.tags || []).join(', ')
  modalVisible.value = true
}

const reloadPrompts = async () => {
  await loadPrompts({
    search_word: searchWord.value,
  })
  if (isDetailRoute.value) {
    await selectPrompt(String(route.params.prompt_id || ''))
  } else {
    selectedPromptId.value = ''
    prompt.value = null
    versions.value = []
    editorContent.value = ''
  }
}

const selectPrompt = async (promptId: string) => {
  selectedPromptId.value = promptId
  const detail = await loadPrompt(promptId)
  editorContent.value = detail?.draft_content || ''
}

const submitPrompt = async ({ errors }: { errors: Record<string, ValidatedError> | undefined }) => {
  if (errors) return
  const tags = tagsInput.value
    .split(',')
    .map((item) => item.trim())
    .filter(Boolean)
  const saved = await handleSavePrompt(editingPromptId.value, {
    name: form.name,
    description: form.description,
    tags,
    draft_content: form.draft_content || '',
    status: form.status,
  })
  Message.success(editingPromptId.value ? t('promptManager.updateSuccess') : t('promptManager.createSuccess'))
  modalVisible.value = false
  await reloadPrompts()
  if (isDetailRoute.value) await selectPrompt(saved.id)
  else openPromptInNewTab(saved.id)
}

const saveDraft = async () => {
  if (!currentPrompt.value) return
  await handleSaveDraft(currentPrompt.value.id, editorContent.value)
  Message.success(t('promptManager.saveDraftSuccess'))
  await selectPrompt(currentPrompt.value.id)
  await reloadPrompts()
}

const commitVersion = async () => {
  if (!currentPrompt.value) return
  await handleCommitVersion(currentPrompt.value.id, {
    content: editorContent.value,
    commit_message: commitMessage.value,
    set_default: true,
  })
  Message.success(t('promptManager.commitSuccess'))
  commitMessage.value = ''
  await selectPrompt(currentPrompt.value.id)
  await reloadPrompts()
}

const setDefaultVersion = async (version: PromptVersion) => {
  if (!currentPrompt.value) return
  await handleSetDefaultVersion(currentPrompt.value.id, version.id)
  Message.success(t('promptManager.defaultSuccess'))
  await selectPrompt(currentPrompt.value.id)
  await reloadPrompts()
}

const archiveCurrentPrompt = async () => {
  if (!currentPrompt.value) return
  Modal.warning({
    title: t('promptManager.archiveTitle'),
    content: t('promptManager.archiveContent'),
    hideCancel: false,
    onOk: async () => {
      await handleArchivePrompt(currentPrompt.value!.id)
      Message.success(t('promptManager.archiveSuccess'))
      selectedPromptId.value = ''
      prompt.value = null
      versions.value = []
      editorContent.value = ''
      await reloadPrompts()
    },
  })
}

const copyDefaultVersion = async () => {
  if (!defaultVersion.value) return
  await navigator.clipboard.writeText(defaultVersion.value.content)
  Message.success(t('common.copySuccess'))
}

const openDiffDrawer = async () => {
  if (!currentPrompt.value || versions.value.length < 2) return
  selectedDiffVersionIds.value = versions.value.slice(0, Math.min(2, MAX_DIFF_VERSIONS)).map((version) => version.id)
  diffExpanded.value = false
  diffDrawerVisible.value = true
}

onMounted(async () => {
  await reloadPrompts()
})

watch(
  () => route.params.prompt_id,
  async (promptId) => {
    if (promptId) await reloadPrompts()
  },
)
</script>

<template>
  <div :class="['prompt-manager-page flex h-full min-h-0 w-full', { 'workbench-list-page': !isDetailRoute, 'prompt-manager-page--detail': isDetailRoute }]">
    <aside v-if="!isDetailRoute" class="prompt-library-panel flex min-w-0 flex-1 flex-col">
      <WorkbenchListHeader
        :title="t('promptManager.title')"
        :description="t('promptManager.subtitle')"
        :eyebrow="t('nav.assets')"
        icon="icon-file"
      >
        <template #actions>
          <a-button type="primary" size="small" @click="openCreateModal">
            <template #icon>
              <icon-plus />
            </template>
            {{ t('common.create') }}
          </a-button>
        </template>
      </WorkbenchListHeader>
      <WorkbenchListToolbar
        ref="toolbarRef"
        v-model="selectedCategoryId"
        :assets="prompts.map((item) => ({ id: item.id, name: item.name }))"
        asset-type="prompt"
        :search-value="searchWord"
        :search-placeholder="t('promptManager.searchPlaceholder')"
        :empty="visiblePrompts.length === 0"
        @update:search-value="searchWord = $event"
        @search="reloadPrompts"
        @filter="setCategoryFilter"
      />

      <a-spin :loading="loading" class="workbench-list-content">
        <div class="prompt-card-grid workbench-list-grid">
          <WorkbenchAssetCard
            v-for="item in visiblePrompts"
            :key="item.id"
            :name="item.name"
            :description="item.description || t('promptManager.noDescription')"
            :meta="`${t('promptManager.versionCount', { count: item.version_count })} · 引用 ${item.reference_count || 0}`"
            :status="statusLabel(item.status)"
            :status-color="statusColor(item.status)"
            open-mode="new-tab"
            @open="openPromptInNewTab(item.id)"
          >
            <template #footer>
              <span>{{ moment(item.updated_at * 1000).format('MM-DD') }}</span>
            </template>
          </WorkbenchAssetCard>
          <WorkbenchAddCard
            v-if="selectedCategoryId"
            title="添加 Prompt"
            @click="toolbarRef?.openCategoryContentPicker()"
          />
        </div>
        <a-empty v-if="!loading && visiblePrompts.length === 0 && !selectedCategoryId" class="mt-12" :description="t('promptManager.empty')" />
      </a-spin>
    </aside>

    <main v-if="isDetailRoute" class="min-w-0 flex-1 overflow-hidden">
      <a-spin :loading="detailLoading" class="h-full w-full min-w-0">
        <div v-if="currentPrompt" class="flex h-full min-h-0 w-full min-w-0 flex-col">
          <div class="border-b border-gray-200 bg-white px-6 py-5">
            <div class="flex items-start justify-between gap-6">
            <div class="min-w-0">
              <div class="flex items-center gap-2">
                <div class="truncate text-lg font-medium text-gray-900">{{ currentPrompt.name }}</div>
                <a-tag :color="statusColor(currentPrompt.status)">{{ statusLabel(currentPrompt.status) }}</a-tag>
              </div>
              <div class="mt-1 flex flex-wrap items-center gap-2 text-xs text-gray-500">
                <span>{{ currentPrompt.description || t('promptManager.noDescription') }}</span>
                <a-tag v-for="tag in currentPrompt.tags" :key="tag" size="small">{{ tag }}</a-tag>
              </div>
              <div class="mt-4 flex flex-wrap items-center gap-3 text-xs text-gray-500">
                <div class="rounded-md bg-gray-100 px-3 py-1.5">版本 {{ currentPrompt.version_count }}</div>
                <div class="rounded-md bg-gray-100 px-3 py-1.5">引用 {{ currentPrompt.reference_count }}</div>
                <div v-if="defaultVersion" class="rounded-md bg-emerald-50 px-3 py-1.5 text-emerald-700">
                  默认 v{{ defaultVersion.version_number }}
                </div>
                <div v-if="staleReferenceCount" class="rounded-md bg-amber-50 px-3 py-1.5 text-amber-700">
                  {{ staleReferenceCount }} 处引用不是最新默认版本
                </div>
              </div>
            </div>
            <a-space>
              <a-button @click="openEditModal(currentPrompt)">
                <template #icon>
                  <icon-edit />
                </template>
                {{ t('common.edit') }}
              </a-button>
              <a-button :disabled="!defaultVersion" @click="copyDefaultVersion">
                <template #icon>
                  <icon-copy />
                </template>
                {{ t('promptManager.copyDefault') }}
              </a-button>
              <a-button status="danger" @click="archiveCurrentPrompt">
                <template #icon>
                  <icon-archive />
                </template>
                {{ t('promptManager.archive') }}
              </a-button>
            </a-space>
            </div>
          </div>

          <div class="grid min-h-0 w-full min-w-0 flex-1 grid-cols-[minmax(640px,1fr)_minmax(360px,28vw)]">
            <section class="flex min-h-0 flex-col border-r border-gray-200 bg-white">
              <div class="flex items-center justify-between border-b border-gray-200 px-6 py-3">
                <div class="text-sm font-medium text-gray-900">{{ t('promptManager.draft') }}</div>
                <a-space>
                  <a-button :loading="actionLoading" @click="saveDraft">{{ t('promptManager.saveDraft') }}</a-button>
                  <a-button type="primary" :loading="actionLoading" @click="commitVersion">
                    {{ t('promptManager.commitVersion') }}
                  </a-button>
                </a-space>
              </div>
              <div class="min-h-0 flex-1 p-4">
                <a-textarea
                  v-model="editorContent"
                  class="h-full font-mono text-sm"
                  :auto-size="false"
                  :placeholder="t('promptManager.editorPlaceholder')"
                />
              </div>
              <div class="border-t border-gray-200 bg-gray-50 px-6 py-3">
                <a-input
                  v-model="commitMessage"
                  :placeholder="t('promptManager.commitPlaceholder')"
                  allow-clear
                />
              </div>
            </section>

            <aside class="min-h-0 overflow-auto bg-gray-50">
              <div class="border-b border-gray-200 bg-white px-5 py-4">
                <div class="flex items-center justify-between">
                  <div class="text-sm font-medium text-gray-900">被引用位置</div>
                  <a-tag size="small">{{ promptReferences.length }}</a-tag>
                </div>
                <div v-if="promptReferences.length" class="mt-3 space-y-2">
                  <button
                    v-for="reference in promptReferences"
                    :key="`${reference.type}-${reference.scope}-${reference.id}-${reference.node_id || ''}`"
                    type="button"
                    class="block w-full rounded-md border border-gray-200 bg-gray-50 px-3 py-2 text-left transition hover:border-blue-300 hover:bg-blue-50 focus:outline-none focus:ring-2 focus:ring-blue-200"
                    @click="openReference(reference)"
                  >
                    <div class="flex items-center justify-between gap-2">
                      <div class="min-w-0 truncate text-xs font-medium text-gray-800">
                        {{ reference.name }}
                      </div>
                      <a-tag size="small" :color="reference.type === 'app' ? 'blue' : 'purple'">
                        {{ reference.type === 'app' ? '对话式服务' : '工作流' }}
                      </a-tag>
                    </div>
                    <div class="mt-1 flex items-center justify-between text-xs text-gray-500">
                      <span>{{ reference.scope === 'published' ? '发布版' : '草稿' }}</span>
                      <span :class="reference.is_latest_default === false ? 'text-amber-600' : ''">
                        v{{ reference.version_number || '-' }}
                      </span>
                    </div>
                    <div v-if="reference.node_title" class="mt-1 truncate text-xs text-gray-400">
                      节点：{{ reference.node_title }}
                    </div>
                  </button>
                </div>
                <a-empty v-else class="mt-3" description="暂无引用" />
              </div>
              <div class="border-b border-gray-200 bg-white px-5 py-4">
                <div class="flex items-center justify-between">
                  <div class="text-sm font-medium text-gray-900">{{ t('promptManager.versions') }}</div>
                  <a-button size="small" :disabled="versions.length < 2" @click="openDiffDrawer">
                    <template #icon>
                      <icon-code />
                    </template>
                    {{ t('promptManager.diff') }}
                  </a-button>
                </div>
                <div class="mt-2 text-xs text-gray-500">{{ t('promptManager.versionHint') }}</div>
              </div>
              <div class="space-y-3 p-4">
                <div
                  v-for="version in versions"
                  :key="version.id"
                  class="rounded-lg border border-gray-200 bg-white p-4"
                >
                  <div class="flex items-center justify-between">
                    <div class="font-medium text-gray-900">v{{ version.version_number }}</div>
                    <a-tag v-if="version.is_default" color="green">{{ t('promptManager.defaultVersion') }}</a-tag>
                  </div>
                  <div class="mt-2 line-clamp-2 text-xs leading-5 text-gray-500">
                    {{ version.commit_message || t('promptManager.noCommitMessage') }}
                  </div>
                  <div class="mt-3 flex items-center justify-between text-xs text-gray-400">
                    <span>{{ moment(version.created_at * 1000).format('YYYY-MM-DD HH:mm') }}</span>
                    <a-button
                      v-if="!version.is_default"
                      type="text"
                      size="mini"
                      @click="setDefaultVersion(version)"
                    >
                      {{ t('promptManager.setDefault') }}
                    </a-button>
                  </div>
                </div>
                <a-empty v-if="versions.length === 0" :description="t('promptManager.emptyVersions')" />
              </div>
            </aside>
          </div>
        </div>

        <div v-else class="flex h-full items-center justify-center">
          <a-empty :description="t('promptManager.emptySelect')">
            <a-button type="primary" @click="openCreateModal">{{ t('promptManager.createFirst') }}</a-button>
          </a-empty>
        </div>
      </a-spin>
    </main>

    <a-modal
      v-model:visible="modalVisible"
      :title="editingPromptId ? t('promptManager.edit') : t('promptManager.create')"
      :ok-loading="saveLoading"
      :width="640"
      @before-ok="
        async (done) => {
          const errors = await formRef?.validate()
          await submitPrompt({ errors })
          done(!modalVisible)
        }
      "
      @cancel="resetForm"
    >
      <a-form ref="formRef" :model="form" layout="vertical">
        <a-form-item
          field="name"
          :label="t('promptManager.name')"
          :rules="[{ required: true, message: t('promptManager.nameRequired') }]"
        >
          <a-input v-model="form.name" :placeholder="t('promptManager.namePlaceholder')" />
        </a-form-item>
        <a-form-item field="description" :label="t('promptManager.description')">
          <a-textarea v-model="form.description" :auto-size="{ minRows: 3, maxRows: 5 }" />
        </a-form-item>
        <a-form-item field="tags" :label="t('promptManager.tags')">
          <a-input v-model="tagsInput" :placeholder="t('promptManager.tagsPlaceholder')" />
        </a-form-item>
      </a-form>
    </a-modal>

    <a-drawer v-if="isDetailRoute"
      v-model:visible="diffDrawerVisible"
      :title="t('promptManager.diff')"
      :width="diffDrawerWidth"
      unmount-on-close
    >
      <div class="flex h-full min-h-0 flex-col gap-4">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div class="flex flex-wrap items-center gap-2">
            <a-tag color="green">{{ t('promptManager.added') }} {{ diffSummary.added }}</a-tag>
            <a-tag color="red">{{ t('promptManager.removed') }} {{ diffSummary.removed }}</a-tag>
            <a-tag color="orange">{{ t('promptManager.modified') }} {{ diffSummary.modified }}</a-tag>
            <a-tag>{{ t('promptManager.unchanged') }} {{ diffSummary.unchanged }}</a-tag>
          </div>
          <a-space>
            <a-button
              size="small"
              :disabled="selectedDiffVersionIds.length >= MAX_DIFF_VERSIONS || selectedDiffVersionIds.length >= versions.length"
              @click="addDiffVersion"
            >
              <template #icon>
                <icon-plus />
              </template>
              {{ t('promptManager.addCompareVersion') }}
            </a-button>
            <a-button size="small" @click="diffExpanded = !diffExpanded">
              <template #icon>
                <icon-fullscreen />
              </template>
              {{ diffExpanded ? t('promptManager.exitExpanded') : t('promptManager.expandCompare') }}
            </a-button>
          </a-space>
        </div>

        <div class="grid gap-3" :style="diffColumnGridStyle">
          <div v-for="(versionId, index) in selectedDiffVersionIds" :key="`${versionId}-${index}`" class="flex items-center gap-2">
            <a-select
              :model-value="versionId"
              class="min-w-0 flex-1"
              @change="(value) => updateDiffVersion(String(value), index)"
            >
              <a-option v-for="version in versions" :key="version.id" :value="version.id">
                v{{ version.version_number }}
              </a-option>
            </a-select>
            <a-button
              v-if="selectedDiffVersionIds.length > 2"
              size="small"
              status="danger"
              @click="removeDiffVersion(index)"
            >
              <template #icon>
                <icon-delete />
              </template>
            </a-button>
          </div>
        </div>

        <div class="min-h-0 flex-1 overflow-auto rounded-lg border border-gray-200 bg-gray-50">
          <div class="sticky top-0 z-10 grid gap-0 border-b border-gray-200 bg-white" :style="diffColumnGridStyle">
            <div
              v-for="version in selectedDiffVersions"
              :key="version.id"
              class="border-r border-gray-200 px-4 py-3 last:border-r-0"
            >
              <div class="flex items-center justify-between gap-2">
                <div class="text-sm font-semibold text-gray-900">v{{ version.version_number }}</div>
                <a-tag v-if="version.is_default" color="green" size="small">{{ t('promptManager.defaultVersion') }}</a-tag>
              </div>
              <div class="mt-1 line-clamp-1 text-xs text-gray-500">
                {{ version.commit_message || t('promptManager.noCommitMessage') }}
              </div>
            </div>
          </div>

          <div v-if="diffRows.length" class="divide-y divide-gray-200">
            <div v-for="row in diffRows" :key="row.key" class="grid gap-0" :style="diffColumnGridStyle">
              <div
                v-for="cell in row.cells"
                :key="`${row.key}-${cell.versionId}`"
                class="min-h-[160px] border-r p-4 last:border-r-0"
                :class="diffCellClass(cell.status)"
              >
                <div class="mb-3 flex items-start justify-between gap-3">
                  <div class="min-w-0">
                    <div v-if="row.hasHeading" class="text-sm font-semibold text-gray-900">
                      {{ row.title }}
                    </div>
                  </div>
                  <a-tag size="small" :color="cell.status === 'added' ? 'green' : cell.status === 'removed' ? 'red' : cell.status === 'modified' ? 'orange' : undefined">
                    {{ t(`promptManager.${cell.status}`) }}
                  </a-tag>
                </div>
                <pre v-if="cell.content" class="whitespace-pre-wrap break-words font-mono text-xs leading-6">{{ cell.content }}</pre>
              </div>
            </div>
          </div>
          <a-empty v-else class="py-16" :description="t('promptManager.emptyVersions')" />
        </div>
      </div>
    </a-drawer>
  </div>
</template>

<style scoped>
.prompt-manager-page :deep(.arco-spin),
.prompt-manager-page :deep(.arco-spin-children) {
  width: 100%;
  height: 100%;
  min-width: 0;
}

.prompt-card-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 20px;
}

.prompt-asset-card {
  display: flex;
  min-height: 184px;
  flex-direction: column;
  gap: 9px;
  padding: 14px;
  border: 1px solid color-mix(in srgb, var(--app-primary) 12%, var(--app-border));
  border-radius: 14px;
  background: var(--app-surface);
  color: var(--app-text);
  text-align: left;
  cursor: pointer;
  box-shadow: 0 6px 18px rgb(15 23 42 / 4%);
  transition: border-color 160ms ease, box-shadow 160ms ease, transform 160ms ease;
}

.prompt-asset-card:hover,
.prompt-asset-card--active {
  border-color: color-mix(in srgb, var(--app-primary) 48%, var(--app-border));
  box-shadow: 0 12px 24px rgb(15 23 42 / 9%);
  transform: translateY(-1px);
}

.prompt-asset-card__top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 8px;
}

.prompt-asset-card__name {
  overflow: hidden;
  font-size: 14px;
  font-weight: 700;
  line-height: 20px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.prompt-asset-card__description {
  display: -webkit-box;
  overflow: hidden;
  color: var(--app-text-muted);
  font-size: 12px;
  line-height: 18px;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.prompt-asset-card__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 10px;
  margin-top: auto;
  color: var(--app-text-subtle);
  font-size: 11px;
}

</style>
