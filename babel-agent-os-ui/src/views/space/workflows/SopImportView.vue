<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { Message, Modal } from '@arco-design/web-vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import MermaidOutput from '@/components/preview/MermaidOutput.vue'
import type { SopImportSession, SpecToGraphPreview, SpecToGraphPreviewTask } from '@/models/spec-to-graph'
import {
  chatSopImportSession,
  confirmSopImportSession,
  createSopImportPreview,
  createSopImportSession,
  getSopImportSession,
  getSpecToGraphPreviewTask,
  importSopMaterial,
  runSopImportExperience,
} from '@/services/spec-to-graph'
import { uploadFile } from '@/services/upload-file'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()

const sourceText = ref('')
const inputType = ref<'text' | 'sop' | 'markdown' | 'skill_text'>('sop')
const chatDraft = ref('')
const experienceDraft = ref('{}')
const session = ref<SopImportSession | null>(null)
const previewTask = ref<SpecToGraphPreviewTask | null>(null)
const preview = ref<SpecToGraphPreview | null>(null)
const loading = ref(false)
const previewLoading = ref(false)
const experienceLoading = ref(false)
const documentInput = ref<HTMLInputElement>()
const skillInput = ref<HTMLInputElement>()
const folderInput = ref<HTMLInputElement>()
let pollTimer: ReturnType<typeof setTimeout> | null = null

const isPreviewActive = computed(() =>
  ['queued', 'running'].includes(previewTask.value?.status || ''),
)
const canPreview = computed(() => Boolean(session.value?.can_generate_preview))
const experience = computed(() => session.value?.experience || {})
const canConfirm = computed(() => experience.value.status === 'succeeded')
const htmlOutput = computed(() => {
  const output = experience.value.output || {}
  const candidate = output.html || output.content || output.result
  return typeof candidate === 'string' && /<[^>]+>/.test(candidate) ? candidate : ''
})
const outputText = computed(() => JSON.stringify(experience.value.output || {}, null, 2))
const nodeTrace = computed(() => JSON.stringify(experience.value.node_results || [], null, 2))
const conversationItems = computed(() => {
  const turns = session.value?.memory?.turns || []
  return turns.map((turn) => ({
    id: `${turn.round || 0}-${turn.field}-${turn.answer}`,
    question: turn.question,
    answer: turn.answer,
  }))
})

const stopPolling = () => {
  if (pollTimer) clearTimeout(pollTimer)
  pollTimer = null
}

const syncSessionId = async (sessionId: string) => {
  if (route.query.session_id === sessionId) return
  await router.replace({ query: { ...route.query, session_id: sessionId } })
}

const applySession = async (next: SopImportSession) => {
  session.value = next
  sourceText.value = next.request.source_text || sourceText.value
  inputType.value = (next.request.input_type || 'sop') as typeof inputType.value
  await syncSessionId(next.session_id)
}

const applyPreviewTask = async (task: SpecToGraphPreviewTask) => {
  previewTask.value = task
  if (task.status === 'completed' && task.result?.can_generate) {
    preview.value = task.result as SpecToGraphPreview
    stopPolling()
    return
  }
  if (!isPreviewActive.value) stopPolling()
}

const pollPreview = async () => {
  if (!previewTask.value) return
  const response = await getSpecToGraphPreviewTask(previewTask.value.task_id)
  await applyPreviewTask(response.data)
  if (isPreviewActive.value) {
    pollTimer = setTimeout(() => void pollPreview(), 1200)
  }
}

const startSession = async () => {
  if (!sourceText.value.trim()) {
    Message.warning(t('sopImport.sourceRequired'))
    return
  }
  loading.value = true
  try {
    const response = await createSopImportSession({
      source_text: sourceText.value.trim(),
      input_type: inputType.value,
      preflight_mode: 'model',
    })
    await applySession(response.data)
  } finally {
    loading.value = false
  }
}

const sendMessage = async () => {
  if (!session.value) {
    await startSession()
    return
  }
  const message = chatDraft.value.trim()
  if (!message) return
  loading.value = true
  try {
    const response = await chatSopImportSession(session.value.session_id, {
      message,
      source_text: sourceText.value,
      input_type: inputType.value,
    })
    chatDraft.value = ''
    preview.value = null
    previewTask.value = null
    await applySession(response.data)
  } finally {
    loading.value = false
  }
}

const generatePreview = async () => {
  if (!session.value || !canPreview.value) return
  previewLoading.value = true
  try {
    const response = await createSopImportPreview(session.value.session_id)
    await applySession(response.data.session)
    await applyPreviewTask(response.data.preview_task)
    if (isPreviewActive.value) await pollPreview()
  } finally {
    previewLoading.value = false
  }
}

