<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { Message, Modal } from '@arco-design/web-vue'
import {
  addChatServiceSkillFromAsset,
  deleteChatServiceSkill,
  getChatServiceSkills,
  uploadChatServiceSkill,
} from '@/services/chat-service-skill'
import { getSkills } from '@/services/skill'
import type { ChatServiceSkill } from '@/models/chat-service-skill'
import type { Skill } from '@/models/skill'
import { PAGINATION_MAX_PAGE_SIZE } from '@/models/base'
import { useUpdateDraftChatServiceConfig } from '@/hooks/use-chat-service'
import WorkbenchAssetVisual from '@/components/workbench/WorkbenchAssetVisual.vue'

type SkillReferenceMode = 'auto' | 'explicit'
type SkillModalTab = 'asset' | 'upload'

const props = defineProps<{
  chat_service_id: string
  skill_reference_mode: SkillReferenceMode
  skill_references: string[]
}>()

const emits = defineEmits<{
  (event: 'update:skill_reference_mode', value: SkillReferenceMode): void
  (event: 'update:skill_references', value: string[]): void
}>()

const rows = ref<ChatServiceSkill[]>([])
const assets = ref<Skill[]>([])
const selectedAssetIds = ref<string[]>([])
const uploadInput = ref<HTMLInputElement>()
const skillsModalVisible = ref(false)
const skillModalTab = ref<SkillModalTab>('asset')
const saveToAssets = ref(false)
const submitting = ref(false)
const { handleUpdateDraftChatServiceConfig } = useUpdateDraftChatServiceConfig()

const fixedSkills = computed(() => rows.value.filter((row) => row.source_type === 'local'))
const assetBindings = computed(() => rows.value.filter((row) => row.source_type === 'asset'))
const selectedAssets = computed(() =>
  assets.value.filter((asset) => selectedAssetIds.value.includes(asset.id)),
)
const isSkillActive = (row: ChatServiceSkill) =>
  row.source_type === 'local' ||
  props.skill_reference_mode === 'auto' ||
  props.skill_references.includes(row.id)

const modalTitle = '选择 Skill'
const modalDescription = '上传的 Skill 会固定保留；资产 Skill 可多选后统一保存。'

const load = async () => {
  rows.value = (await getChatServiceSkills(props.chat_service_id)).data.sort((left, right) => {
    if (left.source_type === right.source_type) return 0
    return left.source_type === 'local' ? -1 : 1
  })
  assets.value = (
    await getSkills({ current_page: 1, page_size: PAGINATION_MAX_PAGE_SIZE, status: 'draft' })
  ).data.list
}

const openSkillsModal = async () => {
  selectedAssetIds.value = []
  skillModalTab.value = 'asset'
  skillsModalVisible.value = true
  await load()
  selectedAssetIds.value = assetBindings.value
    .filter(
      (row) => props.skill_reference_mode === 'auto' || props.skill_references.includes(row.id),
    )
    .map((row) => row.source_asset_id)
    .filter((id): id is string => Boolean(id))
}

const resetSkillsModal = () => {
  skillsModalVisible.value = false
  selectedAssetIds.value = []
  skillModalTab.value = 'asset'
  saveToAssets.value = false
  submitting.value = false
}

const setMode = async (mode: SkillReferenceMode) => {
  if (mode === props.skill_reference_mode) return
  emits('update:skill_reference_mode', mode)
  await handleUpdateDraftChatServiceConfig(props.chat_service_id, {
    skill_reference_mode: mode,
    skill_references: props.skill_references,
  })
}

const toggleAsset = (assetId: string) => {
  selectedAssetIds.value = selectedAssetIds.value.includes(assetId)
    ? selectedAssetIds.value.filter((id) => id !== assetId)
    : [...selectedAssetIds.value, assetId]
}

const saveSkillSelection = async () => {
  if (submitting.value) return
  submitting.value = true
  try {
    const selectedIds = new Set(selectedAssetIds.value)
    const bindingIdsByAsset = new Map<string, string>()

    for (const binding of assetBindings.value) {
      if (binding.source_asset_id) bindingIdsByAsset.set(binding.source_asset_id, binding.id)
    }

    for (const assetId of selectedAssetIds.value) {
      if (bindingIdsByAsset.has(assetId)) continue
      const created = (await addChatServiceSkillFromAsset(props.chat_service_id, assetId)).data
      bindingIdsByAsset.set(assetId, created.id)
    }

    for (const binding of assetBindings.value) {
      if (binding.source_asset_id && !selectedIds.has(binding.source_asset_id)) {
        await deleteChatServiceSkill(props.chat_service_id, binding.id)
      }
    }

    const nextReferences = [
      ...fixedSkills.value.map((row) => row.id),
      ...selectedAssetIds.value.map((assetId) => bindingIdsByAsset.get(assetId)).filter(Boolean),
    ] as string[]
    emits('update:skill_references', nextReferences)
    await handleUpdateDraftChatServiceConfig(props.chat_service_id, {
      skill_reference_mode: props.skill_reference_mode,
      skill_references: nextReferences,
    })
    await load()
    resetSkillsModal()
    Message.success('Skill 选择已保存')
  } finally {
    submitting.value = false
  }
}

