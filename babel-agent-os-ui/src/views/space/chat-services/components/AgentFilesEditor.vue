<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { Message } from '@arco-design/web-vue'
import { useI18n } from 'vue-i18n'
import {
  getAgentsMarkdown,
  getMemoryMarkdown,
  updateAgentsMarkdown,
  updateMemoryMarkdown,
} from '@/services/chat-service'
import { getChatServiceSkills } from '@/services/chat-service-skill'
import type { ChatServiceSkill } from '@/models/chat-service-skill'
import { useUpdateDraftChatServiceConfig } from '@/hooks/use-chat-service'
import AgentMarkdownEditor from './AgentMarkdownEditor.vue'

const props = withDefaults(defineProps<{
  chatServiceId: string
  tools?: any[]
  workflows?: any[]
  skillReferences?: string[]
  longTermMemoryEnabled?: boolean
}>(), {
  tools: () => [],
  workflows: () => [],
  skillReferences: () => [],
  longTermMemoryEnabled: true,
})

const emits = defineEmits<{
  (event: 'update:skill-references', value: string[]): void
}>()

const { t } = useI18n()
const { handleUpdateDraftChatServiceConfig } = useUpdateDraftChatServiceConfig()
const active = ref<'agents' | 'memory'>('agents')
const agents = ref('')
const memory = ref('')
const skills = ref<ChatServiceSkill[]>([])
const loading = ref(false)
const saving = ref(false)
const agentsLocked = ref(false)
const memoryLocked = ref(false)

