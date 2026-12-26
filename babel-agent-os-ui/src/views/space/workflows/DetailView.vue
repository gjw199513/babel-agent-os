<script setup lang="ts">
import { v4 } from 'uuid'
import { computed, markRaw, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import moment from 'moment/moment'
import { useRoute } from 'vue-router'
import { ConnectionMode, Panel, useVueFlow, VueFlow } from '@vue-flow/core'
import { Background } from '@vue-flow/background'
import { MiniMap } from '@vue-flow/minimap'
import dagre from 'dagre'
import { cloneDeep } from 'lodash'
import {
  useCancelPublishWorkflow,
  useGetDraftGraph,
  useGetWorkflow,
  usePublishWorkflow,
  useUpdateDraftGraph,
} from '@/hooks/use-workflow'
import { downloadWorkflowYaml } from '@/services/workflow'
import StartNode from './components/nodes/StartNode.vue'
import LlmNode from './components/nodes/LLMNode.vue'
import DatasetRetrievalNode from './components/nodes/DatasetRetrievalNode.vue'
import CodeNode from './components/nodes/CodeNode.vue'
import HttpRequestNode from './components/nodes/HttpRequestNode.vue'
import ToolNode from './components/nodes/ToolNode.vue'
import TemplateTransformNode from './components/nodes/TemplateTransformNode.vue'
import QuestionClassifierNode from './components/nodes/QuestionClassifierNode.vue'
import ParameterExtractorNode from './components/nodes/ParameterExtractorNode.vue'
import VariableAssignerNode from './components/nodes/VariableAssignerNode.vue'
import IterationNode from './components/nodes/IterationNode.vue'
import EndNode from './components/nodes/EndNode.vue'
import IfElseNode from './components/nodes/IfElseNode.vue'
import LoopNode from './components/nodes/LoopNode.vue'
import LoopContainerNode from './components/nodes/LoopContainerNode.vue'
import ContainerBodyNode from './components/nodes/ContainerBodyNode.vue'
import DocumentExtractorNode from './components/nodes/DocumentExtractorNode.vue'
import FieldExtractorNode from './components/nodes/FieldExtractorNode.vue'
import VariableAggregatorNode from './components/nodes/VariableAggregatorNode.vue'
import ImageComposerNode from './components/nodes/ImageComposerNode.vue'
import DebugModal from './components/DebugModal.vue'
import ModelComparisonModal from './components/ModelComparisonModal.vue'
import WorkflowRunTracePanel from './components/WorkflowRunTracePanel.vue'
import WorkflowNodePicker from './components/WorkflowNodePicker.vue'
import WorkflowInsertEdge from './components/WorkflowInsertEdge.vue'
import WorkbenchAssetVisual from '@/components/workbench/WorkbenchAssetVisual.vue'
import WorkflowHoverHint from '@/components/WorkflowHoverHint.vue'

// 导入所有节点信息组件
import StartNodeInfo from './components/infos/StartNodeInfo.vue'
import LlmNodeInfo from './components/infos/LLMNodeInfo.vue'
import DatasetRetrievalNodeInfo from './components/infos/DatasetRetrievalNodeInfo.vue'
import CodeNodeInfo from './components/infos/CodeNodeInfo.vue'
import HttpRequestNodeInfo from './components/infos/HttpRequestNodeInfo.vue'
import ToolNodeInfo from './components/infos/ToolNodeInfo.vue'
import TemplateTransformNodeInfo from './components/infos/TemplateTransformNodeInfo.vue'
import QuestionClassifierNodeInfo from './components/infos/QuestionClassifierNodeInfo.vue'
import ParameterExtractorNodeInfo from './components/infos/ParameterExtractorNodeInfo.vue'
import VariableAssignerNodeInfo from './components/infos/VariableAssignerNodeInfo.vue'
import IterationNodeInfo from './components/infos/IterationNodeInfo.vue'
import EndNodeInfo from './components/infos/EndNodeInfo.vue'
import IfElseNodeInfo from './components/infos/IfElseNodeInfo.vue'
import LoopNodeInfo from './components/infos/LoopNodeInfo.vue'
import LoopContainerNodeInfo from './components/infos/LoopContainerNodeInfo.vue'
import DocumentExtractorNodeInfo from './components/infos/DocumentExtractorNodeInfo.vue'
import FieldExtractorNodeInfo from './components/infos/FieldExtractorNodeInfo.vue'
import VariableAggregatorNodeInfo from './components/infos/VariableAggregatorNodeInfo.vue'
import ImageComposerNodeInfo from './components/infos/ImageComposerNodeInfo.vue'

import '@vue-flow/core/dist/style.css'
import '@vue-flow/core/dist/theme-default.css'
import '@vue-flow/minimap/dist/style.css'
import { Message } from '@arco-design/web-vue'
import { generateRandomString } from '@/utils/helper'
import { isValidRightOutputHandle } from '@/utils/workflow-node-handles'
import IconMerge from '@/components/icons/IconMerge.vue'
import { useWorkflowDebugResults } from './hooks/use-workflow-debug-results'
import { useAccountStore } from '@/stores/account'
import { localCache, LocalCacheNamespace } from '@/utils/local-cache'
import {
  recordWorkflowContainerDebug,
  summarizeWorkflowContainerNodes,
} from '@/utils/workflow-container-debug'

// 1.定义页面所需数据
const route = useRoute()
const currentWorkflowId = () => String(route.params?.workflow_id ?? '')
const accountStore = useAccountStore()
const instance = ref<any>(null)
const zoomLevel = ref<number>(1)
const restoredCanvasState = ref<WorkflowCanvasState | null>(null)
let viewportSaveTimer: ReturnType<typeof setTimeout> | null = null
const newlyAddedNodeTimers = new Map<string, ReturnType<typeof setTimeout>>()

interface WorkflowCanvasState {
  viewport?: {
    x: number
    y: number
    zoom: number
  }
  selectedNodeId?: string
  nodeInfoVisible?: boolean
}
const zoomOptions = [
  { label: '200%', value: 2 },
  { label: '100%', value: 1 },
  { label: '75%', value: 0.75 },
  { label: '50%', value: 0.5 },
  { label: '25%', value: 0.25 },
]
// 概览节点和 body 子画布是两个独立的前端节点；body 只负责包裹子节点。
// 它不是可调整大小的节点，尺寸由子节点的实际包围盒自动计算。
const CONTAINER_BODY_OFFSET = 174
const CONTAINER_BODY_GAP = 24
const CONTAINER_BODY_MIN_WIDTH = 560
const CONTAINER_BODY_MIN_HEIGHT = 240
// 自适应布局生成的容器尺寸属于展示数据。上限要覆盖多节点的横向/纵向排布，
// 并与后端循环体、迭代体数据模型保持一致，避免保存后运行校验丢弃容器。
const CONTAINER_BODY_MAX_WIDTH = 4800
const CONTAINER_BODY_MAX_HEIGHT = 3200
const CONTAINER_BODY_PADDING = { left: 32, right: 32, top: 72, bottom: 32 }
const CONTAINER_TYPES = new Set(['loop_container', 'iteration_container'])
const BODY_TYPES = new Set(['loop_body', 'iteration_body'])
const containerBodyId = (ownerId: string) => `container-body:${ownerId}`
const containerLinkId = (ownerId: string) => `container-link:${ownerId}`
const bodyEntryLinkId = (ownerId: string, nodeId: string) => `container-entry:${ownerId}:${nodeId}`
const bodyExitLinkId = (ownerId: string, nodeId: string) => `container-exit:${ownerId}:${nodeId}`
const isSyntheticContainerEdge = (edge: Record<string, any>) =>
  String(edge.id).startsWith('container-link:') ||
  String(edge.id).startsWith('container-entry:') ||
  String(edge.id).startsWith('container-exit:')
const NOTE_TYPES = {
  start: markRaw(StartNode),
  llm: markRaw(LlmNode),
  tool: markRaw(ToolNode),
  dataset_retrieval: markRaw(DatasetRetrievalNode),
  template_transform: markRaw(TemplateTransformNode),
  http_request: markRaw(HttpRequestNode),
  code: markRaw(CodeNode),
  question_classifier: markRaw(QuestionClassifierNode),
  parameter_extractor: markRaw(ParameterExtractorNode),
  variable_assigner: markRaw(VariableAssignerNode),
  iteration: markRaw(IterationNode),
  ifelse: markRaw(IfElseNode),
  end: markRaw(EndNode),
  loop: markRaw(LoopNode),
  loop_container: markRaw(LoopContainerNode),
  iteration_container: markRaw(LoopContainerNode),
  loop_body: markRaw(ContainerBodyNode),
  iteration_body: markRaw(ContainerBodyNode),
  variable_aggregator: markRaw(VariableAggregatorNode),
  document_extractor: markRaw(DocumentExtractorNode),
  field_extractor: markRaw(FieldExtractorNode),
  image_composer: markRaw(ImageComposerNode),
}
const EDGE_TYPES = {
  insertable: markRaw(WorkflowInsertEdge),
}
const NODE_DATA_MAP: Record<string, any> = {
  start: {
    title: '开始节点',
    description: '工作流的起点节点，支持定义工作流的起点输入等信息',
    inputs: [],
  },
  llm: {
    title: '大语言模型',
    description: '调用大语言模型，根据输入参数和提示词生成回复。',
    prompt: '',
    prompt_reference: { enabled: false, prompt_id: '', version_id: '' },
    output_parser: 'none',
    language_model_config: {
      runtime_config_id: '',
      parameters: {
        max_tokens: 1024,
        temperature: 0.7,
      },
    },
    inputs: [],
    outputs: [{ name: 'output', type: 'string', value: { type: 'generated', content: '' } }],
  },
  tool: {
    title: '扩展工具',
    description: '调用工具广场或自定义 API 工具，支持能力扩展和复用',
    tool_type: '',
    provider_id: '',
    tool_id: '',
    params: {},
    inputs: [],
    outputs: [{ name: 'text', type: 'string', value: { type: 'generated', content: '' } }],
    meta: {
      type: 'api_tool',
      provider: { id: '', name: '', label: '', icon: '', description: '' },
      tool: { id: '', name: '', label: '', description: '', notice: '', params: {} },
    },
  },
  dataset_retrieval: {
    title: '知识库检索',
    description: '根据输入的参数，在选定的知识库中检索相关片段并召回，返回切片列表',
    dataset_ids: [],
    retrieval_config: {
      retrieval_strategy: 'semantic',
      k: 4,
      score: 0,
    },
    inputs: [
      {
        name: 'query',
        type: 'string',
        value: { type: 'ref', content: { ref_node_id: '', ref_var_name: '' } },
      },
    ],
    outputs: [
      { name: 'combine_documents', type: 'string', value: { type: 'generated', content: '' } },
    ],
    meta: { datasets: [] },
  },
  template_transform: {
    title: '模板转换',
    description: '对多个字符串变量的格式进行处理',
    template: '',
    inputs: [],
    outputs: [{ name: 'output', type: 'string', value: { type: 'generated', content: '' } }],
  },
  http_request: {
    title: 'HTTP请求',
    description: '配置外部API服务，并发起请求。',
    url: '',
    method: 'get',
    inputs: [],
    outputs: [
      { name: 'status_code', type: 'int', value: { type: 'generated', content: 0 } },
      { name: 'text', type: 'string', value: { type: 'generated', content: '' } },
    ],
  },
  code: {
    title: 'Python代码执行',
    description: '编写代码，处理输入输出变量来生成返回值',
    code: '',
    inputs: [],
    outputs: [],
  },
  question_classifier: {
    title: '意图识别',
    description: '定义用户问题的分类条件，LLM能够根据分类描述执行不同的分支。',
    classes: [],
    inputs: [
      {
        name: 'query',
        type: 'string',
        value: { type: 'ref', content: { ref_node_id: '', ref_var_name: '' } },
      },
    ],
    outputs: [],
    language_model_config: {
      runtime_config_id: '',
      parameters: { temperature: 0, max_tokens: 512 },
    },
  },
  parameter_extractor: {
    title: '参数提取器',
    description: '从自然语言中提取结构化字段，供条件、循环和代码节点引用。',
    instruction: '',
    language_model_config: {
      runtime_config_id: '',
      parameters: { temperature: 0, max_tokens: 512 },
    },
    inputs: [
      {
        name: 'query',
        type: 'string',
        required: true,
        value: { type: 'ref', content: { ref_node_id: '', ref_var_name: '' } },
      },
    ],
    parameters: [],
    outputs: [],
  },
  variable_assigner: {
    title: '变量赋值',
    description: '将字面值或上游变量写入新的工作流变量。',
    assignments: [],
    outputs: [],
  },
  iteration: {
    title: '迭代节点',
    description: '调用一个已发布的外部工作流，对列表中的每一项执行并聚合结果',
    workflow_ids: [],
    inputs: [
      {
        name: 'inputs',
        type: 'list[string]',
        value: { type: 'ref', content: { ref_node_id: '', ref_var_name: '' } },
      },
    ],
    outputs: [{ name: 'outputs', type: 'list[string]', value: { type: 'generated', content: '' } }],
    meta: { workflows: [] },
  },
  ifelse: {
    title: '条件分支',
    description: '根据条件判断执行不同的分支路径',
    classes: [],
    inputs: [
      {
        name: 'condition_var',
        type: 'string',
        value: { type: 'ref', content: { ref_node_id: '', ref_var_name: '' } },
      },
    ],
    outputs: [],
    else_source_handle_id: null,
  },
  end: {
    title: '结束节点',
    description: '工作流的结束节点，支持定义工作流最终输出的变量等信息',
    outputs: [],
  },
  loop: {
    title: '循环节点',
    description: '调用一个已发布的外部工作流，按条件重复执行并聚合输出',
    node_type: 'loop',
    inputs: [
      {
        name: 'iterator',
        type: 'list[string]',
        value: { type: 'ref', content: { ref_node_id: '', ref_var_name: '' } },
        required: true,
      },
    ],
    outputs: [
      {
        name: 'outputs',
        type: 'list[string]',
        value: { type: 'generated', content: null },
      },
    ],
    meta: {},
    termination_conditions: [],
    max_loops: 100,
  },
  loop_container: {
    title: '循环体',
    description: '在当前工作流内重复执行一个可视化子图，并可从结果中选择最佳项',
    repeat_count: 5,
    selection_mode: 'all',
    score_path: 'score',
    canvas_width: 920,
    canvas_height: 360,
    inputs: [
      { name: 'seed', type: 'string', required: true, value: { type: 'literal', content: '' } },
    ],
    outputs: [
      { name: 'outputs', type: 'list[object]', value: { type: 'generated', content: null } },
      { name: 'selected', type: 'object', value: { type: 'generated', content: null } },
    ],
    body_steps: [],
  },
  iteration_container: {
    title: '迭代体',
    description: '在当前工作流内按列表逐项执行一个可视化子图；当前版本按顺序执行以保持确定性',
    parallelism: 1,
    flatten_output: false,
    canvas_width: 920,
    canvas_height: 360,
    inputs: [
      {
        name: 'items',
        type: 'list[object]',
        required: true,
        value: { type: 'literal', content: [] },
      },
    ],
    outputs: [
      { name: 'outputs', type: 'list[object]', value: { type: 'generated', content: null } },
    ],
  },
  variable_aggregator: {
    title: '变量聚合器',
    description: '将多路分支的变量聚合为一个变量，以实现下游节点统一配置',
    enable_grouping: false,
    groups: [],
    inputs: [],
    outputs: [{ name: 'output', type: 'string', value: { type: 'generated', content: '' } }],
  },
  document_extractor: {
    title: '文档提取器',
    description: '从上传的文件中提取文本内容，支持PDF、Word、Excel等多种格式',
    is_array_file: false,
    variable_selector: [],
    output_var_name: 'contents',
    outputs: [
      { name: 'contents', type: 'list[string]', value: { type: 'generated', content: '' } },
    ],
    inputs: [{ name: 'files', type: 'string', value: { type: 'literal', content: '' } }],
  },
  field_extractor: {
    title: '字段提取器',
    description: '从不同格式的数据中提取字段',
    input_format: 'json',
    extraction_path: '',
    default_value: '',
    array_handling: 'all',
    join_delimiter: ',',
    inputs: [
      {
        name: 'input',
        type: 'string',
        value: { type: 'ref', content: { ref_node_id: '', ref_var_name: '' } },
      },
    ],
    outputs: [{ name: 'output', type: 'string', value: { type: 'generated', content: '' } }],
  },
  image_composer: {
    title: '图片排版画板',
    description: '使用画板拼接图片、文字和色块，输出可被下游节点消费的画板工程数据。',
    project: {
      title: '图片排版_1',
      width: 720,
      height: 1280,
      background: '#050505',
      canvas: null,
    },
    inputs: [],
    outputs: [{ name: 'data', type: 'file', value: { type: 'generated', content: '' } }],
  },
}
const NODE_TYPE_SEARCH_LABELS: Record<string, string> = {
  start: '开始节点 start',
  end: '结束节点 end',
  llm: '大模型节点 大语言模型 LLM llm',
  tool: '工具节点 扩展工具 tool',
  dataset_retrieval: '知识库检索节点 数据集检索 dataset retrieval',
  template_transform: '模板转换节点 template transform',
  http_request: 'HTTP请求节点 接口请求 http request',
  code: '代码节点 Python代码执行 code',
  question_classifier: '意图识别节点 问题分类 question classifier',
  parameter_extractor: '参数提取节点 parameter extractor',
  variable_assigner: '变量赋值节点 variable assigner',
  variable_aggregator: '变量聚合器节点 variable aggregator',
  iteration: '迭代节点 iteration',
  end_loop: '循环结束节点 loop end',
  loop: '循环节点 loop',
  loop_container: '循环体节点 循环容器 loop container',
  iteration_container: '迭代体节点 迭代容器 iteration container',
  loop_body: '循环体 loop body',
  iteration_body: '迭代体 iteration body',
  document_extractor: '文档提取器节点 document extractor',
  field_extractor: '字段提取器节点 field extractor',
  image_composer: '图片排版画板节点 image composer',
}
const selectedNode = ref<any>(null) // 选择的节点
const runTracePanelRef = ref<InstanceType<typeof WorkflowRunTracePanel> | null>(null)
const isInitializing = ref(true) // 数据是否初始化
const isDebug = ref(false) // 是否处于调试状态
const isModelComparison = ref(false)
const nodeInfoVisible = ref(false) // 节点信息是否显示
const nodeInfoPanelRef = ref<HTMLElement | null>(null)
type NodeInfoComponentExpose = {
  autoSave?: () => void | Promise<void>
}
const nodeInfoComponentRef = ref<NodeInfoComponentExpose | null>(null)
let nodeInfoCloseInFlight: Promise<void> | null = null
const canvasSearchOpen = ref(false)
const canvasSearchQuery = ref('')
const canvasSearchInputRef = ref<any>(null)
const canvasSearchIndex = ref<Record<string, string>>({})
const canvasSearchActiveIndex = ref(0)
let canvasSearchFocusRequest = 0
const {
  onPaneReady, // 面板加载完毕事件
  onViewportChange, // 视口变化回调函数
  onConnect, // 边连接回调函数
  onConnectStart,
  onConnectEnd,
  onPaneClick, // 工作流面板点击事件
  onNodeClick, // 节点点击事件
  onEdgeClick, // 边点击事件
  onNodeDragStop, // 节点拖动停止回调函数
  findNode, // 根据id查找节点
  nodes: allNodes, // 所有节点
} = useVueFlow()
const selectedLoopContainerId = ref('')
const pendingConnection = ref<{
  nodeId: string
  handleId: string | null
  handleType?: string
} | null>(null)
const connectionWasCompleted = ref(false)
const suppressNextPaneClick = ref(false)
let suppressNextPaneClickTimer: ReturnType<typeof setTimeout> | null = null
const contextualPicker = ref<{
  mode: 'connection' | 'edge'
  source: string
  sourceHandle?: string | null
  target?: string
  targetHandle?: string | null
  parentId?: string
  containerId?: string
  position: { x: number; y: number }
  clientX: number
  clientY: number
} | null>(null)
const { loading: getWorkflowLoading, workflow, loadWorkflow } = useGetWorkflow()
const {
  loading: updateDraftGraphLoading,
  handleUpdateDraftGraph,
  convertGraphToReq,
} = useUpdateDraftGraph()
const { nodes, edges, loadDraftGraph } = useGetDraftGraph()
const { loading: publishWorkflowLoading, handlePublishWorkflow } = usePublishWorkflow()
const { handleCancelPublish } = useCancelPublishWorkflow()
const { clearNodeDebugResults, loadPinnedNodeDebugRecords, pinnedNodeDebugCount } =
  useWorkflowDebugResults()

type PendingDraftGraphSave = {
  request: ReturnType<typeof convertGraphToReq>
  notify: boolean
  reason: string
  sequence: number
}

let pendingDraftGraphSave: PendingDraftGraphSave | null = null
let draftGraphSaveInFlight: Promise<void> | null = null
let draftGraphSaveSequence = 0

// 节点尺寸测量、容器自动包围和调试弹窗挂载都会触发 Vue Flow 的更新事件。
// 将自动保存压成一个串行的“最后快照”，避免旧的中间快照在请求返回较晚时覆盖
// 已包含 parentNode 的正确快照。
const flushDraftGraphSave = async (): Promise<void> => {
  // 不管调用发生在上一笔保存前、后，或保存期间，都要等到队列真正清空。
  // 这对自适应布局很关键：先到的中间快照不能比“容器重算后的最终快照”更晚落库。
  while (draftGraphSaveInFlight || pendingDraftGraphSave) {
    if (draftGraphSaveInFlight) {
      await draftGraphSaveInFlight
      continue
    }

    const nextSave = pendingDraftGraphSave
    if (!nextSave) return
    pendingDraftGraphSave = null
    const savePromise = (async () => {
      recordWorkflowContainerDebug(
        'draft-save-flush-start',
        {
          saveSequence: nextSave.sequence,
          reason: nextSave.reason,
          snapshot: summarizeWorkflowContainerNodes(nextSave.request.nodes, {
            expectSyntheticBodies: false,
          }),
        },
        currentWorkflowId(),
      )
      try {
        await handleUpdateDraftGraph(
          currentWorkflowId(),
          nextSave.request,
          nextSave.notify,
        )
      } catch (error) {
        console.error('自动保存工作流草稿失败', error)
      }
    })()
    draftGraphSaveInFlight = savePromise
    try {
      await savePromise
    } finally {
      if (draftGraphSaveInFlight === savePromise) draftGraphSaveInFlight = null
    }
  }
}

const queueDraftGraphSave = (notify = false, reason = 'unspecified') => {
  if (isInitializing.value) return Promise.resolve()
  const canvasNodes = cloneDeep(nodes.value)
  const canvasEdges = cloneDeep(edges.value)
  const sequence = ++draftGraphSaveSequence
  pendingDraftGraphSave = {
    request: convertGraphToReq(canvasNodes, canvasEdges),
    notify,
    reason,
    sequence,
  }
  recordWorkflowContainerDebug(
    'draft-save-queued',
    {
      saveSequence: sequence,
      reason,
      canvasSnapshot: summarizeWorkflowContainerNodes(canvasNodes),
      requestSnapshot: summarizeWorkflowContainerNodes(pendingDraftGraphSave.request.nodes, {
        expectSyntheticBodies: false,
      }),
    },
    currentWorkflowId(),
  )
  return flushDraftGraphSave()
}

// 容器关联线和首尾边界线是画布投影，不写回 DSL。它们让循环体与内部流程
// 在视觉上保持连续，但内部真实流程仍只由子节点之间的边表达。
const syncContainerBoundaryEdges = () => {
  const persistedEdges = edges.value.filter((edge: any) => !isSyntheticContainerEdge(edge))
  const boundaryEdges = nodes.value
    .filter((node: any) => BODY_TYPES.has(String(node.type)))
    .flatMap((body: any) => {
      const children = nodes.value.filter((node: any) => node.parentNode === body.id)
      const childIds = new Set(children.map((node: any) => node.id))
      const localEdges = persistedEdges.filter(
        (edge: any) => childIds.has(edge.source) && childIds.has(edge.target),
      )
      const sourceIds = new Set(localEdges.map((edge: any) => edge.source))
      const targetIds = new Set(localEdges.map((edge: any) => edge.target))
      return [
        {
          id: containerLinkId(body.data.owner_id),
          source: body.data.owner_id,
          target: body.id,
          sourceHandle: 'container-body',
          targetHandle: 'container-body',
          selectable: false,
          focusable: false,
          interactionWidth: 0,
          style: { strokeWidth: 2, stroke: '#0891b2' },
        },
        ...children
          .filter((node: any) => !targetIds.has(node.id))
          .map((node: any) => ({
            id: bodyEntryLinkId(body.data.owner_id, node.id),
            source: body.id,
            target: node.id,
            sourceHandle: 'body-entry',
            selectable: false,
            focusable: false,
            interactionWidth: 0,
            style: { strokeWidth: 2, stroke: '#06b6d4' },
          })),
        ...children
          .filter((node: any) => !sourceIds.has(node.id))
          .map((node: any) => ({
            id: bodyExitLinkId(body.data.owner_id, node.id),
            source: node.id,
            target: body.id,
            targetHandle: 'body-exit',
            selectable: false,
            focusable: false,
            interactionWidth: 0,
            style: { strokeWidth: 2, stroke: '#06b6d4' },
          })),
      ]
    })
  const nextEdges = [...persistedEdges, ...boundaryEdges]
  const unchanged =
    nextEdges.length === edges.value.length &&
    nextEdges.every((edge: any, index: number) => edge.id === edges.value[index]?.id)
  if (!unchanged) edges.value = nextEdges
}
const modelComparisonNodes = computed(() =>
  nodes.value.filter((node: any) => {
    const data = node.data || node
    return node.type === 'llm' || node.node_type === 'llm' || data.node_type === 'llm'
  }),
)

const canvasCacheScope = computed(() => {
  return localCache.createScope({
    accountId: accountStore.account.id || 'anonymous',
    workflowId: String(route.params?.workflow_id ?? 'unknown'),
  })
})

const canvasCacheKey = computed(() => {
  return localCache.createKey({
    accountId: accountStore.account.id || 'anonymous',
    workflowId: String(route.params?.workflow_id ?? 'unknown'),
    resourceType: 'workflow-canvas-state',
  })
})

const loadCanvasState = async () => {
  restoredCanvasState.value = await localCache.get<WorkflowCanvasState>(
    LocalCacheNamespace.workflowCanvas,
    canvasCacheKey.value,
  )
}

const saveCanvasState = async (patch: Partial<WorkflowCanvasState> = {}) => {
  const current = restoredCanvasState.value || {}
  const nextState: WorkflowCanvasState = {
    ...current,
    ...patch,
    selectedNodeId: patch.selectedNodeId ?? selectedNode.value?.id ?? current.selectedNodeId,
    nodeInfoVisible: patch.nodeInfoVisible ?? nodeInfoVisible.value,
  }
  restoredCanvasState.value = nextState
  await localCache.set<WorkflowCanvasState>(
    LocalCacheNamespace.workflowCanvas,
    canvasCacheKey.value,
    nextState,
    {
      scope: canvasCacheScope.value,
      schemaVersion: 1,
    },
  )
}

const submitNodeInfoForm = async () => {
  const form = nodeInfoPanelRef.value?.querySelector<HTMLFormElement>('form')
  if (!form) return

  if (typeof form.requestSubmit === 'function') {
    form.requestSubmit()
  } else {
    form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
  }

  // Arco Form 会在校验 Promise 完成后触发 submit 事件；等待两个渲染周期，
  // 确保 onUpdateNode 已经把最新表单数据写回画布，再卸载配置面板。
  await nextTick()
  await Promise.resolve()
  await nextTick()
}

const autoSaveNodeInfo = async () => {
  const component = nodeInfoComponentRef.value
  if (component?.autoSave) {
    await component.autoSave()
    await nextTick()
    return
  }

  // 兼容尚未接入自动保存入口的节点组件，避免关闭时丢失配置。
  await submitNodeInfoForm()
}

const closeNodeInfoPanel = async () => {
  if (!nodeInfoVisible.value) return
  if (nodeInfoCloseInFlight) return nodeInfoCloseInFlight

  const closePromise = (async () => {
    try {
      await autoSaveNodeInfo()
      await flushDraftGraphSave()
    } finally {
      nodeInfoVisible.value = false
      nodeInfoCloseInFlight = null
    }
  })()
  nodeInfoCloseInFlight = closePromise
  return closePromise
}

const handleNodeInfoVisibilityChange = (visible: boolean) => {
  if (visible) {
    nodeInfoVisible.value = true
    return
  }
  void closeNodeInfoPanel()
}

const restoreCanvasSelection = () => {
  const state = restoredCanvasState.value
  if (!state?.selectedNodeId || !state.nodeInfoVisible) return
  const node = nodes.value.find((item: any) => item.id === state.selectedNodeId)
  if (!node) return
  selectedNode.value = node
  nodeInfoVisible.value = true
}

const restoreViewport = () => {
  const viewport = restoredCanvasState.value?.viewport
  if (!viewport || !instance.value?.setViewport) return false
  instance.value.setViewport(viewport)
  zoomLevel.value = viewport.zoom
  return true
}

const getEstimatedNodeSize = (nodeType: string) => {
  if (CONTAINER_TYPES.has(nodeType)) return { width: 460, height: 120 }
  if (nodeType === 'llm') return { width: 360, height: 260 }
  if (nodeType === 'image_composer') return { width: 420, height: 260 }
  return { width: 280, height: 160 }
}

const getMeasuredNodeSize = (node: any, axis: 'width' | 'height') => {
  const measured = Number(node.dimensions?.[axis])
  if (Number.isFinite(measured) && measured > 0) return measured

  const styled = Number.parseFloat(String(node.style?.[axis] || ''))
  if (Number.isFinite(styled) && styled > 0) return styled

  const element = Array.from(document.querySelectorAll<HTMLElement>('.vue-flow__node')).find(
    (item) => item.dataset.id === node.id,
  )
  const zoom = Math.max(Number(zoomLevel.value) || 1, 0.25)
  const rendered = element?.getBoundingClientRect()[axis]
  if (rendered && rendered > 0) return rendered / zoom

  return getEstimatedNodeSize(String(node.type))[axis]
}

const fitContainerBody = (bodyId: string) => {
  const body = nodes.value.find((node: any) => node.id === bodyId)
  if (!body) return false

  const children = nodes.value.filter((node: any) => node.parentNode === bodyId)
  const bounds = children.map((node: any) => ({
    left: Number(node.position?.x || 0),
    top: Number(node.position?.y || 0),
    right: Number(node.position?.x || 0) + getMeasuredNodeSize(node, 'width'),
    bottom: Number(node.position?.y || 0) + getMeasuredNodeSize(node, 'height'),
  }))
  const minLeft = bounds.length
    ? Math.min(...bounds.map((item) => item.left))
    : CONTAINER_BODY_PADDING.left
  const minTop = bounds.length
    ? Math.min(...bounds.map((item) => item.top))
    : CONTAINER_BODY_PADDING.top
  const maxRight = bounds.length
    ? Math.max(...bounds.map((item) => item.right))
    : CONTAINER_BODY_PADDING.left
  const maxBottom = bounds.length
    ? Math.max(...bounds.map((item) => item.bottom))
    : CONTAINER_BODY_PADDING.top
  const nextWidth = Math.min(
    CONTAINER_BODY_MAX_WIDTH,
    Math.max(
      CONTAINER_BODY_MIN_WIDTH,
      maxRight - minLeft + CONTAINER_BODY_PADDING.left + CONTAINER_BODY_PADDING.right,
    ),
  )
  const nextHeight = Math.min(
    CONTAINER_BODY_MAX_HEIGHT,
    Math.max(
      CONTAINER_BODY_MIN_HEIGHT,
      maxBottom - minTop + CONTAINER_BODY_PADDING.top + CONTAINER_BODY_PADDING.bottom,
    ),
  )
  const nextPosition = {
    x: body.position.x + minLeft - CONTAINER_BODY_PADDING.left,
    y: body.position.y + minTop - CONTAINER_BODY_PADDING.top,
  }
  const nextChildOffset = {
    x: minLeft - CONTAINER_BODY_PADDING.left,
    y: minTop - CONTAINER_BODY_PADDING.top,
  }
  const currentWidth = Number.parseFloat(String(body.style?.width || ''))
  const currentHeight = Number.parseFloat(String(body.style?.height || ''))
  const changed =
    Math.abs(body.position.x - nextPosition.x) > 0.5 ||
    Math.abs(body.position.y - nextPosition.y) > 0.5 ||
    Math.abs(currentWidth - nextWidth) > 0.5 ||
    Math.abs(currentHeight - nextHeight) > 0.5
  recordWorkflowContainerDebug(
    'container-fit-calculated',
    {
      bodyId,
      childCount: children.length,
      currentPosition: body.position,
      currentWidth,
      currentHeight,
      nextPosition,
      nextWidth,
      nextHeight,
      childOffset: nextChildOffset,
      changed,
      snapshot: summarizeWorkflowContainerNodes(nodes.value),
    },
    currentWorkflowId(),
  )
  if (!changed) return false

  const owner = nodes.value.find((node: any) => node.id === body.data?.owner_id)
  if (owner) {
    owner.data = {
      ...owner.data,
      canvas_width: Math.round(nextWidth),
      canvas_height: Math.round(nextHeight),
      body_position: nextPosition,
    }
  }

  nodes.value = nodes.value.map((node: any) => {
    if (node.id === bodyId) {
      return {
        ...node,
        position: nextPosition,
        style: {
          ...node.style,
          width: `${Math.round(nextWidth)}px`,
          height: `${Math.round(nextHeight)}px`,
        },
        data: {
          ...node.data,
          canvas_width: Math.round(nextWidth),
          canvas_height: Math.round(nextHeight),
        },
      }
    }
    if (node.parentNode === bodyId) {
      return {
        ...node,
        position: {
          x: node.position.x - nextChildOffset.x,
          y: node.position.y - nextChildOffset.y,
        },
      }
    }
    return node
  })
  return true
}

const fitAllContainerBodies = () => {
  return nodes.value
    .filter((node: any) => BODY_TYPES.has(String(node.type)))
    .reduce((changed, body: any) => fitContainerBody(body.id) || changed, false)
}

const fitContainerBodyAfterRender = async (bodyId?: string) => {
  await nextTick()
  await new Promise<void>((resolve) => requestAnimationFrame(() => resolve()))
  const changed = bodyId ? fitContainerBody(bodyId) : fitAllContainerBodies()
  if (changed) syncContainerBoundaryEdges()
  return changed
}

const getVisibleCanvasBounds = () => {
  const pane = document.querySelector<HTMLElement>('.vue-flow__pane')
  const canvas = pane?.closest<HTMLElement>('.vue-flow')
  if (!pane) return null

  const bounds = pane.getBoundingClientRect()
  const nodeInfoPanel = canvas?.querySelector<HTMLElement>('.workflow-node-info-panel')
  const nodeInfoPanelBounds = nodeInfoPanel?.getBoundingClientRect()
  const right =
    nodeInfoPanelBounds && nodeInfoPanelBounds.left > bounds.left
      ? Math.min(bounds.right, nodeInfoPanelBounds.left)
      : bounds.right

  return { left: bounds.left, top: bounds.top, right, bottom: bounds.bottom }
}

const getVisibleCanvasCenter = () => {
  const bounds = getVisibleCanvasBounds()
  if (!bounds || !instance.value?.screenToFlowCoordinate) return null

  return instance.value.screenToFlowCoordinate({
    x: (bounds.left + bounds.right) / 2,
    y: (bounds.top + bounds.bottom) / 2,
  })
}

const getViewportCenteredNodePosition = (nodeType: string, parentId?: string) => {
  const center = getVisibleCanvasCenter()
  if (!center) return null

  const size = getEstimatedNodeSize(nodeType)
  if (!parentId) {
    return { x: center.x - size.width / 2, y: center.y - size.height / 2 }
  }

  const parent = nodes.value.find((node) => node.id === parentId)
  if (!parent) return null
  return {
    x: Math.max(24, center.x - parent.position.x - 24 - size.width / 2),
    y: Math.max(88, center.y - parent.position.y - 24 - size.height / 2),
  }
}

const centerNodeInVisibleViewport = async (nodeId: string) => {
  await nextTick()
  await new Promise<void>((resolve) => requestAnimationFrame(() => resolve()))

  const node = nodes.value.find((item) => item.id === nodeId)
  const center = getVisibleCanvasCenter()
  if (!node || !center) return

  const nodeElement = Array.from(document.querySelectorAll<HTMLElement>('.vue-flow__node')).find(
    (element) => element.dataset.id === nodeId,
  )
  const zoom = Math.max(Number(zoomLevel.value) || 1, 0.25)
  const estimatedSize = getEstimatedNodeSize(String(node.type))
  const nodeBounds = nodeElement?.getBoundingClientRect()
  const width = nodeBounds ? nodeBounds.width / zoom : estimatedSize.width
  const height = nodeBounds ? nodeBounds.height / zoom : estimatedSize.height
  const parent = node.parentNode
    ? nodes.value.find((item) => item.id === node.parentNode)
    : undefined
  const nextPosition = parent
    ? {
        x: Math.max(24, center.x - parent.position.x - 24 - width / 2),
        y: Math.max(88, center.y - parent.position.y - 24 - height / 2),
      }
    : { x: center.x - width / 2, y: center.y - height / 2 }
  const delta = {
    x: nextPosition.x - node.position.x,
    y: nextPosition.y - node.position.y,
  }
  if (Math.abs(delta.x) < 1 && Math.abs(delta.y) < 1) return

  const bodyId = CONTAINER_TYPES.has(String(node.type)) ? containerBodyId(node.id) : null
  nodes.value = nodes.value.map((item) => {
    if (item.id === node.id) {
      const currentBodyPosition = item.data?.body_position || item.position
      return {
        ...item,
        position: nextPosition,
        data: bodyId
          ? {
              ...item.data,
              body_position: {
                x: currentBodyPosition.x + delta.x,
                y: currentBodyPosition.y + delta.y,
              },
            }
          : item.data,
      }
    }
    if (bodyId && item.id === bodyId) {
      return {
        ...item,
        position: { x: item.position.x + delta.x, y: item.position.y + delta.y },
      }
    }
    return item
  })
  selectedNode.value = nodes.value.find((item) => item.id === nodeId) || selectedNode.value
}

const markNewlyAddedNode = (nodeId: string, centerInViewport = false) => {
  const node = nodes.value.find((item) => item.id === nodeId)
  if (!node) return

  const currentClass = String(node.class || '')
    .split(' ')
    .filter(Boolean)
  const markedClass = [...new Set([...currentClass, 'workflow-node-newly-added'])].join(' ')
  nodes.value = nodes.value.map((item) =>
    item.id === nodeId
      ? { ...item, class: markedClass, selected: true }
      : { ...item, selected: false },
  )
  selectedNode.value = nodes.value.find((item) => item.id === nodeId) || node

  const previousTimer = newlyAddedNodeTimers.get(nodeId)
  if (previousTimer) clearTimeout(previousTimer)
  newlyAddedNodeTimers.set(
    nodeId,
    setTimeout(() => {
      nodes.value = nodes.value.map((item) => {
        if (item.id !== nodeId) return item
        const nextClass = String(item.class || '')
          .split(' ')
          .filter((className) => className && className !== 'workflow-node-newly-added')
          .join(' ')
        return { ...item, class: nextClass || undefined }
      })
      newlyAddedNodeTimers.delete(nodeId)
    }, 4800),
  )

  void saveCanvasState({ selectedNodeId: nodeId, nodeInfoVisible: nodeInfoVisible.value })
  if (centerInViewport) void centerNodeInVisibleViewport(nodeId)
}

interface WorkflowSearchMatch {
  nodeId: string
  nodeType: string
  title: string
  snippet: string
}

const getNodeTypeSearchLabel = (node: any) => {
  const nodeType = String(node.type || node.data?.node_type || 'node')
  return NODE_TYPE_SEARCH_LABELS[nodeType] || `${nodeType} 节点`
}

const rebuildCanvasSearchIndex = async () => {
  await nextTick()
  const nextIndex: Record<string, string> = {}
  nodes.value.forEach((node: any) => {
    const nodeElement = Array.from(document.querySelectorAll<HTMLElement>('.vue-flow__node')).find(
      (element) => element.dataset.id === String(node.id),
    )
    const visibleText = nodeElement?.innerText || nodeElement?.textContent || ''
    const fallbackText = [node.data?.title, node.data?.description].filter(Boolean).join(' ')
    nextIndex[String(node.id)] = [getNodeTypeSearchLabel(node), visibleText, fallbackText]
      .filter(Boolean)
      .join('\n')
  })
  canvasSearchIndex.value = nextIndex
}

const getSearchSnippet = (text: string, query: string) => {
  const compactText = text.replace(/\s+/g, ' ').trim()
  if (!compactText) return '节点内容'
  const matchIndex = compactText.toLocaleLowerCase().indexOf(query)
  if (matchIndex < 0) return compactText.slice(0, 72)
  const start = Math.max(0, matchIndex - 18)
  const end = Math.min(compactText.length, matchIndex + query.length + 42)
  return `${start > 0 ? '…' : ''}${compactText.slice(start, end)}${end < compactText.length ? '…' : ''}`
}

const canvasSearchMatches = computed<WorkflowSearchMatch[]>(() => {
  const query = canvasSearchQuery.value.trim().toLocaleLowerCase()
  if (!query) return []

  return nodes.value.flatMap((node: any) => {
    const nodeId = String(node.id)
    const searchText = canvasSearchIndex.value[nodeId] || getNodeTypeSearchLabel(node)
    if (!searchText.toLocaleLowerCase().includes(query)) return []
    const title = String(node.data?.title || getNodeTypeSearchLabel(node).split(' ')[0])
    return [
      {
        nodeId,
        nodeType: getNodeTypeSearchLabel(node),
        title,
        snippet: getSearchSnippet(searchText, query),
      },
    ]
  })
})

const clearCanvasSearchHighlight = () => {
  document.querySelectorAll('.workflow-search-match').forEach((element) => {
    element.classList.remove('workflow-search-match')
  })
}

const focusCanvasSearchMatch = async (match: WorkflowSearchMatch) => {
  const focusRequest = ++canvasSearchFocusRequest
  const node =
    findNode(match.nodeId) || nodes.value.find((item: any) => String(item.id) === match.nodeId)
  if (!node) return

  const position = node.computedPosition || node.position || { x: 0, y: 0 }
  const width = Number(node.dimensions?.width || node.width || 240)
  const height = Number(node.dimensions?.height || node.height || 120)
  const viewportZoom = Math.max(Number(zoomLevel.value) || 1, 0.85)
  if (typeof instance.value?.setCenter === 'function') {
    await instance.value.setCenter(
      Number(position.x || 0) + width / 2,
      Number(position.y || 0) + height / 2,
      { zoom: viewportZoom, duration: 360 },
    )
  }
  if (focusRequest !== canvasSearchFocusRequest) return

  const bodyOwnerId = node.data?.owner_id
  const body = node.parentNode
    ? nodes.value.find(
        (item: any) => item.id === node.parentNode && BODY_TYPES.has(String(item.type)),
      )
    : undefined
  const selected = bodyOwnerId
    ? nodes.value.find((item: any) => item.id === bodyOwnerId) || node
    : node
  if (selectedNode.value && String(selectedNode.value.id) !== String(selected.id)) {
    await closeNodeInfoPanel()
  }
  selectedNode.value = selected
  selectedLoopContainerId.value =
    bodyOwnerId ||
    body?.data?.owner_id ||
    (CONTAINER_TYPES.has(String(selected.type)) ? selected.id : '')
  void saveCanvasState({ selectedNodeId: selected.id, nodeInfoVisible: nodeInfoVisible.value })

  await nextTick()
  clearCanvasSearchHighlight()
  const nodeElement = Array.from(document.querySelectorAll<HTMLElement>('.vue-flow__node')).find(
    (element) => element.dataset.id === match.nodeId,
  )
  nodeElement?.classList.add('workflow-search-match')
}

const selectCanvasSearchResult = (index: number) => {
  if (!canvasSearchMatches.value.length) return
  canvasSearchActiveIndex.value =
    (index + canvasSearchMatches.value.length) % canvasSearchMatches.value.length
  void focusCanvasSearchMatch(canvasSearchMatches.value[canvasSearchActiveIndex.value])
}

const moveCanvasSearchResult = (direction: 1 | -1) => {
  selectCanvasSearchResult(canvasSearchActiveIndex.value + direction)
}

const openCanvasSearch = () => {
  canvasSearchOpen.value = true
  void rebuildCanvasSearchIndex()
  void nextTick().then(() => canvasSearchInputRef.value?.focus?.())
}

const closeCanvasSearch = () => {
  canvasSearchFocusRequest += 1
  canvasSearchOpen.value = false
  canvasSearchQuery.value = ''
  canvasSearchActiveIndex.value = 0
  clearCanvasSearchHighlight()
}

watch(canvasSearchQuery, async () => {
  canvasSearchActiveIndex.value = 0
  await nextTick()
  if (canvasSearchMatches.value.length) {
    void focusCanvasSearchMatch(canvasSearchMatches.value[0])
  } else {
    clearCanvasSearchHighlight()
  }
})

watch(
  nodes,
  () => {
    if (canvasSearchOpen.value) void rebuildCanvasSearchIndex()
  },
  { deep: true, flush: 'post' },
)

const refreshWorkflow = async () => {
  await loadWorkflow(String(route.params?.workflow_id ?? ''))
}

const openDebug = async () => {
  await closeNodeInfoPanel()
  // 调试会读取持久化草稿图，先写完最新画布快照，避免执行与自动保存交叉。
  await flushDraftGraphSave()
  selectedNode.value = null
  isDebug.value = true
}

const openModelComparison = async () => {
  await closeNodeInfoPanel()
  selectedNode.value = null
  isModelComparison.value = true
  isDebug.value = false
}

const onDebugSuccess = async () => {
  await flushDraftGraphSave()
  workflow.value = {
    ...workflow.value,
    is_debug_passed: true,
  }
  await refreshWorkflow()
  await runTracePanelRef.value?.refresh()
}

const onModelComparisonDefaultChatServicelied = async () => {
  const workflowId = String(route.params?.workflow_id ?? '')
  await loadDraftGraph(workflowId)
  await refreshWorkflow()
}

watch(nodeInfoVisible, (visible) => {
  void saveCanvasState({
    selectedNodeId: visible ? selectedNode.value?.id : '',
    nodeInfoVisible: visible,
  })
})

// 添加状态变更类型标识，用于区分不同的操作来源
const OperationType = {
  NORMAL: 'normal', // 普通的用户操作
  DELETE: 'delete', // 删除操作
  UNDO_REDO: 'undo_redo', // 撤销/重做操作
}
const currentOperation = ref(OperationType.NORMAL)

// 2.定义自适应布局处理器
const autoLayout = async () => {
  // 2.1 创建dagre图结构
  const dagreGraph = new dagre.graphlib.Graph()

  // 2.2 设置布局参数
  dagreGraph.setDefaultEdgeLabel(() => ({}))
  dagreGraph.setGraph({
    rankdir: 'LR', // 主流程从左到右，容器与循环体在同一垂直轴线上
    align: 'UL', // 左上对齐
    nodesep: 96, // 同一层的垂直间距，避免节点贴在一起看不出连线
    ranksep: 112, // 主流程层次间距，给连线和标签留下呼吸空间
    edgesep: 24, // 分支边之间保留可辨识的间隙
  })

  // 2.3 深度拷贝nodes和edges对应的数据，避免影响元数据
  const cloneNodes = cloneDeep(
    nodes.value.filter(
      (node: any) =>
        !node.parentNode && !['loop_body', 'iteration_body'].includes(String(node.type)),
    ),
  )
  const cloneEdges = cloneDeep(
    edges.value.filter((edge: any) => {
      const source = nodes.value.find((node: any) => node.id === edge.source)
      const target = nodes.value.find((node: any) => node.id === edge.target)
      return (
        !source?.parentNode &&
        !target?.parentNode &&
        !['loop_body', 'iteration_body'].includes(String(source?.type)) &&
        !['loop_body', 'iteration_body'].includes(String(target?.type))
      )
    }),
  )

  const bodyByOwnerId = new Map(
    nodes.value
      .filter((node: any) => BODY_TYPES.has(String(node.type)) && node.data?.owner_id)
      .map((node: any) => [String(node.data.owner_id), node]),
  )
  const getNodeSize = (node: any, key: 'width' | 'height', fallback: number) => {
    const measured = Number(node.dimensions?.[key])
    if (Number.isFinite(measured) && measured > 0) return measured
    const styled = Number.parseFloat(String(node.style?.[key] || ''))
    return Number.isFinite(styled) && styled > 0 ? styled : fallback
  }

  // Vue Flow 在节点刚加载或刚切换画布时可能还没有完成测量。回退尺寸要
  // 与各节点组件的固定宽度一致，否则 dagre 计算出来的间距会比实际占用小。
  const getFallbackNodeSize = (node: any, key: 'width' | 'height') => {
    const type = String(node.type || node.data?.node_type || '')
    if (key === 'width') {
      if (['start', 'end', 'ifelse', 'question_classifier'].includes(type)) return 240
      if (type === 'parameter_extractor') return 300
      if (CONTAINER_TYPES.has(type)) return 460
      return 360
    }
    if (BODY_TYPES.has(type)) return 360
    if (type === 'start' || type === 'end') return 150
    return 180
  }

  const getLayoutSize = (node: any) => ({
    width: getNodeSize(node, 'width', getFallbackNodeSize(node, 'width')),
    height: getNodeSize(node, 'height', getFallbackNodeSize(node, 'height')),
  })

  // 2.4 将节点添加到图中
  cloneNodes.forEach((node: any) => {
    const nodeSize = getLayoutSize(node)
    const body = bodyByOwnerId.get(String(node.id))
    const bodySize = body ? getLayoutSize(body) : null
    dagreGraph.setNode(node.id, {
      // 将容器和内部画布作为一个布局组占位，避免主流程节点压到内部画布上。
      // 这个尺寸是两者的真实包围盒，而不是概览节点本身的尺寸。
      width: bodySize ? Math.max(nodeSize.width, bodySize.width) : nodeSize.width,
      height: bodySize ? nodeSize.height + CONTAINER_BODY_GAP + bodySize.height : nodeSize.height,
    })
  })

  // 2.5 将边添加到图中
  cloneEdges.forEach((edge: any) => {
    dagreGraph.setEdge(edge.source, edge.target)
  })

  // 2.6 运行布局算法
  dagre.layout(dagreGraph)

  // 2.7 根据布局结果更新工作流的图结构布局
  const positionedRootNodes = cloneNodes.map((node: any) => {
    const layoutNode = dagreGraph.node(node.id)
    const nodeSize = getLayoutSize(node)
    const body = bodyByOwnerId.get(String(node.id))
    const bodySize = body ? getLayoutSize(body) : null
    const layoutWidth = bodySize ? Math.max(nodeSize.width, bodySize.width) : nodeSize.width
    const layoutHeight = bodySize
      ? nodeSize.height + CONTAINER_BODY_GAP + bodySize.height
      : nodeSize.height
    // dagre 返回的是中心点；Vue Flow position 使用左上角坐标。
    const layoutLeft = layoutNode.x - layoutWidth / 2
    const layoutTop = layoutNode.y - layoutHeight / 2
    return {
      ...node,
      position: {
        x: layoutLeft + (layoutWidth - nodeSize.width) / 2,
        y: layoutTop,
      },
    }
  })
  const positions = new Map(positionedRootNodes.map((node: any) => [node.id, node.position]))
  const bodyPositions = new Map<string, { x: number; y: number }>()
  positionedRootNodes.forEach((node: any) => {
    if (!CONTAINER_TYPES.has(String(node.type))) return
    const body = bodyByOwnerId.get(String(node.id))
    if (!body) return

    const nodeSize = getLayoutSize(node)
    const bodySize = getLayoutSize(body)
    const layoutWidth = Math.max(nodeSize.width, bodySize.width)
    const layoutHeight = nodeSize.height + CONTAINER_BODY_GAP + bodySize.height
    const layoutTop = node.position.y
    const layoutLeft = node.position.x - (layoutWidth - nodeSize.width) / 2
    bodyPositions.set(body.id, {
      // 内部画布水平居中，垂直方向紧跟概览节点。
      x: layoutLeft + (layoutWidth - bodySize.width) / 2,
      y: layoutTop + layoutHeight - bodySize.height,
    })
  })
  nodes.value = nodes.value.map((node: any) => {
    if (positions.has(node.id)) {
      const nextBodyPosition = bodyPositions.get(containerBodyId(String(node.id)))
      return {
        ...node,
        position: positions.get(node.id),
        // body 是前端投影节点。容器自身也同步记录其坐标，避免后续重测量
        // 在 body 尚未注册时覆盖掉这次自适应布局的结果。
        data: nextBodyPosition && CONTAINER_TYPES.has(String(node.type))
          ? { ...node.data, body_position: nextBodyPosition }
          : node.data,
      }
    }
    if (bodyPositions.has(node.id)) return { ...node, position: bodyPositions.get(node.id) }
    return node
  })
  syncContainerBoundaryEdges()
  await fitContainerBodyAfterRender()
  // 不能依赖 Vue Flow 的 update 事件保存布局：程序化更新不会稳定地触发该事件。
  // 只有容器完成包围计算后的最终坐标，才是刷新后应恢复的布局。
  await queueDraftGraphSave(false, 'auto-layout')
}

// 3.定义添加节点处理器
const addNode = (node_type: string, position?: { x: number; y: number }) => {
  // 开始、结束由系统在创建工作流时生成；用户只配置它们的输入/输出，
  // 不需要也不能再从节点面板手动维护边界节点。
  if (['start', 'end'].includes(node_type)) {
    Message.info('开始和结束节点由系统维护，无需手动添加')
    return
  }

  // 3.4 计算所有节点的平均位置
  const node_count = allNodes.value.length
  const total = allNodes.value.reduce(
    (acc, item) => {
      acc.xSum += item.position.x
      acc.ySum += item.position.y
      return acc
    },
    { xSum: 0, ySum: 0 },
  )
  const xAverage = node_count > 0 ? total.xSum / node_count : 0
  const yAverage = node_count > 0 ? total.ySum / node_count : 0

  const centeredPosition = position ? null : getViewportCenteredNodePosition(node_type)
  const nodePosition = position || centeredPosition || { x: xAverage, y: yAverage }
  const centerInViewport = !position && Boolean(centeredPosition)

  if (CONTAINER_TYPES.has(node_type)) {
    const containerId = v4()
    const isIteration = node_type === 'iteration_container'
    const bodyId = containerBodyId(containerId)
    const zIndex = Math.max(0, ...nodes.value.map((node) => node.zIndex || 0)) + 1
    const nodeData = cloneDeep(NODE_DATA_MAP[node_type])
    const bodyPosition = { x: nodePosition.x, y: nodePosition.y + CONTAINER_BODY_OFFSET }
    const containerNode = {
      id: containerId,
      type: node_type,
      position: nodePosition,
      data: {
        ...nodeData,
        node_type,
        title: `${nodeData.title}_${generateRandomString(5)}`,
        body_position: bodyPosition,
      },
      zIndex,
    }
    const bodyNode = {
      id: bodyId,
      type: isIteration ? 'iteration_body' : 'loop_body',
      position: bodyPosition,
      style: { width: `${nodeData.canvas_width}px`, height: `${nodeData.canvas_height}px` },
      draggable: true,
      class: 'workflow-loop-body',
      data: {
        owner_id: containerId,
        owner_type: node_type,
        title: isIteration ? '迭代体' : '循环体',
        canvas_width: nodeData.canvas_width,
        canvas_height: nodeData.canvas_height,
      },
      zIndex: Math.max(0, zIndex - 1),
    }
    nodes.value = [...nodes.value, containerNode, bodyNode]
    markNewlyAddedNode(containerId, centerInViewport)
    void fitContainerBodyAfterRender(bodyId)
    return nodes.value.find((node) => node.id === containerId)
  }

  // 3.5 提取节点数据的默认值
  const node_data = cloneDeep(NODE_DATA_MAP[node_type])
  if (node_type === 'ifelse' && !node_data.else_source_handle_id) {
    node_data.else_source_handle_id = v4()
  }

  // 3.6 添加节点数据
  const createdNode = {
    id: v4(),
    type: node_type,
    position: nodePosition,
    data: {
      ...node_data,
      node_type: node_type, // 确保节点类型正确设置
      title: `${node_data.title}_${generateRandomString(5)}`,
    },
    // 设置新节点的层级为当前最高层级+1，确保它显示在所有其他节点之上
    zIndex: Math.max(0, ...nodes.value.map((node) => node.zIndex || 0)) + 1,
  }
  nodes.value = [...nodes.value, createdNode]
  markNewlyAddedNode(createdNode.id, centerInViewport)
  return createdNode
}

const createContainerChild = (
  parentId: string,
  nodeType: string,
  position?: { x: number; y: number },
  options: { centerInViewport?: boolean } = {},
) => {
  const parent = nodes.value.find(
    (node) => node.id === parentId && CONTAINER_TYPES.has(String(node.type)),
  )
  const body = nodes.value.find((node) => node.id === containerBodyId(parentId))
  const isIteration = parent?.type === 'iteration_container'
  if (!parent || !body) {
    Message.error(`${isIteration ? '迭代体' : '循环体'}画布缺失，请重新创建`)
    return
  }
  const nodeData = cloneDeep(NODE_DATA_MAP[nodeType])
  if (!nodeData) return
  if (nodeType === 'ifelse' && !nodeData.else_source_handle_id) {
    nodeData.else_source_handle_id = v4()
  }
  const childCount = nodes.value.filter((node) => node.parentNode === body.id).length
  const highestZIndex = Math.max(0, ...nodes.value.map((node) => node.zIndex || 0)) + 1
  const nodeId = v4()
  if (nodeType === 'code') {
    const bodyInputs = isIteration
      ? [
          {
            name: 'item',
            type: 'object',
            value: { type: 'generated', content: null },
            meta: { runtime_context: 'item' },
          },
          {
            name: 'index',
            type: 'int',
            value: { type: 'generated', content: null },
            meta: { runtime_context: 'index' },
          },
        ]
      : [
          {
            name: 'seed',
            type: parent.data.inputs?.[0]?.type || 'object',
            value: { type: 'generated', content: null },
            meta: { runtime_context: 'seed' },
          },
          {
            name: 'index',
            type: 'int',
            value: { type: 'generated', content: null },
            meta: { runtime_context: 'index' },
          },
        ]
    nodeData.code =
      "def main(params):\n    return {'result': params.get('item'), 'score': params.get('index', 0)}\n"
    if (!isIteration)
      nodeData.code =
        "def main(params):\n    return {'result': params.get('seed'), 'score': params.get('index', 0)}\n"
    nodeData.inputs = bodyInputs
    nodeData.outputs = [
      { name: 'result', type: 'object', value: { type: 'generated', content: null } },
      { name: 'score', type: 'int', value: { type: 'generated', content: 0 } },
    ]
  }
  const createdNode = {
    id: nodeId,
    type: nodeType,
    parentNode: body.id,
    // 不限制在旧 body 边界内，拖动停止后由 fitContainerBody 自动扩展/回缩。
    extent: undefined,
    expandParent: false,
    position: position || { x: 180 + childCount * 250, y: 128 },
    data: {
      ...nodeData,
      node_type: nodeType,
      // 作为 Vue Flow 短暂缺少 parentNode 时的持久化归属兜底。
      parent_id: parentId,
      title: `${nodeData.title}_${generateRandomString(5)}`,
    },
    zIndex: highestZIndex,
  }
  nodes.value = [...nodes.value, createdNode]
  markNewlyAddedNode(createdNode.id, options.centerInViewport ?? !position)
  return { createdNode, parent, body, isIteration }
}

const addContainerChild = (
  parentId: string,
  nodeType: string,
  position?: { x: number; y: number },
) => {
  const centeredPosition =
    position || getViewportCenteredNodePosition(nodeType, containerBodyId(parentId))
  const created = createContainerChild(parentId, nodeType, centeredPosition || position, {
    centerInViewport: !position && Boolean(centeredPosition),
  })
  if (!created) return
  const { createdNode, body, isIteration } = created
  const childIds = new Set(
    nodes.value
      .filter((node) => node.parentNode === body.id && node.id !== createdNode.id)
      .map((node) => node.id),
  )
  const previous = edges.value
    .filter(
      (edge: any) =>
        !isSyntheticContainerEdge(edge) && childIds.has(edge.source) && childIds.has(edge.target),
    )
    .map((edge: any) => edge.source)
  const terminal = [...childIds].find((nodeId) => !previous.includes(nodeId))
  if (terminal) {
    const previousNode = nodes.value.find((node) => node.id === terminal)
    edges.value.push({
      id: v4(),
      type: 'insertable',
      source: terminal,
      source_type: previousNode?.type,
      source_handle_id: null,
      target: createdNode.id,
      target_type: nodeType,
      animated: true,
      style: { strokeWidth: 2, stroke: '#0891b2' },
    })
  }
  void fitContainerBodyAfterRender(body.id)
  Message.success(`已添加到${isIteration ? '迭代体' : '循环体'}，请继续配置并连线`)
  return createdNode
}

const getFlowPosition = (clientX: number, clientY: number, parentId?: string) => {
  const flowPosition = instance.value?.screenToFlowCoordinate?.({ x: clientX, y: clientY }) || {
    x: clientX,
    y: clientY,
  }
  if (!parentId) return flowPosition
  const parent = nodes.value.find((node) => node.id === parentId)
  if (!parent) return flowPosition
  return {
    x: Math.max(24, flowPosition.x - parent.position.x - 24),
    y: Math.max(88, flowPosition.y - parent.position.y - 24),
  }
}

const connectNodes = (
  source: string,
  target: string,
  parentId?: string,
  sourceHandle?: string | null,
  targetHandle?: string | null,
) => {
  const sourceNode = nodes.value.find((node) => node.id === source)
  const targetNode = nodes.value.find((node) => node.id === target)
  if (
    !sourceNode ||
    !targetNode ||
    sourceNode.parentNode !== targetNode.parentNode ||
    sourceNode.parentNode !== parentId
  ) {
    Message.error('节点必须在同一画布内连线')
    return
  }
  const nextEdge = {
    id: v4(),
    type: 'insertable',
    source,
    sourceHandle: sourceHandle || undefined,
    source_type: sourceNode.type,
    source_handle_id: sourceHandle || null,
    target,
    targetHandle: targetHandle || undefined,
    target_type: targetNode.type,
    animated: true,
    style: { strokeWidth: 2, stroke: parentId ? '#0891b2' : '#9ca3af' },
  }
  edges.value = [...edges.value, nextEdge]
  return nextEdge
}

const openContextualPicker = (picker: NonNullable<typeof contextualPicker.value>) => {
  contextualPicker.value = picker
}

const handlePickerNodeSelection = (nodeType: string) => {
  const intent = contextualPicker.value
  if (!intent) {
    if (selectedLoopContainerId.value) addContainerChild(selectedLoopContainerId.value, nodeType)
    else addNode(nodeType)
    return
  }

  let newNode: any
  if (intent.parentId) {
    newNode = intent.containerId
      ? createContainerChild(intent.containerId, nodeType, intent.position)?.createdNode
      : undefined
  } else {
    newNode = addNode(nodeType, intent.position)
  }
  if (!newNode) {
    contextualPicker.value = null
    return
  }

  if (intent.mode === 'edge' && intent.target) {
    edges.value = edges.value.filter(
      (edge) =>
        !(
          edge.source === intent.source &&
          edge.target === intent.target &&
          edge.sourceHandle === intent.sourceHandle &&
          edge.targetHandle === intent.targetHandle
        ),
    )
    connectNodes(intent.source, newNode.id, intent.parentId, intent.sourceHandle)
    connectNodes(newNode.id, intent.target, intent.parentId, undefined, intent.targetHandle)
  } else {
    const sourceHandle = intent.sourceHandle ?? null
    const existingOutgoing = edges.value.find(
      (edge) => edge.source === intent.source && (edge.sourceHandle ?? null) === sourceHandle,
    )
    if (existingOutgoing) {
      edges.value = edges.value.filter((edge) => edge.id !== existingOutgoing.id)
      connectNodes(intent.source, newNode.id, intent.parentId, intent.sourceHandle)
      connectNodes(
        newNode.id,
        existingOutgoing.target,
        intent.parentId,
        undefined,
        existingOutgoing.targetHandle,
      )
    } else {
      connectNodes(intent.source, newNode.id, intent.parentId, intent.sourceHandle)
    }
  }
  syncContainerBoundaryEdges()
  contextualPicker.value = null
}

const handleInsertNodeOnEdge = (event: Event) => {
  const detail = (
    event as CustomEvent<{
      source: string
      sourceHandle?: string | null
      target: string
      targetHandle?: string | null
      clientX: number
      clientY: number
    }>
  ).detail
  if (!detail?.source || !detail.target) return
  const sourceNode = nodes.value.find((node) => node.id === detail.source)
  const targetNode = nodes.value.find((node) => node.id === detail.target)
  if (!sourceNode || !targetNode || sourceNode.parentNode !== targetNode.parentNode) return
  const parentId = sourceNode.parentNode
  const body = parentId ? nodes.value.find((node) => node.id === parentId) : undefined
  openContextualPicker({
    mode: 'edge',
    source: detail.source,
    sourceHandle: detail.sourceHandle,
    target: detail.target,
    targetHandle: detail.targetHandle,
    parentId,
    containerId: body?.data?.owner_id,
    position: getFlowPosition(detail.clientX, detail.clientY, parentId),
    clientX: detail.clientX,
    clientY: detail.clientY,
  })
}

// 定义监听工作流变化事件（涵盖节点+边）
const onChange = (source: 'nodes-update' | 'edges-update') => {
  // 检测是否初始化，如果是则直接中断程序
  if (isInitializing.value) return
  syncContainerBoundaryEdges()

  // 只在普通操作时保存历史，撤销/重做和删除操作会在各自的函数中单独处理
  // if (currentOperation.value === OperationType.NORMAL) {
  //   saveToHistory()
  // }

  // 发起更新图草稿配置
  void queueDraftGraphSave(currentOperation.value === OperationType.DELETE, source)

  // 重置操作类型
  currentOperation.value = OperationType.NORMAL
}

// 4.定义节点数据更新函数
const onUpdateNode = (node_data: any) => {
  // 4.1 找到需要更新的节点索引
  const idx = nodes.value.findIndex((node) => node.id === node_data.id)
  if (idx < 0) return

  // 4.2 创建节点的深拷贝并进行部分更新
  const cloneNode = cloneDeep(nodes.value[idx])
  cloneNode.data = { ...cloneNode.data, ...node_data }
  if (CONTAINER_TYPES.has(String(cloneNode.type))) {
    const body = nodes.value.find((node) => node.id === containerBodyId(cloneNode.id))
    if (body) {
      void fitContainerBodyAfterRender(body.id)
    }
  }

  // 4.3 更新节点
  // Vue Flow 的 v-model 同步依赖节点数组引用变化；原地 splice 会让后端保存成功，
  // 但画布内部仍保留旧节点，直到刷新才重新读取到最新配置。
  nodes.value = nodes.value.map((node) => (node.id === node_data.id ? cloneNode : node))
  selectedNode.value = cloneNode

  // 4.4 特殊处理ifelse条件节点
  if (nodes.value[idx].type === 'ifelse' && 'classes' in node_data) {
    const cloneEdges = cloneDeep(edges.value)

    // 循环遍历所有边并剔除无效的边
    for (let i = cloneEdges.length - 1; i >= 0; i--) {
      const edge = cloneEdges[i]
      // 分支被剔除或 handle ID 改变，则删除对应的边信息。
      if (edge.source === node_data.id && !isValidRightOutputHandle(cloneNode, edge.sourceHandle)) {
        // 分支被剔除或 handle ID 改变，则删除对应的边信息
        cloneEdges.splice(i, 1)
      }
    }
    edges.value = cloneEdges
  }
  syncContainerBoundaryEdges()

  // 调用API发起更新请求，由于字典嵌套比较深@update有可能无法主动监听
  void queueDraftGraphSave(true, 'node-config-update')
}

// 复制节点函数
const copyNode = () => {
  // 如果没有选中的节点，则不执行操作
  if (!selectedNode.value) {
    Message.info('请先选择一个节点')
    return
  }

  // 不允许复制开始节点和结束节点
  if (
    [
      'start',
      'end',
      'loop_container',
      'iteration_container',
      'loop_body',
      'iteration_body',
    ].includes(String(selectedNode.value.type))
  ) {
    Message.warning('开始、结束和循环容器节点不能直接复制')
    return
  }

  // 深度复制选中的节点数据
  const nodeToCopy = cloneDeep(selectedNode.value)

  // 生成新的ID和随机后缀
  const newNodeId = v4()

  // 复制也视为一次新增：放到当前可视区域中央，避免复制结果落在视野外。
  const centeredPosition = getViewportCenteredNodePosition(String(nodeToCopy.type))
  const newPosition = centeredPosition || {
    x: nodeToCopy.position.x + 100,
    y: nodeToCopy.position.y + 50,
  }

  // 获取当前最高的zIndex并加1确保新节点在最上层
  const highestZIndex = Math.max(0, ...nodes.value.map((node) => node.zIndex || 0)) + 1

  // 创建新节点
  const newNode = {
    id: newNodeId,
    type: nodeToCopy.type,
    position: newPosition,
    data: {
      ...nodeToCopy.data,
      title: `${nodeToCopy.data.title}_copy_${generateRandomString(3)}`,
    },
    zIndex: highestZIndex,
  }

  // 保存当前状态到历史记录（复制前的状态）
  // saveToHistory()

  // 直接添加新节点到节点数组
  nodes.value = [...nodes.value, newNode]

  // 设置新节点为选中状态
  selectedNode.value = newNode
  markNewlyAddedNode(newNodeId, Boolean(centeredPosition))

  // 提示用户
  Message.success('节点复制成功')
}

// 删除选中的节点或连线
const deleteSelected = () => {
  if (selectedNode.value) {
    // 开始和结束是系统边界，不允许通过快捷键、工具栏或其他画布操作删除。
    if (['start', 'end'].includes(String(selectedNode.value.type))) {
      Message.warning('开始和结束节点由系统维护，不能删除')
      return
    }

    // 设置当前操作为删除
    currentOperation.value = OperationType.DELETE

    // 保存历史记录
    // saveToHistory()

    // 保存要删除的节点ID
    const nodeIdToDelete = selectedNode.value.id
    const nodeIdsToDelete = new Set<string>([nodeIdToDelete])
    if (CONTAINER_TYPES.has(String(selectedNode.value.type))) {
      const bodyId = containerBodyId(nodeIdToDelete)
      nodeIdsToDelete.add(bodyId)
      nodes.value
        .filter((node) => node.parentNode === bodyId)
        .forEach((node) => nodeIdsToDelete.add(node.id))
    }

    // 删除与该节点相关的所有边
    edges.value = edges.value.filter(
      (edge) => !nodeIdsToDelete.has(edge.source) && !nodeIdsToDelete.has(edge.target),
    )

    // 删除节点
    nodes.value = nodes.value.filter((node) => !nodeIdsToDelete.has(node.id))
    syncContainerBoundaryEdges()

    // 清空选中状态
    selectedNode.value = null

    // 关闭右侧节点配置弹框
    nodeInfoVisible.value = false

    // 提示用户
    Message.success('节点已删除')
  }
}

// 注释保存历史记录函数
// // 保存当前状态到历史记录
// const saveToHistory = () => {
//   // 深拷贝当前状态的节点和边
//   const cloneNodes = cloneDeep(nodes.value)
//
//   // 确保工具节点的输出数据正确设置
//   cloneNodes.forEach(node => {
//     if (node.type === 'tool' && (!node.data.outputs || node.data.outputs.length === 0)) {
//       // 为工具节点添加默认输出
//       node.data.outputs = [{ name: 'text', type: 'string', value: { type: 'generated', content: '' } }]
//     }
//   })
//
//   // 如果当前不是最新状态（用户进行了撤销操作），则删除后面的历史记录
//   if (historyIndex.value < historyStates.value.length - 1) {
//     historyStates.value = historyStates.value.slice(0, historyIndex.value + 1)
//   }
//
//   // 保存当前状态的深拷贝
//   const currentState = {
//     nodes: cloneNodes,
//     edges: cloneDeep(edges.value)
//   }
//
//   // 如果已有状态且当前状态与最新状态相同，则不重复保存
//   if (historyStates.value.length > 0) {
//     const latestState = historyStates.value[historyStates.value.length - 1]
//     if (JSON.stringify(latestState) === JSON.stringify(currentState)) {
//       return
//     }
//   }
//
//   // 保存当前状态
//   historyStates.value.push(currentState)
//
//   // 更新历史索引
//   historyIndex.value = historyStates.value.length - 1
//
//   // 限制历史记录数量，防止占用过多内存
//   if (historyStates.value.length > 30) {
//     historyStates.value.shift()
//     historyIndex.value--
//   }
// }

// 注释撤销操作函数
// // 撤销操作
// const undo = () => {
//   if (historyIndex.value > 0) {
//     // 设置当前操作为撤销/重做
//     currentOperation.value = OperationType.UNDO_REDO
//
//     // 减少历史索引
//     historyIndex.value--
//
//     // 获取对应的历史状态
//     const prevState = historyStates.value[historyIndex.value]
//
//     // 恢复状态前确保深拷贝
//     const newNodes = cloneDeep(prevState.nodes)
//
//     // 确保工具节点的输出数据正确设置
//     newNodes.forEach(node => {
//       if (node.type === 'tool' && (!node.data.outputs || node.data.outputs.length === 0)) {
//         // 为工具节点添加默认输出
//         node.data.outputs = [{ name: 'text', type: 'string', value: { type: 'generated', content: '' } }]
//       }
//     })
//
//     // 恢复状态
//     nodes.value = newNodes
//     edges.value = cloneDeep(prevState.edges)
//
//     // 提示用户
//     Message.success('已撤销上一步操作')
//   } else {
//     Message.info('没有更多操作可以撤销')
//   }
// }

// 注释重做操作函数
// // 重做操作
// const redo = () => {
//   if (historyIndex.value < historyStates.value.length - 1) {
//     // 设置当前操作为撤销/重做
//     currentOperation.value = OperationType.UNDO_REDO
//
//     // 增加历史索引
//     historyIndex.value++
//
//     // 获取对应的历史状态
//     const nextState = historyStates.value[historyIndex.value]
//
//     // 恢复状态前确保深拷贝
//     const newNodes = cloneDeep(nextState.nodes)
//
//     // 确保工具节点的输出数据正确设置
//     newNodes.forEach(node => {
//       if (node.type === 'tool' && (!node.data.outputs || node.data.outputs.length === 0)) {
//         // 为工具节点添加默认输出
//         node.data.outputs = [{ name: 'text', type: 'string', value: { type: 'generated', content: '' } }]
//       }
//     })
//
//     // 恢复状态
//     nodes.value = newNodes
//     edges.value = cloneDeep(nextState.edges)
//
//     // 提示用户
//     Message.success('已重做操作')
//   } else {
//     Message.info('没有更多操作可以重做')
//   }
// }

// 键盘事件处理函数
const handleKeyDown = (event: KeyboardEvent) => {
  if ((event.ctrlKey || event.metaKey) && event.key.toLocaleLowerCase() === 'f') {
    event.preventDefault()
    openCanvasSearch()
    return
  }

  if (canvasSearchOpen.value && event.key === 'Escape') {
    event.preventDefault()
    closeCanvasSearch()
    return
  }

  // 跳过处理输入框中的事件
  if (
    event.target instanceof HTMLInputElement ||
    event.target instanceof HTMLTextAreaElement ||
    (event.target instanceof HTMLElement &&
      (event.target.isContentEditable || event.target.closest('[contenteditable="true"]')))
  ) {
    return
  }

  // 如果处于调试模式，不拦截复制事件，允许正常文本复制
  if (isDebug.value) {
    return
  }

  // 复制节点 - Ctrl+C 或 Command+C (⌘+C)
  if ((event.ctrlKey || event.metaKey) && event.key === 'c') {
    event.preventDefault() // 阻止默认复制行为
    copyNode()
  }

  // 删除节点或连线 - Delete 或 Backspace
  if (event.key === 'Delete' || event.key === 'Backspace') {
    event.preventDefault()
    deleteSelected()
  }

  // 注释撤销操作快捷键
  // // 撤销操作 - Ctrl+Z 或 Command+Z (⌘+Z)
  // if ((event.ctrlKey || event.metaKey) && event.key === 'z' && !event.shiftKey) {
  //   event.preventDefault()
  //   undo()
  // }

  // 注释重做操作快捷键
  // // 重做操作 - Ctrl+Shift+Z 或 Command+Shift+Z (⌘+Shift+Z) 或 Ctrl+Y 或 Command+Y (⌘+Y)
  // if (((event.ctrlKey || event.metaKey) && event.key === 'z' && event.shiftKey) ||
  //     ((event.ctrlKey || event.metaKey) && event.key === 'y')) {
  //   event.preventDefault()
  //   redo()
  // }
}

// 工作流Node点击hooks
onNodeClick(async (nodeMouseEvent) => {
  // 点击 body 时回到它的概览节点配置，但保留 body 作为添加节点的作用域。
  const bodyOwnerId = nodeMouseEvent.node.data?.owner_id
  const selected = bodyOwnerId
    ? nodes.value.find((node) => node.id === bodyOwnerId) || nodeMouseEvent.node
    : nodeMouseEvent.node
  if (selectedNode.value && String(selectedNode.value.id) !== String(selected.id)) {
    await closeNodeInfoPanel()
  }
  selectedNode.value = selected
  selectedLoopContainerId.value = CONTAINER_TYPES.has(String(selected.type)) ? selected.id : ''
  nodeInfoVisible.value = true
  isDebug.value = false
  void saveCanvasState({
    selectedNodeId: selected.id,
    nodeInfoVisible: true,
  })
})

// 添加键盘事件监听
onMounted(async () => {
  const workflow_id = String(route.params?.workflow_id ?? '')
  await loadCanvasState()
  await loadWorkflow(workflow_id)
  await loadDraftGraph(workflow_id)
  await loadPinnedNodeDebugRecords(workflow_id)
  edges.value = edges.value.map((edge: any) =>
    isSyntheticContainerEdge(edge) ? edge : { ...edge, type: 'insertable' },
  )
  syncContainerBoundaryEdges()

  // 确保所有工具节点都有正确的outputs字段
  nodes.value.forEach((node) => {
    if (node.type === 'tool' && (!node.data.outputs || node.data.outputs.length === 0)) {
      node.data.outputs = [
        { name: 'text', type: 'string', value: { type: 'generated', content: '' } },
      ]
    }
  })

  // 注释初始化历史记录
  // // 初始化历史记录
  // historyStates.value = [{
  //   nodes: cloneDeep(nodes.value),
  //   edges: cloneDeep(edges.value)
  // }]
  // historyIndex.value = 0

  restoreCanvasSelection()
  restoreViewport()
  await fitContainerBodyAfterRender()
  recordWorkflowContainerDebug(
    'editor-initialized',
    { snapshot: summarizeWorkflowContainerNodes(nodes.value) },
    workflow_id,
  )
  isInitializing.value = false
  void rebuildCanvasSearchIndex()

  // 添加键盘事件监听器
  document.addEventListener('keydown', handleKeyDown)
  window.addEventListener('workflow:insert-node-on-edge', handleInsertNodeOnEdge as EventListener)
})

// 移除键盘事件监听
onUnmounted(() => {
  if (viewportSaveTimer) clearTimeout(viewportSaveTimer)
  if (suppressNextPaneClickTimer) clearTimeout(suppressNextPaneClickTimer)
  newlyAddedNodeTimers.forEach((timer) => clearTimeout(timer))
  newlyAddedNodeTimers.clear()
  document.removeEventListener('keydown', handleKeyDown)
  window.removeEventListener(
    'workflow:insert-node-on-edge',
    handleInsertNodeOnEdge as EventListener,
  )
  clearNodeDebugResults()
})

// 节点链接hooks
onConnect((connection) => {
  connectionWasCompleted.value = true
  // 获取节点和目标的节点id
  const { source, target } = connection

  // 检查是否连接统一节点
  if (source === target) {
    Message.error('不能将节点连接到本身')
    return
  }

  // 检查节点和目标节点是否已经存在链接
  const isAlreadyConnected = edges.value.some((edge: any) => {
    return (
      ((edge.source === source && edge.target === target) ||
        (edge.source === target && edge.target === source)) &&
      connection.sourceHandle === edge.sourceHandle
    )
  })

  // 如果已经连接，则提示用户并阻止连接
  if (isAlreadyConnected) {
    Message.error('这两个节点已有连接，无需重复添加')
    return
  }

  // 获取边的起点和终点类型
  const source_node = findNode(source)
  const target_node = findNode(target)
  // 循环体是视觉容器，不是可连接的工作流节点；实际边只能连接同一作用域内的节点。
  if (BODY_TYPES.has(String(source_node?.type)) || BODY_TYPES.has(String(target_node?.type))) return
  if (source_node?.parentNode !== target_node?.parentNode) {
    Message.error('循环体或迭代体内外不能直接连线，请使用容器的输入和输出传递数据')
    return
  }

  // 将数据添加到edges
  edges.value.push({
    ...connection,
    id: v4(),
    type: 'insertable',
    source_type: source_node?.type,
    source_handle_id: connection?.sourceHandle,
    target_type: target_node?.type,
    animated: true,
    style: { strokeWidth: 2, stroke: '#9ca3af' },
  })
  syncContainerBoundaryEdges()
})

onConnectStart(({ nodeId, handleId, handleType }) => {
  connectionWasCompleted.value = false
  pendingConnection.value = nodeId ? { nodeId, handleId, handleType } : null
})

onConnectEnd((event) => {
  const pending = pendingConnection.value
  pendingConnection.value = null
  if (connectionWasCompleted.value || !pending || !event || pending.handleType !== 'source') return
  const clientX = 'clientX' in event ? event.clientX : 0
  const clientY = 'clientY' in event ? event.clientY : 0
  const eventTarget = event.target instanceof Element ? event.target : null
  if (eventTarget?.closest('.vue-flow__node, .vue-flow__edge, .vue-flow__panel')) return
  const dropTarget = eventTarget?.closest('.vue-flow__pane, .vue-flow__viewport')
    || document.elementFromPoint(clientX, clientY)?.closest('.vue-flow__pane, .vue-flow__viewport')
  if (!dropTarget) return
  const sourceNode = nodes.value.find((node) => node.id === pending.nodeId)
  if (!sourceNode) return
  if (BODY_TYPES.has(String(sourceNode.type))) return
  const parentId = sourceNode.parentNode
  const body = parentId ? nodes.value.find((node) => node.id === parentId) : undefined
  suppressNextPaneClick.value = true
  if (suppressNextPaneClickTimer) clearTimeout(suppressNextPaneClickTimer)
  suppressNextPaneClickTimer = setTimeout(() => {
    suppressNextPaneClick.value = false
    suppressNextPaneClickTimer = null
  }, 0)
  openContextualPicker({
    mode: 'connection',
    source: pending.nodeId,
    sourceHandle: pending.handleId,
    parentId,
    containerId: body?.data?.owner_id,
    position: getFlowPosition(clientX, clientY, parentId),
    clientX,
    clientY,
  })
})

// 工作流面板点击hooks
onPaneClick(async () => {
  if (suppressNextPaneClick.value) {
    suppressNextPaneClick.value = false
    if (suppressNextPaneClickTimer) clearTimeout(suppressNextPaneClickTimer)
    suppressNextPaneClickTimer = null
    return
  }
  isDebug.value = false
  await closeNodeInfoPanel()
  selectedNode.value = null
  clearNodeDebugResults()
  selectedLoopContainerId.value = ''
  contextualPicker.value = null
})

// 工作流Edge边点击hooks
onEdgeClick(async () => {
  isDebug.value = false
  await closeNodeInfoPanel()
  selectedNode.value = null
  clearNodeDebugResults()
})

// 工作流节点拖动停止hooks
onNodeDragStop((event: any) => {
  const moved = event?.node
  recordWorkflowContainerDebug(
    'node-drag-stop-before-fit',
    {
      movedNode: moved ? summarizeWorkflowContainerNodes([moved]) : null,
      canvasSnapshot: summarizeWorkflowContainerNodes(nodes.value),
    },
    currentWorkflowId(),
  )
  if (moved && BODY_TYPES.has(String(moved.type))) {
    const owner = nodes.value.find((node: any) => node.id === moved.data?.owner_id)
    if (owner) {
      owner.data = { ...owner.data, body_position: { ...moved.position } }
    }
  }
  const bodyId =
    moved && moved.parentNode
      ? String(moved.parentNode)
      : moved && BODY_TYPES.has(String(moved.type))
        ? String(moved.id)
        : undefined
  void (async () => {
    if (bodyId) await fitContainerBodyAfterRender(bodyId)
    syncContainerBoundaryEdges()
    recordWorkflowContainerDebug(
      'node-drag-stop-after-fit',
      {
        movedNodeId: moved?.id || null,
        bodyId: bodyId || null,
        canvasSnapshot: summarizeWorkflowContainerNodes(nodes.value),
      },
      currentWorkflowId(),
    )
    await queueDraftGraphSave(false, 'node-drag-stop')
  })()
})

// 工作流面板加载完毕后的回调函数
onPaneReady((vueFlowInstance) => {
  instance.value = vueFlowInstance
  if (!restoreViewport()) {
    vueFlowInstance.fitView()
  }
})

// 定义视口变化回调函数
onViewportChange((viewportTransform) => {
  zoomLevel.value = viewportTransform.zoom
  if (viewportSaveTimer) clearTimeout(viewportSaveTimer)
  viewportSaveTimer = setTimeout(() => {
    void saveCanvasState({
      viewport: {
        x: viewportTransform.x,
        y: viewportTransform.y,
        zoom: viewportTransform.zoom,
      },
    })
  }, 240)
})

// 处理导出工作流YAML
const handleExportWorkflowYaml = async (workflow_id: string) => {
  try {
    // 使用新的下载函数
    await downloadWorkflowYaml(workflow_id)
  } catch (error) {
    console.error('导出工作流YAML失败', error)
    Message.error('导出工作流YAML失败')
  }
}

// 获取节点信息组件
const getNodeInfoComponent = (nodeType: string) => {
  const componentMap: Record<string, any> = {
    start: markRaw(StartNodeInfo),
    llm: markRaw(LlmNodeInfo),
    dataset_retrieval: markRaw(DatasetRetrievalNodeInfo),
    code: markRaw(CodeNodeInfo),
    http_request: markRaw(HttpRequestNodeInfo),
    tool: markRaw(ToolNodeInfo),
    template_transform: markRaw(TemplateTransformNodeInfo),
    question_classifier: markRaw(QuestionClassifierNodeInfo),
    parameter_extractor: markRaw(ParameterExtractorNodeInfo),
    variable_assigner: markRaw(VariableAssignerNodeInfo),
    iteration: markRaw(IterationNodeInfo),
    end: markRaw(EndNodeInfo),
    ifelse: markRaw(IfElseNodeInfo),
    loop: markRaw(LoopNodeInfo),
    loop_container: markRaw(LoopContainerNodeInfo),
    iteration_container: markRaw(LoopContainerNodeInfo),
    document_extractor: markRaw(DocumentExtractorNodeInfo),
    field_extractor: markRaw(FieldExtractorNodeInfo),
    variable_aggregator: markRaw(VariableAggregatorNodeInfo),
    image_composer: markRaw(ImageComposerNodeInfo),
  }

  return componentMap[nodeType] || null
}
</script>

<template>
  <!-- 外部容器 -->
  <div class="workflow-detail-page min-h-screen flex flex-col h-full overflow-hidden relative">
    <!-- 顶部Header -->
    <div
      class="h-[77px] flex-shrink-0 bg-white p-4 flex items-center justify-between relative border-b"
    >
      <!-- 左侧工作流信息 -->
      <div class="flex items-center gap-2">
        <!-- 工作流容器 -->
        <div class="flex items-center gap-3">
          <!-- 工作流图标 -->
          <WorkbenchAssetVisual
            :name="workflow?.name || '工作流'"
            :image="workflow?.icon"
            :size="40"
          />
          <!-- 工作流信息 -->
          <div class="flex flex-col justify-between h-[40px]">
            <a-skeleton-line v-if="getWorkflowLoading" :widths="[100]" />
            <div v-else class="text-gray-700 font-bold">{{ workflow.name }}</div>
            <div v-if="getWorkflowLoading" class="flex items-center gap-2">
              <a-skeleton-line :widths="[60]" :line-height="18" />
              <a-skeleton-line :widths="[60]" :line-height="18" />
              <a-skeleton-line :widths="[60]" :line-height="18" />
            </div>
            <div v-else class="flex items-center gap-2">
              <div class="max-w-[160px] line-clamp-1 text-xs text-gray-500">
                {{ workflow.description }}
              </div>
              <div class="flex items-center h-[18px] text-xs text-gray-500">
                <icon-schedule />
                {{ workflow.status === 'draft' ? '草稿' : '已发布' }}
              </div>
              <a-tag size="small" class="rounded h-[18px] leading-[18px] bg-gray-200 text-gray-500">
                已自动保存 {{ moment(workflow.updated_at * 1000).format('HH:mm:ss') }}
              </a-tag>
              <a-tag
                v-if="pinnedNodeDebugCount > 0"
                size="small"
                color="arcoblue"
                class="rounded h-[18px] leading-[18px]"
              >
                已盯住 {{ pinnedNodeDebugCount }} 项
              </a-tag>
            </div>
          </div>
        </div>
      </div>
      <!-- 右侧操作按钮 -->
      <div class="">
        <a-space :size="12">
          <a-button size="small" class="rounded-lg" @click="openCanvasSearch">
            <template #icon>
              <icon-search />
            </template>
            搜索画布
            <span class="ml-1 text-[10px] text-gray-400">⌘F</span>
          </a-button>
          <!-- 快捷键提示 -->
          <WorkflowHoverHint
            placement="bottom"
            content="选中节点后按 Ctrl+C 或 ⌘+C 可复制节点；选中节点或连线后按 Delete 或 Backspace 可删除"
          >
            <a-button size="small" class="rounded-lg">
              <template #icon>
                <icon-question-circle />
              </template>
              快捷键
            </a-button>
          </WorkflowHoverHint>

          <a-button-group>
            <a-button
              :loading="publishWorkflowLoading || getWorkflowLoading"
              type="primary"
              class="!rounded-tl-lg !rounded-bl-lg"
              @click="
                async () => {
                  await handlePublishWorkflow(String(workflow.id), refreshWorkflow)
                }
              "
            >
              更新发布
            </a-button>
            <a-dropdown position="br">
              <a-button
                :disabled="workflow.status !== 'published'"
                type="primary"
                class="!rounded-tr-lg !rounded-br-lg !w-5"
              >
                <template #icon>
                  <icon-down />
                </template>
              </a-button>
              <template #content>
                <a-doption
                  :disabled="workflow.status !== 'published'"
                  class="!text-red-700"
                  @click="
                    async () => {
                      await handleCancelPublish(String(workflow.id))
                      await loadWorkflow(String(workflow.id))
                    }
                  "
                >
                  取消发布
                </a-doption>
                <a-doption @click="() => handleExportWorkflowYaml(String(workflow.id))">
                  导出YAML
                </a-doption>
              </template>
            </a-dropdown>
          </a-button-group>
        </a-space>
      </div>
    </div>
    <!-- 中间编排画布 -->
    <div class="flex-1">
      <vue-flow
        :min-zoom="0.25"
        :max-zoom="2"
        :nodes-connectable="true"
        :nodes-draggable="true"
        :connection-mode="ConnectionMode.Strict"
        :connection-line-options="{ style: { strokeWidth: 2, stroke: '#9ca3af' } }"
        :node-types="NOTE_TYPES"
        :edge-types="EDGE_TYPES"
        v-model:nodes="nodes"
        v-model:edges="edges"
        @update:nodes="onChange('nodes-update')"
        @update:edges="onChange('edges-update')"
        :elevate-nodes-on-select="true"
      >
        <!-- 工作流背景 -->
        <background />
        <!-- 迷你地图 -->
        <mini-map
          class="rounded-xl border border-gray-300 overflow-hidden !left-0 !right-auto"
          :width="160"
          :height="96"
          pannable
          zoomable
        />
        <div
          v-if="canvasSearchOpen"
          class="workflow-canvas-search absolute top-3 right-3 z-[80] w-[390px] max-w-[calc(100vw-32px)]"
          @mousedown.stop
          @click.stop
        >
          <div class="workflow-canvas-search__bar">
            <icon-search class="workflow-canvas-search__icon" />
            <a-input
              ref="canvasSearchInputRef"
              v-model="canvasSearchQuery"
              allow-clear
              class="workflow-canvas-search__input"
              placeholder="搜索画布文字或节点类型"
              @press-enter="moveCanvasSearchResult(1)"
            />
            <span class="workflow-canvas-search__count">
              {{
                canvasSearchQuery.trim()
                  ? canvasSearchMatches.length
                    ? `${canvasSearchActiveIndex + 1}/${canvasSearchMatches.length}`
                    : '无结果'
                  : 'Ctrl F'
              }}
            </span>
            <button
              type="button"
              class="workflow-canvas-search__nav"
              :disabled="!canvasSearchMatches.length"
              aria-label="上一个搜索结果"
              @click="moveCanvasSearchResult(-1)"
            >
              ↑
            </button>
            <button
              type="button"
              class="workflow-canvas-search__nav"
              :disabled="!canvasSearchMatches.length"
              aria-label="下一个搜索结果"
              @click="moveCanvasSearchResult(1)"
            >
              ↓
            </button>
            <button
              type="button"
              class="workflow-canvas-search__close"
              aria-label="关闭画布搜索"
              @click="closeCanvasSearch"
            >
              ×
            </button>
          </div>
          <div v-if="canvasSearchQuery.trim()" class="workflow-canvas-search__results">
            <button
              v-for="(match, index) in canvasSearchMatches"
              :key="match.nodeId"
              type="button"
              class="workflow-canvas-search__result"
              :class="{ 'is-active': index === canvasSearchActiveIndex }"
              @click="selectCanvasSearchResult(index)"
            >
              <span class="workflow-canvas-search__result-title">{{ match.title }}</span>
              <span class="workflow-canvas-search__result-type">{{ match.nodeType }}</span>
              <span class="workflow-canvas-search__result-snippet">{{ match.snippet }}</span>
            </button>
            <div v-if="!canvasSearchMatches.length" class="workflow-canvas-search__empty">
              没有找到画布内的文字或节点类型
            </div>
          </div>
        </div>
        <!-- 使用默认插槽添加工具菜单 -->
        <panel position="bottom-center">
          <div class="p-[5px] bg-white rounded-xl border z-50">
            <a-space :size="8">
              <template #split>
                <a-divider direction="vertical" class="m-0" />
              </template>
              <!-- 添加节点 -->
              <a-trigger position="top" :popup-translate="[0, -16]">
                <a-button type="primary" size="small" class="rounded-lg px-2">
                  <template #icon>
                    <icon-plus-circle-fill />
                  </template>
                  节点
                </a-button>
                <template #content>
                  <workflow-node-picker
                    :scope="selectedLoopContainerId ? 'loop' : 'workflow'"
                    @select="handlePickerNodeSelection"
                  />
                  <div
                    v-if="false"
                    class="workflow-node-picker bg-white border border-gray-200 w-[496px] max-w-[calc(100vw-32px)] shadow rounded-xl overflow-hidden py-2"
                  >
                    <!-- 流程控制 (Flow Control) -->
                    <div class="px-3 py-1 text-xs text-gray-400 font-semibold uppercase">
                      流程控制
                    </div>
                    <div class="workflow-node-picker-grid">
                      <!-- 开始节点 -->
                      <WorkflowHoverHint placement="right">
                        <template #content>
                          <div class="text-xs max-w-[200px]">
                            工作流的起始节点，支持定义工作流的起点输入等信息。
                          </div>
                        </template>
                        <div
                          class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                          @click="() => addNode('start')"
                        >
                          <a-avatar shape="square" :size="24" class="bg-blue-700 rounded-lg">
                            <icon-home />
                          </a-avatar>
                          <div class="text-gray-700 font-semibold">开始节点</div>
                        </div>
                      </WorkflowHoverHint>
                      <!-- 条件分支节点 -->
                      <WorkflowHoverHint placement="right">
                        <template #content>
                          <div class="text-xs max-w-[200px]">根据条件判断执行不同的分支路径。</div>
                        </template>
                        <div
                          class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                          @click="() => addNode('ifelse')"
                        >
                          <a-avatar shape="square" :size="24" class="bg-blue-700 rounded-lg">
                            <icon-branch />
                          </a-avatar>
                          <div class="text-gray-700 font-semibold">条件分支</div>
                        </div>
                      </WorkflowHoverHint>
                      <WorkflowHoverHint
                        placement="right"
                        content="在当前工作流内重复执行循环体步骤，可按评分选择最佳结果。"
                      >
                        <div
                          class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                          @click="() => addNode('loop_container')"
                        >
                          <a-avatar shape="square" :size="24" class="bg-violet-700 rounded-lg"
                            ><icon-loop
                          /></a-avatar>
                          <div class="text-gray-700 font-semibold">循环体</div>
                        </div>
                      </WorkflowHoverHint>
                      <!-- 迭代节点 -->
                      <WorkflowHoverHint placement="right">
                        <template #content>
                          <div class="text-xs max-w-[200px]">
                            传递一个列表型数据，并引用一个工作流完成多轮迭代得到处理后的列表数据。
                          </div>
                        </template>
                        <div
                          class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                          @click="() => addNode('iteration')"
                        >
                          <a-avatar shape="square" :size="24" class="bg-pink-700 rounded-lg">
                            <icon-sync />
                          </a-avatar>
                          <div class="text-gray-700 font-semibold">迭代节点</div>
                        </div>
                      </WorkflowHoverHint>
                      <!-- 循环节点 -->
                      <WorkflowHoverHint placement="right">
                        <template #content>
                          <div class="text-xs max-w-[200px]">
                            对一个列表进行遍历，对每一项执行循环体内的节点，并将结果聚合输出。
                          </div>
                        </template>
                        <div
                          class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                          @click="() => addNode('loop')"
                        >
                          <a-avatar shape="square" :size="24" class="bg-purple-700 rounded-lg">
                            <icon-loop />
                          </a-avatar>
                          <div class="text-gray-700 font-semibold">循环节点</div>
                        </div>
                      </WorkflowHoverHint>
                      <!-- 结束节点 -->
                      <WorkflowHoverHint placement="right">
                        <template #content>
                          <div class="text-xs max-w-[200px]">
                            工作流的结束节点，支持定义工作流最终输出的变量等信息。
                          </div>
                        </template>
                        <div
                          class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                          @click="() => addNode('end')"
                        >
                          <a-avatar shape="square" :size="24" class="bg-red-700 rounded-lg">
                            <icon-filter />
                          </a-avatar>
                          <div class="text-gray-700 font-semibold">结束节点</div>
                        </div>
                      </WorkflowHoverHint>
                    </div>
                    <a-divider class="my-1" />

                    <!-- AI 能力 (AI Capabilities) -->
                    <div class="px-3 py-1 text-xs text-gray-400 font-semibold uppercase">
                      AI 能力
                    </div>
                    <div class="workflow-node-picker-grid">
                      <!-- 大语言模型节点 -->
                      <WorkflowHoverHint placement="right">
                        <template #content>
                          <div class="text-xs max-w-[200px]">
                            调用大语言模型，根据输入参数和提示词生成回复
                          </div>
                        </template>
                        <div
                          class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                          @click="() => addNode('llm')"
                        >
                          <a-avatar shape="square" :size="24" class="bg-sky-500 rounded-lg">
                            <icon-language />
                          </a-avatar>
                          <div class="text-gray-700 font-semibold">大语言模型</div>
                        </div>
                      </WorkflowHoverHint>
                      <!-- 知识库检索 -->
                      <WorkflowHoverHint placement="right">
                        <template #content>
                          <div class="text-xs max-w-[200px]">
                            根据输入的参数，在选定的知识库中检索相关片段并召回，返回切片列表。
                          </div>
                        </template>
                        <div
                          class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                          @click="() => addNode('dataset_retrieval')"
                        >
                          <a-avatar shape="square" :size="24" class="bg-violet-500 rounded-lg">
                            <icon-storage />
                          </a-avatar>
                          <div class="text-gray-700 font-semibold">知识库检索</div>
                        </div>
                      </WorkflowHoverHint>
                      <!-- 意图识别节点 -->
                      <WorkflowHoverHint placement="right">
                        <template #content>
                          <div class="text-xs max-w-[200px]">
                            定义用户问题的分类条件，LLM能够根据分类描述执行不同的分支。
                          </div>
                        </template>
                        <div
                          class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                          @click="() => addNode('question_classifier')"
                        >
                          <a-avatar shape="square" :size="24" class="bg-green-700 rounded-lg">
                            <icon-mind-mapping />
                          </a-avatar>
                          <div class="text-gray-700 font-semibold">意图识别</div>
                        </div>
                      </WorkflowHoverHint>
                    </div>
                    <a-divider class="my-1" />

                    <!-- 数据与执行 (Data & Execution) -->
                    <div class="px-3 py-1 text-xs text-gray-400 font-semibold uppercase">
                      数据与执行
                    </div>
                    <div class="workflow-node-picker-grid">
                      <!-- 模板转换 -->
                      <WorkflowHoverHint placement="right">
                        <template #content>
                          <div class="text-xs max-w-[200px]">对多个字符串变量的格式进行处理。</div>
                        </template>
                        <div
                          class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                          @click="() => addNode('template_transform')"
                        >
                          <a-avatar shape="square" :size="24" class="bg-emerald-400 rounded-lg">
                            <icon-branch />
                          </a-avatar>
                          <div class="text-gray-700 font-semibold">模板转换</div>
                        </div>
                      </WorkflowHoverHint>
                      <!-- 变量聚合器 -->
                      <WorkflowHoverHint placement="right">
                        <template #content>
                          <div class="text-xs max-w-[200px]">
                            将多路分支的变量聚合为一个变量，以实现下游节点统一配置。
                          </div>
                        </template>
                        <div
                          class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                          @click="() => addNode('variable_aggregator')"
                        >
                          <a-avatar shape="square" :size="24" class="bg-emerald-400 rounded-lg">
                            <icon-merge />
                          </a-avatar>
                          <div class="text-gray-700 font-semibold">变量聚合器</div>
                        </div>
                      </WorkflowHoverHint>
                      <!-- HTTP请求 -->
                      <WorkflowHoverHint placement="right">
                        <template #content>
                          <div class="text-xs max-w-[200px]">配置外部API服务，并发起请求。</div>
                        </template>
                        <div
                          class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                          @click="() => addNode('http_request')"
                        >
                          <a-avatar shape="square" :size="24" class="bg-rose-500 rounded-lg">
                            <icon-link />
                          </a-avatar>
                          <div class="text-gray-700 font-semibold">HTTP请求</div>
                        </div>
                      </WorkflowHoverHint>
                      <!-- Python代码执行 -->
                      <WorkflowHoverHint placement="right">
                        <template #content>
                          <div class="text-xs max-w-[200px]">
                            编写代码处理输入输出变量来生成返回值。
                          </div>
                        </template>
                        <div
                          class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                          @click="() => addNode('code')"
                        >
                          <a-avatar shape="square" :size="24" class="bg-cyan-500 rounded-lg">
                            <icon-code />
                          </a-avatar>
                          <div class="text-gray-700 font-semibold">Python代码执行</div>
                        </div>
                      </WorkflowHoverHint>
                      <!-- 文档提取器节点 -->
                      <WorkflowHoverHint placement="right">
                        <template #content>
                          <div class="text-xs max-w-[200px]">
                            从上传的文件中提取文本内容，支持PDF、Word、Excel等多种格式
                          </div>
                        </template>
                        <div
                          class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                          @click="() => addNode('document_extractor')"
                        >
                          <a-avatar shape="square" :size="24" class="bg-orange-500 rounded-lg">
                            <icon-file />
                          </a-avatar>
                          <div class="text-gray-700 font-semibold">文档提取器</div>
                        </div>
                      </WorkflowHoverHint>
                      <!-- 字段提取器节点 -->
                      <WorkflowHoverHint placement="right">
                        <template #content>
                          <div class="text-xs max-w-[200px]">
                            从不同格式的数据中提取字段，支持JSON、XML、Text、CSV和Markdown格式
                          </div>
                        </template>
                        <div
                          class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                          @click="() => addNode('field_extractor')"
                        >
                          <a-avatar shape="square" :size="24" class="bg-teal-600 rounded-lg">
                            <icon-filter />
                          </a-avatar>
                          <div class="text-gray-700 font-semibold">字段提取器</div>
                        </div>
                      </WorkflowHoverHint>
                    </div>
                    <a-divider class="my-1" />

                    <!-- 扩展 (Extensions) -->
                    <div class="px-3 py-1 text-xs text-gray-400 font-semibold uppercase">扩展</div>
                    <div class="workflow-node-picker-grid">
                      <!-- 扩展工具 -->
                      <WorkflowHoverHint placement="right">
                        <template #content>
                          <div class="text-xs max-w-[200px]">
                            添加工具广场内或自定义 API 工具，支持能力扩展和复用。
                          </div>
                        </template>
                        <div
                          class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                          @click="() => addNode('tool')"
                        >
                          <a-avatar shape="square" :size="24" class="bg-orange-500 rounded-lg">
                            <icon-tool />
                          </a-avatar>
                          <div class="text-gray-700 font-semibold">扩展工具</div>
                        </div>
                      </WorkflowHoverHint>
                    </div>
                  </div>
                </template>
              </a-trigger>
              <!-- 自适应布局&视口大小 -->
              <div class="flex items-center gap-3">
                <WorkflowHoverHint content="自适应布局">
                  <a-button
                    size="small"
                    type="text"
                    class="!text-gray-700 rounded-lg"
                    @click="() => autoLayout()"
                  >
                    <template #icon>
                      <icon-chat-service />
                    </template>
                  </a-button>
                </WorkflowHoverHint>
                <a-dropdown
                  trigger="hover"
                  @select="
                    (value: any) => {
                      // 调整视口大小并更新视口等级
                      zoomLevel = Number(value)
                      instance.zoomTo(value)
                    }
                  "
                >
                  <a-button size="small" class="!text-gray-700 px-2 rounded-lg gap-1 w-[80px]">
                    {{ (zoomLevel * 100).toFixed(0) }}%
                    <icon-down />
                  </a-button>
                  <template #content>
                    <a-doption v-for="zoom in zoomOptions" :key="zoom.value" :value="zoom.value">
                      {{ zoom.label }}
                    </a-doption>
                  </template>
                </a-dropdown>
              </div>
              <!-- 调试与预览 -->
              <a-button
                type="text"
                size="small"
                class="px-2 rounded-lg"
                @click="openDebug"
              >
                <template #icon>
                  <icon-play-arrow />
                </template>
                调试
              </a-button>
              <a-button
                type="text"
                size="small"
                class="px-2 rounded-lg"
                @click="openModelComparison"
              >
                <template #icon>
                  <icon-swap />
                </template>
                模型对比
              </a-button>
            </a-space>
          </div>
        </panel>
        <div
          v-if="contextualPicker"
          class="fixed z-[100]"
          @mousedown.stop
          @click.stop
          :style="{
            left: `${contextualPicker.clientX + 12}px`,
            top: `${contextualPicker.clientY + 12}px`,
          }"
        >
          <workflow-node-picker
            :scope="contextualPicker.parentId ? 'loop' : 'workflow'"
            @select="handlePickerNodeSelection"
          />
        </div>
        <!-- 调试与预览窗口 -->
        <debug-modal
          :workflow_id="String(route.params?.workflow_id ?? '')"
          v-model:visible="isDebug"
          @debug-success="onDebugSuccess"
        />
        <model-comparison-modal
          v-if="isModelComparison"
          :workflow_id="String(route.params?.workflow_id ?? '')"
          :nodes="modelComparisonNodes"
          v-model:visible="isModelComparison"
          @default-applied="onModelComparisonDefaultChatServicelied"
        />
        <workflow-run-trace-panel
          ref="runTracePanelRef"
          :workflow-id="String(route.params?.workflow_id ?? '')"
        />
        <!-- 节点信息容器 -->
        <div
          v-if="nodeInfoVisible"
          ref="nodeInfoPanelRef"
          class="workflow-node-info-panel absolute top-0 right-0 bottom-0 w-[400px] border-l z-50 bg-white overflow-hidden"
        >
          <!-- 添加复制按钮到标题栏 -->
          <div class="flex items-center justify-between gap-3 p-3 border-b">
            <!-- 标题 -->
            <div class="text-lg font-bold text-gray-700">节点设置</div>
            <!-- 操作按钮区域 -->
            <div class="flex items-center gap-2">
              <!-- 复制按钮 - 只在非start和非end节点显示 -->
              <a-button
                v-if="selectedNode && selectedNode.type !== 'start' && selectedNode.type !== 'end'"
                type="text"
                size="mini"
                class="!text-gray-700"
                @click="copyNode"
              >
                <template #icon>
                  <icon-copy />
                </template>
                复制
              </a-button>
              <!-- 关闭按钮 -->
              <a-button
                type="text"
                size="mini"
                class="!text-gray-700"
                @click="closeNodeInfoPanel"
              >
                <template #icon>
                  <icon-close />
                </template>
              </a-button>
            </div>
          </div>
          <!-- 节点信息组件 -->
          <div class="h-[calc(100%-52px)] overflow-auto">
            <component
              ref="nodeInfoComponentRef"
              :is="selectedNode ? getNodeInfoComponent(selectedNode.type) : null"
              :visible="nodeInfoVisible"
              :node="selectedNode"
              :loading="updateDraftGraphLoading"
              @update:visible="handleNodeInfoVisibilityChange"
              @update-node="onUpdateNode"
            />
          </div>
        </div>
      </vue-flow>
    </div>
  </div>