const upload = async (event: Event) => {
  const file = (event.target as HTMLInputElement).files?.[0]
  if (!file || submitting.value) return
  submitting.value = true
  try {
    const created = (
      await uploadChatServiceSkill(props.chat_service_id, file, [], saveToAssets.value)
    ).data
    const nextReferences = [...new Set([...props.skill_references, created.id])]
    emits('update:skill_references', nextReferences)
    await handleUpdateDraftChatServiceConfig(props.chat_service_id, {
      skill_reference_mode: props.skill_reference_mode,
      skill_references: nextReferences,
    })
    await load()
    selectedAssetIds.value = assetBindings.value
      .filter((row) => props.skill_reference_mode === 'auto' || nextReferences.includes(row.id))
      .map((row) => row.source_asset_id)
      .filter((id): id is string => Boolean(id))
    Message.success(saveToAssets.value ? '已上传并保存到 Skill 资产' : '已上传固定 Skill')
  } finally {
    submitting.value = false
    if (uploadInput.value) uploadInput.value.value = ''
  }
}

const remove = (row: ChatServiceSkill) =>
  Modal.warning({
    title: '移除 Skill',
    content: '只会删除当前服务副本，不影响资产源文件。',
    onOk: async () => {
      await deleteChatServiceSkill(props.chat_service_id, row.id)
      const nextReferences = props.skill_references.filter((id) => id !== row.id)
      emits('update:skill_references', nextReferences)
      await handleUpdateDraftChatServiceConfig(props.chat_service_id, {
        skill_reference_mode: props.skill_reference_mode,
        skill_references: nextReferences,
      })
      await load()
    },
  })

watch(() => props.chat_service_id, load)
onMounted(load)
</script>

