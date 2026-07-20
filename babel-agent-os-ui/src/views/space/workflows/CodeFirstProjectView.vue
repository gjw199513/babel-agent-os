<script setup lang="ts">
import WorkflowHoverHint from '@/components/WorkflowHoverHint.vue'
import { computed, onMounted, ref } from 'vue'
import { Message, Modal } from '@arco-design/web-vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import type { CodeFirstProject, SolutionAssetVersion } from '@/models/spec-to-graph'
import {
  confirmCodeFirstProject,
  executeCodeFirstProjectDemo,
  getCodeFirstProject,
  getSolutionAssetVersions,
  sendCodeFirstProjectMessage,
  submitCodeFirstProjectFeedback,
} from '@/services/spec-to-graph'

const route = useRoute()
const router = useRouter()
const { t } = useI18n()
const projectName = ref('')
const message = ref('')
const project = ref<CodeFirstProject | null>(null)
const loading = ref(false)
const activeTab = ref('conversation')
const demoInputs = ref<Record<string, string>>({})
const demoRun = ref<CodeFirstProject['last_run'] | null>(null)
const demoLoading = ref(false)
const feedback = ref('')
const feedbackLoading = ref(false)
const feedbackResult = ref('')
const projectVersions = ref<SolutionAssetVersion[]>([])

const isClarifying = computed(() => project.value?.status === 'clarifying')
const systemValidation = computed(() => project.value?.system_validation || {})
const canRunDemo = computed(() => systemValidation.value.passed === true)
const canConfirm = computed(() => canRunDemo.value && project.value?.last_run?.status === 'succeeded')
const assetId = computed(() => project.value?.asset_id || '')
const codeVersions = computed(() => {
  const source = projectVersions.value.filter((version) => ['code_and_tests_ready', 'feedback_repaired'].includes(String(version.snapshot?.stage || '')))
  return source.map((version, index) => ({ version, revision: source.length - index }))
})
const clarificationProgress = computed(() => {
  const clarification = project.value?.clarification
  return clarification ? `${clarification.current_index}/${clarification.question_budget || 5}` : ''
})
const visibleConversation = computed(() => {
  const seenQuestions = new Set<string>()
  return (project.value?.conversation || []).filter((item) => {
    if (item.type !== 'clarification_question') return true
    const fingerprint = String(item.data.question_id || `${item.data.round || ''}:${item.content}`)
    if (seenQuestions.has(fingerprint)) return false
    seenQuestions.add(fingerprint)
    return true
  })
})
const interviewRuntime = computed(() => project.value?.clarification.runtime || {})
const interviewRuntimeLabel = computed(() => {
  const clarification = project.value?.clarification
  if (clarification?.mode === 'legacy_static') return '旧版固定访谈（非 DeepAgent）'
  if (clarification?.mode === 'rule_based_fallback') return '规则型兜底（模型不可用）'
  const model = interviewRuntime.value.display_name || interviewRuntime.value.model || '已配置模型'
  const duration = interviewRuntime.value.duration_ms ? ` · ${(interviewRuntime.value.duration_ms / 1000).toFixed(1)} 秒` : ''
  return `InterviewSubAgent · ${model}${duration}`
})
const interviewRuntimeDetail = computed(() => {
  if (project.value?.clarification.mode === 'legacy_static') return '这是升级前保存的固定题库会话；继续时会保留原记录，但不会被标记为模型驱动访谈。'
  if (project.value?.clarification.mode !== 'rule_based_fallback') return '每次提交后，InterviewSubAgent 会基于完整项目对话决定是否继续追问。'
  return `未能调用模型：${interviewRuntime.value.reason || '未知原因'}。当前使用可追溯的规则型兜底访谈。`
})

const messageTraceLabel = (item: CodeFirstProject['conversation'][number]) => {
  const runtime = item.data.runtime as Record<string, any> | undefined
  if (item.data.mode === 'legacy_static') return '旧版固定访谈'
  if (item.data.mode === 'rule_based_fallback') return '规则型兜底'
  const model = runtime?.display_name || runtime?.model
  const duration = runtime?.duration_ms ? ` · ${(Number(runtime.duration_ms) / 1000).toFixed(1)} 秒` : ''
  return model ? `InterviewSubAgent · ${model}${duration}` : ''
}
const currentRun = computed(() => demoRun.value || project.value?.last_run || {})
const demoToken = computed(() => {
  const source = project.value?.demo_url || ''
  try {
    return new URL(source, window.location.origin).searchParams.get('token') || ''
  } catch {
    return ''
  }
})

