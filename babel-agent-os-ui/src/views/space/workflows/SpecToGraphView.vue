<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { Message, Modal } from '@arco-design/web-vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import MermaidOutput from '@/components/preview/MermaidOutput.vue'
import type {
  SpecToGraphConversationTurn,
  SpecToGraphNodeSummary,
  SpecToGraphPreflight,
  SpecToGraphPreview,
  SpecToGraphPreviewTask,
  SpecToGraphRequest,
} from '@/models/spec-to-graph'
import type { UserRuntimeConfig } from '@/models/runtime'
import {
  confirmSpecToGraph,
  createSpecToGraphPreviewTask,
  getSpecToGraphPreviewTask,
  preflightSpecToGraph,
  regenerateSpecToGraphPreviewNode,
  reviseSpecToGraphPreviewTask,
  resumeSpecToGraphPreviewTask,
} from '@/services/spec-to-graph'
import { getUserRuntimeConfigs } from '@/services/runtime'

type StepKey = 1 | 2 | 3

const router = useRouter()
const route = useRoute()
const { t } = useI18n()

const form = reactive({
  name: '',
  input_type: 'markdown',
  source_text: '',
  supplement_text: '',
  model_config_id: '',
})

const activeStep = ref<StepKey>(1)
const preflight = ref<SpecToGraphPreflight | null>(null)
const preview = ref<SpecToGraphPreview | null>(null)
const conversation = ref<SpecToGraphConversationTurn[]>([])
const conversationDraft = ref('')
const graphRevisionDraft = ref('')
const previewTask = ref<SpecToGraphPreviewTask | null>(null)
const missingAnswers = reactive<Record<string, string>>({})
const runtimeConfigs = ref<UserRuntimeConfig[]>([])
const loadingConfigs = ref(false)
const preflightLoading = ref(false)
const previewLoading = ref(false)
const confirmLoading = ref(false)
const revisionLoading = ref(false)
const repairingNodeIds = ref<string[]>([])
let taskPollTimer: ReturnType<typeof setTimeout> | null = null

const steps = [
  { key: 1, title: '预检核心', desc: '识别目标、输入、输出和步骤' },
  { key: 2, title: '生成预览', desc: '承接预检结果生成图和节点摘要' },
  { key: 3, title: '资产化', desc: '确认后创建工作流草稿和版本' },
] as const

const missingQuestions = computed(() => preflight.value?.questions ?? [])
const recognized = computed(() => preflight.value?.recognized)
const capabilityPlan = computed(() => preflight.value?.capability_plan)
const missingCapabilities = computed(() => capabilityPlan.value?.missing_capabilities ?? [])
const nodeSummaries = computed<SpecToGraphNodeSummary[]>(() => preview.value?.node_summaries ?? [])
const generatedNodes = computed(
  () => nodeSummaries.value.filter((node) => node.status === 'generated').length,
)
const pendingNodes = computed(
  () => nodeSummaries.value.filter((node) => node.status !== 'generated').length,
)
const failedNodes = computed(() => nodeSummaries.value.filter((node) => node.status === 'failed'))
const currentStepTitle = computed(
  () => steps.find((step) => step.key === activeStep.value)?.title ?? '',
)
const currentStepDesc = computed(
  () => steps.find((step) => step.key === activeStep.value)?.desc ?? '',
)

const selectedRuntimeConfig = computed(() =>
  runtimeConfigs.value.find((config) => config.id === form.model_config_id),
)

const canOpenPreview = computed(() => Boolean(preflight.value?.can_generate_graph))
const canConfirm = computed(
  () =>
    Boolean(preview.value?.can_generate) &&
    previewTask.value?.status !== 'needs_repair' &&
    preview.value?.validation_report?.runnable !== false,
)
const taskSteps = computed(() => previewTask.value?.progress?.steps ?? [])
const taskIsActive = computed(() => ['queued', 'running'].includes(previewTask.value?.status ?? ''))
const taskProgressPercent = computed(() => {
  const total = previewTask.value?.progress?.total_count ?? 5
  const completed = previewTask.value?.progress?.completed_count ?? 0
  return Math.round((completed / Math.max(total, 1)) * 100)
})
const stageTitle = (stage: string) => t(`specToGraph.stages.${stage}`)
const taskStatusLabel = (status: string) => t(`specToGraph.status.${status}`)
const taskStatusColor = (status: string) => {
  if (status === 'completed') return 'green'
  if (status === 'running') return 'blue'
  if (status === 'paused' || status === 'failed' || status === 'needs_repair') return 'red'
  return 'gray'
}

const buildBasePayload = (): SpecToGraphRequest => ({
  source_text: form.source_text.trim(),
  supplement_text: form.supplement_text.trim(),
  input_type: form.input_type as SpecToGraphRequest['input_type'],
  conversation: conversation.value,
  model_config: form.model_config_id ? { runtime_config_id: form.model_config_id } : undefined,
  preflight_mode: 'model',
})