const runExperience = async () => {
  if (!session.value) return
  let inputs: Record<string, any>
  try {
    inputs = JSON.parse(experienceDraft.value || '{}')
    if (Array.isArray(inputs) || !inputs || typeof inputs !== 'object') throw new Error()
  } catch {
    Message.warning(t('sopImport.invalidInputs'))
    return
  }
  experienceLoading.value = true
  try {
    const response = await runSopImportExperience(session.value.session_id, inputs)
    session.value = { ...session.value, experience: response.data }
    if (response.data.status === 'succeeded') {
      Message.success(t('sopImport.experienceSuccess'))
    } else {
      Message.warning(t('sopImport.experienceFailed'))
    }
  } finally {
    experienceLoading.value = false
  }
}

const confirmWorkflow = () => {
  if (!session.value || !canConfirm.value) return
  Modal.confirm({
    title: t('sopImport.confirmTitle'),
    content: t('sopImport.confirmContent'),
    onOk: async () => {
      const response = await confirmSopImportSession(session.value!.session_id, {
        name: session.value?.preflight.recognized.goal || 'SOP 工作流',
        description: session.value?.preflight.recognized.expected_output || 'SOP 导入生成的工作流',
      })
      Message.success(t('sopImport.confirmed'))
      await router.push({
        name: 'space-workflows-detail',
        params: { workflow_id: response.data.workflow_id },
      })
    },
  })
}

const importFile = async (file: File, kind: 'document' | 'skill') => {
  loading.value = true
  try {
    const uploaded = await uploadFile(file)
    const material = await importSopMaterial(uploaded.data.key, kind)
    sourceText.value = material.data.source_text
    inputType.value = material.data.input_type || (kind === 'skill' ? 'skill_text' : 'sop')
    session.value = null
    preview.value = null
    previewTask.value = null
    Message.success(t('sopImport.sourceReady'))
  } catch {
    Message.error(t('sopImport.uploadFailed'))
  } finally {
    loading.value = false
  }
}

const handleFileInput = async (event: Event, kind: 'document' | 'skill') => {
  const file = (event.target as HTMLInputElement).files?.[0]
  if (file) await importFile(file, kind)
  ;(event.target as HTMLInputElement).value = ''
}

const handleFolderInput = async (event: Event) => {
  const files = Array.from((event.target as HTMLInputElement).files || [])
  const skillFile = files.find((file) => file.name.toLowerCase() === 'skill.md')
  if (!skillFile) {
    Message.error(t('sopImport.uploadFailed'))
  } else {
    await importFile(skillFile, 'skill')
  }
  ;(event.target as HTMLInputElement).value = ''
}

onMounted(async () => {
  const sessionId = typeof route.query.session_id === 'string' ? route.query.session_id : ''
  if (!sessionId) return
  const response = await getSopImportSession(sessionId)
  await applySession(response.data)
  if (response.data.preview_task_id) {
    const taskResponse = await getSpecToGraphPreviewTask(response.data.preview_task_id)
    await applyPreviewTask(taskResponse.data)
    if (isPreviewActive.value) void pollPreview()
  }
})

onBeforeUnmount(stopPolling)
</script>