const sendMessage = async () => {
  if (loading.value || !project.value || !message.value.trim()) return
  const wasClarifying = isClarifying.value
  loading.value = true
  try {
    project.value = (await sendCodeFirstProjectMessage(project.value.project_id, message.value.trim())).data
    message.value = ''
    if (wasClarifying && !isClarifying.value) await focusDemo()
  } finally {
    loading.value = false
  }
}

const focusDemo = async () => {
  activeTab.value = 'demo'
}

const sendQuickReply = async (option: string) => {
  if (loading.value) return
  if (option.startsWith('其他情况')) {
    document.getElementById('code-project-reply')?.focus()
    return
  }
  message.value = option
  await sendMessage()
}

const loadProjectVersions = async () => {
  if (!assetId.value) {
    projectVersions.value = []
    return
  }
  try {
    projectVersions.value = (await getSolutionAssetVersions(assetId.value)).data
  } catch {
    projectVersions.value = []
  }
}

const versionLabel = (stage: string) => stage === 'feedback_repaired'
  ? t('specToGraph.codeProjectVersionRepaired')
  : t('specToGraph.codeProjectVersionInitial')

const versionTime = (version: SolutionAssetVersion) => {
  const timeline = Array.isArray(version.snapshot?.timeline) ? version.snapshot.timeline : []
  const timestamp = timeline[timeline.length - 1]?.created_at
  return timestamp ? new Date(timestamp).toLocaleString() : t('specToGraph.codeProjectVersionSaved')
}

const timelineLabel = (type: string) => {
  const labels: Record<string, string> = {
    code_and_tests_ready: 'codeProjectTimelineCodeReady',
    html_demo_run: 'codeProjectTimelineDemoRun',
    user_feedback: 'codeProjectTimelineFeedback',
    code_repaired: 'codeProjectTimelineRepaired',
    code_repair_not_applied: 'codeProjectTimelineNoChange',
    workflow_compiled: 'codeProjectTimelineWorkflow',
  }
  return labels[type] ? t(`specToGraph.${labels[type]}`) : type
}

const setDemoInputs = (target: CodeFirstProject) => {
  const example = target.contract.example_input || {}
  demoInputs.value = Object.fromEntries(
    target.contract.inputs.map((field) => {
      const value = example[field.name]
      return [field.name, field.type === 'json' ? JSON.stringify(value ?? [], null, 2) : String(value ?? '')]
    }),
  )
  demoRun.value = target.last_run?.status ? target.last_run : null
}

const parseDemoInputs = () => {
  if (!project.value) return null
  const inputs: Record<string, any> = {}
  for (const field of project.value.contract.inputs) {
    const value = demoInputs.value[field.name] ?? ''
    if (field.required && !value.trim()) {
      Message.warning(`请填写${field.label || field.name}`)
      return null
    }
    if (!value.trim()) continue
    if (field.type === 'json') {
      try {
        inputs[field.name] = JSON.parse(value)
      } catch {
        Message.error(`${field.label || field.name} 不是有效 JSON`)
        return null
      }
    } else {
      inputs[field.name] = value
    }
  }
  return inputs
}

const runDemo = async () => {
  if (!project.value || demoLoading.value) return
  const inputs = parseDemoInputs()
  if (!inputs) return
  if (!demoToken.value) {
    Message.error('试运行凭证无效，请刷新项目后重试')
    return
  }
  demoLoading.value = true
  try {
    const response = await executeCodeFirstProjectDemo(project.value.project_id, demoToken.value, inputs)
    demoRun.value = response.data
    project.value = (await getCodeFirstProject(project.value.project_id)).data
    if (response.data.status === 'succeeded') Message.success('试运行完成')
    else Message.error('试运行失败，请查看错误信息')
  } finally {
    demoLoading.value = false
  }
}