const assertSourceText = () => {
  if (!form.source_text.trim()) {
    Message.warning('请先粘贴 SOP、Markdown、长文本或 Skill 文本说明')
    return false
  }
  return true
}

const resetGeneratedState = () => {
  stopTaskPolling()
  preflight.value = null
  preview.value = null
  previewTask.value = null
  conversation.value = []
  Object.keys(missingAnswers).forEach((key) => delete missingAnswers[key])
  activeStep.value = 1
  if (route.query.task_id) {
    void router.replace({ query: { ...route.query, task_id: undefined } })
  }
}

const stopTaskPolling = () => {
  if (taskPollTimer) clearTimeout(taskPollTimer)
  taskPollTimer = null
}

const clearAnsweredQuestions = () => {
  missingQuestions.value.forEach((question) => {
    if (preflight.value?.missing_fields.includes(question.field)) return
    delete missingAnswers[question.field]
  })
}

const loadRuntimeConfigs = async () => {
  try {
    loadingConfigs.value = true
    const resp = await getUserRuntimeConfigs('chat_model')
    runtimeConfigs.value = resp.data
    const gemmaConfig = runtimeConfigs.value.find((config) =>
      `${config.display_name} ${config.model_name}`.toLowerCase().includes('gemma'),
    )
    form.model_config_id = gemmaConfig?.id || runtimeConfigs.value[0]?.id || ''
  } finally {
    loadingConfigs.value = false
  }
}

const handlePreflight = async () => {
  if (!assertSourceText()) return
  try {
    preflightLoading.value = true
    preview.value = null
    const resp = await preflightSpecToGraph(buildBasePayload())
    preflight.value = resp.data
    conversation.value = resp.data.conversation ?? conversation.value
    clearAnsweredQuestions()
    if (resp.data.core_complete) {
      activeStep.value = 2
      Message.success(
        resp.data.can_generate_graph
          ? '信息确认完成，可以生成流程图'
          : '核心信息完整，请确认执行细节',
      )
    } else {
      activeStep.value = 1
      Message.warning('核心信息还不完整，请按提示补充')
    }
  } finally {
    preflightLoading.value = false
  }
}

const handlePreview = async () => {
  if (!assertSourceText()) return
  if (!preflight.value?.can_generate_graph) {
    await handlePreflight()
    if (!preflight.value?.can_generate_graph) return
  }
  try {
    previewLoading.value = true
    activeStep.value = 2
    const resp = await createSpecToGraphPreviewTask({
      ...buildBasePayload(),
      preflight_snapshot: preflight.value,
    })
    await applyPreviewTask(resp.data)
    if (taskIsActive.value) scheduleTaskPoll()
  } catch {
    previewLoading.value = false
  }
}

const applyPreviewTask = async (task: SpecToGraphPreviewTask) => {
  previewTask.value = task
  previewLoading.value = ['queued', 'running'].includes(task.status)
  await router.replace({ query: { ...route.query, task_id: task.task_id } })

  const taskPreflight = task.result?.preflight
  if (taskPreflight) {
    preflight.value = taskPreflight
    conversation.value = taskPreflight.conversation ?? conversation.value
  }
  if (task.status === 'completed' && task.result?.can_generate) {
    preview.value = task.result as SpecToGraphPreview
    preflight.value = preview.value.preflight
    activeStep.value = 3
    previewLoading.value = false
    stopTaskPolling()
    Message.success(t('specToGraph.previewCompleted'))
    return
  }
  if (task.status === 'needs_repair' && task.result?.can_generate) {
    preview.value = task.result as SpecToGraphPreview
    preflight.value = preview.value.preflight
    activeStep.value = 3
    previewLoading.value = false
    stopTaskPolling()
    return
  }
  if (task.status === 'waiting_for_user') {
    activeStep.value = taskPreflight?.core_complete ? 2 : 1
    previewLoading.value = false
    stopTaskPolling()
    return
  }
  activeStep.value = 2
}

const pollPreviewTask = async () => {
  if (!previewTask.value) return
  try {
    const resp = await getSpecToGraphPreviewTask(previewTask.value.task_id)
    await applyPreviewTask(resp.data)
    if (resp.data.status === 'interrupted') {
      const resumed = await resumeSpecToGraphPreviewTask(resp.data.task_id)
      await applyPreviewTask(resumed.data)
    }
    if (taskIsActive.value) scheduleTaskPoll()
  } catch {
    previewLoading.value = false
    stopTaskPolling()
  }
}

const scheduleTaskPoll = () => {
  stopTaskPolling()
  taskPollTimer = setTimeout(() => void pollPreviewTask(), 1200)
}

const handleResumeTask = async () => {
  if (!previewTask.value) return
  previewLoading.value = true
  const resp = await resumeSpecToGraphPreviewTask(previewTask.value.task_id)
  await applyPreviewTask(resp.data)
  if (taskIsActive.value) scheduleTaskPoll()
}