const hasMemoryContent = (value: string) => value.replace(/^#\s*长期记忆\s*$/m, '').trim().length > 0

const updateLockState = () => {
  agentsLocked.value = agents.value.trim().length > 0
  memoryLocked.value = hasMemoryContent(memory.value)
}

const load = async () => {
  loading.value = true
  try {
    const [agentsResponse, memoryResponse, skillsResponse] = await Promise.all([
      getAgentsMarkdown(props.chatServiceId),
      getMemoryMarkdown(props.chatServiceId),
      getChatServiceSkills(props.chatServiceId),
    ])
    agents.value = agentsResponse.data?.content || ''
    memory.value = memoryResponse.data?.content || ''
    skills.value = skillsResponse.data || []
    updateLockState()
  } finally {
    loading.value = false
  }
}

const saveAgents = async () => {
  if (agentsLocked.value) return
  saving.value = true
  try {
    await updateAgentsMarkdown(props.chatServiceId, agents.value)
    agentsLocked.value = agents.value.trim().length > 0
    Message.success(t('common.saveSuccess'))
  } finally {
    saving.value = false
  }
}

const saveMemory = async () => {
  if (memoryLocked.value || !props.longTermMemoryEnabled) return
  saving.value = true
  try {
    const response = await updateMemoryMarkdown(props.chatServiceId, memory.value)
    memory.value = response.data?.content || memory.value
    memoryLocked.value = hasMemoryContent(memory.value)
    Message.success(t('common.saveSuccess'))
  } finally {
    saving.value = false
  }
}

const toggleLock = (file: 'agents' | 'memory') => {
  if (file === 'agents') agentsLocked.value = !agentsLocked.value
  else if (props.longTermMemoryEnabled) memoryLocked.value = !memoryLocked.value
}

const handleSkillReference = async (skillId: string) => {
  const next = [...new Set([...props.skillReferences, skillId])]
  emits('update:skill-references', next)
  await handleUpdateDraftChatServiceConfig(props.chatServiceId, {
    skill_reference_mode: 'explicit',
    skill_references: next,
  })
}

watch(() => props.chatServiceId, load)
watch(() => props.longTermMemoryEnabled, (enabled) => {
  if (!enabled) memoryLocked.value = false
})
onMounted(load)
</script>

<template>
  <div class="h-full flex flex-col px-4">
    <a-tabs v-model:active-key="active" class="agent-files-tabs flex-1 min-h-0" :animation="false">
      <a-tab-pane key="agents" :title="t('chatServiceFiles.agents')">
        <div class="agent-file-panel">
          <a-alert type="info" class="flex-none">{{ t('chatServiceFiles.publishRequired') }}</a-alert>
          <div class="agent-file-toolbar">
            <span class="text-xs text-gray-500">{{ agentsLocked ? t('chatServiceFiles.lockedHint') : t('chatServiceFiles.unlockedHint') }}</span>
            <div class="flex items-center gap-2">
              <a-button size="mini" type="text" class="!text-gray-700" @click="toggleLock('agents')">
                <template #icon><icon-lock v-if="agentsLocked" /><icon-edit v-else /></template>
                {{ agentsLocked ? t('chatServiceFiles.unlock') : t('chatServiceFiles.lock') }}
              </a-button>
              <a-button type="primary" size="small" :loading="saving" :disabled="agentsLocked" @click="saveAgents">
                <template #icon><icon-save /></template>
                {{ t('chatServiceFiles.save') }}
              </a-button>
            </div>
          </div>
          <AgentMarkdownEditor
            v-model="agents"
            :chat-service-id="props.chatServiceId"
            :tools="props.tools"
            :workflows="props.workflows"
            :skills="skills"
            :locked="agentsLocked"
            :disabled="loading"
            :placeholder="t('chatServiceFiles.agentsPlaceholder')"
            @reference-skill="handleSkillReference"
          />
        </div>
      </a-tab-pane>
      <a-tab-pane key="memory" :title="t('chatServiceFiles.memory')">
        <div class="agent-file-panel relative">
          <a-alert type="info" class="flex-none">{{ t('chatServiceFiles.memoryHint') }}</a-alert>
          <template v-if="props.longTermMemoryEnabled">
            <div class="agent-file-toolbar">
              <span class="text-xs text-gray-500">{{ memoryLocked ? t('chatServiceFiles.lockedHint') : t('chatServiceFiles.unlockedHint') }}</span>
              <div class="flex items-center gap-2">
                <a-button size="mini" type="text" class="!text-gray-700" @click="toggleLock('memory')">
                  <template #icon><icon-lock v-if="memoryLocked" /><icon-edit v-else /></template>
                  {{ memoryLocked ? t('chatServiceFiles.unlock') : t('chatServiceFiles.lock') }}
                </a-button>
                <a-button type="primary" size="small" :loading="saving" :disabled="memoryLocked" @click="saveMemory">
                  <template #icon><icon-save /></template>
                  {{ t('chatServiceFiles.save') }}
                </a-button>
              </div>
            </div>
            <AgentMarkdownEditor
              v-model="memory"
              :chat-service-id="props.chatServiceId"
              :tools="props.tools"
              :workflows="props.workflows"
              :skills="skills"
              :locked="memoryLocked"
              :disabled="loading"
              :placeholder="t('chatServiceFiles.memoryPlaceholder')"
              @reference-skill="handleSkillReference"
            />
          </template>
          <div v-else class="absolute inset-0 z-10 flex items-center justify-center rounded-xl bg-gray-50/95 p-8 text-center">
            <div class="max-w-xs">
              <icon-lock class="mb-3 text-3xl text-gray-400" />
              <div class="font-semibold text-gray-700">{{ t('chatServiceFiles.memoryDisabledTitle') }}</div>
              <div class="mt-2 text-xs leading-5 text-gray-500">{{ t('chatServiceFiles.memoryDisabledHint') }}</div>
            </div>
          </div>
        </div>
      </a-tab-pane>
    </a-tabs>
  </div>
</template>

<style scoped>
.agent-files-tabs {
  display: flex;
  flex-direction: column;
}

.agent-files-tabs :deep(.arco-tabs-content),
.agent-files-tabs :deep(.arco-tabs-content-list),
.agent-files-tabs :deep(.arco-tabs-pane) {
  min-height: 0;
  height: 100%;
}

.agent-files-tabs :deep(.arco-tabs-content) {
  flex: 1;
}

.agent-file-panel {
  display: flex;
  height: 100%;
  min-height: 0;
  flex-direction: column;
  gap: 10px;
}

.agent-file-toolbar {
  display: flex;
  flex: none;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  min-height: 34px;
  padding: 4px 6px 4px 10px;
  border: 1px solid #e5e7eb;
  border-radius: 9px;
  background: rgb(249 250 251 / 85%);
}

.agent-file-panel :deep(.agent-markdown-editor) {
  flex: 1;
  min-height: 0;
}
</style>
