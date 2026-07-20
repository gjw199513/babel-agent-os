<script setup lang="ts">
import WorkflowHoverHint from '@/components/WorkflowHoverHint.vue'
import moment from 'moment/moment'
import { Background } from '@vue-flow/background'
import { Controls } from '@vue-flow/controls'
import { MiniMap } from '@vue-flow/minimap'
import { MarkerType, VueFlow, type Connection, type Edge, type Node } from '@vue-flow/core'
import { computed, nextTick, onBeforeUnmount, onMounted, provide, ref, shallowRef, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { Message, Modal } from '@arco-design/web-vue'
import {
  getMultiAgentOrchestration,
  getMultiAgentGraphVersions,
  getMultiAgentRunTrace,
  previewMultiAgentOrchestrationDraftGraph,
  streamMultiAgentOrchestration,
  updateMultiAgentOrchestrationDraftGraph,
} from '@/services/workflow'
import { getChatService, getChatServicesWithPage } from '@/services/chat-service'
import { uploadFile } from '@/services/upload-file'
import type {
  MultiAgentGraphVersion,
  MultiAgentInputConfig,
  MultiAgentOrchestration,
  MultiAgentRunTrace,
  MultiAgentStreamEvent,
} from '@/models/workflow'
import type { GetChatServicesWithPageResponse } from '@/models/chat-service'
import MultiAgentWorkflowNode from './components/MultiAgentWorkflowNode.vue'
import MultiAgentWorkflowEdge from './components/MultiAgentWorkflowEdge.vue'
import MultiAgentVersionHistoryDrawer from './components/MultiAgentVersionHistoryDrawer.vue'
import MultiAgentMarkdownOutput from './components/MultiAgentMarkdownOutput.vue'

import '@vue-flow/core/dist/style.css'
import '@vue-flow/core/dist/theme-default.css'

const route = useRoute()
const router = useRouter()
const { t } = useI18n()
const loading = ref(false)
const saving = ref(false)
const running = ref(false)
const leftCollapsed = ref(false)
const rightCollapsed = ref(false)
const orchestration = ref<MultiAgentOrchestration | null>(null)
const runTrace = ref<MultiAgentRunTrace | null>(null)
type LiveNodeRunState = {
  status: 'idle' | 'running' | 'succeeded' | 'failed' | 'skipped'
  summary: string
  error: string
  latency: number
  output: Record<string, any>
  stage?: string
  steps?: MultiAgentStreamEvent[]
}
type LiveNodeProgressGroup = {
  key: string
  summary: string
  stage: string
  status: string
  count: number
}
type RunEventGroup = {
  key: string
  eventType: string
  eventLabel: string
  summary: string
  status: string
  count: number
}
const liveNodeStates = ref<Record<string, LiveNodeRunState>>({})
// 运行必须从用户明确提交的任务开始；这里仅保存最近一次实际提交的内容，不能作为默认任务。
const taskInput = ref('')
const runTaskDraft = ref('')
const runTaskModalVisible = ref(false)
const runAttachmentInputRef = ref<HTMLInputElement | null>(null)
type RunAttachment = {
  file_key: string
  name: string
  extension: string
  size: number
}
const runAttachments = ref<RunAttachment[]>([])
const uploadingRunAttachment = ref(false)
const selectedNodeId = ref('')
const workflowStage = ref<'design' | 'run'>('design')
const versionHistoryVisible = ref(false)
const versionHistoryInitialId = ref('')
const recentVersions = ref<MultiAgentGraphVersion[]>([])
const vueFlowRef = ref<any>(null)
// Vue Flow 的递归泛型在深度响应式代理下会触发 TypeScript 过度实例化；画布数组只通过整体替换同步。
const flowNodes = shallowRef<Node[]>([])
const flowEdges = shallowRef<Edge[]>([])
type WorkflowHistoryEntry = {
  graph: Record<string, any>
  selectedNodeId: string
}
const workflowUndoStack = ref<WorkflowHistoryEntry[]>([])
const WORKFLOW_HISTORY_LIMIT = 50
type ChatServiceListItem = GetChatServicesWithPageResponse['data']['list'][number]
type ChatServiceBindingOption = Pick<ChatServiceListItem, 'id' | 'name' | 'description' | 'status'>
type ChatServiceSelectOption = ChatServiceBindingOption & {
  value: string
  label: string
  disabled: boolean
}
const chatServices = ref<ChatServiceListItem[]>([])
const chatServicesLoading = ref(false)
const chatServicesLoaded = ref(false)
const liveChatServiceBindings = ref<Record<string, ChatServiceBindingOption>>({})
const workflowNodeTypes = { workflowNode: MultiAgentWorkflowNode }
const workflowEdgeTypes = { workflowEdge: MultiAgentWorkflowEdge }
const workflowEdgeStyle = { stroke: '#2563eb', strokeWidth: 2 }
const workflowConnectionLineOptions = { style: workflowEdgeStyle }
provide('multiAgentWorkflowInsert', insertAgentOnEdge)

const modeMeta: Record<string, { label: string; color: string; tone: string; rules: string[]; assets: string[] }> = {
  workflow: {
    label: 'Workflow 流水线',
    color: 'arcoblue',
    tone: '有向流程、串并行协作、输出沿连线传递',
    rules: ['必须保留开始节点与结束节点', '首版不允许回环', 'Agent 节点按有向边依次产出'],
    assets: ['开始节点', 'Agent 工位', '结束节点'],
  },
  supervisor: {
    label: 'Supervisor 主管调度',
    color: 'green',
    tone: '一个主管派活，成员返回结果，主管收口',
    rules: ['必须有且只有一个主 Agent', '子 Agent 只能由主 Agent 调用', '最终由主 Agent 汇总结果'],
    assets: ['主 Agent', '子 Agent'],
  },
  hierarchical: {
    label: 'Hierarchical 分层协同',
    color: 'purple',
    tone: '根主管向下委派，结果逐层回收',
    rules: ['必须有且只有一个根 Agent', '每个非根 Agent 只能有一个直接上级', '首版不允许回环'],
    assets: ['根 Agent', '上级 Agent', '下级 Agent'],
  },
  swarm: {
    label: 'Swarm 自主移交',
    color: 'orange',
    tone: '入口分诊后，控制权在专员之间接力',
    rules: ['必须有入口/分诊 Agent', '至少两个可移交 Agent', '运行以最终回复或最大轮次终止'],
    assets: ['分诊 Agent', '业务专员', '账务专员', '结案 Agent'],
  },
}

const currentMode = computed(() => orchestration.value?.mode || 'workflow')
const currentMeta = computed(() => modeMeta[currentMode.value] || modeMeta.workflow)
const INPUT_CONFIG_DEFAULTS: Record<string, MultiAgentInputConfig> = {
  workflow: {
    title: '销售分析主题与数据材料',
    description: '输入分析范围、业务口径和期望报告；可附销售报表或历史数据。',
    placeholder: '例如：分析华东区 2026 年上半年销售数据，找出增长来源、异常波动和下季度建议。',
    instruction: '请基于上传材料完成销售分析，并交付可直接阅读的报告。',
    task_required: true,
    document_enabled: true,
    document_required: false,
    intent_enabled: true,
    intent_description: '仅处理需要基于销售数据或销售材料进行分析、诊断、预测或生成销售经营报告的任务。',
    intent_rejection_message: '本次任务与当前多 Agent 编排的适用范围不匹配，未启动任何 Agent。',
  },
  supervisor: {
    title: '研究主题与参考材料',
    description: '输入需要研究的主题、已知背景和交付要求；可附参考文件。',
    placeholder: '例如：调研企业采用多 Agent 系统的主要收益、风险和实施路径，输出研究报告。',
    instruction: '请基于上传材料完成研究并交付结构化报告。',
    task_required: true,
    document_enabled: true,
    document_required: false,
    intent_enabled: true,
    intent_description: '仅处理需要围绕明确主题开展资料研究、信息核验、观点综合，并输出研究报告或决策摘要的任务。',
    intent_rejection_message: '本次任务与当前多 Agent 编排的适用范围不匹配，未启动任何 Agent。',
  },
  hierarchical: {
    title: '软件需求与项目材料',
    description: '输入待交付的软件目标、边界和验收要求；可附需求文档或合同。',
    placeholder: '例如：根据附件需求说明，输出可执行的开发方案、实现要点和验收清单。',
    instruction: '请基于上传材料完成软件交付分析，并给出可执行的最终结果。',
    task_required: true,
    document_enabled: true,
    document_required: false,
    intent_enabled: true,
    intent_description: '仅处理软件需求、技术方案、研发实施、验收清单或项目交付分析类任务。',
    intent_rejection_message: '本次任务与当前多 Agent 编排的适用范围不匹配，未启动任何 Agent。',
  },
  swarm: {
    title: '客户请求与相关材料',
    description: '输入一个清晰的客户问题和预期结果；可附订单、合同或说明文件。',
    placeholder: '例如：根据附件合同核对客户的退款条件，并给出可直接回复客户的结论。',
    instruction: '请基于上传材料处理该请求，并给出可直接使用的结论。',
    task_required: true,
    document_enabled: true,
    document_required: false,
    intent_enabled: true,
    intent_description: '仅处理需要多角色协作分诊、核对事实并给出客户问题处理结论的任务。',
    intent_rejection_message: '本次任务与当前多 Agent 编排的适用范围不匹配，未启动任何 Agent。',
  },
}
const inputConfig = computed<MultiAgentInputConfig>(() => ({
  ...(INPUT_CONFIG_DEFAULTS[currentMode.value] || INPUT_CONFIG_DEFAULTS.workflow),
  ...(orchestration.value?.draft_graph?.input_config || {}),
}))
const agentNodes = computed(() => {
  return (orchestration.value?.draft_graph?.nodes || []).filter(
    (node) => node?.node_type === 'agent',
  )
})
const isAgentChatServiceAvailable = (node: Record<string, any>) => {
  const chatServiceId = String(node?.chat_service_id || '')
  if (!chatServiceId) return false
  const liveBinding = liveChatServiceBindings.value[chatServiceId]
  if (liveBinding) return liveBinding.status === 'published'
  if (chatServicesLoaded.value) {
    return chatServices.value.some((item) => item.id === chatServiceId && item.status === 'published')
  }
  return true
}
const unboundAgentNodes = computed(() => agentNodes.value.filter(
  (node) => !isAgentChatServiceAvailable(node),
))
const chatServiceOptions = computed<ChatServiceBindingOption[]>(() => {
  const options = new Map<string, ChatServiceBindingOption>()
  for (const node of agentNodes.value) {
    const sourceApp = node?.source_app
    const chatServiceId = String(node?.chat_service_id || sourceApp?.id || '')
    const chatServiceName = String(node?.chat_service_name || sourceApp?.name || '')
    if (!chatServiceId || !chatServiceName) continue
    const liveBinding = liveChatServiceBindings.value[chatServiceId]
    const publishedBinding = chatServices.value.find((item) => item.id === chatServiceId)
    options.set(chatServiceId, {
      id: chatServiceId,
      name: liveBinding?.name || publishedBinding?.name || chatServiceName,
      description: liveBinding?.description || publishedBinding?.description || String(sourceApp?.description || ''),
      status: liveBinding?.status
        || publishedBinding?.status
        || (chatServicesLoaded.value ? 'draft' : 'unknown'),
    })
  }
  for (const chatService of chatServices.value) {
    options.set(chatService.id, chatService)
  }
  return Array.from(options.values())
})
const chatServiceSelectOptions = computed<ChatServiceSelectOption[]>(() => {
  return chatServiceOptions.value.map((chatService) => ({
    ...chatService,
    value: chatService.id,
    label: chatService.name,
    disabled: chatService.status !== 'published',
  }))
})
const getNodeChatService = (node: Record<string, any>) => {
  const chatServiceId = String(node?.chat_service_id || '')
  return chatServiceOptions.value.find((item) => item.id === chatServiceId) || null
}
const updateInputConfig = (
  key: 'title' | 'description' | 'placeholder' | 'instruction' | 'intent_description' | 'intent_rejection_message',
  value: string | number | boolean,
) => {
  if (!orchestration.value?.draft_graph) return
  orchestration.value.draft_graph.input_config = {
    ...inputConfig.value,
    [key]: String(value),
  }
}
const updateInputConfigBoolean = (
  key: 'task_required' | 'document_enabled' | 'document_required' | 'intent_enabled',
  value: string | number | boolean,
) => {
  if (!orchestration.value?.draft_graph) return
  orchestration.value.draft_graph.input_config = {
    ...inputConfig.value,
    [key]: value === true || value === 'true' || value === 1,
  }
}
const canvasWidthClass = computed(() => {
  if (leftCollapsed.value && rightCollapsed.value) return 'grid-cols-[48px_1fr_48px]'
  if (leftCollapsed.value) return 'grid-cols-[48px_1fr_360px]'
  if (rightCollapsed.value) return 'grid-cols-[300px_1fr_48px]'
  return 'grid-cols-[300px_1fr_360px]'
})
const finalResult = computed(() => runTrace.value?.final_result || {})
const finalResultDeliveryStatus = computed(() => String(finalResult.value?.delivery_status || 'delivered'))
const finalResultDeliveryReason = computed(() => String(finalResult.value?.delivery_reason || ''))
const visibleRunTask = computed(() => taskInput.value || runTrace.value?.run_inputs?.task || '')
const visibleRunAttachments = computed(() => runTrace.value?.run_inputs?.attachments || runAttachments.value)
const hasDeliverableFinalResult = computed(() => finalResultDeliveryStatus.value === 'delivered'
  && Boolean(String(finalResult.value?.summary || '').trim()))
const runEvents = computed(() => runTrace.value?.events || [])
const runEventLabel = (eventType: string) => ({
  intent_check_started: '正在检查任务适配性',
  intent_checked: '任务适配性检查完成',
  agent_started: 'Agent 开始处理',
  agent_progress: 'Agent 内部执行',
  tool_call: '工具调用',
  service_returned: '服务返回结果',
  result_recorded: '结果已记录',
  agent_output: 'Agent 交付结果',
  dispatch: '任务派发',
  handoff: '任务移交',
  return: '结果回传',
  error: '运行异常',
}[eventType] || eventType)
const runEventGroups = computed<RunEventGroup[]>(() => {
  const groups: RunEventGroup[] = []
  for (const event of runEvents.value) {
    const eventType = String(event.event_type || event.event || 'event')
    const summary = String(event.summary || '-')
    const status = String(event.status || 'running')
    const source = String(event.source_agent || event.node_id || '')
    const stage = String(event.stage || event.raw_event || '')
    const key = [eventType, summary, status, source, stage].join('|')
    const previous = groups[groups.length - 1]
    if (previous?.key === key) {
      previous.count += 1
      continue
    }
    groups.push({
      key,
      eventType,
      eventLabel: runEventLabel(eventType),
      summary,
      status,
      count: 1,
    })
  }
  return groups
})
const runAgents = computed(() => runTrace.value?.agents || [])
const selectedLiveNodeState = computed(() => liveNodeStates.value[selectedNodeId.value] || null)
const selectedLiveNodeStepGroups = computed<LiveNodeProgressGroup[]>(() => {
  const groups: LiveNodeProgressGroup[] = []
  for (const step of selectedLiveNodeState.value?.steps || []) {
    const stage = step.stage || step.raw_event || 'processing'
    const key = [step.status, stage, step.raw_event || '', step.summary || ''].join('|')
    const previous = groups[groups.length - 1]
    if (previous?.key === key) {
      previous.count += 1
      continue
    }
    groups.push({
      key,
      summary: step.summary || t('multiAgent.liveNodeWaiting'),
      stage,
      status: step.status,
      count: 1,
    })
  }
  return groups.reverse()
})
const completedAgentCount = computed(() => Object.values(liveNodeStates.value).filter(
  (item) => ['succeeded', 'failed'].includes(item.status),
).length)
const skippedAgentCount = computed(() => Object.values(liveNodeStates.value).filter(
  (item) => item.status === 'skipped',
).length)
const liveTraceProgress = computed(() => {
  if (runTrace.value?.status === 'succeeded' && currentMode.value === 'swarm') {
    return t('multiAgent.liveTraceSwarmFinished', {
      visited: completedAgentCount.value,
      total: agentNodes.value.length,
      skipped: skippedAgentCount.value,
    })
  }
  return t('multiAgent.liveTraceProgress', {
    completed: completedAgentCount.value,
    total: agentNodes.value.length,
  })
})
const liveTracePercent = computed(() => {
  if (runTrace.value?.status === 'succeeded') return 1
  return agentNodes.value.length ? completedAgentCount.value / agentNodes.value.length : 0
})
const latestVersion = computed(() => recentVersions.value[0] || null)
const selectedNode = computed(() => {
  return (orchestration.value?.draft_graph?.nodes || []).find(
    (node) => String(node.id) === selectedNodeId.value,
  ) || null
})
const selectedChatServiceId = computed({
  get: () => String(selectedNode.value?.chat_service_id || ''),
  set: (chatServiceId: string) => {
    if (!selectedNode.value) return
    selectedNode.value.chat_service_id = chatServiceId || null
    delete selectedNode.value.chat_service_config_id
    delete selectedNode.value.chat_service_config_fingerprint
    delete selectedNode.value.chat_service_name
    const chatService = chatServiceOptions.value.find((item) => item.id === chatServiceId)
    if (chatService) {
      liveChatServiceBindings.value = {
        ...liveChatServiceBindings.value,
        [chatService.id]: chatService,
      }
    }
    selectedNode.value.source_app = chatService
      ? {
        id: chatService.id,
        name: chatService.name,
        description: chatService.description,
        status: chatService.status,
      }
      : null
    refreshFlow()
  },
})
const selectedChatService = computed(() => {
  return chatServiceOptions.value.find((item) => item.id === selectedChatServiceId.value) || null
})
const openSelectedChatService = () => {
  if (!selectedChatServiceId.value) return
  router.push({
    name: 'space-chat-services-detail',
    params: { chat_service_id: selectedChatServiceId.value },
  })
}
const getWorkflowExecutionGroups = (
  nodes: Record<string, any>[],
  edges: Array<Pick<Edge, 'source' | 'target'>>,
) => {
  const startNode = nodes.find((node) => node?.node_type === 'start')
  if (!startNode) return []

  const reachable = new Set<string>([String(startNode.id)])
  let expanded = true
  while (expanded) {
    expanded = false
    for (const edge of edges) {
      if (reachable.has(String(edge.source)) && !reachable.has(String(edge.target))) {
        reachable.add(String(edge.target))
        expanded = true
      }
    }
  }

  const indegree = new Map<string, number>()
  const outgoing = new Map<string, string[]>()
  for (const nodeId of reachable) {
    indegree.set(nodeId, 0)
    outgoing.set(nodeId, [])
  }
  for (const edge of edges) {
    const source = String(edge.source)
    const target = String(edge.target)
    if (!reachable.has(source) || !reachable.has(target)) continue
    outgoing.get(source)?.push(target)
    indegree.set(target, (indegree.get(target) || 0) + 1)
  }

  const depth = new Map<string, number>([[String(startNode.id), 0]])
  const queue = Array.from(reachable)
    .filter((nodeId) => (indegree.get(nodeId) || 0) === 0)
    .sort((left, right) => left === String(startNode.id) ? -1 : right === String(startNode.id) ? 1 : 0)
  const visited = new Set<string>()
  while (queue.length) {
    const source = queue.shift()!
    visited.add(source)
    for (const target of outgoing.get(source) || []) {
      depth.set(target, Math.max(depth.get(target) || 0, (depth.get(source) || 0) + 1))
      const nextIndegree = (indegree.get(target) || 0) - 1
      indegree.set(target, nextIndegree)
      if (nextIndegree === 0) queue.push(target)
    }
  }

  let fallbackDepth = Math.max(0, ...Array.from(depth.values()))
  const ungroupedNodes = nodes
    .filter((node) => !visited.has(String(node.id)))
    .sort((left, right) => Number(left?.position?.x || 0) - Number(right?.position?.x || 0))
  for (const node of ungroupedNodes) {
    if (node.node_type === 'end') continue
    fallbackDepth += 1
    depth.set(String(node.id), fallbackDepth)
  }
  const endNode = nodes.find((node) => node?.node_type === 'end')
  if (endNode && !depth.has(String(endNode.id))) {
    depth.set(String(endNode.id), fallbackDepth + 1)
  }

  const grouped = new Map<number, Record<string, any>[]>()
  for (const node of nodes) {
    const nodeDepth = depth.get(String(node.id)) ?? fallbackDepth
    if (!grouped.has(nodeDepth)) grouped.set(nodeDepth, [])
    grouped.get(nodeDepth)!.push(node)
  }
  return Array.from(grouped.entries())
    .sort(([left], [right]) => left - right)
    .map(([nodeDepth, groupedNodes]) => ({
      depth: nodeDepth,
      nodes: groupedNodes.sort(
        (left, right) => Number(left?.position?.y || 0) - Number(right?.position?.y || 0),
      ),
    }))
}
const workflowExecutionGroups = computed(() => getWorkflowExecutionGroups(
  orchestration.value?.draft_graph?.nodes || [],
  flowEdges.value,
))
const workflowStructureReady = computed(() => {
  if (currentMode.value !== 'workflow') return true
  const nodes = orchestration.value?.draft_graph?.nodes || []
  const startNode = nodes.find((node) => node?.node_type === 'start')
  const endNode = nodes.find((node) => node?.node_type === 'end')
  if (!startNode || !endNode || agentNodes.value.length === 0) return false
  const reachable = new Set<string>([String(startNode.id)])
  let expanded = true
  while (expanded) {
    expanded = false
    for (const edge of flowEdges.value) {
      if (reachable.has(String(edge.source)) && !reachable.has(String(edge.target))) {
        reachable.add(String(edge.target))
        expanded = true
      }
    }
  }
  return reachable.has(String(endNode.id)) && agentNodes.value.every((node) => reachable.has(String(node.id)))
})
const resolveChatServiceFallbackOption = (value: string | number | boolean | Record<string, unknown>) => {
  const chatServiceId = String(value)
  const chatService = chatServiceOptions.value.find((item) => item.id === chatServiceId)
  return {
    value: chatServiceId,
    label: chatService?.name || t('multiAgent.boundChatService'),
    description: chatService?.description || '',
    status: chatService?.status || 'unknown',
  }
}
const agentRelationLabel = (node: Record<string, any>) => {
  if (currentMode.value === 'workflow') return ''
  if (currentMode.value === 'supervisor') {
    return node.agent_role === 'supervisor' ? t('multiAgent.supervisorAgent') : t('multiAgent.subagent')
  }
  const graphConfig = (orchestration.value?.draft_graph as Record<string, any> | undefined)?.mode_config || {}
  const rootAgentId = String(graphConfig.root_agent_id || '')
  if (String(node.id) === rootAgentId || node.agent_role === 'supervisor') {
    return t('multiAgent.rootAgent')
  }
  const hasChildren = (orchestration.value?.draft_graph?.edges || []).some(
    (edge: Record<string, any>) => String(edge.source) === String(node.id),
  )
  return hasChildren ? t('multiAgent.parentChildAgent') : t('multiAgent.childAgent')
}
const canRemoveSelectedAgent = computed(() => {
  if (!selectedNode.value || selectedNode.value.node_type !== 'agent' || agentNodes.value.length <= 1) {
    return false
  }
  if (
    (currentMode.value === 'supervisor' && selectedNode.value.agent_role === 'supervisor')
    || (currentMode.value === 'hierarchical' && (
      selectedNode.value.agent_role === 'supervisor'
      || String(selectedNode.value.id) === String(
        ((orchestration.value?.draft_graph as Record<string, any> | undefined)?.mode_config || {}).root_agent_id || '',
      )
    ))
  ) {
    return false
  }
  return true
})
const getWorkflowAgentEdges = (nodeId: string) => {
  return {
    incoming: flowEdges.value.filter((edge) => String(edge.target) === nodeId),
    outgoing: flowEdges.value.filter((edge) => String(edge.source) === nodeId),
  }
}
const canAddParallelAgent = (nodeId: string) => {
  const node = (orchestration.value?.draft_graph?.nodes || [])
    .find((item) => String(item.id) === nodeId)
  const edges = getWorkflowAgentEdges(nodeId)
  return currentMode.value === 'workflow'
    && node?.node_type === 'agent'
    && edges.incoming.length === 1
    && edges.outgoing.length === 1
}
const canRemoveWorkflowAgent = (nodeId: string) => currentMode.value === 'workflow'
  && agentNodes.value.length > 1
  && agentNodes.value.some((node) => String(node.id) === nodeId)
const canUndoWorkflow = computed(() => workflowUndoStack.value.length > 0)

const toFlowNodeType = (nodeType: string) => {
  return 'workflowNode'
}

const makeFlowEdge = (edge: Record<string, any>): Edge => ({
  id: String(edge.id || crypto.randomUUID()),
  source: String(edge.source),
  target: String(edge.target),
  sourceHandle: edge.sourceHandle || edge.source_handle_id || undefined,
  markerEnd: MarkerType.ArrowClosed,
  type: currentMode.value === 'workflow' ? 'workflowEdge' : undefined,
  animated: currentMode.value === 'swarm',
  style: currentMode.value === 'workflow'
    ? workflowEdgeStyle
    : {
      stroke: currentMode.value === 'swarm' ? '#f97316' : '#2563eb',
      strokeWidth: 2,
    },
})

const makeGraphEdge = (source: string, target: string) => {
  const graphNodes = orchestration.value?.draft_graph?.nodes || []
  const sourceNode = graphNodes.find((node) => String(node.id) === source)
  const targetNode = graphNodes.find((node) => String(node.id) === target)
  return {
    id: crypto.randomUUID(),
    source,
    target,
    source_type: sourceNode?.node_type || 'agent',
    target_type: targetNode?.node_type || 'agent',
    source_handle_id: null,
    relation_type: currentMode.value === 'workflow' ? 'workflow_flow' : undefined,
  }
}

const fitCanvasView = async () => {
  await nextTick()
  await vueFlowRef.value?.fitView?.({ padding: 0.18, duration: 320, maxZoom: 1 })
}

const autoLayoutWorkflow = async (fitView = true, recordHistory = false) => {
  if (currentMode.value !== 'workflow' || !orchestration.value?.draft_graph) return
  if (recordHistory) recordWorkflowHistory()
  const graphNodes = orchestration.value.draft_graph.nodes || []
  const groups = getWorkflowExecutionGroups(graphNodes, flowEdges.value)
  const positions = new Map<string, { x: number; y: number }>()
  groups.forEach((group, columnIndex) => {
    const groupCenterY = 230
    const verticalGap = 138
    group.nodes.forEach((node, rowIndex) => {
      positions.set(String(node.id), {
        x: 80 + columnIndex * 330,
        y: groupCenterY + (rowIndex - (group.nodes.length - 1) / 2) * verticalGap,
      })
    })
  })
  for (const node of graphNodes) {
    node.position = positions.get(String(node.id)) || node.position
  }
  flowNodes.value = flowNodes.value.map((node) => ({
    ...node,
    position: positions.get(String(node.id)) || node.position,
  }))
  if (fitView) await fitCanvasView()
}

const autoLayoutHierarchical = async (fitView = true) => {
  if (currentMode.value !== 'hierarchical' || !orchestration.value?.draft_graph) return
  const graphNodes = orchestration.value.draft_graph.nodes || []
  const graphConfig = (orchestration.value.draft_graph as Record<string, any>).mode_config || {}
  const rootId = String(graphConfig.root_agent_id || '')
  const agentsById = new Map(
    graphNodes
      .filter((node: Record<string, any>) => node?.node_type === 'agent')
      .map((node: Record<string, any>) => [String(node.id), node]),
  )
  if (!rootId || !agentsById.has(rootId)) return
  const childrenByParent = new Map<string, string[]>()
  for (const edge of orchestration.value.draft_graph.edges || []) {
    const source = String(edge?.source || '')
    const target = String(edge?.target || '')
    if (!agentsById.has(source) || !agentsById.has(target)) continue
    childrenByParent.set(source, [...(childrenByParent.get(source) || []), target])
  }
  const layers: string[][] = [[rootId]]
  const visited = new Set<string>([rootId])
  for (let level = 0; layers[level]?.length; level += 1) {
    const nextLayer = layers[level]
      .flatMap((nodeId) => childrenByParent.get(nodeId) || [])
      .filter((nodeId) => !visited.has(nodeId))
    if (!nextLayer.length) break
    nextLayer.forEach((nodeId) => visited.add(nodeId))
    layers.push(nextLayer)
  }
  const positions = new Map<string, { x: number; y: number }>()
  layers.forEach((layer, level) => {
    const horizontalGap = 300
    const startX = 520 - ((layer.length - 1) * horizontalGap) / 2
    layer.forEach((nodeId, index) => positions.set(nodeId, {
      x: startX + index * horizontalGap,
      y: 64 + level * 178,
    }))
  })
  for (const node of graphNodes) {
    const position = positions.get(String(node.id))
    if (position) node.position = position
  }
  flowNodes.value = flowNodes.value.map((node) => ({
    ...node,
    position: positions.get(String(node.id)) || node.position,
  }))
  if (fitView) await fitCanvasView()
}

const createAgentNode = (id: string, index: number, position: { x: number; y: number }) => ({
  id,
  node_type: 'agent',
  title: `Agent ${index}`,
  description: '',
  agent_goal: '',
  agent_role: currentMode.value === 'workflow' ? 'agent' : 'member',
  agent_kind: currentMode.value === 'workflow' ? 'agent' : 'member',
  collaboration_mode: currentMode.value,
  chat_service_id: null,
  inputs: [],
  outputs: [],
  run_strategy: {
    max_rounds: currentMode.value === 'swarm' ? 5 : 3,
    max_concurrency: 2,
    failure_strategy: 'fail_fast',
    termination_condition: 'all_required_agents_completed',
  },
  position,
})

function insertAgentOnEdge(edgeId: string) {
  if (currentMode.value !== 'workflow' || !orchestration.value?.draft_graph) return
  recordWorkflowHistory()
  const graph = orchestration.value.draft_graph
  graph.edges = syncFlowToGraph().edges
  const edge = (graph.edges || []).find((item: Record<string, any>) => String(item.id) === edgeId)
    || (flowEdges.value as unknown as Array<Record<string, any>>).find((item) => String(item.id) === edgeId)
  if (!edge) return
  const sourceNode = (graph.nodes || []).find((node: Record<string, any>) => String(node.id) === String(edge.source))
  const targetNode = (graph.nodes || []).find((node: Record<string, any>) => String(node.id) === String(edge.target))
  if (!sourceNode || !targetNode) return

  const id = crypto.randomUUID()
  graph.nodes = [
    ...(graph.nodes || []),
    createAgentNode(id, agentNodes.value.length + 1, {
      x: (Number(sourceNode.position?.x || 0) + Number(targetNode.position?.x || 0)) / 2,
      y: (Number(sourceNode.position?.y || 0) + Number(targetNode.position?.y || 0)) / 2,
    }),
  ]
  graph.edges = (graph.edges || []).filter((item: Record<string, any>) => String(item.id) !== edgeId)
  graph.edges.push(
    makeGraphEdge(String(edge.source), id),
    makeGraphEdge(id, String(edge.target)),
  )
  selectedNodeId.value = id
  workflowStage.value = 'design'
  refreshFlow()
  void autoLayoutWorkflow(false)
}

const refreshFlow = () => {
  const graph = orchestration.value?.draft_graph || { nodes: [], edges: [] }
  flowNodes.value = (graph.nodes || []).map((node: Record<string, any>) => ({
    id: String(node.id),
    type: toFlowNodeType(node.node_type),
    position: node.position || { x: 0, y: 0 },
    label: node.title || node.node_type,
    selected: String(node.id) === selectedNodeId.value,
    data: {
      ...node,
      label: node.title || node.node_type,
      chat_service_status: node.chat_service_id
        ? (liveChatServiceBindings.value[String(node.chat_service_id)]?.status || 'unknown')
        : 'unbound',
      run_status: liveNodeStates.value[String(node.id)]?.status || 'idle',
      // Supervisor 仍是只读画布，但必须保留连接锚点来呈现主管派单关系。
      show_handles: true,
      flow_direction: ['hierarchical', 'supervisor'].includes(currentMode.value) ? 'vertical' : 'horizontal',
    },
    class: [
      currentMode.value === 'workflow' ? 'multi-agent-workflow-flow-node' : 'multi-agent-flow-node',
      node.node_type === 'agent' ? `agent-role-${node.agent_role || node.agent_kind || 'agent'}` : '',
    ].join(' '),
  }))
  flowEdges.value = (graph.edges || []).map((edge: Record<string, any>) => makeFlowEdge(edge))
}

const syncFlowToGraph = () => {
  if (!orchestration.value?.draft_graph) return { nodes: [], edges: [] }
  const positionById = new Map<string, { x: number; y: number }>()
  for (const flowNode of flowNodes.value) {
    positionById.set(String(flowNode.id), flowNode.position)
  }
  const originalEdges = orchestration.value.draft_graph.edges || []
  const originalEdgeById = new Map(
    originalEdges.map((edge: Record<string, any>) => [String(edge.id), edge]),
  )
  const nodeById = new Map(
    (orchestration.value.draft_graph.nodes || []).map((node: Record<string, any>) => [String(node.id), node]),
  )
  const editableEdges = flowEdges.value as unknown as Array<{
    id?: string
    source?: string
    target?: string
  }>
  return {
    ...orchestration.value.draft_graph,
    nodes: (orchestration.value.draft_graph.nodes || []).map((node: Record<string, any>) => ({
      ...node,
      position: positionById.get(String(node.id)) || node.position,
    })),
    edges: currentMode.value === 'supervisor'
      ? originalEdges
      : editableEdges.map((edge) => {
        const originalEdge = originalEdgeById.get(String(edge.id))
        return {
          ...(originalEdge || {}),
          id: String(edge.id),
          source: String(edge.source),
          target: String(edge.target),
          source_type: originalEdge?.source_type || nodeById.get(String(edge.source))?.node_type || 'agent',
          target_type: originalEdge?.target_type || nodeById.get(String(edge.target))?.node_type || 'agent',
          source_handle_id: originalEdge?.source_handle_id || null,
          relation_type: originalEdge?.relation_type || (currentMode.value === 'workflow' ? 'workflow_flow' : undefined),
        }
      }),
  }
}

const cloneWorkflowGraph = (graph: Record<string, any>) => JSON.parse(JSON.stringify(graph))

function recordWorkflowHistory() {
  if (currentMode.value !== 'workflow' || !orchestration.value?.draft_graph) return
  const graph = cloneWorkflowGraph(syncFlowToGraph())
  const lastEntry = workflowUndoStack.value[workflowUndoStack.value.length - 1]
  if (lastEntry && JSON.stringify(lastEntry.graph) === JSON.stringify(graph)) return
  workflowUndoStack.value = [
    ...workflowUndoStack.value,
    { graph, selectedNodeId: selectedNodeId.value },
  ].slice(-WORKFLOW_HISTORY_LIMIT)
}

const undoWorkflow = () => {
  if (!orchestration.value || !canUndoWorkflow.value) return
  const previous = workflowUndoStack.value[workflowUndoStack.value.length - 1]
  workflowUndoStack.value = workflowUndoStack.value.slice(0, -1)
  orchestration.value.draft_graph = cloneWorkflowGraph(previous.graph)
  selectedNodeId.value = previous.selectedNodeId
  refreshFlow()
  Message.success(t('multiAgent.workflowUndoComplete'))
}

const organizeWorkflow = () => autoLayoutWorkflow(true, true)

const addParallelAgent = (nodeId: string) => {
  if (!orchestration.value?.draft_graph || !canAddParallelAgent(nodeId)) return
  recordWorkflowHistory()
  const graph = orchestration.value.draft_graph
  graph.edges = syncFlowToGraph().edges
  const sourceNode = (graph.nodes || []).find((node: Record<string, any>) => String(node.id) === nodeId)
  if (!sourceNode) return
  const agentEdges = getWorkflowAgentEdges(nodeId)
  const incomingEdge = agentEdges.incoming[0]
  const outgoingEdge = agentEdges.outgoing[0]
  const sourceId = String(incomingEdge.source)
  const targetId = String(outgoingEdge.target)
  const id = crypto.randomUUID()
  graph.nodes = [
    ...(graph.nodes || []),
    createAgentNode(id, agentNodes.value.length + 1, {
      x: Number(sourceNode.position?.x || 0),
      y: Number(sourceNode.position?.y || 0) + 138,
    }),
  ]
  graph.edges.push(
    makeGraphEdge(sourceId, id),
    makeGraphEdge(id, targetId),
  )
  selectedNodeId.value = id
  workflowStage.value = 'design'
  refreshFlow()
  void autoLayoutWorkflow(false)
}

const removeWorkflowAgent = (nodeId: string) => {
  if (!canRemoveWorkflowAgent(nodeId)) return
  selectedNodeId.value = nodeId
  removeSelectedAgent()
}

const addAgentRole = () => {
  if (!orchestration.value?.draft_graph) return
  const graph = orchestration.value.draft_graph
  graph.edges = syncFlowToGraph().edges
  const endNode = (graph.nodes || []).find((node: Record<string, any>) => node.node_type === 'end')
  const incomingEndEdge = currentMode.value === 'workflow' && endNode
    ? (graph.edges || []).find((edge: Record<string, any>) => String(edge.target) === String(endNode.id))
    : null
  if (incomingEndEdge) {
    insertAgentOnEdge(String(incomingEndEdge.id))
    return
  }
  if (currentMode.value === 'workflow') recordWorkflowHistory()
  const id = crypto.randomUUID()
  graph.nodes = [
    ...(graph.nodes || []),
    createAgentNode(id, agentNodes.value.length + 1, { x: 440, y: 230 }),
  ]
  selectedNodeId.value = id
  workflowStage.value = 'design'
  refreshFlow()
  if (currentMode.value === 'workflow') void autoLayoutWorkflow(false)
}

const removeSelectedAgent = () => {
  if (!orchestration.value?.draft_graph || !canRemoveSelectedAgent.value) return
  if (currentMode.value === 'workflow') recordWorkflowHistory()
  const nodeId = selectedNodeId.value
  orchestration.value.draft_graph.edges = syncFlowToGraph().edges
  const graphEdges = orchestration.value.draft_graph.edges || []
  const incomingEdges = graphEdges.filter((edge: Record<string, any>) => String(edge.target) === nodeId)
  const outgoingEdges = graphEdges.filter((edge: Record<string, any>) => String(edge.source) === nodeId)
  const hasParallelRoute = currentMode.value === 'workflow'
    && incomingEdges.length === 1
    && outgoingEdges.length === 1
    && graphEdges.some((edge: Record<string, any>) => (
      String(edge.source) === String(incomingEdges[0].source)
      && String(edge.target) !== nodeId
    ))
    && graphEdges.some((edge: Record<string, any>) => (
      String(edge.target) === String(outgoingEdges[0].target)
      && String(edge.source) !== nodeId
    ))
  orchestration.value.draft_graph.nodes = (orchestration.value.draft_graph.nodes || [])
    .filter((node: Record<string, any>) => String(node.id) !== nodeId)
  orchestration.value.draft_graph.edges = (orchestration.value.draft_graph.edges || [])
    .filter((edge: Record<string, any>) => String(edge.source) !== nodeId && String(edge.target) !== nodeId)
  if (
    currentMode.value === 'workflow'
    && incomingEdges.length === 1
    && outgoingEdges.length === 1
    && !hasParallelRoute
  ) {
    orchestration.value.draft_graph.edges.push(
      makeGraphEdge(String(incomingEdges[0].source), String(outgoingEdges[0].target)),
    )
  }
  selectedNodeId.value = ''
  refreshFlow()
  if (currentMode.value === 'workflow') void autoLayoutWorkflow(false)
}

const onConnect = (connection: Connection) => {
  if (currentMode.value === 'supervisor') {
    Message.info(t('multiAgent.supervisorNoManualEdges'))
    return
  }
  const source = String(connection.source || '')
  const target = String(connection.target || '')
  if (!source || !target) return
  if (source === target) {
    Message.warning(t('multiAgent.selfConnection'))
    return
  }
  const graphNodes = orchestration.value?.draft_graph?.nodes || []
  const sourceNode = graphNodes.find((node) => String(node.id) === source)
  const targetNode = graphNodes.find((node) => String(node.id) === target)
  if (currentMode.value === 'workflow' && sourceNode?.node_type === 'end') {
    Message.warning(t('multiAgent.workflowEndNoOutput'))
    return
  }
  if (currentMode.value === 'workflow' && targetNode?.node_type === 'start') {
    Message.warning(t('multiAgent.workflowStartNoInput'))
    return
  }
  if (flowEdges.value.some((edge) => edge.source === source && edge.target === target)) {
    Message.warning(t('multiAgent.duplicateConnection'))
    return
  }
  if (currentMode.value === 'workflow') {
    const reachable = new Set<string>([target])
    let expanded = true
    while (expanded) {
      expanded = false
      for (const edge of flowEdges.value) {
        if (reachable.has(String(edge.source)) && !reachable.has(String(edge.target))) {
          reachable.add(String(edge.target))
          expanded = true
        }
      }
    }
    if (reachable.has(source)) {
      Message.warning(t('multiAgent.workflowNoCycle'))
      return
    }
    recordWorkflowHistory()
  }
  flowEdges.value = [...flowEdges.value, makeFlowEdge(makeGraphEdge(source, target))]
  if (currentMode.value === 'workflow') void autoLayoutWorkflow(false)
}

const loadRecentVersions = async () => {
  const orchestrationId = String(route.params.orchestration_id || '')
  if (!orchestrationId) return
  const resp = await getMultiAgentGraphVersions(orchestrationId, {
    current_page: 1,
    page_size: 3,
  })
  recentVersions.value = resp.data.list
}

const openVersionHistory = (versionId: string = '') => {
  versionHistoryInitialId.value = versionId
  versionHistoryVisible.value = true
}

const handleVersionRestored = async () => {
  await loadOrchestration()
}

const loadOrchestration = async () => {
  const orchestrationId = String(route.params.orchestration_id || '')
  if (!orchestrationId) return
  try {
    loading.value = true
    const resp = await getMultiAgentOrchestration(orchestrationId)
    orchestration.value = resp.data
    workflowUndoStack.value = []
    liveChatServiceBindings.value = {}
    chatServices.value = []
    chatServicesLoaded.value = false
    refreshFlow()
    if (currentMode.value === 'workflow') await autoLayoutWorkflow()
    if (currentMode.value === 'hierarchical') await autoLayoutHierarchical()
    const traceResp = await getMultiAgentRunTrace(orchestrationId)
    runTrace.value = traceResp.data
    await loadRecentVersions()
  } finally {
    loading.value = false
  }
}

const loadChatServices = async () => {
  if (chatServicesLoaded.value || chatServicesLoading.value) return
  try {
    chatServicesLoading.value = true
    const publishedChatServices: ChatServiceListItem[] = []
    let currentPage = 1
    let totalPage = 1

    do {
      const resp = await getChatServicesWithPage({
        current_page: currentPage,
        page_size: 50,
        search_word: '',
        status: 'published',
      })
      publishedChatServices.push(...resp.data.list)
      totalPage = resp.data.paginator.total_page
      currentPage += 1
    } while (currentPage <= totalPage)

    chatServices.value = publishedChatServices
    chatServicesLoaded.value = true
  } finally {
    chatServicesLoading.value = false
  }
}

const onChatServicePopupVisibleChange = (visible: boolean) => {
  if (visible) {
    recordWorkflowHistory()
    void loadChatServices()
  }
}

const validateNodeChatServiceBinding = async (nodeId: string) => {
  const node = (orchestration.value?.draft_graph?.nodes || [])
    .find((item) => String(item.id) === nodeId)
  const chatServiceId = String(node?.chat_service_id || '')
  if (!chatServiceId || liveChatServiceBindings.value[chatServiceId]) return
  try {
    const resp = await getChatService(chatServiceId)
    liveChatServiceBindings.value = {
      ...liveChatServiceBindings.value,
      [chatServiceId]: {
        id: resp.data.id,
        name: resp.data.name,
        description: resp.data.description,
        status: resp.data.status,
      },
    }
    refreshFlow()
  } catch {
    liveChatServiceBindings.value = {
      ...liveChatServiceBindings.value,
      [chatServiceId]: {
        id: chatServiceId,
        name: String(node?.chat_service_name || node?.source_app?.name || t('multiAgent.boundChatService')),
        description: '',
        status: 'invalid',
      },
    }
    refreshFlow()
  }
}

const saveDraftGraph = async () => {
  if (!orchestration.value) return false
  try {
    saving.value = true
    const graph = syncFlowToGraph()
    const previewResp = await previewMultiAgentOrchestrationDraftGraph(orchestration.value.id, graph)
    const preview = previewResp.data
    let confirmed = false
    if (preview.requires_confirmation) {
      const replacementSummary = preview.binding_changes
        .filter((change) => change.previous_chat_service_id && change.next_chat_service_id)
        .map((change) => `${change.agent_title}: ${change.previous_chat_service_name || change.previous_chat_service_id} → ${change.next_chat_service_name || change.next_chat_service_id}`)
        .join('\n')
      confirmed = await new Promise<boolean>((resolve) => {
        Modal.warning({
          title: t('multiAgent.confirmReplacementTitle'),
          content: t('multiAgent.confirmReplacementContent', { summary: replacementSummary }),
          okText: t('multiAgent.confirmReplacement'),
          cancelText: t('common.cancel'),
          hideCancel: false,
          onOk: () => resolve(true),
          onCancel: () => resolve(false),
        })
      })
      if (!confirmed) return false
    }
    const resp = await updateMultiAgentOrchestrationDraftGraph(
      orchestration.value.id,
      preview.proposed_graph,
      confirmed,
    )
    orchestration.value.draft_graph = preview.proposed_graph
    refreshFlow()
    Message.success(
      resp.data.version_number
        ? t('multiAgent.savedVersion', { version: resp.data.version_number })
        : t('multiAgent.saved'),
    )
    await loadRecentVersions()
    return true
  } finally {
    saving.value = false
  }
}

const openRunTaskModal = () => {
  if (running.value) return
  // 每一次运行都要求重新确认任务，避免把上一次的主题悄悄复用成新的执行输入。
  runTaskDraft.value = ''
  runAttachments.value = []
  runTaskModalVisible.value = true
}

const formatAttachmentSize = (size: number) => {
  if (size < 1024 * 1024) return `${Math.max(1, Math.round(size / 1024))} KB`
  return `${(size / (1024 * 1024)).toFixed(1)} MB`
}

const uploadRunAttachment = async (event: Event) => {
  const file = (event.target as HTMLInputElement).files?.[0]
  if (!file) return
  try {
    uploadingRunAttachment.value = true
    const response = await uploadFile(file)
    const attachment = response.data
    runAttachments.value = [
      ...runAttachments.value,
      {
        file_key: attachment.key,
        name: attachment.name,
        extension: attachment.extension,
        size: attachment.size,
      },
    ]
    Message.success(t('multiAgent.attachmentUploaded', { name: attachment.name }))
  } finally {
    uploadingRunAttachment.value = false
    if (runAttachmentInputRef.value) runAttachmentInputRef.value.value = ''
  }
}

const removeRunAttachment = (fileKey: string) => {
  runAttachments.value = runAttachments.value.filter((item) => item.file_key !== fileKey)
}

const runOrchestration = async () => {
  if (!orchestration.value) return
  if (inputConfig.value.task_required && !taskInput.value.trim()) {
    Message.warning(t('multiAgent.taskRequired'))
    return
  }
  if (inputConfig.value.document_required && runAttachments.value.length === 0) {
    Message.warning(t('multiAgent.documentRequired'))
    return
  }
  if (inputConfig.value.intent_enabled && !inputConfig.value.intent_description.trim()) {
    Message.warning(t('multiAgent.intentDescriptionRequired'))
    return
  }
  if (unboundAgentNodes.value.length > 0) {
    Message.warning(t('multiAgent.bindBeforeRun', {
      agents: unboundAgentNodes.value.map((node) => node.title).join('、'),
    }))
    return
  }
  if (currentMode.value === 'workflow' && !workflowStructureReady.value) {
    Message.warning(t('multiAgent.workflowCompleteBeforeRun'))
    return
  }
  try {
    if (currentMode.value === 'workflow') workflowStage.value = 'run'
    running.value = true
    let receivedTerminalEvent = false
    liveNodeStates.value = Object.fromEntries(agentNodes.value.map((node) => [
      String(node.id),
      { status: 'idle', summary: '', error: '', latency: 0, output: {} },
    ]))
    runTrace.value = {
      workflow_id: orchestration.value.id,
      mode: currentMode.value,
      status: 'running',
      data_flow: [],
      agents: [],
      events: [],
      final_result: {},
    }
    refreshFlow()
    const saved = await saveDraftGraph()
    if (!saved) return
    const handleEvent = (event: MultiAgentStreamEvent) => {
      if (event.event === 'run_started' && runTrace.value) {
        runTrace.value = {
          ...runTrace.value,
          workflow_result_id: event.workflow_result_id,
          graph_version_id: event.graph_version_id,
          graph_version_number: event.graph_version_number,
          executed_at: event.timestamp,
        }
        return
      }
      if (event.event === 'intent_checked' && runTrace.value) {
        runTrace.value = {
          ...runTrace.value,
          events: [
            ...(runTrace.value.events || []),
            {
              event_type: 'intent_checked',
              status: event.status,
              summary: event.summary || '',
              source_agent: String(event.output?.agent_id || ''),
              target_agent: '',
              latency: event.output?.latency || 0,
            },
          ],
        }
        return
      }
      if (event.event === 'intent_check_started' && runTrace.value) {
        runTrace.value = {
          ...runTrace.value,
          events: [
            ...(runTrace.value.events || []),
            {
              event_type: 'intent_check_started',
              status: 'running',
              summary: event.summary || t('multiAgent.intentChecking'),
              source_agent: String(event.output?.agent_id || ''),
              target_agent: '',
              latency: 0,
            },
          ],
        }
        Message.info(t('multiAgent.intentChecking'))
        return
      }
      if (event.event === 'node_started' && event.node_id) {
        liveNodeStates.value = {
          ...liveNodeStates.value,
          [event.node_id]: {
            ...(liveNodeStates.value[event.node_id] || {}),
            status: 'running',
            summary: '',
            error: '',
            latency: 0,
            output: {},
            stage: 'starting',
            steps: [],
          },
        }
        selectedNodeId.value = event.node_id
        refreshFlow()
        return
      }
      if (event.event === 'agent_progress' && event.node_id) {
        const previous = liveNodeStates.value[event.node_id] || {
          status: 'running' as const,
          summary: '',
          error: '',
          latency: 0,
          output: {},
          steps: [],
        }
        const failed = event.status === 'failed'
        liveNodeStates.value = {
          ...liveNodeStates.value,
          [event.node_id]: {
            ...previous,
            status: failed ? 'failed' : 'running',
            stage: event.stage || previous.stage,
            summary: event.summary || previous.summary,
            error: event.error || previous.error,
            latency: event.latency || previous.latency,
            output: event.output || previous.output,
            steps: [...(previous.steps || []), event].slice(-30),
          },
        }
        if (runTrace.value) {
          runTrace.value = {
            ...runTrace.value,
            events: [...(runTrace.value.events || []), event],
          }
        }
        refreshFlow()
        return
      }
      if (event.event === 'node_completed' && event.node_id) {
        const status = event.status === 'failed' ? 'failed' : 'succeeded'
        const previous = liveNodeStates.value[event.node_id] || {
          status: 'idle' as const,
          summary: '',
          error: '',
          latency: 0,
          output: {},
          steps: [],
        }
        liveNodeStates.value = {
          ...liveNodeStates.value,
          [event.node_id]: {
            ...previous,
            status,
            stage: status === 'failed' ? 'error' : 'completed',
            summary: event.summary || '',
            error: event.error || '',
            latency: event.latency || 0,
            output: event.output || {},
          },
        }
        if (runTrace.value) {
          const nextAgent = {
            agent_id: event.node_id,
            title: event.node_title || event.node_id,
            status,
            calls: 1,
            latency: event.latency || 0,
            cost: Number(event.output?.metrics?.total_price || 0),
            tool_calls: Number(event.output?.metrics?.tool_calls || 0),
            error: event.error || '',
            final_output: event.output || {},
          }
          runTrace.value = {
            ...runTrace.value,
            agents: [
              ...runTrace.value.agents.filter((item) => item.agent_id !== event.node_id),
              nextAgent,
            ],
            events: [...(runTrace.value.events || []), event],
          }
        }
        refreshFlow()
        return
      }
      if (event.event === 'run_completed' && event.trace) {
        receivedTerminalEvent = true
        runTrace.value = event.trace
        liveNodeStates.value = {
          ...liveNodeStates.value,
          ...Object.fromEntries(event.trace.agents.map((agent) => [
            agent.agent_id,
            {
              ...(liveNodeStates.value[agent.agent_id] || {}),
              status: agent.status === 'failed'
                ? 'failed'
                : agent.status === 'skipped' ? 'skipped' : 'succeeded',
              summary: agent.final_output?.summary || agent.final_output?.answer || agent.error || '',
              error: agent.error || '',
              latency: agent.latency || 0,
              output: agent.final_output || {},
            },
          ])),
        }
        refreshFlow()
        if (event.trace.termination_reason === 'intent_rejected') {
          Message.warning(t('multiAgent.intentRejected'))
        } else {
          Message.success(t('multiAgent.runCompleted'))
        }
        return
      }
      if (event.event === 'run_failed') {
        receivedTerminalEvent = true
        if (event.trace) runTrace.value = event.trace
        Message.error(t('multiAgent.runFailed', { error: event.error || event.trace?.final_result?.error || '-' }))
      }
    }
    await streamMultiAgentOrchestration(
      orchestration.value.id,
      {
        task: taskInput.value.trim(),
        attachments: runAttachments.value.map(({ file_key }) => ({ file_key })),
      },
      handleEvent,
    )
    if (!receivedTerminalEvent && runTrace.value?.status === 'running') {
      const error = '运行连接已结束，但未收到最终状态；请查看运行记录后重试。'
      runTrace.value = {
        ...runTrace.value,
        status: 'failed',
        termination_reason: 'stream_ended_without_terminal_event',
        events: [
          ...(runTrace.value.events || []),
          {
            event_type: 'error',
            status: 'failed',
            summary: error,
            source_agent: '',
            target_agent: '',
          },
        ],
        final_result: { error },
      }
      Message.error(error)
    }
  } finally {
    running.value = false
    refreshFlow()
  }
}

const confirmRunTask = async () => {
  const task = runTaskDraft.value.trim()
  if (inputConfig.value.task_required && !task) {
    Message.warning(t('multiAgent.taskRequired'))
    return
  }
  if (inputConfig.value.document_required && runAttachments.value.length === 0) {
    Message.warning(t('multiAgent.documentRequired'))
    return
  }
  if (inputConfig.value.intent_enabled && !inputConfig.value.intent_description.trim()) {
    Message.warning(t('multiAgent.intentDescriptionRequired'))
    return
  }
  taskInput.value = task
  runTaskModalVisible.value = false
  await runOrchestration()
}

const selectNode = (nodeId: string) => {
  selectedNodeId.value = nodeId
  flowNodes.value = flowNodes.value.map((node) => ({
    ...node,
    selected: String(node.id) === nodeId,
  }))
  void validateNodeChatServiceBinding(nodeId)
}

const onNodeClick = ({ node }: { node: Node }) => {
  selectNode(String(node.id))
}

const onWorkflowKeydown = (event: KeyboardEvent) => {
  if (currentMode.value !== 'workflow' || workflowStage.value !== 'design') return
  const target = event.target as HTMLElement | null
  if (target?.closest('input, textarea, [contenteditable="true"]')) return
  if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'z' && !event.shiftKey) {
    event.preventDefault()
    undoWorkflow()
  }
}