const handleConversationSubmit = async () => {
  const answer = conversationDraft.value.trim()
  if (!answer) return
  conversation.value = [
    ...conversation.value,
    {
      round: conversation.value.length + 1,
      stage: 'user_followup',
      field: preflight.value?.hard_missing_fields?.length
        ? `core_supplement_${conversation.value.length + 1}`
        : `followup_${conversation.value.length + 1}`,
      label: t('specToGraph.additionalContext'),
      question: t('specToGraph.additionalContextQuestion'),
      answer,
      status: 'answered',
    },
  ]
  conversationDraft.value = ''
  await handlePreflight()
}

const handleGraphRevision = async () => {
  if (!previewTask.value || !graphRevisionDraft.value.trim()) return
  try {
    revisionLoading.value = true
    const resp = await reviseSpecToGraphPreviewTask(
      previewTask.value.task_id,
      graphRevisionDraft.value.trim(),
    )
    graphRevisionDraft.value = ''
    await applyPreviewTask(resp.data)
    const summaries = resp.data.result.change_summary ?? []
    Message.success(summaries[summaries.length - 1] || '流程图已更新')
  } finally {
    revisionLoading.value = false
  }
}

const handleRegenerateNode = async (node: SpecToGraphNodeSummary) => {
  if (!previewTask.value || repairingNodeIds.value.includes(node.node_id)) return
  try {
    repairingNodeIds.value = [...repairingNodeIds.value, node.node_id]
    const modelConfig = form.model_config_id
      ? { runtime_config_id: form.model_config_id }
      : undefined
    const resp = await regenerateSpecToGraphPreviewNode(
      previewTask.value.task_id,
      node.node_id,
      modelConfig,
    )
    await applyPreviewTask(resp.data)
    const repairedNode = resp.data.result.node_summaries?.find(
      (item) => item.node_id === node.node_id,
    )
    if (resp.data.status === 'completed') {
      Message.success(t('specToGraph.nodeRepairSuccess', { name: node.node_name }))
    } else if (repairedNode?.regeneration?.suggest_model_switch) {
      Message.warning(t('specToGraph.switchModelSuggestion'))
    } else {
      Message.warning(t('specToGraph.nodeRepairFailed'))
    }
  } finally {
    repairingNodeIds.value = repairingNodeIds.value.filter((id) => id !== node.node_id)
  }
}

const handleSubmitAnswers = async () => {
  if (!preflight.value || !missingQuestions.value.length) return
  const unanswered = missingQuestions.value.filter(
    (question) => !missingAnswers[question.field]?.trim(),
  )
  if (unanswered.length) {
    Message.warning(`请先回答：${unanswered.map((item) => item.label).join('、')}`)
    return
  }

  const round = preflight.value.conversation_turn?.round ?? conversation.value.length + 1
  const answeredTurns = missingQuestions.value.map((question) => ({
    round,
    stage: question.stage || 'interview_loop',
    field: question.field,
    label: question.label,
    question: question.question,
    answer: missingAnswers[question.field].trim(),
    status: 'answered',
  }))
  conversation.value = [...conversation.value, ...answeredTurns]
  Object.keys(missingAnswers).forEach((key) => delete missingAnswers[key])
  await handlePreflight()
}

const performConfirm = async () => {
  if (!preview.value?.can_generate) {
    Message.warning('请先完成图预览')
    return
  }

  try {
    confirmLoading.value = true
    const resp = await confirmSpecToGraph({
      ...buildBasePayload(),
      name: form.name.trim() || preview.value.spec.goal || 'AgentOS 工作流草稿',
      preview: preview.value,
      preview_task_id: previewTask.value?.task_id,
      graph_confirmed: true,
      model_config: form.model_config_id
        ? {
            runtime_config_id: form.model_config_id,
            parameters: {
              temperature: 0.7,
              max_tokens: 1024,
            },
          }
        : undefined,
    })
    Message.success('工作流草稿和解决方案资产已生成')
    await router.push({
      name: 'space-workflows-detail',
      params: { workflow_id: resp.data.workflow_id },
    })
  } finally {
    confirmLoading.value = false
  }
}

const handleConfirm = () => {
  if (!preview.value?.can_generate) {
    Message.warning('请先完成图预览')
    return
  }
  Modal.confirm({
    title: t('specToGraph.finalConfirmTitle'),
    content: t('specToGraph.finalConfirmContent'),
    okText: t('specToGraph.finalConfirmAction'),
    cancelText: t('specToGraph.continueEditing'),
    onOk: performConfirm,
  })
}

const goStep = (step: StepKey) => {
  if (step === 2 && !canOpenPreview.value) return
  if (step === 3 && !canConfirm.value) return
  activeStep.value = step
}