</template>

<style>
.selected {
  .vue-flow__edge-path {
    @apply !stroke-blue-700;
  }
}

/* 节点配置统一在关闭面板时提交，隐藏各节点表单底部的手动保存按钮。 */
.workflow-node-info-panel form button[type='submit'] {
  display: none;
}

.arco-tree-node.workflow-reference-option-current {
  animation: workflow-reference-option-pulse 1.2s ease-out;
  border-radius: 6px;
  background-color: rgba(37, 99, 235, 0.12);
}

@keyframes workflow-reference-option-pulse {
  0%,
  100% {
    filter: drop-shadow(0 0 0 rgba(37, 99, 235, 0));
  }
  25% {
    filter: drop-shadow(0 0 0.9rem rgba(37, 99, 235, 0.72));
  }
}

.vue-flow__node.workflow-node-newly-added {
  animation: workflow-new-node-pulse 4.8s ease-out;
  filter: drop-shadow(0 0 0.9rem rgba(14, 165, 233, 0.72));
}

.vue-flow__node.workflow-node-newly-added::before {
  content: '刚刚添加';
  position: absolute;
  z-index: 30;
  top: -17px;
  left: 12px;
  padding: 4px 9px;
  border: 1px solid rgba(14, 116, 144, 0.28);
  border-radius: 999px;
  background: linear-gradient(135deg, #ecfeff 0%, #cffafe 100%);
  box-shadow: 0 5px 14px rgba(8, 145, 178, 0.2);
  color: #0e7490;
  font-size: 11px;
  font-weight: 700;
  line-height: 1;
  letter-spacing: 0.04em;
  pointer-events: none;
  white-space: nowrap;
}

.vue-flow__node.workflow-node-newly-added::after {
  content: '';
  position: absolute;
  z-index: 0;
  inset: -7px;
  border: 2px solid rgba(6, 182, 212, 0.72);
  border-radius: 22px;
  pointer-events: none;
}

@keyframes workflow-new-node-pulse {
  0% {
    filter: drop-shadow(0 0 0 rgba(14, 165, 233, 0));
  }
  18% {
    filter: drop-shadow(0 0 1.1rem rgba(14, 165, 233, 0.9));
  }
  48% {
    filter: drop-shadow(0 0 0.55rem rgba(14, 165, 233, 0.55));
  }
  100% {
    filter: drop-shadow(0 0 0 rgba(14, 165, 233, 0));
  }
}

.workflow-canvas-search {
  color: #164e63;
}

.workflow-canvas-search__bar {
  display: flex;
  align-items: center;
  gap: 7px;
  min-height: 42px;
  padding: 5px 7px 5px 11px;
  border: 1px solid rgba(8, 145, 178, 0.28);
  border-radius: 15px;
  background: rgba(255, 255, 255, 0.96);
  box-shadow:
    0 14px 34px rgba(15, 23, 42, 0.16),
    0 2px 7px rgba(8, 145, 178, 0.12);
  backdrop-filter: blur(14px);
}

.workflow-canvas-search__icon {
  flex: 0 0 auto;
  color: #0891b2;
}

.workflow-canvas-search__input {
  min-width: 0;
  flex: 1;
}

.workflow-canvas-search__input .arco-input-wrapper {
  padding: 0;
  border: 0;
  background: transparent;
  box-shadow: none;
}

.workflow-canvas-search__count {
  flex: 0 0 auto;
  min-width: 42px;
  color: #64748b;
  font-size: 11px;
  text-align: center;
  white-space: nowrap;
}

.workflow-canvas-search__nav,
.workflow-canvas-search__close {
  display: inline-flex;
  width: 25px;
  height: 25px;
  flex: 0 0 auto;
  align-items: center;
  justify-content: center;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: #475569;
  cursor: pointer;
  font-size: 16px;
  line-height: 1;
  transition:
    background 140ms ease,
    color 140ms ease;
}

.workflow-canvas-search__nav:hover:not(:disabled),
.workflow-canvas-search__close:hover {
  background: #ecfeff;
  color: #0e7490;
}

.workflow-canvas-search__nav:disabled {
  cursor: not-allowed;
  opacity: 0.32;
}

.workflow-canvas-search__close {
  font-size: 21px;
}

.workflow-canvas-search__results {
  max-height: min(360px, calc(100vh - 150px));
  margin-top: 7px;
  overflow: auto;
  padding: 5px;
  border: 1px solid rgba(148, 163, 184, 0.22);
  border-radius: 15px;
  background: rgba(255, 255, 255, 0.97);
  box-shadow: 0 16px 34px rgba(15, 23, 42, 0.14);
  backdrop-filter: blur(14px);
}

.workflow-canvas-search__result {
  display: grid;
  width: 100%;
  gap: 2px;
  padding: 9px 10px;
  border: 0;
  border-left: 3px solid transparent;
  border-radius: 10px;
  background: transparent;
  color: #334155;
  cursor: pointer;
  text-align: left;
  transition:
    background 140ms ease,
    border-color 140ms ease;
}

.workflow-canvas-search__result:hover,
.workflow-canvas-search__result.is-active {
  border-left-color: #06b6d4;
  background: #ecfeff;
}

.workflow-canvas-search__result-title {
  overflow: hidden;
  color: #0f172a;
  font-size: 12px;
  font-weight: 700;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.workflow-canvas-search__result-type {
  overflow: hidden;
  color: #0e7490;
  font-size: 10px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.workflow-canvas-search__result-snippet {
  overflow: hidden;
  color: #64748b;
  font-size: 11px;
  line-height: 1.45;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.workflow-canvas-search__empty {
  padding: 20px 10px;
  color: #64748b;
  font-size: 12px;
  text-align: center;
}

.vue-flow__node.workflow-search-match {
  outline: 3px solid #f59e0b;
  outline-offset: 7px;
  filter: drop-shadow(0 0 0.9rem rgba(245, 158, 11, 0.7));
  animation: workflow-search-match-pulse 1.8s ease-in-out infinite;
}

@keyframes workflow-search-match-pulse {
  0%,
  100% {
    outline-color: rgba(245, 158, 11, 0.72);
    filter: drop-shadow(0 0 0.35rem rgba(245, 158, 11, 0.42));
  }
  50% {
    outline-color: rgba(234, 88, 12, 1);
    filter: drop-shadow(0 0 0.95rem rgba(245, 158, 11, 0.86));
  }
}
</style>

<style scoped>
.workflow-node-picker-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 2px 4px;
  padding: 0 4px;
}

.workflow-node-picker-grid :deep(.arco-trigger-popup),
.workflow-node-picker-grid :deep(.arco-tooltip-open) {
  min-width: 0;
}

@media (max-width: 440px) {
  .workflow-node-picker-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

/* 循环体是画布上的包裹层：高于背景，低于循环体内部节点。 */
:global(.vue-flow__node.workflow-loop-body) {
  z-index: 0 !important;
}
</style>