onMounted(() => {
  loadOrchestration()
  window.addEventListener('keydown', onWorkflowKeydown)
})
onBeforeUnmount(() => window.removeEventListener('keydown', onWorkflowKeydown))
watch(() => route.params.orchestration_id, loadOrchestration)
</script>

<template>
  <a-spin :loading="loading" class="block h-screen w-screen overflow-hidden">
    <div v-if="orchestration" class="flex h-screen w-screen flex-col overflow-hidden bg-[#f7f8fb]">
      <div class="flex h-16 shrink-0 items-center justify-between border-b border-gray-200 bg-white px-5">
        <div class="flex min-w-0 items-center gap-3">
          <div class="min-w-0">
            <div class="flex items-center gap-2">
              <div class="truncate text-lg font-semibold text-gray-900">{{ orchestration.name }}</div>
              <a-tag :color="currentMeta.color">{{ currentMeta.label }}</a-tag>
              <a-tag>{{ orchestration.status === 'published' ? '已发布' : '草稿' }}</a-tag>
              <a-tag :color="unboundAgentNodes.length ? 'orange' : 'green'">
                {{ unboundAgentNodes.length ? t('multiAgent.pendingBindings', { count: unboundAgentNodes.length }) : t('multiAgent.allBindingsReady') }}
              </a-tag>
            </div>
            <div class="mt-0.5 truncate text-xs text-gray-500">
              {{ currentMeta.tone }} · 最近编辑 {{ moment(orchestration.updated_at * 1000).format('MM-DD HH:mm') }}
            </div>
          </div>
        </div>
        <a-space>
          <a-radio-group
            v-if="currentMode === 'workflow'"
            v-model="workflowStage"
            type="button"
            class="workflow-stage-switch"
          >
            <a-radio value="design">{{ t('multiAgent.workflowDesign') }}</a-radio>
            <a-radio value="run">{{ t('multiAgent.workflowRun') }}</a-radio>
          </a-radio-group>
          <a-button class="rounded-lg" :loading="saving" @click="saveDraftGraph">
            <template #icon><icon-save /></template>
            保存
          </a-button>
          <a-button
            type="primary"
            class="rounded-lg"
            :loading="running"
            @click="openRunTaskModal"
          >
            <template #icon><icon-play-arrow /></template>
            运行
          </a-button>
        </a-space>
      </div>

      <div class="grid min-h-0 flex-1 transition-all duration-200" :class="canvasWidthClass">
        <aside class="min-h-0 border-r border-gray-200 bg-white">
          <button
            v-if="leftCollapsed"
            class="flex h-full w-full items-start justify-center pt-5 text-gray-500"
            @click="leftCollapsed = false"
          >
            <icon-menu-fold />
          </button>
          <div v-else class="flex h-full flex-col">
            <div class="flex items-center justify-between border-b border-gray-100 px-4 py-3">
              <div class="text-sm font-semibold text-gray-900">
                      {{ currentMode === 'workflow' ? t('multiAgent.workflowNodes') : t('multiAgent.agentNodes') }}
              </div>
              <a-button size="mini" type="text" @click="leftCollapsed = true">
                <template #icon><icon-menu-fold /></template>
              </a-button>
            </div>
            <div class="min-h-0 flex-1 space-y-4 overflow-auto p-4">
              <template v-if="currentMode === 'workflow'">
                <section class="workflow-structure-panel">
                  <div class="workflow-structure-heading">
                    <div>
                      <div class="workflow-structure-title">{{ t('multiAgent.workflowStructure') }}</div>
                      <div class="workflow-structure-count">
                        {{ t('multiAgent.workflowNodeCount', { count: orchestration.draft_graph?.nodes?.length || 0 }) }}
                      </div>
                    </div>
                    <a-button type="primary" size="small" class="rounded-lg" @click="addAgentRole">
                      <template #icon><icon-plus /></template>
                      {{ t('multiAgent.workflowAddNode') }}
                    </a-button>
                  </div>
                  <div class="workflow-node-list">
                    <div
                      v-for="(group, groupIndex) in workflowExecutionGroups"
                      :key="group.depth"
                      class="workflow-node-list__group"
                    >
                      <div v-if="group.nodes.length > 1" class="workflow-node-list__parallel">
                        <span>{{ t('multiAgent.workflowStep', { step: groupIndex + 1 }) }}</span>
                        <a-tag size="small" color="arcoblue">
                          {{ t('multiAgent.workflowParallel', { count: group.nodes.length }) }}
                        </a-tag>
                      </div>
                      <div
                        v-for="node in group.nodes"
                        :key="node.id"
                        class="workflow-node-list__item"
                        :class="{ 'is-selected': String(node.id) === selectedNodeId }"
                      >
                        <button
                          class="workflow-node-list__select"
                          @click="selectNode(String(node.id))"
                        >
                          <span class="workflow-node-list__index">{{ groupIndex + 1 }}</span>
                          <span class="workflow-node-list__body">
                            <span class="workflow-node-list__title">{{ node.title }}</span>
                            <span class="workflow-node-list__meta">
                              {{ node.node_type === 'agent'
                                ? (isAgentChatServiceAvailable(node)
                                  ? t('multiAgent.boundChatService')
                                  : (node.chat_service_id ? t('multiAgent.unpublishedService') : t('multiAgent.unboundChatService')))
                                : (node.node_type === 'start' ? t('multiAgent.workflowInputBoundary') : t('multiAgent.workflowOutputBoundary'))
                              }}
                            </span>
                            <template v-if="node.node_type === 'agent'">
                              <span class="workflow-node-list__service">
                                {{ getNodeChatService(node)?.name || t('multiAgent.unboundChatService') }}
                              </span>
                              <span class="workflow-node-list__service-description">
                                {{ getNodeChatService(node)?.description || node.agent_goal || node.description || t('multiAgent.serviceDescriptionFallback') }}
                              </span>
                            </template>
                          </span>
                          <span class="workflow-node-list__state">
                            <icon-check-circle-fill
                              v-if="node.node_type !== 'agent' || isAgentChatServiceAvailable(node)"
                              class="workflow-node-list__ready"
                            />
                            <span v-else class="workflow-node-list__pending" />
                          </span>
                        </button>
                        <div v-if="node.node_type === 'agent'" class="workflow-node-list__actions">
                          <WorkflowHoverHint :content="t('multiAgent.workflowAddParallelAgent')">
                            <a-button
                              size="mini"
                              type="text"
                              :aria-label="t('multiAgent.workflowAddParallelAgent')"
                              :disabled="!canAddParallelAgent(String(node.id))"
                              @click.stop="addParallelAgent(String(node.id))"
                            >
                              <template #icon><icon-branch /></template>
                              {{ t('multiAgent.workflowParallelAction') }}
                            </a-button>
                          </WorkflowHoverHint>
                          <WorkflowHoverHint :content="t('multiAgent.workflowRemoveNode')">
                            <a-button
                              size="mini"
                              type="text"
                              status="danger"
                              :aria-label="t('multiAgent.workflowRemoveNode')"
                              :disabled="!canRemoveWorkflowAgent(String(node.id))"
                              @click.stop="removeWorkflowAgent(String(node.id))"
                            >
                              <template #icon><icon-delete /></template>
                            </a-button>
                          </WorkflowHoverHint>
                        </div>
                      </div>
                    </div>
                  </div>
                </section>
                <section class="workflow-readiness" :class="{ 'is-ready': workflowStructureReady }">
                  <icon-check-circle-fill v-if="workflowStructureReady" />
                  <icon-exclamation-circle-fill v-else />
                  <span>
                    {{ workflowStructureReady
                      ? t('multiAgent.workflowStructureReady')
                      : t('multiAgent.workflowStructureIncomplete')
                    }}
                  </span>
                </section>
              </template>
              <template v-else>
              <section>
                <div class="mb-2 text-xs font-medium text-gray-500">可用组件</div>
                <div class="space-y-2">
                  <div
                    v-for="asset in currentMeta.assets"
                    :key="asset"
                    class="rounded-lg border border-gray-200 bg-gray-50 px-3 py-2 text-sm text-gray-700"
                  >
                    {{ asset }}
                  </div>
                </div>
              </section>
              <section>
                <div class="mb-2 text-xs font-medium text-gray-500">结构规则</div>
                <div class="space-y-2">
                  <div
                    v-for="rule in currentMeta.rules"
                    :key="rule"
                    class="rounded-lg border border-blue-100 bg-blue-50 px-3 py-2 text-xs leading-5 text-blue-800"
                  >
                    {{ rule }}
                  </div>
                </div>
              </section>
              <section>
                <div class="mb-2 flex items-center justify-between gap-2">
                  <div class="text-xs font-medium text-gray-500">Agent</div>
                  <a-button size="mini" type="text" @click="addAgentRole">
                    <template #icon><icon-plus /></template>
                    {{ t('multiAgent.addAgent') }}
                  </a-button>
                </div>
                <div class="space-y-2">
                  <button
                    v-for="node in agentNodes"
                    :key="node.id"
                    class="w-full rounded-lg border border-gray-200 bg-white p-3 text-left hover:border-blue-300 hover:bg-blue-50"
                    @click="selectNode(String(node.id))"
                  >
                    <div class="flex items-center justify-between gap-2">
                      <div class="truncate text-sm font-semibold text-gray-900">{{ node.title }}</div>
                      <a-tag size="small" :color="node.chat_service_id ? 'green' : 'gray'">
                        {{ node.chat_service_id ? t('multiAgent.bound') : t('multiAgent.unbound') }}
                      </a-tag>
                    </div>
                    <div class="mt-2 text-xs font-medium text-gray-700">
                      {{ getNodeChatService(node)?.name || t('multiAgent.unboundChatService') }}
                    </div>
                    <div class="mt-1 whitespace-normal text-xs leading-5 text-gray-500">
                      {{ getNodeChatService(node)?.description || node.agent_goal || node.description || t('multiAgent.serviceDescriptionFallback') }}
                    </div>
                  </button>
                </div>
              </section>
              </template>
            </div>
          </div>
        </aside>

        <main
          class="relative min-h-0 overflow-hidden bg-[#f3f5f9]"
          :class="{ 'workflow-run-mode': currentMode === 'workflow' && workflowStage === 'run' }"
        >
          <VueFlow
            ref="vueFlowRef"
            v-model:nodes="flowNodes"
            v-model:edges="flowEdges"
            :default-viewport="{ zoom: 0.9 }"
            :min-zoom="0.3"
            :max-zoom="1.5"
            :nodes-connectable="currentMode !== 'supervisor' && (currentMode !== 'workflow' || workflowStage === 'design')"
            :nodes-draggable="currentMode !== 'workflow' || workflowStage === 'design'"
            :node-types="workflowNodeTypes"
            :edge-types="workflowEdgeTypes"
            :connection-line-options="currentMode === 'workflow' ? workflowConnectionLineOptions : undefined"
            fit-view-on-init
            class="h-full w-full"
            @node-click="onNodeClick"
            @node-drag-start="recordWorkflowHistory"
            @connect="onConnect"
          >
            <Background pattern-color="#d6dbe7" :gap="22" />
            <Controls />
            <MiniMap
              v-if="currentMode === 'workflow'"
              class="workflow-minimap"
              pannable
              zoomable
            />
          </VueFlow>
          <div v-if="currentMode === 'workflow'" class="workflow-canvas-status">
            <div class="workflow-canvas-status__eyebrow">{{ t('multiAgent.workflowCanvas') }}</div>
            <div class="workflow-canvas-status__main">
              <span class="workflow-canvas-status__dot" :class="{ 'is-ready': workflowStructureReady }" />
              <span>{{ t('multiAgent.workflowCanvasSummary', { agents: agentNodes.length, edges: flowEdges.length }) }}</span>
            </div>
          </div>
          <div v-else class="pointer-events-none absolute left-4 top-4 rounded-lg border border-gray-200 bg-white/90 px-3 py-2 shadow-sm">
            <div class="text-xs text-gray-500">画布节点</div>
            <div class="mt-1 text-sm font-semibold text-gray-900">
              {{ agentNodes.length }} Agents · {{ flowEdges.length }} Edges
            </div>
          </div>
          <div v-if="currentMode === 'workflow' && workflowStage === 'design'" class="workflow-connect-tip">
            <icon-link />
            <span>{{ t('multiAgent.workflowConnectTip') }}</span>
          </div>
          <div v-if="currentMode === 'workflow' && workflowStage === 'design'" class="workflow-canvas-tools">
            <WorkflowHoverHint :content="t('multiAgent.workflowUndoShortcut')">
              <a-button size="small" :disabled="!canUndoWorkflow" @click="undoWorkflow">
                <template #icon><icon-undo /></template>
                {{ t('multiAgent.workflowUndo') }}
              </a-button>
            </WorkflowHoverHint>
            <span class="workflow-canvas-tools__divider" />
            <a-button size="small" @click="organizeWorkflow">
              <template #icon><icon-apps /></template>
              {{ t('multiAgent.workflowAutoLayout') }}
            </a-button>
            <a-button size="small" @click="fitCanvasView">
              <template #icon><icon-fullscreen /></template>
              {{ t('multiAgent.workflowFitView') }}
            </a-button>
          </div>
        </main>

        <aside class="min-h-0 border-l border-gray-200 bg-white">
          <button
            v-if="rightCollapsed"
            class="flex h-full w-full items-start justify-center pt-5 text-gray-500"
            @click="rightCollapsed = false"
          >
            <icon-menu-unfold />
          </button>
          <div v-else class="flex h-full flex-col">
            <div class="flex items-center justify-between border-b border-gray-100 px-4 py-3">
              <div class="text-sm font-semibold text-gray-900">
                {{ currentMode === 'workflow' && workflowStage === 'design'
                  ? t('multiAgent.workflowNodeSettings')
                  : t('multiAgent.workflowRunPanel')
                }}
              </div>
              <a-button size="mini" type="text" @click="rightCollapsed = true">
                <template #icon><icon-menu-unfold /></template>
              </a-button>
            </div>
            <div class="min-h-0 flex-1 space-y-4 overflow-auto p-4">
              <section v-if="currentMode !== 'workflow' || workflowStage === 'run'">
                <div class="mb-2 text-xs font-medium text-gray-500">本次任务</div>
                <div class="rounded-lg border border-gray-200 bg-gray-50 px-3 py-2 text-xs leading-5 text-gray-700">
                  {{ visibleRunTask || '尚未提交任务。点击顶部“运行”输入目标后开始执行。' }}
                </div>
                <div v-if="visibleRunAttachments.length" class="mt-2 space-y-1">
                  <div
                    v-for="attachment in visibleRunAttachments"
                    :key="attachment.file_key"
                    class="rounded-md border border-gray-200 px-2 py-1 text-xs text-gray-600"
                  >
                    <icon-file class="mr-1" />{{ attachment.name }}
                  </div>
                </div>
              </section>
              <section
                v-if="currentMode !== 'workflow' || workflowStage === 'design'"
                class="rounded-lg border border-gray-200 bg-gray-50 p-3"
              >
                <div class="text-xs font-medium text-gray-500">{{ t('multiAgent.inputEntry') }}</div>
                <div class="mt-3 space-y-3">
                  <a-form-item :label="t('multiAgent.inputTitle')" hide-asterisk>
                    <a-input
                      :model-value="inputConfig.title"
                      @update:model-value="updateInputConfig('title', $event)"
                    />
                  </a-form-item>
                  <a-form-item :label="t('multiAgent.inputDescription')" hide-asterisk>
                    <a-textarea
                      :model-value="inputConfig.description"
                      :auto-size="{ minRows: 2, maxRows: 4 }"
                      @update:model-value="updateInputConfig('description', $event)"
                    />
                  </a-form-item>
                  <a-form-item :label="t('multiAgent.inputPlaceholder')" hide-asterisk>
                    <a-textarea
                      :model-value="inputConfig.placeholder"
                      :auto-size="{ minRows: 2, maxRows: 4 }"
                      @update:model-value="updateInputConfig('placeholder', $event)"
                    />
                  </a-form-item>
                  <a-form-item :label="t('multiAgent.attachmentInstruction')" hide-asterisk>
                    <a-textarea
                      :model-value="inputConfig.instruction"
                      :auto-size="{ minRows: 2, maxRows: 4 }"
                      @update:model-value="updateInputConfig('instruction', $event)"
                    />
                  </a-form-item>
                  <div class="flex items-center justify-between gap-3">
                    <span class="text-xs text-gray-600">{{ t('multiAgent.enableIntentRecognition') }}</span>
                    <a-switch
                      :model-value="inputConfig.intent_enabled"
                      @update:model-value="updateInputConfigBoolean('intent_enabled', $event)"
                    />
                  </div>
                  <template v-if="inputConfig.intent_enabled">
                    <a-form-item :label="t('multiAgent.intentDescription')" hide-asterisk>
                      <a-textarea
                        :model-value="inputConfig.intent_description"
                        :placeholder="t('multiAgent.intentDescriptionPlaceholder')"
                        :auto-size="{ minRows: 3, maxRows: 6 }"
                        @update:model-value="updateInputConfig('intent_description', $event)"
                      />
                    </a-form-item>
                    <a-form-item :label="t('multiAgent.intentRejectionMessage')" hide-asterisk>
                      <a-textarea
                        :model-value="inputConfig.intent_rejection_message"
                        :auto-size="{ minRows: 2, maxRows: 4 }"
                        @update:model-value="updateInputConfig('intent_rejection_message', $event)"
                      />
                    </a-form-item>
                  </template>
                  <div class="flex items-center justify-between gap-3">
                    <span class="text-xs text-gray-600">{{ t('multiAgent.requireTaskText') }}</span>
                    <a-switch
                      :model-value="inputConfig.task_required"
                      @update:model-value="updateInputConfigBoolean('task_required', $event)"
                    />
                  </div>
                  <div class="flex items-center justify-between gap-3">
                    <span class="text-xs text-gray-600">{{ t('multiAgent.enableDocuments') }}</span>
                    <a-switch
                      :model-value="inputConfig.document_enabled"
                      @update:model-value="updateInputConfigBoolean('document_enabled', $event)"
                    />
                  </div>
                  <div class="flex items-center justify-between gap-3">
                    <span class="text-xs text-gray-600">{{ t('multiAgent.requireDocument') }}</span>
                    <a-switch
                      :model-value="inputConfig.document_required"
                      :disabled="!inputConfig.document_enabled"
                      @update:model-value="updateInputConfigBoolean('document_required', $event)"
                    />
                  </div>
                </div>
              </section>
              <section
                v-if="selectedNode && (currentMode !== 'workflow' || workflowStage === 'design')"
                class="rounded-lg border border-gray-200 bg-gray-50 p-3"
              >
                <div class="text-xs font-medium text-gray-500">选中节点</div>
                <div class="mt-2 text-sm font-semibold text-gray-900">{{ selectedNode.title }}</div>
                <div class="mt-1 text-xs leading-5 text-gray-500">
                  {{ selectedNode.agent_goal || selectedNode.description || selectedNode.node_type }}
                </div>
                <div class="mt-3 flex items-center gap-2">
                  <a-tag v-if="agentRelationLabel(selectedNode)">{{ agentRelationLabel(selectedNode) }}</a-tag>
                  <a-tag :color="selectedNode.chat_service_id ? 'green' : 'gray'">
                    {{ selectedNode.chat_service_id ? t('multiAgent.boundChatService') : t('multiAgent.unboundChatService') }}
                  </a-tag>
                </div>
                <div v-if="selectedNode.node_type === 'agent'" class="mt-4">
                  <div class="space-y-3 border-t border-gray-200 pt-3">
                    <a-form-item :label="t('multiAgent.nodeName')" hide-asterisk>
                      <a-input v-model="selectedNode.title" @focus="recordWorkflowHistory" @change="refreshFlow" />
                    </a-form-item>
                    <a-form-item v-if="agentRelationLabel(selectedNode)" :label="t('multiAgent.structuralRelation')" hide-asterisk>
                      <a-input :model-value="agentRelationLabel(selectedNode)" disabled />
                    </a-form-item>
                  </div>
                  <div class="binding-service-panel">
                    <div class="binding-service-header">
                      <span>{{ t('multiAgent.bindChatService') }}</span>
                      <a-tag
                        v-if="selectedChatService"
                        size="small"
                        :color="selectedChatService.status === 'published'
                          ? 'green'
                          : selectedChatService.status === 'unknown' ? 'gray' : 'orange'"
                      >
                        {{ selectedChatService.status === 'published'
                          ? t('multiAgent.publishedService')
                          : selectedChatService.status === 'unknown'
                            ? t('multiAgent.checkingServiceStatus')
                            : t('multiAgent.unpublishedService')
                        }}
                      </a-tag>
                    </div>
                    <a-select
                      v-model:model-value="selectedChatServiceId"
                      class="binding-service-select"
                      :options="chatServiceSelectOptions"
                      :loading="chatServicesLoading"
                      :fallback-option="resolveChatServiceFallbackOption"
                      allow-clear
                      allow-search
                      :placeholder="t('multiAgent.selectPublishedChatService')"
                      @popup-visible-change="onChatServicePopupVisibleChange"
                    >
                      <template #label="{ data }">
                        <div class="binding-service-label">
                          <span
                            class="binding-service-dot"
                            :class="{
                              'is-invalid': data.status !== 'published' && data.status !== 'unknown',
                              'is-pending': data.status === 'unknown',
                            }"
                          />
                          <span class="binding-service-name">{{ data.label }}</span>
                        </div>
                      </template>
                      <template #option="{ data }">
                        <div class="binding-service-option">
                          <div class="binding-service-option-title">
                            <span>{{ data.label }}</span>
                            <span
                              class="binding-service-option-status"
                              :class="{ 'is-invalid': data.status !== 'published' }"
                            >
                              {{ data.status === 'published'
                                ? t('multiAgent.publishedService')
                                : t('multiAgent.unpublishedService')
                              }}
                            </span>
                          </div>
                          <div class="binding-service-option-description">
                            {{ data.description || t('multiAgent.serviceDescriptionFallback') }}
                          </div>
                        </div>
                      </template>
                    </a-select>
                    <div
                      v-if="selectedChatService && selectedChatService.status !== 'published' && selectedChatService.status !== 'unknown'"
                      class="binding-service-invalid"
                    >
                      <icon-exclamation-circle-fill />
                      <span>{{ t('multiAgent.invalidBindingHint') }}</span>
                    </div>
                    <div class="binding-service-description">
                      {{ selectedChatService?.description || (selectedChatService ? t('multiAgent.serviceDescriptionFallback') : t('multiAgent.unboundHint')) }}
                    </div>
                    <a-button
                      v-if="selectedChatServiceId"
                      class="binding-service-open"
                      type="outline"
                      long
                      @click="openSelectedChatService"
                    >
                      <template #icon><icon-link /></template>
                      查看已绑定的对话服务
                    </a-button>
                  </div>
                  <a-button
                    v-if="currentMode !== 'workflow'"
                    class="mt-2"
                    status="danger"
                    long
                    :disabled="!canRemoveSelectedAgent"
                    @click="removeSelectedAgent"
                  >
                    {{ t('multiAgent.removeAgent') }}
                  </a-button>
                </div>
              </section>
              <a-empty
                v-else-if="currentMode === 'workflow' && workflowStage === 'design'"
                :description="t('multiAgent.workflowSelectNode')"
              />
              <template v-if="currentMode !== 'workflow' || workflowStage === 'run'">
              <section class="live-trace-card" :class="{ 'is-running': running }">
                <div class="live-trace-card__header">
                  <div>
                    <div class="live-trace-card__eyebrow">{{ t('multiAgent.liveTrace') }}</div>
                    <div class="live-trace-card__progress">
                      {{ liveTraceProgress }}
                    </div>
                  </div>
                  <span class="live-trace-card__signal" :class="{ 'is-active': running }">
                    <i />
                    {{ running ? t('multiAgent.runRunning') : (runTrace?.status || t('multiAgent.runWaiting')) }}
                  </span>
                </div>
                <a-progress
                  :percent="liveTracePercent"
                  :show-text="false"
                  size="small"
                  :status="runTrace?.status === 'failed' ? 'danger' : 'normal'"
                />
                <div v-if="selectedNode?.node_type === 'agent'" class="live-trace-card__node">
                  <div class="live-trace-card__node-title">
                    <span>{{ selectedNode.title }}</span>
                    <a-tag
                      size="small"
                      :color="selectedLiveNodeState?.status === 'succeeded'
                        ? 'green'
                        : selectedLiveNodeState?.status === 'failed'
                          ? 'red'
                        : selectedLiveNodeState?.status === 'running' ? 'blue' : 'gray'"
                    >
                      {{ selectedLiveNodeState?.status === 'succeeded'
                        ? t('multiAgent.runSucceeded')
                        : selectedLiveNodeState?.status === 'failed'
                          ? t('multiAgent.runNodeFailed')
                          : selectedLiveNodeState?.status === 'running'
                            ? t('multiAgent.runRunning')
                            : selectedLiveNodeState?.status === 'skipped'
                              ? t('multiAgent.runSkipped')
                            : t('multiAgent.runWaiting')
                      }}
                    </a-tag>
                  </div>
                  <div class="live-trace-card__result-label">{{ t('multiAgent.liveNodeResult') }}</div>
                  <div class="live-trace-card__result">
                    <MultiAgentMarkdownOutput
                      :value="selectedLiveNodeState?.summary || selectedLiveNodeState?.error"
                      :empty-text="t('multiAgent.liveNodeWaiting')"
                      compact
                    />
                  </div>
                  <div v-if="selectedLiveNodeState?.stage" class="live-trace-card__stage">
                    {{ t('multiAgent.liveNodeStage', { stage: selectedLiveNodeState.stage }) }}
                  </div>
                  <div v-if="selectedLiveNodeStepGroups.length" class="live-trace-card__steps">
                    <div
                      v-for="group in selectedLiveNodeStepGroups"
                      :key="group.key"
                      class="live-trace-card__step-stack"
                      :class="{ 'is-stacked': group.count > 1, 'is-failed': group.status === 'failed' }"
                    >
                      <div class="live-trace-card__step">
                        <span>{{ group.summary }}</span>
                        <div class="live-trace-card__step-meta">
                          <a-tag size="small" :color="group.status === 'failed' ? 'red' : 'blue'">{{ group.stage }}</a-tag>
                          <strong v-if="group.count > 1">×{{ group.count }}</strong>
                        </div>
                      </div>
                    </div>
                  </div>
                  <div v-if="selectedLiveNodeState?.latency" class="live-trace-card__latency">
                    {{ selectedLiveNodeState.latency.toFixed(2) }}s
                  </div>
                </div>
              </section>
              <section class="version-board-card">
                <div class="version-board-card__header">
                  <div>
                    <div class="version-board-card__title">{{ t('multiAgent.versionHistory') }}</div>
                    <div v-if="runTrace?.graph_version_number" class="version-board-card__run">
                      {{ t('multiAgent.latestRunVersion') }} v{{ runTrace.graph_version_number }}
                      <span v-if="runTrace.executed_at">
                        · {{ t('multiAgent.versionExecutedAt', { time: moment(runTrace.executed_at * 1000).format('MM-DD HH:mm') }) }}
                      </span>
                    </div>
                  </div>
                  <a-button size="mini" type="text" @click="openVersionHistory()">
                    <template #icon><icon-history /></template>
                    {{ t('multiAgent.viewAllVersions') }}
                  </a-button>
                </div>
                <div class="version-board-list">
                  <button
                    v-for="version in recentVersions"
                    :key="version.id"
                    type="button"
                    class="version-board-list__item"
                    @click="openVersionHistory(version.id)"
                  >
                    <span class="version-board-list__number">v{{ version.version_number }}</span>
                    <span class="version-board-list__content">
                      <strong>{{ version.commit_message }}</strong>
                      <small>
                        {{ t('multiAgent.versionCreatedAt', { time: moment(version.created_at * 1000).format('MM-DD HH:mm') }) }}
                      </small>
                    </span>
                    <a-tag v-if="version.id === latestVersion?.id" size="small" color="green">
                      {{ t('multiAgent.currentVersion') }}
                    </a-tag>
                    <icon-right v-else />
                  </button>
                  <a-empty v-if="recentVersions.length === 0" :description="t('multiAgent.noVersions')" />
                </div>
              </section>
              <section class="rounded-lg border border-gray-200 bg-white p-3">
                <div class="flex items-center justify-between">
                  <div class="text-xs font-medium text-gray-500">最近运行</div>
                  <a-tag :color="runTrace?.status === 'succeeded' ? 'green' : runTrace?.status === 'failed' ? 'red' : runTrace?.status === 'rejected' ? 'orange' : 'gray'">
                    {{ runTrace?.status || 'not_run' }}
                  </a-tag>
                </div>
                <div class="mt-3 text-xs leading-5 text-gray-500">
                  耗时 {{ runTrace?.latency ? `${runTrace.latency.toFixed(2)}s` : '-' }} · 终止 {{ runTrace?.termination_reason || '-' }}
                </div>
              </section>
              <section class="run-board-section">
                <div class="run-board-section__title">Agent 输出</div>
                <div class="run-board-section__list">
                  <div
                    v-for="agent in runAgents"
                    :key="agent.agent_id"
                    class="run-agent-output"
                  >
                    <div class="run-agent-output__header">
                      <div class="run-agent-output__title">{{ agent.title }}</div>
                      <a-tag size="small" :color="agent.status === 'succeeded' ? 'green' : agent.status === 'failed' ? 'red' : 'gray'">
                        {{ agent.status === 'skipped' ? t('multiAgent.runSkipped') : agent.status }}
                      </a-tag>
                    </div>
                    <div class="run-agent-output__content">
                      <MultiAgentMarkdownOutput
                        :value="agent.error || agent.final_output"
                        empty-text="暂无输出"
                        compact
                      />
                    </div>
                  </div>
                  <a-empty v-if="runAgents.length === 0" description="运行后展示 Agent 输出" />
                </div>
              </section>
              <section class="rounded-lg border border-gray-200 bg-white p-3">
                <div class="mb-3 text-xs font-medium text-gray-500">Agent 事件</div>
                <div class="space-y-3">
                  <div
                    v-for="event in runEventGroups"
                    :key="event.key"
                    class="run-event-stack"
                    :class="{ 'is-stacked': event.count > 1, 'is-failed': event.status === 'failed' }"
                  >
                    <div class="run-event-stack__card">
                      <div class="flex items-center justify-between gap-2">
                        <a-tag size="small">{{ event.eventLabel }}</a-tag>
                        <div class="run-event-stack__meta">
                          <strong v-if="event.count > 1">×{{ event.count }}</strong>
                          <span class="text-[11px] text-gray-400">{{ event.status }}</span>
                        </div>
                      </div>
                      <div class="mt-2">
                        <MultiAgentMarkdownOutput
                          :value="event.summary"
                          empty-text="-"
                          compact
                        />
                      </div>
                    </div>
                  </div>
                  <a-empty v-if="runEventGroups.length === 0" description="暂无运行事件" />
                </div>
              </section>
              <section class="run-board-section run-board-section--final">
                <div class="run-board-section__title">最终输出</div>
                <div
                  v-if="finalResultDeliveryStatus === 'rejected'"
                  class="final-output-pending"
                >
                  <icon-exclamation-circle-fill />
                  <div>
                    <strong>任务未通过当前编排的意图识别，未启动业务 Agent</strong>
                    <p>{{ finalResultDeliveryReason }}</p>
                  </div>
                </div>
                <div
                  v-else-if="finalResultDeliveryStatus === 'incomplete' || finalResultDeliveryStatus === 'missing'"
                  class="final-output-pending"
                >
                  <icon-exclamation-circle-fill />
                  <div>
                    <strong>本次运行尚未形成可交付的最终内容</strong>
                    <p>{{ finalResultDeliveryReason || '请查看各节点输出，确认末节点已完成实际处理后再运行。' }}</p>
                  </div>
                </div>
                <div class="run-board-section__final-output">
                  <MultiAgentMarkdownOutput
                    v-if="hasDeliverableFinalResult"
                    :value="finalResult.summary"
                    empty-text="运行后展示最终输出"
                  />
                  <a-empty
                    v-else
                    description="末节点尚未返回可交付结果；过程信息请查看 Agent 输出"
                  />
                </div>
              </section>
              </template>
            </div>
          </div>
        </aside>
      </div>
    </div>
    <MultiAgentVersionHistoryDrawer
      v-if="orchestration"
      v-model:visible="versionHistoryVisible"
      :orchestration-id="orchestration.id"
      :mode="currentMode"
      :initial-version-id="versionHistoryInitialId"
      @restored="handleVersionRestored"
    />
    <a-modal
      v-model:visible="runTaskModalVisible"
      :title="t('multiAgent.startRun')"
      :mask-closable="!running"
      :closable="!running"
      :footer="false"
      unmount-on-close
    >
      <div class="space-y-4 py-1">
        <div>
          <div class="text-sm font-medium text-gray-900">{{ inputConfig.title }}</div>
          <p class="mt-1 text-xs leading-5 text-gray-500">
            {{ inputConfig.description }}
          </p>
          <a-tag v-if="inputConfig.intent_enabled" class="mt-2" color="arcoblue">
            {{ t('multiAgent.intentWillBeChecked') }}
          </a-tag>
        </div>
        <a-textarea
          v-model="runTaskDraft"
          autofocus
          :placeholder="inputConfig.placeholder"
          :auto-size="{ minRows: 7, maxRows: 12 }"
          :disabled="running"
        />
        <div v-if="inputConfig.document_enabled" class="rounded-lg border border-dashed border-gray-300 p-3">
          <input
            ref="runAttachmentInputRef"
            type="file"
            class="hidden"
            accept=".pdf,.doc,.docx,.xls,.xlsx,.csv,.txt,.md,.markdown,.html,.htm"
            @change="uploadRunAttachment"
          />
          <div class="flex items-center justify-between gap-3">
            <div>
              <div class="text-sm font-medium text-gray-800">{{ t('multiAgent.documentAttachment') }}</div>
              <div class="mt-1 text-xs leading-5 text-gray-500">{{ t('multiAgent.documentAttachmentHint') }}</div>
            </div>
            <a-button :loading="uploadingRunAttachment" :disabled="running" @click="runAttachmentInputRef?.click()">
              <template #icon><icon-upload /></template>
              {{ t('multiAgent.uploadDocument') }}
            </a-button>
          </div>
          <div v-if="runAttachments.length" class="mt-3 space-y-2">
            <div
              v-for="attachment in runAttachments"
              :key="attachment.file_key"
              class="flex items-center justify-between gap-3 rounded-md bg-gray-50 px-3 py-2"
            >
              <div class="min-w-0">
                <div class="truncate text-xs font-medium text-gray-800">{{ attachment.name }}</div>
                <div class="mt-0.5 text-[11px] text-gray-500">
                  {{ attachment.extension.toUpperCase() }} · {{ formatAttachmentSize(attachment.size) }} · {{ t('multiAgent.documentWillBeParsed') }}
                </div>
              </div>
              <a-button type="text" status="danger" size="mini" @click="removeRunAttachment(attachment.file_key)">
                <template #icon><icon-delete /></template>
              </a-button>
            </div>
          </div>
        </div>
        <div class="flex items-center justify-end gap-2">
          <a-button :disabled="running" @click="runTaskModalVisible = false">{{ t('common.cancel') }}</a-button>
          <a-button type="primary" :loading="running" @click="confirmRunTask">
            <template #icon><icon-play-arrow /></template>
            {{ t('multiAgent.startRun') }}
          </a-button>
        </div>
      </div>
    </a-modal>
  </a-spin>