onMounted(async () => {
  await loadRuntimeConfigs()
  const taskId = typeof route.query.task_id === 'string' ? route.query.task_id : ''
  if (taskId) {
    const resp = await getSpecToGraphPreviewTask(taskId)
    const request = resp.data.request
    form.source_text = request.source_text ?? ''
    form.supplement_text = request.supplement_text ?? ''
    form.input_type = request.input_type ?? 'markdown'
    conversation.value = request.conversation ?? []
    const runtimeConfigId = request.model_config?.runtime_config_id
    if (runtimeConfigId) form.model_config_id = String(runtimeConfigId)
    await applyPreviewTask(resp.data)
    if (resp.data.status === 'interrupted') await handleResumeTask()
    else if (taskIsActive.value) scheduleTaskPoll()
  }
})

onBeforeUnmount(stopTaskPolling)
</script>

<template>
  <div class="h-full overflow-hidden pb-6">
    <div class="grid h-full grid-cols-[420px_minmax(0,1fr)] gap-4">
      <section class="min-h-0 overflow-y-auto rounded-lg border border-gray-200 bg-white p-4">
        <div class="mb-4 flex items-center justify-between">
          <div>
            <div class="text-base font-semibold text-gray-900">文档生成工作流</div>
            <div class="mt-1 text-xs text-gray-500">按步骤把文档转成可追踪的工作流资产。</div>
          </div>
          <a-tag color="blue">MVP</a-tag>
        </div>

        <div class="mb-4 rounded-lg border border-gray-100 bg-gray-50 p-3">
          <button
            v-for="step in steps"
            :key="step.key"
            type="button"
            class="grid w-full grid-cols-[28px_minmax(0,1fr)] gap-2 rounded-md px-2 py-2 text-left transition"
            :class="[
              activeStep === step.key ? 'bg-white shadow-sm' : 'hover:bg-white/70',
              (step.key === 2 && !canOpenPreview) || (step.key === 3 && !canConfirm)
                ? 'cursor-not-allowed opacity-60'
                : '',
            ]"
            @click="goStep(step.key)"
          >
            <span
              class="flex h-6 w-6 items-center justify-center rounded-full text-xs font-semibold"
              :class="
                activeStep === step.key ? 'bg-blue-600 text-white' : 'bg-gray-200 text-gray-600'
              "
            >
              {{ step.key }}
            </span>
            <span class="min-w-0">
              <span class="block text-sm font-medium text-gray-900">{{ step.title }}</span>
              <span class="block truncate text-xs text-gray-500">{{ step.desc }}</span>
            </span>
          </button>
        </div>

        <a-form layout="vertical" :model="form">
          <a-form-item field="name" label="工作流名称">
            <a-input v-model="form.name" placeholder="默认使用识别到的目标" allow-clear />
          </a-form-item>

          <a-form-item field="input_type" label="输入类型">
            <a-select v-model="form.input_type" @change="resetGeneratedState">
              <a-option value="markdown">Markdown / 长文本</a-option>
              <a-option value="sop">SOP</a-option>
              <a-option value="skill_text">纯文本 Skill</a-option>
              <a-option value="text">普通文本</a-option>
            </a-select>
          </a-form-item>

          <a-form-item field="model_config_id" label="生成后节点模型">
            <a-select
              v-model="form.model_config_id"
              :loading="loadingConfigs"
              allow-clear
              placeholder="未选择时使用后端默认配置"
              @change="resetGeneratedState"
            >
              <a-option v-for="config in runtimeConfigs" :key="config.id" :value="config.id">
                {{ config.display_name }} · {{ config.model_name }}
              </a-option>
            </a-select>
          </a-form-item>

          <a-form-item field="source_text" label="原始文档">
            <a-textarea
              v-model="form.source_text"
              :auto-size="{ minRows: 12, maxRows: 18 }"
              placeholder="粘贴 SOP、Markdown、长文本或纯文本 Skill 说明"
              @input="resetGeneratedState"
            />
          </a-form-item>

          <a-form-item field="supplement_text" label="补充说明">
            <a-textarea
              v-model="form.supplement_text"
              :auto-size="{ minRows: 5, maxRows: 8 }"
              placeholder="补充目标、输入、输出、关键步骤等信息"
              @input="resetGeneratedState"
            />
          </a-form-item>
        </a-form>

        <div class="sticky bottom-0 -mx-4 -mb-4 border-t border-gray-100 bg-white p-4">
          <div
            v-if="selectedRuntimeConfig"
            class="mb-3 rounded bg-gray-50 px-3 py-2 text-xs text-gray-600"
          >
            当前模型：{{ selectedRuntimeConfig.display_name }} ·
            {{ selectedRuntimeConfig.model_name }}
          </div>
          <a-button
            v-if="activeStep === 1"
            type="primary"
            long
            :loading="preflightLoading"
            @click="handlePreflight"
          >
            下一步：预检核心信息
          </a-button>
          <div
            v-if="activeStep === 1 && preflightLoading"
            class="mt-2 text-center text-xs text-blue-600"
          >
            RequirementSubAgent 正在调用所选模型理解需求并检查核心缺口…
          </div>
          <div v-else-if="activeStep === 2" class="grid grid-cols-2 gap-2">
            <a-button @click="activeStep = 1">返回修改</a-button>
            <a-button
              type="primary"
              :loading="previewLoading"
              :disabled="!preflight?.can_generate_graph"
              @click="handlePreview"
            >
              下一步：生成图预览
            </a-button>
          </div>
          <div v-else class="grid grid-cols-2 gap-2">
            <a-button @click="activeStep = 2">返回预览</a-button>
            <a-button
              type="primary"
              status="success"
              :loading="confirmLoading"
              :disabled="!canConfirm"
              @click="handleConfirm"
            >
              生成工作流资产
            </a-button>
          </div>
        </div>
      </section>

      <section class="min-h-0 overflow-y-auto rounded-lg border border-gray-200 bg-white p-4">
        <div class="mb-4 flex items-center justify-between">
          <div>
            <div class="text-base font-semibold text-gray-900">{{ currentStepTitle }}</div>
            <div class="mt-1 text-xs text-gray-500">{{ currentStepDesc }}</div>
          </div>
          <a-tag v-if="preflight" :color="preflight.can_generate_graph ? 'green' : 'orange'">
            {{
              preflight.can_generate_graph
                ? '可生成图'
                : preflight.core_complete
                  ? '待确认细节'
                  : '需补充'
            }}
          </a-tag>
        </div>

        <a-empty
          v-if="!preflight && !preview"
          description="请先在左侧粘贴文档，然后点击下一步"
          class="h-[360px] justify-center"
        />

        <div v-else-if="activeStep === 1" class="space-y-4">
          <a-alert v-if="preflight?.requirement_runtime?.mode === 'model'" type="info">
            本次预检由 {{ preflight.requirement_runtime.subagent }} 调用
            {{ preflight.requirement_runtime.display_name || preflight.requirement_runtime.model }}
            重新分析完成；未复用历史结果。
          </a-alert>
          <a-alert v-if="preflight" :type="preflight.can_generate ? 'success' : 'warning'">
            {{ preflight.missing_summary || preflight.message }}
          </a-alert>

          <div
            v-if="preflight?.memory"
            class="rounded-lg border border-blue-100 bg-blue-50 px-3 py-2 text-sm text-blue-900"
          >
            记忆摘要：{{ preflight.memory.summary }}
          </div>

          <div
            v-if="capabilityPlan?.required_capabilities?.length"
            class="rounded-lg border border-gray-200"
          >
            <div class="border-b border-gray-100 px-3 py-2 text-sm font-semibold text-gray-900">
              执行能力计划
            </div>
            <div class="space-y-2 p-3">
              <div class="flex flex-wrap gap-2 text-xs">
                <a-tag color="blue">{{ capabilityPlan.runtime || 'compiler' }}</a-tag>
                <a-tag v-if="capabilityPlan.upgrade_path" color="purple">
                  {{ capabilityPlan.upgrade_path }}
                </a-tag>
              </div>
              <div
                v-for="capability in capabilityPlan.required_capabilities"
                :key="capability.capability_id || capability.label"
                class="rounded-md bg-gray-50 px-3 py-2"
              >
                <div class="flex items-center justify-between gap-2">
                  <div class="text-sm font-medium text-gray-900">{{ capability.label }}</div>
                  <a-tag size="small" color="orange">{{ capability.status }}</a-tag>
                </div>
                <div class="mt-1 text-xs text-gray-600">{{ capability.reason }}</div>
              </div>
            </div>
          </div>

          <div v-if="preflight" class="rounded-lg border border-gray-200">
            <div class="border-b border-gray-100 px-3 py-2 text-sm font-semibold text-gray-900">
              {{ t('specToGraph.conversationTitle') }}
            </div>
            <div
              v-if="conversation.length"
              class="max-h-64 divide-y divide-gray-100 overflow-y-auto"
            >
              <div
                v-for="(turn, index) in conversation"
                :key="`${turn.field}-${index}`"
                class="px-3 py-3"
              >
                <div class="text-xs text-gray-500">Q{{ index + 1 }} · {{ turn.label }}</div>
                <div class="mt-1 text-sm text-gray-700">{{ turn.question }}</div>
                <div class="mt-2 rounded bg-gray-50 px-2 py-1 text-sm text-gray-900">
                  {{ turn.answer }}
                </div>
              </div>
            </div>
            <div v-else class="px-3 pt-3 text-sm text-gray-600">
              {{ t('specToGraph.conversationReady') }}
            </div>
            <div class="flex gap-2 p-3">
              <a-textarea
                v-model="conversationDraft"
                :auto-size="{ minRows: 2, maxRows: 4 }"
                :placeholder="t('specToGraph.conversationPlaceholder')"
                @keydown.ctrl.enter.prevent="handleConversationSubmit"
                @keydown.meta.enter.prevent="handleConversationSubmit"
              />
              <a-button
                type="primary"
                :loading="preflightLoading"
                :disabled="!conversationDraft.trim()"
                @click="handleConversationSubmit"
              >
                {{ t('specToGraph.send') }}
              </a-button>
            </div>
          </div>

          <div v-if="recognized" class="grid grid-cols-2 gap-3">
            <div class="rounded-lg border border-gray-200 p-3">
              <div class="mb-1 text-xs text-gray-500">目标</div>
              <div class="text-sm text-gray-900">{{ recognized.goal || '-' }}</div>
            </div>
            <div class="rounded-lg border border-gray-200 p-3">
              <div class="mb-1 text-xs text-gray-500">输入来源</div>
              <div class="text-sm text-gray-900">{{ recognized.input_source || '-' }}</div>
            </div>
            <div class="rounded-lg border border-gray-200 p-3">
              <div class="mb-1 text-xs text-gray-500">期望输出</div>
              <div class="text-sm text-gray-900">{{ recognized.expected_output || '-' }}</div>
            </div>
            <div class="rounded-lg border border-gray-200 p-3">
              <div class="mb-1 text-xs text-gray-500">关键步骤</div>
              <div class="text-sm text-gray-900">{{ recognized.key_steps?.length || 0 }} 个</div>
            </div>
          </div>
        </div>

        <div v-else-if="activeStep === 2" class="space-y-4">
          <a-alert
            v-if="preflight?.requirement_runtime?.mode === 'model' && !previewTask"
            type="info"
          >
            RequirementSubAgent 已调用
            {{ preflight.requirement_runtime.display_name || preflight.requirement_runtime.model }}
            重新分析本次输入，耗时
            {{ preflight.requirement_runtime.duration_ms || 1 }}ms；未复用历史结果。
          </a-alert>
          <a-alert
            v-if="!previewTask"
            :type="preflight?.can_generate_graph ? 'success' : 'warning'"
          >
            {{ preflight?.missing_summary }}
          </a-alert>

          <div
            v-if="missingQuestions.length && preflight?.core_complete"
            class="rounded-lg border border-orange-100 bg-orange-50 p-3"
          >
            <div class="mb-2 text-sm font-semibold text-orange-800">
              确认影响流程的执行细节（最多 5 个）
            </div>
            <div class="flex flex-col gap-3">
              <div
                v-for="(question, index) in missingQuestions"
                :key="question.field"
                class="rounded-md bg-white/80 p-3 text-sm text-orange-900"
              >
                <div class="font-medium">{{ index + 1 }}. {{ question.question }}</div>
                <div v-if="question.options?.length" class="mt-2 flex flex-wrap gap-1">
                  <a-tag
                    v-for="option in question.options"
                    :key="option.label"
                    size="small"
                    color="orange"
                    class="cursor-pointer"
                    @click="missingAnswers[question.field] = option.description"
                  >
                    {{ option.label }}
                  </a-tag>
                </div>
                <a-textarea
                  v-model="missingAnswers[question.field]"
                  class="mt-2"
                  :auto-size="{ minRows: 2, maxRows: 4 }"
                  :placeholder="`回答${question.label}`"
                />
              </div>
            </div>
            <a-button
              class="mt-3"
              type="primary"
              :loading="preflightLoading"
              @click="handleSubmitAnswers"
            >
              提交细节并重新检查
            </a-button>
          </div>

          <div v-if="preflight && !previewTask" class="rounded-lg border border-gray-200">
            <div class="border-b border-gray-100 px-3 py-2 text-sm font-semibold text-gray-900">
              {{ t('specToGraph.conversationTitle') }}
            </div>
            <div class="px-3 pt-3 text-sm text-gray-600">
              {{ t('specToGraph.conversationReady') }}
            </div>
            <div class="flex gap-2 p-3">
              <a-textarea
                v-model="conversationDraft"
                :auto-size="{ minRows: 2, maxRows: 4 }"
                :placeholder="t('specToGraph.conversationPlaceholder')"
                @keydown.ctrl.enter.prevent="handleConversationSubmit"
                @keydown.meta.enter.prevent="handleConversationSubmit"
              />
              <a-button
                type="primary"
                :loading="preflightLoading"
                :disabled="!conversationDraft.trim()"
                @click="handleConversationSubmit"
              >
                {{ t('specToGraph.send') }}
              </a-button>
            </div>
          </div>

          <div v-if="previewTask" class="rounded-lg border border-gray-200">
            <div class="flex items-center justify-between border-b border-gray-100 px-4 py-3">
              <div>
                <div class="text-sm font-semibold text-gray-900">
                  {{ t('specToGraph.executionProgress') }}
                </div>
                <div class="mt-1 text-xs text-gray-500">
                  {{ t('specToGraph.refreshSafe') }}
                </div>
              </div>
              <a-tag
                :color="
                  taskIsActive ? 'blue' : previewTask.status === 'completed' ? 'green' : 'orange'
                "
              >
                {{ taskStatusLabel(previewTask.status) }}
              </a-tag>
            </div>
            <div class="p-4">
              <a-progress :percent="taskProgressPercent / 100" :show-text="true" />
              <div class="mt-4 grid gap-2">
                <div
                  v-for="(step, index) in taskSteps"
                  :key="step.stage"
                  class="grid grid-cols-[32px_minmax(0,1fr)_auto] items-center gap-3 rounded-md bg-gray-50 px-3 py-2"
                >
                  <span
                    class="flex h-7 w-7 items-center justify-center rounded-full bg-white text-xs font-semibold text-gray-700"
                  >
                    {{ index + 1 }}
                  </span>
                  <div>
                    <div class="text-sm font-medium text-gray-900">
                      {{ stageTitle(step.stage) }}
                    </div>
                    <div class="text-xs text-gray-500">{{ step.subagent }}</div>
                  </div>
                  <a-tag size="small" :color="taskStatusColor(step.status)">
                    {{ taskStatusLabel(step.status) }}
                  </a-tag>
                </div>
              </div>
              <a-alert v-if="previewTask.error" class="mt-3" type="warning">
                {{ previewTask.error }}
              </a-alert>
              <a-button
                v-if="previewTask.can_resume"
                class="mt-3"
                type="primary"
                :loading="previewLoading"
                @click="handleResumeTask"
              >
                {{ t('specToGraph.resume') }}
              </a-button>
            </div>
          </div>

          <div v-if="recognized" class="rounded-lg border border-gray-200">
            <div class="border-b border-gray-100 px-3 py-2 text-sm font-semibold text-gray-900">
              上一步识别结果
            </div>
            <div class="grid grid-cols-2 gap-3 p-3">
              <div>
                <div class="mb-1 text-xs text-gray-500">目标</div>
                <div class="text-sm text-gray-900">{{ recognized.goal || '-' }}</div>
              </div>
              <div>
                <div class="mb-1 text-xs text-gray-500">输入来源</div>
                <div class="text-sm text-gray-900">{{ recognized.input_source || '-' }}</div>
              </div>
              <div>
                <div class="mb-1 text-xs text-gray-500">期望输出</div>
                <div class="text-sm text-gray-900">{{ recognized.expected_output || '-' }}</div>
              </div>
              <div>
                <div class="mb-1 text-xs text-gray-500">关键步骤</div>
                <div class="text-sm text-gray-900">{{ recognized.key_steps?.length || 0 }} 个</div>
              </div>
            </div>
          </div>

          <div v-if="recognized?.key_steps?.length" class="rounded-lg border border-gray-200">
            <div class="border-b border-gray-100 px-3 py-2 text-sm font-semibold text-gray-900">
              将进入图生成的步骤
            </div>
            <div class="divide-y divide-gray-100">
              <div
                v-for="(step, index) in recognized.key_steps"
                :key="`${index}-${step}`"
                class="flex gap-3 px-3 py-3"
              >
                <span
                  class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-blue-50 text-xs font-semibold text-blue-700"
                >
                  {{ index + 1 }}
                </span>
                <div class="text-sm text-gray-800">{{ step }}</div>
              </div>
            </div>
          </div>

          <div v-if="missingCapabilities.length" class="rounded-lg border border-orange-100">
            <div class="border-b border-orange-100 px-3 py-2 text-sm font-semibold text-orange-900">
              待生成或绑定的能力
            </div>
            <div class="divide-y divide-orange-100">
              <div
                v-for="capability in missingCapabilities"
                :key="capability.capability_id || capability.label"
                class="px-3 py-3"
              >
                <div class="text-sm font-medium text-gray-900">{{ capability.label }}</div>
                <div class="mt-1 text-xs text-gray-600">{{ capability.reason }}</div>
              </div>
            </div>
          </div>

          <div v-if="conversation.length" class="rounded-lg border border-gray-200">
            <div class="border-b border-gray-100 px-3 py-2 text-sm font-semibold text-gray-900">
              已带入图生成的访谈回答
            </div>
            <div class="divide-y divide-gray-100">
              <div
                v-for="(turn, index) in conversation"
                :key="`carry-${turn.field}-${index}`"
                class="px-3 py-2 text-sm"
              >
                <span class="text-gray-500">{{ turn.label }}：</span>
                <span class="text-gray-900">{{ turn.answer }}</span>
              </div>
            </div>
          </div>
        </div>

        <div v-else class="space-y-4">
          <a-alert v-if="previewTask?.status === 'needs_repair'" type="error">
            {{ t('specToGraph.repairRequired', { count: failedNodes.length }) }}
          </a-alert>
          <a-alert v-else type="success">
            图预览已生成。确认后会创建工作流草稿、解决方案资产和第 1 个 Graph 版本。
          </a-alert>

          <div class="grid grid-cols-3 gap-3">
            <div class="rounded-lg border border-gray-200 p-3">
              <div class="text-xs text-gray-500">节点总数</div>
              <div class="mt-1 text-xl font-semibold text-gray-900">{{ nodeSummaries.length }}</div>
            </div>
            <div class="rounded-lg border border-gray-200 p-3">
              <div class="text-xs text-gray-500">已生成节点</div>
              <div class="mt-1 text-xl font-semibold text-green-700">{{ generatedNodes }}</div>
            </div>
            <div class="rounded-lg border border-gray-200 p-3">
              <div class="text-xs text-gray-500">待补节点</div>
              <div class="mt-1 text-xl font-semibold text-orange-700">{{ pendingNodes }}</div>
            </div>
          </div>

          <div v-if="preview?.mermaid" class="grid grid-cols-[minmax(0,1fr)_340px] gap-3">
            <div class="rounded-lg border border-gray-200 p-3">
              <div class="mb-3 flex items-center justify-between">
                <div class="text-sm font-semibold text-gray-900">Mermaid 图</div>
                <a-tag>{{ nodeSummaries.length }} 个节点</a-tag>
              </div>
              <mermaid-output
                :id="`spec-to-graph-${preview.node_summaries.length}`"
                :value="preview.mermaid"
                :max-width="1000"
                :show-download-button="false"
              />
            </div>
            <div class="rounded-lg border border-gray-200">
              <div class="border-b border-gray-100 px-3 py-2 text-sm font-semibold text-gray-900">
                对话修改流程图
              </div>
              <div
                v-if="preview.revisions?.length"
                class="max-h-48 divide-y divide-gray-100 overflow-y-auto"
              >
                <div
                  v-for="revision in preview.revisions"
                  :key="revision.created_at"
                  class="px-3 py-2"
                >
                  <div class="text-xs text-gray-500">{{ revision.instruction }}</div>
                  <div class="mt-1 text-sm text-gray-800">{{ revision.summary }}</div>
                </div>
              </div>
              <div class="p-3">
                <a-textarea
                  v-model="graphRevisionDraft"
                  :auto-size="{ minRows: 4, maxRows: 7 }"
                  placeholder="例如：第2步和第3步并行；或恢复为串行"
                />
                <a-button
                  class="mt-2"
                  type="primary"
                  long
                  :loading="revisionLoading"
                  :disabled="!graphRevisionDraft.trim() || !previewTask"
                  @click="handleGraphRevision"
                >
                  修改并重新校验
                </a-button>
              </div>
            </div>
          </div>

          <div v-if="nodeSummaries.length" class="rounded-lg border border-gray-200">
            <div class="border-b border-gray-100 px-3 py-2 text-sm font-semibold text-gray-900">
              节点摘要与待补项
            </div>
            <div class="divide-y divide-gray-100">
              <div
                v-for="node in nodeSummaries"
                :key="node.node_id"
                class="grid grid-cols-[180px_minmax(0,1fr)] gap-3 px-3 py-3"
                :class="node.status === 'failed' ? 'bg-red-50/70' : ''"
              >
                <div>
                  <div class="truncate text-sm font-medium text-gray-900">{{ node.node_name }}</div>
                  <div class="mt-1 flex flex-wrap gap-1">
                    <a-tag size="small">{{ node.workflow_node_type }}</a-tag>
                    <a-tag size="small" :color="node.status === 'generated' ? 'green' : 'red'">
                      {{ node.status }}
                    </a-tag>
                  </div>
                </div>
                <div class="min-w-0">
                  <div class="text-sm text-gray-700">{{ node.responsibility }}</div>
                  <div
                    v-if="node.annotation"
                    class="mt-2 rounded bg-gray-50 px-2 py-1 text-xs text-gray-600"
                  >
                    {{ node.annotation }}
                  </div>
                  <div v-if="node.todo.length" class="mt-2 flex flex-wrap gap-1">
                    <a-tag v-for="todo in node.todo" :key="todo" size="small" color="orange">{{
                      todo
                    }}</a-tag>
                  </div>
                  <div
                    v-if="node.status === 'failed'"
                    class="mt-3 rounded-md border border-red-200 bg-white p-3"
                  >
                    <div class="text-xs font-medium text-red-700">
                      {{
                        node.implementation?.errors?.join('；') ||
                        t('specToGraph.nodeGenerationError')
                      }}
                    </div>
                    <div class="mt-2 flex flex-wrap items-center gap-2">
                      <a-button
                        size="small"
                        type="primary"
                        status="danger"
                        :loading="repairingNodeIds.includes(node.node_id)"
                        :disabled="!previewTask?.can_regenerate_failed_nodes"
                        @click="handleRegenerateNode(node)"
                      >
                        {{ t('specToGraph.regenerateNode') }}
                      </a-button>
                      <span class="text-xs text-gray-500">
                        {{
                          t('specToGraph.repairAttempts', {
                            count: node.regeneration?.attempt_count ?? 0,
                          })
                        }}
                      </span>
                    </div>
                    <a-alert
                      v-if="node.regeneration?.suggest_model_switch"
                      class="mt-2"
                      type="warning"
                    >
                      {{ t('specToGraph.switchModelSuggestion') }}
                    </a-alert>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>