<template>
  <div class="sop-import">
    <input ref="documentInput" class="hidden-input" type="file" accept=".txt,.md,.pdf,.doc,.docx,.xls,.xlsx,.csv" @change="handleFileInput($event, 'document')" />
    <input ref="skillInput" class="hidden-input" type="file" accept=".md,.zip" @change="handleFileInput($event, 'skill')" />
    <input ref="folderInput" class="hidden-input" type="file" webkitdirectory directory multiple @change="handleFolderInput" />

    <a-card :title="t('sopImport.sourceTitle')" :bordered="false" class="surface-card">
      <template #extra>
        <a-space>
          <a-button @click="documentInput?.click()">{{ t('sopImport.uploadDocument') }}</a-button>
          <a-button @click="skillInput?.click()">{{ t('sopImport.uploadSkill') }}</a-button>
          <a-button @click="folderInput?.click()">{{ t('sopImport.selectSkillFolder') }}</a-button>
        </a-space>
      </template>
      <a-textarea v-model="sourceText" :auto-size="{ minRows: 6, maxRows: 12 }" :placeholder="t('sopImport.sourcePlaceholder')" />
      <div class="source-actions">
        <a-button type="primary" :loading="loading" @click="startSession">{{ t('sopImport.start') }}</a-button>
      </div>
    </a-card>

    <div v-if="session" class="workspace-grid">
      <a-card :title="t('sopImport.chatTitle')" :bordered="false" class="surface-card chat-card">
        <div class="chat-stream">
          <div v-for="item in conversationItems" :key="item.id" class="chat-turn">
            <div v-if="item.question" class="assistant-bubble">{{ item.question }}</div>
            <div class="user-bubble">{{ item.answer }}</div>
          </div>
          <div class="assistant-bubble">{{ session.assistant_message }}</div>
          <div v-if="session.next_question" class="question-hint">
            <strong>{{ t('sopImport.currentQuestion') }}</strong>
            <span>{{ t('sopImport.acceptedDefaults') }}</span>
          </div>
        </div>
        <div class="composer">
          <a-textarea v-model="chatDraft" :auto-size="{ minRows: 2, maxRows: 5 }" :placeholder="t('sopImport.chatPlaceholder')" @press-enter="($event: KeyboardEvent) => { if (!$event.shiftKey) { $event.preventDefault(); void sendMessage() } }" />
          <a-button type="primary" :loading="loading" @click="sendMessage">{{ t('sopImport.send') }}</a-button>
        </div>
        <div class="chat-actions">
          <a-button v-if="canPreview" type="outline" :loading="previewLoading" @click="generatePreview">{{ previewLoading ? t('sopImport.previewing') : t('sopImport.preview') }}</a-button>
          <a-spin v-else-if="previewTask && isPreviewActive" :tip="t('sopImport.waitingPreview')" />
        </div>
      </a-card>

      <div class="result-column">
        <a-card v-if="preview" :title="t('sopImport.graphTitle')" :bordered="false" class="surface-card">
          <MermaidOutput :id="`sop-import-${session.session_id}`" :value="preview.mermaid" type="string" :max-width="960" />
        </a-card>
        <a-card v-if="preview" :title="t('sopImport.experienceTitle')" :bordered="false" class="surface-card experience-card">
          <a-textarea v-model="experienceDraft" :auto-size="{ minRows: 3, maxRows: 8 }" :placeholder="t('sopImport.inputsPlaceholder')" />
          <div class="source-actions">
            <a-button type="primary" :loading="experienceLoading" @click="runExperience">{{ experienceLoading ? t('sopImport.runningExperience') : t('sopImport.runExperience') }}</a-button>
            <a-button v-if="canConfirm" type="primary" status="success" @click="confirmWorkflow">{{ t('sopImport.createWorkflow') }}</a-button>
          </div>
          <a-alert v-if="experience.error" type="error" :title="experience.error" />
          <div v-if="experience.status" class="run-result">
            <div v-if="htmlOutput" class="output-block">
              <div class="output-label">{{ t('sopImport.htmlPreview') }}</div>
              <iframe class="html-preview" sandbox="allow-forms allow-scripts" :srcdoc="htmlOutput" />
            </div>
            <div class="output-block">
              <div class="output-label">{{ t('sopImport.output') }}</div>
              <pre>{{ outputText }}</pre>
            </div>
            <div class="output-block">
              <div class="output-label">{{ t('sopImport.nodeTrace') }}</div>
              <pre>{{ nodeTrace }}</pre>
            </div>
          </div>
        </a-card>
      </div>
    </div>
  </div>
</template>

<style scoped>
.sop-import { display: flex; flex-direction: column; gap: 16px; min-height: 100%; }
.surface-card { background: var(--color-bg-2); box-shadow: var(--shadow-special); }
.hidden-input { display: none; }
.source-actions, .chat-actions { display: flex; justify-content: flex-end; gap: 12px; margin-top: 12px; }
.workspace-grid { display: grid; grid-template-columns: minmax(320px, .8fr) minmax(480px, 1.2fr); gap: 16px; align-items: start; }
.result-column { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
.chat-stream { display: flex; flex-direction: column; gap: 10px; min-height: 400px; max-height: 620px; overflow: auto; padding: 4px; }
.chat-turn { display: flex; flex-direction: column; gap: 8px; }
.assistant-bubble, .user-bubble { max-width: 90%; padding: 10px 12px; border-radius: 10px; line-height: 1.55; white-space: pre-wrap; }
.assistant-bubble { align-self: flex-start; background: var(--color-fill-2); color: var(--color-text-1); }
.user-bubble { align-self: flex-end; background: rgb(var(--primary-6)); color: var(--color-white); }
.question-hint { display: flex; flex-direction: column; gap: 4px; color: var(--color-text-2); font-size: 12px; }
.composer { display: flex; align-items: end; gap: 8px; margin-top: 12px; }
.composer :deep(.arco-textarea-wrapper) { flex: 1; }
.experience-card { display: flex; flex-direction: column; gap: 12px; }
.run-result { display: flex; flex-direction: column; gap: 12px; margin-top: 16px; }
.output-block { border: 1px solid var(--color-border-2); border-radius: 8px; overflow: hidden; }
.output-label { padding: 8px 12px; background: var(--color-fill-1); color: var(--color-text-2); font-size: 12px; }
.output-block pre { max-height: 220px; margin: 0; overflow: auto; padding: 12px; background: var(--color-bg-1); color: var(--color-text-1); font-size: 12px; }
.html-preview { width: 100%; min-height: 360px; border: 0; background: var(--color-bg-1); }
@media (max-width: 1100px) { .workspace-grid { grid-template-columns: 1fr; } .chat-stream { min-height: 260px; } }
</style>