</template>

<style scoped>
:deep(.multi-agent-workflow-flow-node) {
  border: 0;
  background: transparent;
  box-shadow: none;
}

:deep(.multi-agent-workflow-flow-node.selected) {
  box-shadow: none;
}

.workflow-stage-switch {
  padding: 3px;
  border-radius: 10px;
  background: var(--color-fill-2);
}

.live-trace-card {
  overflow: hidden;
  padding: 14px;
  border: 1px solid var(--color-border-2);
  border-radius: 14px;
  background:
    radial-gradient(circle at 92% 8%, rgba(var(--primary-6), 0.1), transparent 35%),
    var(--color-bg-1);
  box-shadow: 0 12px 30px rgba(var(--gray-10), 0.06);
}

.live-trace-card.is-running {
  border-color: rgba(var(--primary-6), 0.45);
}

.live-trace-card__header,
.live-trace-card__node-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.live-trace-card__header {
  margin-bottom: 10px;
}

.live-trace-card__eyebrow {
  color: var(--color-text-1);
  font-size: 13px;
  font-weight: 700;
}

.live-trace-card__progress {
  margin-top: 2px;
  color: var(--color-text-3);
  font-size: 11px;
}

.live-trace-card__signal {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--color-text-3);
  font-size: 11px;
  font-weight: 650;
}