const sendFeedback = async () => {
  if (!project.value || feedbackLoading.value || !feedback.value.trim()) return
  if (!demoToken.value) {
    Message.error('试运行凭证无效，请刷新项目后重试')
    return
  }
  feedbackLoading.value = true
  feedbackResult.value = ''
  try {
    const response = await submitCodeFirstProjectFeedback(project.value.project_id, demoToken.value, feedback.value.trim())
    project.value = response.data
    feedback.value = ''
    setDemoInputs(project.value)
    const repair = project.value.last_repair || {}
    feedbackResult.value = repair.status === 'completed'
      ? t('specToGraph.codeProjectFeedbackCompleted', { version: repair.version_number || 1 })
      : t('specToGraph.codeProjectFeedbackNoChange')
    if (repair.status === 'completed') Message.success(feedbackResult.value)
    else Message.warning(feedbackResult.value)
    void loadProjectVersions()
  } catch {
    feedbackResult.value = t('specToGraph.codeProjectFeedbackFailed')
    Message.error(feedbackResult.value)
  } finally {
    feedbackLoading.value = false
  }
}

const downloadArtifact = () => {
  const output = currentRun.value.output || {}
  const content = output.content_base64
  const filename = output.filename || 'result.bin'
  const mimeType = output.mime_type || 'application/octet-stream'
  if (typeof content !== 'string' || !content) return
  const bytes = Uint8Array.from(atob(content), (char) => char.charCodeAt(0))
  const url = URL.createObjectURL(new Blob([bytes], { type: mimeType }))
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = filename
  anchor.click()
  URL.revokeObjectURL(url)
}

const openAsset = async () => {
  if (assetId.value) await router.push({ name: 'space-assets-detail', params: { asset_id: assetId.value } })
}

const confirmWorkflow = () => {
  if (!project.value || !canConfirm.value) return
  Modal.confirm({
    title: '生成 Workflow',
    content: '将当前已验证的代码保存为一个可继续编辑的 Workflow。',
    onOk: async () => {
      const response = await confirmCodeFirstProject(project.value!.project_id, projectName.value.trim())
      await router.push({ name: 'space-assets-detail', params: { asset_id: response.data.asset_id } })
    },
  })
}

onMounted(async () => {
  const projectId = typeof route.query.project_id === 'string' ? route.query.project_id : ''
  if (!projectId) {
    await router.replace({ name: 'space-workflows-list', query: { create_type: 'code_project' } })
    return
  }
  project.value = (await getCodeFirstProject(projectId)).data
  projectName.value = project.value.contract.name
  setDemoInputs(project.value)
  await loadProjectVersions()
  if (!isClarifying.value) await focusDemo()
})
</script>