<template>
  <div>
    <a-collapse-item key="skills" class="app-ability-item">
      <template #header>
        <div class="text-gray-700 font-bold">Skills</div>
      </template>
      <template #extra>
        <a-button size="mini" type="text" class="!text-gray-700" @click.stop="openSkillsModal()">
          <template #icon>
            <icon-plus />
          </template>
        </a-button>
      </template>

      <div class="flex flex-col gap-3">
        <div class="skill-reference-mode" role="radiogroup" aria-label="Skill 引用方式">
          <button
            type="button"
            role="radio"
            :aria-checked="props.skill_reference_mode === 'auto'"
            :class="[
              'skill-reference-mode__option',
              { 'is-active': props.skill_reference_mode === 'auto' },
            ]"
            @click="setMode('auto')"
          >
            <span class="skill-reference-mode__title">自动引用</span>
            <span class="skill-reference-mode__description">根据问题按需匹配</span>
          </button>
          <button
            type="button"
            role="radio"
            :aria-checked="props.skill_reference_mode === 'explicit'"
            :class="[
              'skill-reference-mode__option',
              { 'is-active': props.skill_reference_mode === 'explicit' },
            ]"
            @click="setMode('explicit')"
          >
            <span class="skill-reference-mode__title">显式引用</span>
            <span class="skill-reference-mode__description">仅使用勾选的 Skill</span>
          </button>
        </div>

        <div v-if="rows.length" class="flex flex-col gap-2">
          <div
            v-for="row in rows"
            :key="row.id"
            class="group flex cursor-pointer items-center justify-between gap-3 rounded-lg border border-gray-200 bg-white px-3 py-2.5 transition-all hover:-translate-y-px hover:border-blue-300 hover:bg-blue-50/40 hover:shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-200"
            role="button"
            tabindex="0"
            @click="openSkillsModal()"
            @keydown.enter="openSkillsModal()"
            @keydown.space.prevent="openSkillsModal()"
          >
            <div class="flex min-w-0 items-center gap-2.5">
              <div class="flex-shrink-0">
                <WorkbenchAssetVisual
                  :name="row.display_name || row.original_name || 'Skill'"
                  color-key="MD"
                  :size="36"
                />
              </div>
              <div class="min-w-0">
                <div class="truncate font-bold leading-5 text-gray-700">
                  {{ row.display_name || row.original_name }}
                  <span
                    :class="[
                      'ml-1 inline-flex items-center gap-1 rounded-full px-1.5 py-0.5 align-middle text-[10px] font-medium',
                      row.source_type === 'local' || isSkillActive(row)
                        ? 'bg-blue-100 text-blue-700'
                        : 'bg-gray-100 text-gray-500',
                    ]"
                  >
                    <icon-lock v-if="row.source_type === 'local'" />
                    <icon-check v-else-if="isSkillActive(row)" />
                    {{
                      row.source_type === 'local' ? '固定' : isSkillActive(row) ? '已选' : '未选'
                    }}
                  </span>
                </div>
                <div class="truncate text-xs leading-5 text-gray-500">
                  {{
                    row.source_type === 'asset' ? `资产：${row.source_asset_name}` : '当前服务私有'
                  }}
                </div>
              </div>
            </div>
            <div class="flex flex-shrink-0 items-center gap-1">
              <a-button
                type="text"
                size="mini"
                class="flex-shrink-0 !text-red-700 rounded"
                title="移除 Skill"
                @click.stop="remove(row)"
              >
                <template #icon><icon-delete :size="16" /></template>
              </a-button>
            </div>
          </div>
        </div>
        <div
          v-else
          class="rounded-lg border border-dashed border-gray-200 bg-gray-50 px-3 py-3 text-xs leading-[22px] text-gray-500"
        >
          <div>Skill 会在运行时按需读取。为当前服务添加第一个 Skill。</div>
          <a-button
            size="mini"
            type="text"
            class="mt-1 !px-0 !text-blue-700"
            @click="openSkillsModal()"
          >
            选择 Skill
            <template #icon><icon-right /></template>
          </a-button>
        </div>
      </div>
    </a-collapse-item>

    <a-drawer
      v-model:visible="skillsModalVisible"
      :header="false"
      :footer="false"
      width="520px"
      unmount-on-close
      @cancel="resetSkillsModal"
    >
      <div class="flex h-full flex-col">
        <div class="mb-5 flex items-center justify-between">
          <div>
            <div class="text-lg font-bold text-gray-700">{{ modalTitle }}</div>
            <div class="mt-1 text-xs text-gray-400">{{ modalDescription }}</div>
          </div>
          <a-button type="text" class="!text-gray-700" size="small" @click="resetSkillsModal">
            <template #icon>
              <icon-close />
            </template>
          </a-button>
        </div>

        <a-radio-group v-model:model-value="skillModalTab" type="button" class="mb-5 w-full">
          <a-radio value="asset" class="flex-1 text-center">从资产选择</a-radio>
          <a-radio value="upload" class="flex-1 text-center">上传本地文件</a-radio>
        </a-radio-group>

        <div class="mb-4 rounded-lg border border-blue-100 bg-blue-50/60 px-3 py-2.5">
          <div class="flex items-center justify-between text-xs">
            <span class="font-semibold text-blue-800">当前已选</span>
            <span class="text-blue-600">
              {{ fixedSkills.length + selectedAssetIds.length }} 个 Skill ·
              {{ props.skill_reference_mode === 'auto' ? '自动引用' : '显式引用' }}
            </span>
          </div>
          <div v-if="rows.length" class="mt-2 flex flex-wrap gap-1.5">
            <span
              v-for="row in fixedSkills"
              :key="row.id"
              class="inline-flex max-w-full items-center gap-1 rounded-full bg-white px-2 py-1 text-xs text-blue-800"
            >
              <icon-lock class="flex-shrink-0" />
              <span class="truncate">{{ row.display_name || row.original_name }}</span>
              <span class="text-[10px]">固定</span>
            </span>
            <span
              v-for="asset in selectedAssets"
              :key="asset.id"
              class="inline-flex max-w-full items-center gap-1 rounded-full bg-white px-2 py-1 text-xs text-blue-800"
            >
              <icon-check class="flex-shrink-0" />
              <span class="truncate">{{ asset.display_name }}</span>
            </span>
          </div>
          <div v-else class="mt-1 text-xs text-blue-600">暂未绑定 Skill</div>
        </div>

        <div v-if="skillModalTab === 'asset'" class="flex min-h-0 flex-1 flex-col">
          <div class="mb-2 text-xs text-gray-500">
            选择资产 Skill，可多选；上传的 Skill 会固定保留在当前服务中。
          </div>
          <div class="flex-1 overflow-scroll scrollbar-w-none">
            <div class="flex flex-col gap-2">
              <div
                v-for="asset in assets"
                :key="asset.id"
                :class="[
                  'flex cursor-pointer items-center gap-3 rounded-lg border px-3 py-2.5 transition-colors',
                  selectedAssetIds.includes(asset.id)
                    ? 'border-blue-600 bg-blue-50'
                    : 'border-gray-200 hover:border-blue-300 hover:bg-blue-50/40',
                ]"
                @click="toggleAsset(asset.id)"
              >
                <div class="flex-shrink-0">
                  <WorkbenchAssetVisual
                    :name="asset.display_name || asset.original_name || 'Skill'"
                    color-key="MD"
                    :size="36"
                  />
                </div>
                <div class="min-w-0 flex-1">
                  <div class="truncate font-bold text-gray-700">{{ asset.display_name }}</div>
                  <div class="truncate text-xs text-gray-400">
                    {{ asset.description || '暂无描述' }}
                  </div>
                </div>
                <span
                  v-if="selectedAssetIds.includes(asset.id)"
                  class="inline-flex flex-shrink-0 items-center gap-1 rounded-full bg-blue-100 px-2 py-1 text-xs text-blue-700"
                >
                  <icon-check />
                  已选
                </span>
                <span v-else class="flex-shrink-0 text-xs text-gray-400">选择</span>
              </div>
              <a-empty
                v-if="assets.length === 0"
                description="没有可用的 Skill 资产"
                class="py-16"
              />
            </div>
          </div>
          <div class="mt-5 flex items-center justify-between">
            <span class="text-xs text-gray-400"
              >已选择 {{ selectedAssetIds.length }} 个资产 Skill</span
            >
            <a-space :size="12">
              <a-button class="rounded-lg" @click="resetSkillsModal">取消</a-button>
              <a-button
                :loading="submitting"
                type="primary"
                class="rounded-lg"
                :disabled="submitting"
                @click="saveSkillSelection"
              >
                保存选择
              </a-button>
            </a-space>
          </div>
        </div>

        <div v-else class="flex min-h-0 flex-1 flex-col">
          <div
            class="mb-4 rounded-lg border border-dashed border-blue-300 bg-blue-50/50 px-4 py-8 text-center"
          >
            <div
              class="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-blue-100 text-blue-700"
            >
              <icon-upload />
            </div>
            <div class="font-bold text-gray-700">上传 Skill 文件</div>
            <div class="mt-1 text-xs leading-5 text-gray-400">
              支持 .zip 或 SKILL.md，必须包含 SKILL.md
            </div>
            <a-button
              class="mt-4 rounded-lg"
              type="primary"
              :loading="submitting"
              @click="uploadInput?.click()"
            >
              选择文件
            </a-button>
            <input
              ref="uploadInput"
              type="file"
              class="hidden"
              accept=".zip,.md"
              @change="upload"
            />
          </div>
          <a-checkbox v-model:model-value="saveToAssets"> 同时保存到 Skill 资产管理 </a-checkbox>
          <div class="mt-2 text-xs leading-5 text-gray-400">
            不勾选时，只在当前对话服务中使用；勾选后会额外保存一份资产源文件。
          </div>
          <div class="mt-auto flex justify-end pt-5">
            <a-button class="rounded-lg" @click="resetSkillsModal">取消</a-button>
          </div>
        </div>
      </div>
    </a-drawer>
  </div>