.live-trace-card__signal i {
  width: 7px;
  height: 7px;
  border-radius: 999px;
  background: var(--color-fill-4);
}

.live-trace-card__signal.is-active {
  color: rgb(var(--primary-6));
}

.live-trace-card__signal.is-active i {
  background: rgb(var(--primary-6));
  box-shadow: 0 0 0 5px rgba(var(--primary-6), 0.12);
  animation: live-trace-pulse 1.4s ease-in-out infinite;
}

.live-trace-card__node {
  position: relative;
  margin-top: 12px;
  padding: 12px;
  border: 1px solid var(--color-border-1);
  border-radius: 10px;
  background: rgba(var(--gray-1), 0.65);
}

.live-trace-card__node-title span:first-child {
  overflow: hidden;
  color: var(--color-text-1);
  font-size: 13px;
  font-weight: 700;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.live-trace-card__result-label {
  margin-top: 10px;
  color: var(--color-text-3);
  font-size: 10px;
  font-weight: 650;
  letter-spacing: 0.05em;
}

.live-trace-card__result {
  display: -webkit-box;
  overflow: hidden;
  margin-top: 5px;
  color: var(--color-text-2);
  font-size: 12px;
  line-height: 19px;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 6;
  white-space: pre-wrap;
}

.live-trace-card__stage {
  margin-top: 9px;
  color: rgb(var(--primary-7));
  font-size: 11px;
  font-weight: 600;
}

.live-trace-card__steps {
  display: flex;
  max-height: 176px;
  flex-direction: column;
  gap: 6px;
  overflow: auto;
  margin-top: 8px;
  padding-top: 8px;
  border-top: 1px solid var(--color-border-1);
}

.live-trace-card__step {
  display: flex;
  position: relative;
  min-width: 0;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 7px 8px;
  border: 1px solid var(--color-border-1);
  border-radius: 7px;
  background: var(--color-bg-1);
  color: var(--color-text-2);
  font-size: 11px;
  line-height: 16px;
  z-index: 2;
}

.live-trace-card__step > span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.live-trace-card__step-stack {
  position: relative;
  padding: 0 5px 4px 0;
}

.live-trace-card__step-stack::before,
.live-trace-card__step-stack::after {
  position: absolute;
  right: 0;
  left: 5px;
  height: calc(100% - 4px);
  border: 1px solid rgba(var(--primary-6), 0.14);
  border-radius: 7px;
  background: rgba(var(--primary-6), 0.05);
  content: '';
}

.live-trace-card__step-stack::before {
  top: 2px;
  transform: translate(2px, 2px);
  z-index: 0;
}

.live-trace-card__step-stack::after {
  top: 1px;
  transform: translate(1px, 1px);
  z-index: 1;
}

.live-trace-card__step-stack:not(.is-stacked)::before,
.live-trace-card__step-stack:not(.is-stacked)::after {
  display: none;
}

.live-trace-card__step-stack.is-failed::before,
.live-trace-card__step-stack.is-failed::after {
  border-color: rgba(var(--red-6), 0.18);
  background: rgba(var(--red-6), 0.05);
}

.live-trace-card__step-meta {
  display: inline-flex;
  flex: none;
  align-items: center;
  gap: 5px;
}

.live-trace-card__step-meta strong {
  min-width: 23px;
  border-radius: 999px;
  padding: 1px 5px;
  background: rgb(var(--primary-6));
  color: #fff;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 10px;
  font-weight: 700;
  text-align: center;
}

.live-trace-card__step :deep(.arco-tag) {
  flex: none;
}

.live-trace-card__latency {
  margin-top: 8px;
  color: var(--color-text-3);
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 10px;
}

.run-board-section {
  overflow: hidden;
  padding: 12px;
  border: 1px solid var(--color-border-2);
  border-radius: 12px;
  background: var(--color-bg-1);
}

.run-board-section__title {
  margin-bottom: 10px;
  color: var(--color-text-2);
  font-size: 12px;
  font-weight: 650;
}

.run-event-stack {
  position: relative;
  padding: 0 6px 5px 0;
}

.run-event-stack::before,
.run-event-stack::after {
  position: absolute;
  right: 0;
  left: 6px;
  height: calc(100% - 5px);
  border: 1px solid rgba(var(--primary-6), 0.15);
  border-radius: 9px;
  background: rgba(var(--primary-6), 0.055);
  content: '';
}

.run-event-stack::before {
  top: 3px;
  transform: translate(3px, 3px);
  z-index: 0;
}

.run-event-stack::after {
  top: 1px;
  transform: translate(1px, 1px);
  z-index: 1;
}

.run-event-stack:not(.is-stacked)::before,
.run-event-stack:not(.is-stacked)::after {
  display: none;
}

.run-event-stack.is-failed::before,
.run-event-stack.is-failed::after {
  border-color: rgba(var(--red-6), 0.16);
  background: rgba(var(--red-6), 0.05);
}

.run-event-stack__card {
  position: relative;
  z-index: 2;
  border: 1px solid var(--color-border-1);
  border-radius: 9px;
  padding: 10px;
  background: var(--color-fill-1);
}

.run-event-stack__meta {
  display: inline-flex;
  align-items: center;
  gap: 7px;
}

.run-event-stack__meta strong {
  min-width: 24px;
  border-radius: 999px;
  padding: 2px 6px;
  background: rgb(var(--primary-6));
  color: #fff;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 10px;
  line-height: 14px;
  text-align: center;
}

.run-board-section__list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.run-agent-output {
  overflow: hidden;
  border: 1px solid var(--color-border-1);
  border-radius: 10px;
  background: var(--color-fill-1);
}

.run-agent-output__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 8px 9px;
  border-bottom: 1px solid var(--color-border-1);
  background: var(--color-bg-1);
}