<template>
  <main class="code-first-project">
    <section v-if="!project" class="loading-project"><a-spin /></section>

    <template v-else>
      <header class="project-topbar">
        <a-avatar :size="36" class="project-icon"><icon-code /></a-avatar>
        <div class="project-title-wrap">
          <span>代码项目</span>
          <a-input v-model="projectName" size="small" class="project-name" />
        </div>
        <div v-if="isClarifying" class="project-progress">
          <span>需求澄清</span><strong>{{ clarificationProgress }}</strong>
        </div>
        <a-button v-if="assetId" size="small" class="history-button" @click="openAsset">项目记录 ↗</a-button>
      </header>

      <a-tabs v-model:active-key="activeTab" class="project-tabs">
        <a-tab-pane v-if="!isClarifying" key="demo" title="试运行">
          <section v-if="!canRunDemo" class="validation-block">
            <span class="section-label">系统验收</span>
            <h2>系统尚未通过验收，暂不开放用户试运行</h2>
            <p>系统会先执行编译、单测和一组真实 CLI 输入；只有三项均通过，才会把测试页交给用户。</p>
            <pre v-if="systemValidation.error">{{ systemValidation.error }}</pre>
          </section>

          <section class="demo-shell">
            <div class="demo-heading">
              <div><span class="section-label">输入</span><p>{{ project.contract.output_description }}</p></div>
              <span class="validation-state"><i />系统验收已通过</span>
            </div>
            <form v-if="canRunDemo" class="demo-form" @submit.prevent="runDemo">
              <label v-for="field in project.contract.inputs" :key="field.name" class="demo-field">
                <span>{{ field.label || field.name }}<em v-if="field.required">*</em></span>
                <a-textarea v-if="field.type === 'json' || field.type === 'textarea'" v-model="demoInputs[field.name]" :auto-size="{ minRows: field.type === 'json' ? 5 : 4, maxRows: 10 }" :placeholder="field.type === 'json' ? '请输入 JSON' : '请输入内容'" />
                <a-select v-else-if="field.type === 'select'" v-model="demoInputs[field.name]" :options="field.options || []" placeholder="请选择" />
                <a-input v-else v-model="demoInputs[field.name]" placeholder="请输入内容" />
              </label>
              <div class="demo-submit"><a-button type="primary" html-type="submit" :loading="demoLoading">运行</a-button></div>
            </form>
          </section>

          <section class="run-card">
            <div class="run-heading"><span class="section-label">输出</span><span v-if="currentRun.status" :class="['run-state', `run-state--${currentRun.status}`]">{{ currentRun.status === 'succeeded' ? '运行成功' : '运行失败' }}</span></div>
            <pre v-if="currentRun.status === 'succeeded'" class="run-output">{{ JSON.stringify(currentRun.output || {}, null, 2) }}</pre>
            <a-button v-if="currentRun.status === 'succeeded' && currentRun.output?.content_base64" size="small" class="download-button" @click="downloadArtifact">下载 {{ currentRun.output.filename || '结果文件' }}</a-button>
            <p v-else-if="currentRun.status === 'failed'" class="run-error">{{ currentRun.error || '运行失败，请提交反馈后重试。' }}</p>
            <p v-else class="run-empty">填写输入并运行后，结果会在这里完整保留。</p>
          </section>

          <section v-if="canRunDemo" class="feedback-card">
            <div><span class="section-label">继续修改</span><p>描述需要调整的功能；修改过程和新版本会保存到项目记录。</p><p v-if="feedbackLoading" class="feedback-state feedback-state--working" role="status">{{ t('specToGraph.codeProjectFeedbackWorking') }}</p><p v-else-if="feedbackResult" class="feedback-state">{{ feedbackResult }}</p></div>
            <form class="feedback-form" @submit.prevent="sendFeedback">
              <a-textarea v-model="feedback" :auto-size="{ minRows: 2, maxRows: 5 }" placeholder="例如：输出中还需要包含原始行号。" />
              <a-button html-type="submit" :loading="feedbackLoading" :disabled="!feedback.trim()">{{ feedbackLoading ? t('specToGraph.codeProjectFeedbackSubmitting') : t('specToGraph.codeProjectFeedbackSubmit') }}</a-button>
            </form>
          </section>

          <div class="actions">
            <a-button type="primary" :disabled="!canConfirm" @click="confirmWorkflow">生成 Workflow</a-button>
          </div>
        </a-tab-pane>

        <a-tab-pane key="conversation" title="需求对话">
          <section class="chat-card">
            <div class="chat-header">
              <div><span class="section-label">需求对话</span><p>{{ isClarifying ? '回答当前问题，随时可以用自己的话补充。' : '完整访谈已保存，可随时回看。' }}</p></div>
              <div v-if="isClarifying" class="interview-meta">
                <WorkflowHoverHint :content="interviewRuntimeDetail"><span :class="['runtime-chip', { 'runtime-chip--fallback': project.clarification.mode === 'rule_based_fallback' }]"><i aria-hidden="true" />{{ interviewRuntimeLabel }}</span></WorkflowHoverHint>
                <span class="round">已完成 {{ clarificationProgress }}</span>
              </div>
            </div>

            <div class="messages">
              <article v-for="(item, index) in visibleConversation" :key="String(item.data.question_id || item.created_at) + '-' + item.type + '-' + index" :class="['message', item.role]">
                <a-avatar :size="28" class="message-avatar" aria-hidden="true">{{ item.role === 'user' ? '你' : 'A' }}</a-avatar>
                <div class="bubble">
                  <p>{{ item.content }}</p>
                  <span v-if="item.type === 'clarification_question' && messageTraceLabel(item)" :class="['message-trace', { 'message-trace--fallback': item.data.mode !== 'deepagent' }]">{{ messageTraceLabel(item) }}</span>
                  <div v-if="item.type === 'clarification_question' && item.data.options?.length" class="options">
                    <button v-for="option in item.data.options" :key="option" type="button" :disabled="loading" :class="['quick-option', { 'quick-option--other': option.startsWith('其他情况') }]" @click="sendQuickReply(option)">
                      <span>{{ option }}</span><span v-if="!option.startsWith('其他情况')" class="quick-option-arrow">↗</span>
                    </button>
                  </div>
                </div>
              </article>
              <article v-if="loading && isClarifying" class="message assistant message--pending" aria-live="polite">
                <a-avatar :size="28" class="message-avatar" aria-hidden="true">A</a-avatar>
                <div class="bubble pending-bubble"><span class="pending-mark" aria-hidden="true"><i /></span><div><strong>InterviewSubAgent 正在处理本轮回答</strong><p>整理已确认信息，检查缺口，并决定下一步。</p></div></div>
              </article>
            </div>

            <form v-if="isClarifying" class="reply" @submit.prevent="sendMessage">
              <a-textarea id="code-project-reply" v-model="message" :auto-size="{ minRows: 2, maxRows: 6 }" placeholder="写下你的回答，或补充任何你认为重要的细节…" @keydown.enter.exact.prevent="sendMessage" />
              <a-button type="primary" html-type="submit" :loading="loading">发送 <span class="button-arrow">↗</span></a-button>
            </form>
          </section>
        </a-tab-pane>

        <a-tab-pane key="records" title="生成记录">
          <section class="record-card">
            <div class="record-section"><div class="record-heading"><span class="section-label">{{ t('specToGraph.codeProjectVersions') }}</span><span class="record-count">{{ t('specToGraph.codeProjectVersionCount', { count: codeVersions.length }) }}</span></div><ol v-if="codeVersions.length" class="version-list"><li v-for="({ version, revision }, index) in codeVersions" :key="version.id" class="version-item"><span class="version-badge">V{{ revision }}</span><div><strong>{{ versionLabel(String(version.snapshot?.stage || '')) }}</strong><span>{{ versionTime(version) }}</span></div><span v-if="index === 0" class="version-current">{{ t('specToGraph.codeProjectVersionCurrent') }}</span></li></ol><p v-else class="empty-record">{{ t('specToGraph.codeProjectVersionEmpty') }}</p></div>
            <div class="record-section"><span class="section-label">{{ t('specToGraph.codeProjectTimeline') }}</span><article v-for="event in project.timeline" :key="`${event.created_at}-${event.type}`" class="record-row"><strong>{{ timelineLabel(event.type) }}</strong><span>{{ event.created_at }}</span></article></div>
          </section>
        </a-tab-pane>
      </a-tabs>
    </template>
  </main>