</template>

<style>
.skill-reference-mode {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 6px;
  padding: 5px;
  border: 1px solid rgb(var(--gray-2));
  border-radius: 12px;
  background: rgb(var(--gray-1));
}

.skill-reference-mode__option {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 2px;
  border: 1px solid transparent;
  border-radius: 8px;
  padding: 8px 10px;
  color: rgb(var(--gray-6));
  text-align: left;
  transition:
    background-color 160ms ease,
    border-color 160ms ease,
    box-shadow 160ms ease,
    color 160ms ease;
}

.skill-reference-mode__option:hover {
  background: rgb(var(--gray-2));
  color: rgb(var(--gray-8));
}

.skill-reference-mode__option:focus-visible {
  outline: 2px solid rgb(var(--primary-6));
  outline-offset: 2px;
}

.skill-reference-mode__option.is-active {
  border-color: rgb(var(--primary-2));
  background: rgb(var(--primary-1));
  color: rgb(var(--primary-6));
  box-shadow: 0 1px 3px rgb(var(--primary-6) / 12%);
}

.skill-reference-mode__title {
  font-size: 13px;
  font-weight: 600;
  line-height: 18px;
}

.skill-reference-mode__description {
  overflow: hidden;
  color: rgb(var(--gray-5));
  font-size: 11px;
  line-height: 16px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.skill-reference-mode__option.is-active .skill-reference-mode__description {
  color: rgb(var(--primary-5));
}
</style>