.run-agent-output__title {
  overflow: hidden;
  color: var(--color-text-1);
  font-size: 12px;
  font-weight: 650;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.run-agent-output__content {
  overflow: auto;
  max-height: 240px;
  padding: 9px;
}

.run-board-section__final-output {
  overflow: auto;
  max-height: 440px;
  padding: 12px;
  border: 1px solid var(--color-border-1);
  border-radius: 10px;
  background: var(--color-fill-1);
}

@keyframes live-trace-pulse {
  0%, 100% { transform: scale(1); opacity: 1; }
  50% { transform: scale(0.72); opacity: 0.65; }
}

.workflow-structure-panel {
  overflow: hidden;
  border: 1px solid var(--color-border-2);
  border-radius: 14px;
  background: var(--color-bg-1);
}

.workflow-structure-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 14px;
  border-bottom: 1px solid var(--color-border-1);
}

.workflow-structure-title {
  color: var(--color-text-1);
  font-size: 14px;
  font-weight: 650;
}

.workflow-structure-count {
  margin-top: 2px;
  color: var(--color-text-3);
  font-size: 11px;
}

.workflow-node-list {
  padding: 6px;
}

.workflow-node-list__group + .workflow-node-list__group {
  margin-top: 2px;
}

.workflow-node-list__parallel {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 8px 8px 3px 42px;
  color: var(--color-text-3);
  font-size: 10px;
  font-weight: 650;
}