</template>

<style scoped>
.code-first-project { max-width: 1120px; margin: 0 auto; padding: 0 0 40px; color: var(--app-text); }
.loading-project { display: grid; min-height: 360px; place-items: center; }
.project-topbar { display: flex; align-items: center; gap: 10px; margin-bottom: 16px; padding: 12px 0 16px; border-bottom: 1px solid var(--app-border); }.project-icon { flex: 0 0 auto; background: var(--app-primary); color: #fff; }.project-title-wrap { display: grid; flex: 1; min-width: 0; gap: 1px; }.project-title-wrap > span, .section-label { font-size: 12px; color: var(--app-text-subtle); }.project-name { width: min(360px, 100%); margin-left: -8px; }.project-name :deep(.arco-input) { padding-left: 8px; border-color: transparent; background: transparent; color: var(--app-text); font-size: 16px; font-weight: 600; }.project-name :deep(.arco-input:hover), .project-name :deep(.arco-input:focus) { border-color: var(--app-border); background: var(--app-surface); }.project-progress { display: flex; align-items: center; gap: 7px; color: var(--app-text-muted); font-size: 12px; }.project-progress strong { color: var(--app-primary); font-size: 13px; }.history-button { border-color: var(--app-border); color: var(--app-text); }
.project-tabs :deep(.arco-tabs-content) { padding-top: 16px; }.chat-card, .demo-shell, .record-card { border: 1px solid var(--app-border); border-radius: var(--app-radius); background: var(--app-surface); }.chat-card { overflow: hidden; }.chat-header { display: flex; align-items: center; justify-content: space-between; gap: 10px; min-height: 70px; padding: 15px 20px; border-bottom: 1px solid var(--app-border); }.chat-header p { margin: 5px 0 0; color: var(--app-text-muted); font-size: 13px; }.interview-meta { display: flex; align-items: center; justify-content: flex-end; gap: 8px; }.runtime-chip, .round { flex: 0 0 auto; padding: 4px 8px; border-radius: 4px; background: var(--app-primary-soft); color: var(--app-primary); font-size: 12px; }.runtime-chip { display: inline-flex; align-items: center; gap: 5px; max-width: 310px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; border: 1px solid color-mix(in srgb, var(--app-primary) 16%, transparent); }.runtime-chip i { width: 6px; height: 6px; border-radius: 50%; background: #18a46e; box-shadow: 0 0 0 3px color-mix(in srgb, #18a46e 14%, transparent); }.runtime-chip--fallback { color: #b25b12; background: #fff7ed; border-color: #fed7aa; }.runtime-chip--fallback i { background: #d97706; box-shadow: 0 0 0 3px color-mix(in srgb, #d97706 14%, transparent); }
.messages { display: grid; gap: 16px; padding: 20px; background: var(--app-bg-muted); }.message { display: flex; align-items: flex-start; gap: 9px; }.message.user { flex-direction: row-reverse; }.message-avatar { flex: 0 0 auto; background: var(--app-primary); color: #fff; font-size: 12px; }.message.user .message-avatar { background: #64748b; }.bubble { max-width: min(690px, 84%); padding: 10px 13px; border: 1px solid var(--app-border); border-radius: var(--app-radius); background: var(--app-surface); color: var(--app-text); }.message.user .bubble { border-color: color-mix(in srgb, var(--app-primary) 18%, var(--app-surface)); background: var(--app-primary-soft); }.bubble p { margin: 0; white-space: pre-wrap; font-size: 14px; line-height: 1.7; }.message-trace { display: inline-flex; margin-top: 10px; padding: 2px 6px; border-radius: 3px; background: color-mix(in srgb, #18a46e 10%, transparent); color: #16875a; font-size: 11px; line-height: 1.45; }.message-trace--fallback { background: #fff7ed; color: #b25b12; }.message--pending .message-avatar { background: color-mix(in srgb, var(--app-primary) 78%, #fff); }.pending-bubble { display: flex; align-items: center; gap: 10px; min-width: 280px; background: color-mix(in srgb, var(--app-primary-soft) 66%, var(--app-surface)); }.pending-bubble strong { display: block; font-size: 13px; font-weight: 600; }.pending-bubble p { margin-top: 2px; color: var(--app-text-muted); font-size: 12px; line-height: 1.5; }.pending-mark { display: grid; width: 20px; height: 20px; flex: 0 0 auto; place-items: center; border: 1px solid color-mix(in srgb, var(--app-primary) 22%, transparent); border-radius: 50%; }.pending-mark i { width: 8px; height: 8px; border: 2px solid var(--app-primary); border-top-color: transparent; border-radius: 50%; animation: interview-pulse .9s linear infinite; }.options { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 14px; padding-top: 12px; border-top: 1px solid color-mix(in srgb, var(--app-primary) 12%, transparent); }.quick-option { display: inline-flex; align-items: center; gap: 8px; min-height: 32px; padding: 5px 10px; border: 1px solid color-mix(in srgb, var(--app-primary) 22%, var(--app-surface)); border-radius: 6px; background: var(--app-primary-soft); color: var(--app-text); font: inherit; font-size: 12px; line-height: 1.35; text-align: left; cursor: pointer; transition: border-color .16s ease, background-color .16s ease, color .16s ease, transform .16s ease; }.quick-option:hover:not(:disabled) { border-color: var(--app-primary); background: color-mix(in srgb, var(--app-primary) 16%, var(--app-surface)); color: var(--app-primary); transform: translateY(-1px); }.quick-option:focus-visible { outline: 2px solid var(--app-primary); outline-offset: 2px; }.quick-option:disabled { cursor: wait; opacity: .55; }.quick-option--other { border-style: dashed; background: var(--app-surface); color: var(--app-text-muted); }.quick-option-arrow { color: var(--app-primary); font-size: 13px; line-height: 1; } @keyframes interview-pulse { to { transform: rotate(360deg); } }
.reply { display: grid; grid-template-columns: 1fr auto; gap: 10px; padding: 14px 20px; border-top: 1px solid var(--app-border); background: var(--app-surface); }.reply :deep(.arco-btn) { align-self: end; }.button-arrow { display: none; }
.validation-block, .demo-shell, .run-card, .feedback-card { padding: 20px; }.validation-block { border: 1px solid #f4d7b2; border-radius: var(--app-radius); background: #fffaf2; }.validation-block h2 { margin: 8px 0; color: var(--app-text); font-size: 17px; }.validation-block p { margin: 0; color: var(--app-text-muted); font-size: 13px; line-height: 1.7; }.validation-block pre { margin: 14px 0 0; padding: 12px; overflow: auto; border-radius: 6px; background: #fff1ed; color: #bd4b32; font: 12px/1.6 ui-monospace, SFMono-Regular, Menlo, monospace; }.demo-shell { overflow: hidden; }.demo-heading, .run-heading { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; }.demo-heading p, .feedback-card p { margin: 5px 0 0; color: var(--app-text-muted); font-size: 13px; line-height: 1.6; }.feedback-state { color: var(--app-primary) !important; }.feedback-state--working::before { display: inline-block; width: 6px; height: 6px; margin-right: 7px; border-radius: 50%; background: currentColor; content: ''; animation: feedback-pulse 1s ease-in-out infinite; }.validation-state { display: inline-flex; align-items: center; gap: 7px; padding: 4px 8px; border-radius: 4px; background: #ecfdf3; color: #16875a; font-size: 12px; }.validation-state i { width: 6px; height: 6px; border-radius: 50%; background: currentColor; }.demo-form { display: grid; gap: 16px; margin-top: 20px; }.demo-field { display: grid; gap: 7px; }.demo-field > span { font-size: 13px; font-weight: 500; }.demo-field em { margin-left: 3px; color: #d64545; font-style: normal; }.demo-field :deep(textarea), .demo-field :deep(input) { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }.demo-submit { display: flex; justify-content: flex-end; }.run-card, .feedback-card { margin-top: 14px; border: 1px solid var(--app-border); border-radius: var(--app-radius); background: var(--app-surface); }.run-heading { align-items: center; }.run-state { padding: 3px 7px; border-radius: 4px; font-size: 12px; }.run-state--succeeded { background: #ecfdf3; color: #16875a; }.run-state--failed { background: #fff1f0; color: #c33c3c; }.run-output { margin: 14px 0 0; padding: 14px; overflow: auto; border-radius: 6px; background: var(--app-bg-muted); color: var(--app-text); font: 12px/1.7 ui-monospace, SFMono-Regular, Menlo, monospace; }.download-button { margin-top: 12px; }.run-empty, .run-error { margin: 14px 0 0; padding: 14px; border-radius: 6px; background: var(--app-bg-muted); color: var(--app-text-muted); font-size: 13px; line-height: 1.7; }.run-error { background: #fff8f7; color: #b33b3b; }.feedback-card { display: grid; grid-template-columns: minmax(0, 1fr) minmax(340px, 1.2fr); gap: 22px; align-items: start; }.feedback-form { display: grid; gap: 9px; }.feedback-form :deep(.arco-btn) { justify-self: end; }.actions { display: flex; justify-content: flex-end; gap: 10px; margin-top: 18px; }.record-card { display: grid; gap: 0; overflow: hidden; }.record-section { display: grid; gap: 10px; padding: 18px 20px; }.record-section + .record-section { border-top: 1px solid var(--app-border); }.record-heading, .version-item, .record-row { display: flex; align-items: center; justify-content: space-between; gap: 16px; }.record-count, .version-item span, .record-row span { color: var(--app-text-muted); font-size: 12px; }.version-list { display: grid; gap: 8px; margin: 0; padding: 0; list-style: none; }.version-item { padding: 10px 0; border-bottom: 1px dashed var(--app-border); }.version-item:last-child { border-bottom: 0; }.version-badge { min-width: 34px; padding: 3px 7px; border-radius: 4px; background: var(--app-primary-soft); color: var(--app-primary) !important; font-weight: 600; text-align: center; }.version-item > div { display: grid; flex: 1; gap: 3px; }.version-item strong, .record-row strong { color: var(--app-text); font-weight: 500; }.version-current { padding: 2px 6px; border-radius: 3px; background: #ecfdf3; color: #16875a !important; }.record-row { padding: 9px 0; border-bottom: 1px dashed var(--app-border); font-size: 13px; }.record-row:last-child { border-bottom: 0; }.empty-record { margin: 0; color: var(--app-text-muted); font-size: 13px; } @keyframes feedback-pulse { 50% { opacity: .3; transform: scale(.8); } }
@media (max-width: 720px) { .project-progress { display: none; }.history-button { font-size: 0; }.history-button::after { content: "记录"; font-size: 12px; }.reply { grid-template-columns: 1fr; }.reply :deep(.arco-btn) { justify-self: end; }.feedback-card { grid-template-columns: 1fr; gap: 14px; }.actions { flex-wrap: wrap; } }
</style>