.workflow-node-list__item {
  position: relative;
  width: 100%;
  border: 1px solid transparent;
  border-radius: 10px;
  background: transparent;
  transition: border-color 140ms ease, background 140ms ease;
}

.workflow-node-list__select {
  display: flex;
  width: 100%;
  align-items: center;
  gap: 10px;
  padding: 10px 40px 10px 8px;
  border: 0;
  border-radius: inherit;
  background: transparent;
  text-align: left;
}

.workflow-node-list__item:has(.workflow-node-list__actions) .workflow-node-list__select {
  padding-right: 92px;
}

.workflow-node-list__item:hover,
.workflow-node-list__item.is-selected {
  border-color: rgba(var(--primary-6), 0.2);
  background: rgba(var(--primary-6), 0.07);
}

.workflow-node-list__index {
  display: grid;
  width: 24px;
  height: 24px;
  flex: none;
  place-items: center;
  border-radius: 8px;
  background: var(--color-fill-2);
  color: var(--color-text-2);
  font-size: 11px;
  font-weight: 700;
}

.workflow-node-list__item.is-selected .workflow-node-list__index {
  background: rgb(var(--primary-6));
  color: var(--color-white);
}

.workflow-node-list__state {
  position: absolute;
  right: 10px;
  display: grid;
  place-items: center;
  transition: opacity 120ms ease;
}

.workflow-node-list__actions {
  position: absolute;
  top: 50%;
  right: 5px;
  display: flex;
  align-items: center;
  padding: 2px;
  border: 1px solid var(--color-border-1);
  border-radius: 8px;
  background: var(--color-bg-1);
  opacity: 0;
  box-shadow: 0 4px 12px rgba(var(--gray-10), 0.08);
  transform: translateY(-50%);
  transition: opacity 120ms ease;
}

.workflow-node-list__item:hover .workflow-node-list__actions,
.workflow-node-list__item:focus-within .workflow-node-list__actions,
.workflow-node-list__item.is-selected .workflow-node-list__actions {
  opacity: 1;
}

.workflow-node-list__item:hover .workflow-node-list__state,
.workflow-node-list__item:focus-within .workflow-node-list__state,
.workflow-node-list__item.is-selected .workflow-node-list__state {
  opacity: 0;
}

.workflow-node-list__body {
  display: flex;
  min-width: 0;
  flex: 1;
  flex-direction: column;
}

.workflow-node-list__title,
.workflow-node-list__meta {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.workflow-node-list__title {
  color: var(--color-text-1);
  font-size: 13px;
  font-weight: 600;
}

.workflow-node-list__meta {
  margin-top: 2px;
  color: var(--color-text-3);
  font-size: 11px;
}

.workflow-node-list__service {
  margin-top: 6px;
  color: var(--color-text-2);
  font-size: 11px;
  font-weight: 650;
  line-height: 16px;
}

.workflow-node-list__service-description {
  margin-top: 2px;
  color: var(--color-text-3);
  font-size: 11px;
  line-height: 16px;
  white-space: normal;
}

.workflow-node-list__ready {
  flex: none;
  color: rgb(var(--green-6));
}

.workflow-node-list__pending {
  width: 8px;
  height: 8px;
  flex: none;
  border-radius: 999px;
  background: rgb(var(--orange-6));
  box-shadow: 0 0 0 3px rgba(var(--orange-6), 0.12);
}

.workflow-readiness {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 11px 12px;
  border: 1px solid rgba(var(--orange-6), 0.24);
  border-radius: 11px;
  background: rgba(var(--orange-6), 0.07);
  color: rgb(var(--orange-7));
  font-size: 12px;
  line-height: 18px;
}

.workflow-readiness.is-ready {
  border-color: rgba(var(--green-6), 0.22);
  background: rgba(var(--green-6), 0.07);
  color: rgb(var(--green-7));
}

.workflow-canvas-status {
  position: absolute;
  top: 16px;
  left: 16px;
  padding: 10px 12px;
  border: 1px solid var(--color-border-2);
  border-radius: 12px;
  background: rgba(var(--gray-1), 0.9);
  box-shadow: 0 8px 24px rgba(var(--gray-10), 0.06);
  backdrop-filter: blur(10px);
}

.workflow-canvas-status__eyebrow {
  color: var(--color-text-3);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.workflow-canvas-status__main {
  display: flex;
  align-items: center;
  gap: 7px;
  margin-top: 4px;
  color: var(--color-text-1);
  font-size: 13px;
  font-weight: 600;
}

.workflow-canvas-status__dot {
  width: 7px;
  height: 7px;
  border-radius: 999px;
  background: rgb(var(--orange-6));
}

.workflow-canvas-status__dot.is-ready {
  background: rgb(var(--green-6));
}

.workflow-connect-tip {
  position: absolute;
  bottom: 18px;
  left: 50%;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 9px 13px;
  border: 1px solid var(--color-border-2);
  border-radius: 999px;
  background: var(--color-bg-1);
  color: var(--color-text-2);
  font-size: 12px;
  box-shadow: 0 10px 28px rgba(var(--gray-10), 0.1);
  transform: translateX(-50%);
}

.workflow-canvas-tools {
  position: absolute;
  top: 16px;
  right: 16px;
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 5px;
  border: 1px solid var(--color-border-2);
  border-radius: 11px;
  background: var(--color-bg-1);
  box-shadow: 0 8px 24px rgba(var(--gray-10), 0.08);
}

.workflow-canvas-tools__divider {
  width: 1px;
  height: 20px;
  background: var(--color-border-2);
}

:deep(.workflow-minimap) {
  right: 16px;
  bottom: 16px;
  left: auto;
  width: 150px;
  height: 88px;
  overflow: hidden;
  border: 1px solid var(--color-border-2);
  border-radius: 12px;
  background: var(--color-bg-1);
  box-shadow: 0 8px 24px rgba(var(--gray-10), 0.08);
}

.workflow-run-mode :deep(.workflow-edge-insert) {
  display: none;
}

:deep(.multi-agent-flow-node) {
  min-width: 180px;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  background: #ffffff;
  color: #111827;
  font-size: 13px;
  font-weight: 600;
  box-shadow: 0 10px 24px rgba(15, 23, 42, 0.08);
}

:deep(.agent-role-supervisor) {
  border-color: #22c55e;
}

:deep(.agent-role-evaluator),
:deep(.agent-role-summarizer) {
  border-color: #8b5cf6;
}

:deep(.agent-role-tool) {
  border-color: #f97316;
}

.binding-service-panel {
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid var(--color-border-2);
}

.binding-service-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  min-height: 24px;
  margin-bottom: 8px;
  color: var(--color-text-2);
  font-size: 12px;
  font-weight: 600;
}

:deep(.binding-service-select.arco-select-view-single) {
  height: 42px;
  padding: 0 12px;
  border-color: var(--color-border-2);
  border-radius: 10px;
  background: var(--color-bg-1);
  box-shadow: none;
  transition: border-color 160ms ease, box-shadow 160ms ease;
}

:deep(.binding-service-select.arco-select-view-single:hover) {
  border-color: rgb(var(--primary-5));
}

:deep(.binding-service-select.arco-select-view-single:focus-within),
:deep(.binding-service-select.arco-select-view-single.arco-select-view-focus) {
  border-color: rgb(var(--primary-6));
  box-shadow: 0 0 0 3px rgba(var(--primary-6), 0.12);
}

.binding-service-label {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 9px;
}

.binding-service-dot {
  width: 8px;
  height: 8px;
  flex: none;
  border-radius: 999px;
  background: rgb(var(--green-6));
  box-shadow: 0 0 0 3px rgba(var(--green-6), 0.12);
}

.binding-service-dot.is-invalid {
  background: rgb(var(--orange-6));
  box-shadow: 0 0 0 3px rgba(var(--orange-6), 0.12);
}

.binding-service-dot.is-pending {
  background: rgb(var(--gray-5));
  box-shadow: 0 0 0 3px rgba(var(--gray-5), 0.12);
}

.binding-service-name {
  min-width: 0;
  overflow: hidden;
  color: var(--color-text-1);
  font-size: 14px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.binding-service-option {
  width: 100%;
  min-width: 0;
  padding: 4px 0;
}

.binding-service-option-title {
  display: flex;
  min-width: 0;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  color: var(--color-text-1);
  font-size: 13px;
  font-weight: 600;
}

.binding-service-option-title > span:first-child {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.binding-service-option-status {
  flex: none;
  color: rgb(var(--green-6));
  font-size: 11px;
  font-weight: 500;
}

.binding-service-option-status.is-invalid {
  color: rgb(var(--orange-6));
}

.binding-service-invalid {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin-top: 8px;
  padding: 8px 10px;
  border: 1px solid rgba(var(--orange-6), 0.22);
  border-radius: 8px;
  background: rgba(var(--orange-6), 0.07);
  color: rgb(var(--orange-7));
  font-size: 11px;
  line-height: 17px;
}

.binding-service-invalid svg {
  flex: none;
  margin-top: 1px;
}

.binding-service-option-description,
.binding-service-description {
  overflow: hidden;
  color: var(--color-text-3);
  font-size: 12px;
  line-height: 18px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.binding-service-option-description {
  margin-top: 2px;
}

.binding-service-description {
  margin-top: 7px;
}

.binding-service-open {
  margin-top: 10px;
  border-color: rgba(var(--primary-6), 0.28);
  color: rgb(var(--primary-7));
  font-weight: 600;
}

.final-output-pending {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-bottom: 10px;
  padding: 10px;
  border: 1px solid rgba(var(--orange-6), 0.26);
  border-radius: 10px;
  background: rgba(var(--orange-6), 0.07);
  color: rgb(var(--orange-7));
  font-size: 12px;
  line-height: 18px;
}

.final-output-pending svg {
  flex: none;
  margin-top: 2px;
}

.final-output-pending strong,
.final-output-pending p {
  display: block;
}

.final-output-pending p {
  margin: 2px 0 0;
  color: var(--color-text-2);
}

.version-board-card {
  overflow: hidden;
  border: 1px solid var(--color-border-2);
  border-radius: 12px;
  background: var(--color-bg-1);
}

.version-board-card__header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  padding: 12px;
  border-bottom: 1px solid var(--color-border-1);
}

.version-board-card__title {
  color: var(--color-text-1);
  font-size: 12px;
  font-weight: 650;
}

.version-board-card__run {
  margin-top: 3px;
  color: var(--color-text-3);
  font-size: 10px;
  line-height: 15px;
}

.version-board-list {
  padding: 5px;
}

.version-board-list__item {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  width: 100%;
  align-items: center;
  gap: 9px;
  border: 0;
  border-radius: 9px;
  padding: 8px;
  background: transparent;
  color: var(--color-text-2);
  text-align: left;
  transition: background-color 150ms ease;
}

.version-board-list__item:hover {
  background: var(--color-fill-2);
}

.version-board-list__number {
  min-width: 30px;
  color: rgb(var(--primary-6));
  font-size: 12px;
  font-weight: 700;
}

.version-board-list__content,
.version-board-list__content strong,
.version-board-list__content small {
  display: block;
  min-width: 0;
}

.version-board-list__content strong {
  overflow: hidden;
  color: var(--color-text-1);
  font-size: 11px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.version-board-list__content small {
  margin-top: 2px;
  color: var(--color-text-3);
  font-size: 10px;
}
</style>
