<script setup lang="ts">
import { v4 } from 'uuid'
import { computed, markRaw, onMounted, onUnmounted, ref, watch } from 'vue'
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
import HumanInLoopNode from './components/nodes/HumanInLoopNode.vue'
import DocumentExtractorNode from './components/nodes/DocumentExtractorNode.vue'
import FieldExtractorNode from './components/nodes/FieldExtractorNode.vue'
import VariableAggregatorNode from './components/nodes/VariableAggregatorNode.vue'
import ImageComposerNode from './components/nodes/ImageComposerNode.vue'
import DebugModal from './components/DebugModal.vue'
import ModelComparisonModal from './components/ModelComparisonModal.vue'
import WorkflowRunTracePanel from './components/WorkflowRunTracePanel.vue'
import WorkflowNodePicker from './components/WorkflowNodePicker.vue'
import WorkflowInsertEdge from './components/WorkflowInsertEdge.vue'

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
import HumanInLoopNodeInfo from './components/infos/HumanInLoopNodeInfo.vue'
import DocumentExtractorNodeInfo from './components/infos/DocumentExtractorNodeInfo.vue'
import FieldExtractorNodeInfo from './components/infos/FieldExtractorNodeInfo.vue'
import VariableAggregatorNodeInfo from './components/infos/VariableAggregatorNodeInfo.vue'
import ImageComposerNodeInfo from './components/infos/ImageComposerNodeInfo.vue'

import '@vue-flow/core/dist/style.css'
import '@vue-flow/core/dist/theme-default.css'
import '@vue-flow/minimap/dist/style.css'
import { Message } from '@arco-design/web-vue'
import { generateRandomString } from '@/utils/helper'
import IconMerge from '@/components/icons/IconMerge.vue'
import { useWorkflowDebugResults } from './hooks/use-workflow-debug-results'
import { useAccountStore } from '@/stores/account'
import { localCache, LocalCacheNamespace } from '@/utils/local-cache'

// 1.定义页面所需数据
const route = useRoute()
const accountStore = useAccountStore()
const instance = ref<any>(null)
const zoomLevel = ref<number>(1)
const restoredCanvasState = ref<WorkflowCanvasState | null>(null)
let viewportSaveTimer: ReturnType<typeof setTimeout> | null = null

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
// 与 use-workflow.ts 保持一致：概览节点和 body 子画布是两个独立的前端节点。
const CONTAINER_BODY_OFFSET = 200
const CONTAINER_TYPES = new Set(['loop_container', 'iteration_container'])
const BODY_TYPES = new Set(['loop_body', 'iteration_body'])
const containerBodyId = (ownerId: string) => `container-body:${ownerId}`
const containerLinkId = (ownerId: string) => `container-link:${ownerId}`
const bodyEntryLinkId = (ownerId: string, nodeId: string) => `container-entry:${ownerId}:${nodeId}`
const bodyExitLinkId = (ownerId: string, nodeId: string) => `container-exit:${ownerId}:${nodeId}`
const isSyntheticContainerEdge = (edge: Record<string, any>) =>
  String(edge.id).startsWith('container-link:')
  || String(edge.id).startsWith('container-entry:')
  || String(edge.id).startsWith('container-exit:')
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
  human_in_loop: markRaw(HumanInLoopNode),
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
    language_model_config: { runtime_config_id: '', parameters: { temperature: 0, max_tokens: 512 } },
  },
  parameter_extractor: {
    title: '参数提取器',
    description: '从自然语言中提取结构化字段，供条件、循环和代码节点引用。',
    instruction: '',
    language_model_config: { runtime_config_id: '', parameters: { temperature: 0, max_tokens: 512 } },
    inputs: [{ name: 'query', type: 'string', required: true, value: { type: 'ref', content: { ref_node_id: '', ref_var_name: '' } } }],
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
    inputs: [{ name: 'seed', type: 'string', required: true, value: { type: 'literal', content: '' } }],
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
    inputs: [{ name: 'items', type: 'list[object]', required: true, value: { type: 'literal', content: [] } }],
    outputs: [{ name: 'outputs', type: 'list[object]', value: { type: 'generated', content: null } }],
  },
  human_in_loop: {
    title: '人工确认',
    description: '在执行外部写入、发送或删除等操作前等待用户确认',
    prompt: '此操作将产生外部影响，是否继续执行？',
    action_summary: '',
    inputs: [],
    outputs: [
      { name: 'approved', type: 'boolean', value: { type: 'generated', content: null } },
      { name: 'request', type: 'object', value: { type: 'generated', content: null } },
      { name: 'payload', type: 'object', value: { type: 'generated', content: null } },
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
    outputs: [
      { name: 'data', type: 'file', value: { type: 'generated', content: '' } },
    ],
  },
}
const selectedNode = ref<any>(null) // 选择的节点
const runTracePanelRef = ref<InstanceType<typeof WorkflowRunTracePanel> | null>(null)
const isInitializing = ref(true) // 数据是否初始化
const isDebug = ref(false) // 是否处于调试状态
const isModelComparison = ref(false)
const nodeInfoVisible = ref(false) // 节点信息是否显示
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
const pendingConnection = ref<{ nodeId: string; handleId: string | null; handleType?: string } | null>(null)
const connectionWasCompleted = ref(false)
const contextualPicker = ref<{
  mode: 'connection' | 'edge'
  source: string
  sourceHandle?: string | null
  target?: string
  targetHandle?: string | null
  parentId?: string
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
const { clearNodeDebugResults, loadPinnedNodeDebugRecords, pinnedNodeDebugCount } = useWorkflowDebugResults()

// 容器关联线和循环体左右边界线是画布投影，不写回 DSL。它们由真实节点位置
// 计算，因此循环体可独立拖动，连线始终跟随两端，而不会被固定在 y + 200。
const syncContainerBoundaryEdges = () => {
  const persistedEdges = edges.value.filter((edge: any) => !isSyntheticContainerEdge(edge))
  const boundaryEdges = nodes.value
    .filter((node: any) => BODY_TYPES.has(String(node.type)))
    .flatMap((body: any) => {
      const children = nodes.value.filter((node: any) => node.parentNode === body.id)
      const childIds = new Set(children.map((node: any) => node.id))
      const localEdges = persistedEdges.filter((edge: any) => childIds.has(edge.source) && childIds.has(edge.target))
      const sourceIds = new Set(localEdges.map((edge: any) => edge.source))
      const targetIds = new Set(localEdges.map((edge: any) => edge.target))
      const contextLabel = body.data.owner_type === 'iteration_container'
        ? 'item · index'
        : 'seed · index'
      return [
        {
          id: containerLinkId(body.data.owner_id), source: body.data.owner_id, target: body.id,
          sourceHandle: 'container-body', targetHandle: 'container-body',
          selectable: false, focusable: false, interactionWidth: 0,
          style: { strokeWidth: 2, stroke: '#0891b2', strokeDasharray: '5 5' },
        },
        ...children.filter((node: any) => !targetIds.has(node.id)).map((node: any) => ({
          id: bodyEntryLinkId(body.data.owner_id, node.id), source: body.id, target: node.id,
          sourceHandle: 'body-entry', selectable: false, focusable: false, interactionWidth: 0,
          label: contextLabel, labelStyle: { fill: '#0e7490', fontSize: 11 },
          style: { strokeWidth: 2, stroke: '#06b6d4' },
        })),
        ...children.filter((node: any) => !sourceIds.has(node.id)).map((node: any) => ({
          id: bodyExitLinkId(body.data.owner_id, node.id), source: node.id, target: body.id,
          targetHandle: 'body-exit', selectable: false, focusable: false, interactionWidth: 0,
          label: '本轮结果', labelStyle: { fill: '#0e7490', fontSize: 11 },
          style: { strokeWidth: 2, stroke: '#06b6d4' },
        })),
      ]
    })
  const nextEdges = [...persistedEdges, ...boundaryEdges]
  const unchanged = nextEdges.length === edges.value.length
    && nextEdges.every((edge: any, index: number) => edge.id === edges.value[index]?.id)
  if (!unchanged) edges.value = nextEdges
}
const modelComparisonNodes = computed(() => nodes.value.filter((node: any) => {
  const data = node.data || node
  return node.type === 'llm' || node.node_type === 'llm' || data.node_type === 'llm'
}))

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

const refreshWorkflow = async () => {
  await loadWorkflow(String(route.params?.workflow_id ?? ''))
}

const onDebugSuccess = async () => {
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
const autoLayout = () => {
  // 2.1 创建dagre图结构
  const dagreGraph = new dagre.graphlib.Graph()

  // 2.2 设置布局参数
  dagreGraph.setDefaultEdgeLabel(() => ({}))
  dagreGraph.setGraph({
    rankdir: 'LR', // 纵向布局
    align: 'UL', // 左上对齐
    nodesep: 80, // 节点间距
    ranksep: 60, // 层次间距
    edgesep: 10, // 边间距
  })

  // 2.3 深度拷贝nodes和edges对应的数据，避免影响元数据
  const cloneNodes = cloneDeep(nodes.value.filter((node: any) =>
    !node.parentNode && !['loop_body', 'iteration_body'].includes(String(node.type)),
  ))
  const cloneEdges = cloneDeep(edges.value.filter((edge: any) => {
    const source = nodes.value.find((node: any) => node.id === edge.source)
    const target = nodes.value.find((node: any) => node.id === edge.target)
    return !source?.parentNode && !target?.parentNode
      && !['loop_body', 'iteration_body'].includes(String(source?.type))
      && !['loop_body', 'iteration_body'].includes(String(target?.type))
  }))

  // 2.4 将节点添加到图中
  cloneNodes.forEach((node: any) => {
    dagreGraph.setNode(node.id, { width: node.dimensions.width, height: node.dimensions.height })
  })

  // 2.5 将边添加到图中
  cloneEdges.forEach((edge: any) => {
    dagreGraph.setEdge(edge.source, edge.target)
  })

  // 2.6 运行布局算法
  dagre.layout(dagreGraph)

  // 2.7 根据布局结果更新工作流的图结构布局
  const positionedRootNodes = cloneNodes.map((node: any) => {
    const { x, y } = dagreGraph.node(node.id)
    return {
      ...node,
      position: { x, y },
    }
  })
  const positions = new Map(positionedRootNodes.map((node: any) => [node.id, node.position]))
  nodes.value = nodes.value.map((node: any) => {
    if (positions.has(node.id)) return { ...node, position: positions.get(node.id) }
    return node
  })
  syncContainerBoundaryEdges()
}

// 3.定义添加节点处理器
const addNode = (node_type: string, position?: { x: number; y: number }) => {
  // 3.1 检测点击的类型是否为start/end，一个工作流中只允许有一个start和一个node
  if (node_type === 'start') {
    // 3.2 判断在图中是否存在开始节点
    if (allNodes.value.some((node) => node.type === 'start')) {
      Message.error('工作流中只允许有一个开始节点')
      return
    }
  } else if (node_type === 'end') {
    // 3.3 判断在图中是否存在结束节点
    if (allNodes.value.some((node) => node.type === 'end')) {
      Message.error('工作流中只允许有一个结束节点')
      return
    }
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

  const nodePosition = position || { x: xAverage, y: yAverage }

  if (CONTAINER_TYPES.has(node_type)) {
    const containerId = v4()
    const isIteration = node_type === 'iteration_container'
    const bodyId = containerBodyId(containerId)
    const zIndex = Math.max(0, ...nodes.value.map((node) => node.zIndex || 0)) + 1
    const nodeData = cloneDeep(NODE_DATA_MAP[node_type])
    const bodyPosition = { x: nodePosition.x, y: nodePosition.y + CONTAINER_BODY_OFFSET }
    nodes.value.push({
      id: containerId,
      type: node_type,
      position: nodePosition,
      data: { ...nodeData, node_type, title: `${nodeData.title}_${generateRandomString(5)}`, body_position: bodyPosition },
      zIndex,
    })
    nodes.value.push(
      {
        id: bodyId, type: isIteration ? 'iteration_body' : 'loop_body',
        position: bodyPosition,
        style: { width: `${nodeData.canvas_width}px`, height: `${nodeData.canvas_height}px` },
        draggable: true,
        data: {
          owner_id: containerId, owner_type: node_type,
          title: isIteration ? '迭代体' : '循环体',
          canvas_width: nodeData.canvas_width, canvas_height: nodeData.canvas_height,
        },
        zIndex: zIndex - 1,
      },
    )
    syncContainerBoundaryEdges()
    return nodes.value.find((node) => node.id === containerId)
  }

  // 3.5 提取节点数据的默认值
  const node_data = NODE_DATA_MAP[node_type]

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
  nodes.value.push(createdNode)
  return createdNode
}

const createContainerChild = (parentId: string, nodeType: string, position?: { x: number; y: number }) => {
  const parent = nodes.value.find((node) => node.id === parentId && CONTAINER_TYPES.has(String(node.type)))
  const body = nodes.value.find((node) => node.id === containerBodyId(parentId))
  const isIteration = parent?.type === 'iteration_container'
  if (!parent || !body) {
    Message.error(`${isIteration ? '迭代体' : '循环体'}画布缺失，请重新创建`)
    return
  }
  const nodeData = cloneDeep(NODE_DATA_MAP[nodeType])
  if (!nodeData) return
  const childCount = nodes.value.filter((node) => node.parentNode === body.id).length
  const nodeId = v4()
  if (nodeType === 'code') {
    const bodyInputs = isIteration
      ? [
          { name: 'item', type: 'object', value: { type: 'generated', content: null }, meta: { runtime_context: 'item' } },
          { name: 'index', type: 'int', value: { type: 'generated', content: null }, meta: { runtime_context: 'index' } },
        ]
      : [
          { name: 'seed', type: parent.data.inputs?.[0]?.type || 'object', value: { type: 'generated', content: null }, meta: { runtime_context: 'seed' } },
          { name: 'index', type: 'int', value: { type: 'generated', content: null }, meta: { runtime_context: 'index' } },
        ]
    nodeData.code = "def main(params):\n    return {'result': params.get('item'), 'score': params.get('index', 0)}\n"
    if (!isIteration) nodeData.code = "def main(params):\n    return {'result': params.get('seed'), 'score': params.get('index', 0)}\n"
    nodeData.inputs = bodyInputs
    nodeData.outputs = [{ name: 'result', type: 'object', value: { type: 'generated', content: null } }, { name: 'score', type: 'int', value: { type: 'generated', content: 0 } }]
  }
  const createdNode = {
    id: nodeId, type: nodeType, parentNode: body.id, extent: 'parent', expandParent: true,
    position: position || { x: 180 + childCount * 250, y: 128 },
    data: { ...nodeData, node_type: nodeType, title: `${nodeData.title}_${generateRandomString(5)}` },
    zIndex: (parent.zIndex || 0) + 1,
  }
  nodes.value.push(createdNode)
  return { createdNode, parent, body, isIteration }
}

const addContainerChild = (parentId: string, nodeType: string, position?: { x: number; y: number }) => {
  const created = createContainerChild(parentId, nodeType, position)
  if (!created) return
  const { createdNode, body, isIteration } = created
  const childIds = new Set(nodes.value.filter((node) => node.parentNode === body.id && node.id !== createdNode.id).map((node) => node.id))
  const previous = edges.value
    .filter((edge: any) => !isSyntheticContainerEdge(edge) && childIds.has(edge.source) && childIds.has(edge.target))
    .map((edge: any) => edge.source)
  const terminal = [...childIds].find((nodeId) => !previous.includes(nodeId))
  if (terminal) {
    const previousNode = nodes.value.find((node) => node.id === terminal)
    edges.value.push({
      id: v4(), type: 'insertable', source: terminal, source_type: previousNode?.type, source_handle_id: null,
      target: createdNode.id, target_type: nodeType, animated: true, style: { strokeWidth: 2, stroke: '#0891b2' },
    })
  }
  syncContainerBoundaryEdges()
  Message.success(`已添加到${isIteration ? '迭代体' : '循环体'}，请继续配置并连线`)
  return createdNode
}

const getFlowPosition = (clientX: number, clientY: number, parentId?: string) => {
  const flowPosition = instance.value?.screenToFlowCoordinate?.({ x: clientX, y: clientY }) || { x: clientX, y: clientY }
  if (!parentId) return flowPosition
  const parent = nodes.value.find((node) => node.id === parentId)
  if (!parent) return flowPosition
  return {
    x: Math.max(24, flowPosition.x - parent.position.x - 24),
    y: Math.max(88, flowPosition.y - parent.position.y - 24),
  }
}

const connectNodes = (source: string, target: string, parentId?: string, sourceHandle?: string | null, targetHandle?: string | null) => {
  const sourceNode = nodes.value.find((node) => node.id === source)
  const targetNode = nodes.value.find((node) => node.id === target)
  if (!sourceNode || !targetNode || sourceNode.parentNode !== targetNode.parentNode || sourceNode.parentNode !== parentId) {
    Message.error('节点必须在同一画布内连线')
    return
  }
  edges.value.push({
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
  })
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
    newNode = createContainerChild(intent.parentId, nodeType, intent.position)?.createdNode
  } else {
    newNode = addNode(nodeType, intent.position)
  }
  if (!newNode) {
    contextualPicker.value = null
    return
  }

  if (intent.mode === 'edge' && intent.target) {
    edges.value = edges.value.filter((edge) => !(edge.source === intent.source && edge.target === intent.target && edge.sourceHandle === intent.sourceHandle && edge.targetHandle === intent.targetHandle))
    connectNodes(intent.source, newNode.id, intent.parentId, intent.sourceHandle)
    connectNodes(newNode.id, intent.target, intent.parentId, undefined, intent.targetHandle)
  } else {
    const existingOutgoing = edges.value.find((edge) => edge.source === intent.source && edge.sourceHandle === intent.sourceHandle)
    if (existingOutgoing) {
      edges.value = edges.value.filter((edge) => edge.id !== existingOutgoing.id)
      connectNodes(intent.source, newNode.id, intent.parentId, intent.sourceHandle)
      connectNodes(newNode.id, existingOutgoing.target, intent.parentId, undefined, existingOutgoing.targetHandle)
    } else {
      connectNodes(intent.source, newNode.id, intent.parentId, intent.sourceHandle)
    }
  }
  syncContainerBoundaryEdges()
  contextualPicker.value = null
}

const handleInsertNodeOnEdge = (event: Event) => {
  const detail = (event as CustomEvent<{ source: string; sourceHandle?: string | null; target: string; targetHandle?: string | null; clientX: number; clientY: number }>).detail
  if (!detail?.source || !detail.target) return
  const sourceNode = nodes.value.find((node) => node.id === detail.source)
  const targetNode = nodes.value.find((node) => node.id === detail.target)
  if (!sourceNode || !targetNode || sourceNode.parentNode !== targetNode.parentNode) return
  const parentId = sourceNode.parentNode
  openContextualPicker({
    mode: 'edge', source: detail.source, sourceHandle: detail.sourceHandle,
    target: detail.target, targetHandle: detail.targetHandle, parentId,
    position: getFlowPosition(detail.clientX, detail.clientY, parentId),
    clientX: detail.clientX, clientY: detail.clientY,
  })
}

// 定义监听工作流变化事件（涵盖节点+边）
const onChange = () => {
  // 检测是否初始化，如果是则直接中断程序
  if (isInitializing.value) return
  syncContainerBoundaryEdges()

  // 只在普通操作时保存历史，撤销/重做和删除操作会在各自的函数中单独处理
  // if (currentOperation.value === OperationType.NORMAL) {
  //   saveToHistory()
  // }

  // 发起更新图草稿配置
  handleUpdateDraftGraph(
    String(route.params?.workflow_id ?? ''),
    convertGraphToReq(nodes.value, edges.value),
    currentOperation.value === OperationType.DELETE, // 删除操作时标记为需要立即更新
  )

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
      body.style = {
        ...body.style,
        width: `${node_data.canvas_width || cloneNode.data.canvas_width || 920}px`,
        height: `${node_data.canvas_height || cloneNode.data.canvas_height || 360}px`,
      }
      body.data = {
        ...body.data,
        canvas_width: node_data.canvas_width || cloneNode.data.canvas_width || 920,
        canvas_height: node_data.canvas_height || cloneNode.data.canvas_height || 360,
      }
    }
  }

  // 4.3 更新节点
  nodes.value.splice(idx, 1, cloneNode)
  selectedNode.value = cloneNode

  // 4.4 特殊处理ifelse条件节点
  if (nodes.value[idx].type === 'ifelse' && 'classes' in node_data) {
    // 获取所有有效的 handle ID (IF分支第一个条件 + 每个ELIF组第一个条件 + ELSE分支)
    const if_classes = node_data.classes.filter((c: any) => c.branch_type === 'if')
    const elif_classes = node_data.classes.filter((c: any) => c.branch_type === 'elif')

    const elif_groups: Record<string, any[]> = {}
    elif_classes.forEach((cond: any) => {
      const groupIndex = String(cond.group_index)
      if (!elif_groups[groupIndex]) {
        elif_groups[groupIndex] = []
      }
      elif_groups[groupIndex].push(cond)
    })

    const valid_handle_ids = [
      if_classes[0]?.source_handle_id, // IF branch handle (first condition's ID)
      ...Object.values(elif_groups).map((group) => group[0]?.source_handle_id), // Each ELIF group handle (first condition's ID)
      node_data.else_source_handle_id, // ELSE branch handle ID
    ].filter((id) => id != null) // Filter out null/undefined IDs

    const cloneEdges = cloneDeep(edges.value)

    // 循环遍历所有边并剔除无效的边
    for (let i = cloneEdges.length - 1; i >= 0; i--) {
      const edge = cloneEdges[i]
      // If the edge starts from this ifelse node AND its sourceHandle is not in the valid list
      if (
        edge.source === node_data.id &&
        edge.sourceHandle &&
        !valid_handle_ids.includes(edge.sourceHandle)
      ) {
        // 分支被剔除或 handle ID 改变，则删除对应的边信息
        cloneEdges.splice(i, 1)
      }
    }
    edges.value = cloneEdges
  }
  syncContainerBoundaryEdges()

  // 调用API发起更新请求，由于字典嵌套比较深@update有可能无法主动监听
  handleUpdateDraftGraph(
    String(route.params?.workflow_id ?? ''),
    convertGraphToReq(nodes.value, edges.value),
    true,
  )
}

// 复制节点函数
const copyNode = () => {
  // 如果没有选中的节点，则不执行操作
  if (!selectedNode.value) {
    Message.info('请先选择一个节点')
    return
  }

  // 不允许复制开始节点和结束节点
  if (['start', 'end', 'loop_container', 'iteration_container', 'loop_body', 'iteration_body'].includes(String(selectedNode.value.type))) {
    Message.warning('开始、结束和循环容器节点不能直接复制')
    return
  }

  // 深度复制选中的节点数据
  const nodeToCopy = cloneDeep(selectedNode.value)

  // 生成新的ID和随机后缀
  const newNodeId = v4()

  // 计算新节点位置（在原节点的右下角偏移）
  const newPosition = {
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
  nodes.value.push(newNode)

  // 设置新节点为选中状态
  selectedNode.value = newNode

  // 提示用户
  Message.success('节点复制成功')
}

// 删除选中的节点或连线
const deleteSelected = () => {
  if (selectedNode.value) {
    // 不允许删除开始节点
    if (selectedNode.value.type === 'start') {
      Message.warning('工作流开始节点不能被删除')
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
onNodeClick((nodeMouseEvent) => {
  // 点击 body 时回到它的概览节点配置，但保留 body 作为添加节点的作用域。
  const bodyOwnerId = nodeMouseEvent.node.data?.owner_id
  const selected = bodyOwnerId ? nodes.value.find((node) => node.id === bodyOwnerId) || nodeMouseEvent.node : nodeMouseEvent.node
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
  edges.value = edges.value.map((edge: any) => (
    isSyntheticContainerEdge(edge) ? edge : { ...edge, type: 'insertable' }
  ))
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

  isInitializing.value = false
  restoreCanvasSelection()
  restoreViewport()

  // 添加键盘事件监听器
  document.addEventListener('keydown', handleKeyDown)
  window.addEventListener('workflow:insert-node-on-edge', handleInsertNodeOnEdge as EventListener)
})

// 移除键盘事件监听
onUnmounted(() => {
  if (viewportSaveTimer) clearTimeout(viewportSaveTimer)
  document.removeEventListener('keydown', handleKeyDown)
  window.removeEventListener('workflow:insert-node-on-edge', handleInsertNodeOnEdge as EventListener)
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
  // 循环体左右边界是画布投影：连到边界不写入 DSL，随后重建真实展示线。
  if (BODY_TYPES.has(String(source_node?.type)) || BODY_TYPES.has(String(target_node?.type))) {
    syncContainerBoundaryEdges()
    return
  }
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
  const target = event.target as HTMLElement | null
  if (!target?.closest('.vue-flow__pane')) return
  const clientX = 'clientX' in event ? event.clientX : 0
  const clientY = 'clientY' in event ? event.clientY : 0
  const sourceNode = nodes.value.find((node) => node.id === pending.nodeId)
  if (!sourceNode) return
  if (BODY_TYPES.has(String(sourceNode.type)) && pending.handleId === 'body-entry') {
    const ownerId = String(sourceNode.data?.owner_id || '')
    if (!ownerId) return
    openContextualPicker({
      mode: 'connection', source: pending.nodeId, sourceHandle: pending.handleId, parentId: ownerId,
      position: getFlowPosition(clientX, clientY, sourceNode.id), clientX, clientY,
    })
    return
  }
  const parentId = sourceNode.parentNode
  openContextualPicker({
    mode: 'connection', source: pending.nodeId, sourceHandle: pending.handleId, parentId,
    position: getFlowPosition(clientX, clientY, parentId), clientX, clientY,
  })
})

// 工作流面板点击hooks
onPaneClick(() => {
  isDebug.value = false
  selectedNode.value = null
  nodeInfoVisible.value = false
  clearNodeDebugResults()
  selectedLoopContainerId.value = ''
  contextualPicker.value = null
})

// 工作流Edge边点击hooks
onEdgeClick(() => {
  isDebug.value = false
  selectedNode.value = null
  nodeInfoVisible.value = false  // 确保点击连线时关闭节点设置面板
  clearNodeDebugResults()
})

// 工作流节点拖动停止hooks
onNodeDragStop((event: any) => {
  const moved = event?.node
  if (moved && BODY_TYPES.has(String(moved.type))) {
    const owner = nodes.value.find((node) => node.id === moved.data?.owner_id)
    if (owner) owner.data = { ...owner.data, body_position: { ...moved.position } }
  }
  syncContainerBoundaryEdges()
  handleUpdateDraftGraph(
    String(route.params?.workflow_id ?? ''),
    convertGraphToReq(nodes.value, edges.value),
    false,
  )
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
    human_in_loop: markRaw(HumanInLoopNodeInfo),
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
    <div class="h-[77px] flex-shrink-0 bg-white p-4 flex items-center justify-between relative border-b">
      <!-- 左侧工作流信息 -->
      <div class="flex items-center gap-2">
        <!-- 回退按钮 -->
        <router-link :to="{ name: 'space-workflows-list' }">
          <a-button size="mini">
            <template #icon>
              <icon-left />
            </template>
          </a-button>
        </router-link>
        <!-- 工作流容器 -->
        <div class="flex items-center gap-3">
          <!-- 工作流图标 -->
          <a-avatar :size="40" shape="square" class="rounded-lg" :image-url="workflow.icon" />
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
          <!-- 快捷键提示 -->
          <a-tooltip position="bottom">
            <template #content>
              <div class="text-xs">
                <div>
                  选中节点后按 <kbd class="px-1 py-0.5 bg-gray-200 rounded">Ctrl+C</kbd> 或
                  <kbd class="px-1 py-0.5 bg-gray-200 rounded">⌘+C</kbd> 可复制节点
                </div>
                <div class="mt-1">
                  选中节点或连线后按 <kbd class="px-1 py-0.5 bg-gray-200 rounded">Delete</kbd> 或
                  <kbd class="px-1 py-0.5 bg-gray-200 rounded">Backspace</kbd> 可删除
                </div>
                <!-- 注释掉撤销和重做快捷键提示 -->
                <!-- <div class="mt-1">按 <kbd class="px-1 py-0.5 bg-gray-200 rounded">Ctrl+Z</kbd> 或 <kbd class="px-1 py-0.5 bg-gray-200 rounded">⌘+Z</kbd> 可撤销操作</div> -->
                <!-- <div class="mt-1">按 <kbd class="px-1 py-0.5 bg-gray-200 rounded">Ctrl+Shift+Z</kbd> 或 <kbd class="px-1 py-0.5 bg-gray-200 rounded">⌘+Shift+Z</kbd> 可重做操作</div> -->
              </div>
            </template>
            <a-button size="small" class="rounded-lg">
              <template #icon>
                <icon-question-circle />
              </template>
              快捷键
            </a-button>
          </a-tooltip>

          <a-button-group>
            <a-button :loading="publishWorkflowLoading || getWorkflowLoading" type="primary"
              class="!rounded-tl-lg !rounded-bl-lg" @click="
                async () => {
                  await handlePublishWorkflow(String(workflow.id), refreshWorkflow)
                }
              ">
              更新发布
            </a-button>
            <a-dropdown position="br">
              <a-button :disabled="workflow.status !== 'published'" type="primary"
                class="!rounded-tr-lg !rounded-br-lg !w-5">
                <template #icon>
                  <icon-down />
                </template>
              </a-button>
              <template #content>
                <a-doption :disabled="workflow.status !== 'published'" class="!text-red-700" @click="
                  async () => {
                    await handleCancelPublish(String(workflow.id))
                    await loadWorkflow(String(workflow.id))
                  }
                ">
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
      <vue-flow :min-zoom="0.25" :max-zoom="2" :nodes-connectable="true" :nodes-draggable="true" :connection-mode="ConnectionMode.Strict"
        :connection-line-options="{ style: { strokeWidth: 2, stroke: '#9ca3af' } }" :node-types="NOTE_TYPES" :edge-types="EDGE_TYPES"
        v-model:nodes="nodes" v-model:edges="edges" @update:nodes="onChange" @update:edges="onChange"
        :elevate-nodes-on-select="true">
        <!-- 工作流背景 -->
        <background />
        <!-- 迷你地图 -->
        <mini-map class="rounded-xl border border-gray-300 overflow-hidden !left-0 !right-auto" :width="160"
          :height="96" pannable zoomable />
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
                  <workflow-node-picker :scope="selectedLoopContainerId ? 'loop' : 'workflow'" @select="handlePickerNodeSelection" />
                  <div v-if="false" class="workflow-node-picker bg-white border border-gray-200 w-[496px] max-w-[calc(100vw-32px)] shadow rounded-xl overflow-hidden py-2">
                    <!-- 流程控制 (Flow Control) -->
                    <div class="px-3 py-1 text-xs text-gray-400 font-semibold uppercase">
                      流程控制
                    </div>
                    <div class="workflow-node-picker-grid">
                    <!-- 开始节点 -->
                    <a-tooltip position="right" :content-style="{
                      backgroundColor: 'white',
                      padding: '8px 12px',
                      borderRadius: '6px',
                      boxShadow: '0 2px 8px rgba(0, 0, 0, 0.15)',
                      color: '#4B5563',
                    }">
                      <template #content>
                        <div class="text-xs max-w-[200px]">
                          工作流的起始节点，支持定义工作流的起点输入等信息。
                        </div>
                      </template>
                      <div class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                        @click="() => addNode('start')">
                        <a-avatar shape="square" :size="24" class="bg-blue-700 rounded-lg">
                          <icon-home />
                        </a-avatar>
                        <div class="text-gray-700 font-semibold">开始节点</div>
                      </div>
                    </a-tooltip>
                    <!-- 条件分支节点 -->
                    <a-tooltip position="right" :content-style="{
                      backgroundColor: 'white',
                      padding: '8px 12px',
                      borderRadius: '6px',
                      boxShadow: '0 2px 8px rgba(0, 0, 0, 0.15)',
                      color: '#4B5563',
                    }">
                      <template #content>
                        <div class="text-xs max-w-[200px]">根据条件判断执行不同的分支路径。</div>
                      </template>
                      <div class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                        @click="() => addNode('ifelse')">
                        <a-avatar shape="square" :size="24" class="bg-blue-700 rounded-lg">
                          <icon-branch />
                        </a-avatar>
                        <div class="text-gray-700 font-semibold">条件分支</div>
                      </div>
                    </a-tooltip>
                    <a-tooltip position="right" content="在当前工作流内重复执行循环体步骤，可按评分选择最佳结果。">
                      <div class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                        @click="() => addNode('loop_container')">
                        <a-avatar shape="square" :size="24" class="bg-violet-700 rounded-lg"><icon-loop /></a-avatar>
                        <div class="text-gray-700 font-semibold">循环体</div>
                      </div>
                    </a-tooltip>
                    <a-tooltip position="right" content="在发送、写入或删除等外部动作之前要求用户明确确认。">
                      <div class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                        @click="() => addNode('human_in_loop')">
                        <a-avatar shape="square" :size="24" class="bg-amber-600 rounded-lg"><icon-user /></a-avatar>
                        <div class="text-gray-700 font-semibold">人工确认</div>
                      </div>
                    </a-tooltip>
                    <!-- 迭代节点 -->
                    <a-tooltip position="right" :content-style="{
                      backgroundColor: 'white',
                      padding: '8px 12px',
                      borderRadius: '6px',
                      boxShadow: '0 2px 8px rgba(0, 0, 0, 0.15)',
                      color: '#4B5563',
                    }">
                      <template #content>
                        <div class="text-xs max-w-[200px]">
                          传递一个列表型数据，并引用一个工作流完成多轮迭代得到处理后的列表数据。
                        </div>
                      </template>
                      <div class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                        @click="() => addNode('iteration')">
                        <a-avatar shape="square" :size="24" class="bg-pink-700 rounded-lg">
                          <icon-sync />
                        </a-avatar>
                        <div class="text-gray-700 font-semibold">迭代节点</div>
                      </div>
                    </a-tooltip>
                    <!-- 循环节点 -->
                    <a-tooltip position="right" :content-style="{
                      backgroundColor: 'white',
                      padding: '8px 12px',
                      borderRadius: '6px',
                      boxShadow: '0 2px 8px rgba(0, 0, 0, 0.15)',
                      color: '#4B5563',
                    }">
                      <template #content>
                        <div class="text-xs max-w-[200px]">
                          对一个列表进行遍历，对每一项执行循环体内的节点，并将结果聚合输出。
                        </div>
                      </template>
                      <div class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                        @click="() => addNode('loop')">
                        <a-avatar shape="square" :size="24" class="bg-purple-700 rounded-lg">
                          <icon-loop />
                        </a-avatar>
                        <div class="text-gray-700 font-semibold">循环节点</div>
                      </div>
                    </a-tooltip>
                    <!-- 结束节点 -->
                    <a-tooltip position="right" :content-style="{
                      backgroundColor: 'white',
                      padding: '8px 12px',
                      borderRadius: '6px',
                      boxShadow: '0 2px 8px rgba(0, 0, 0, 0.15)',
                      color: '#4B5563',
                    }">
                      <template #content>
                        <div class="text-xs max-w-[200px]">
                          工作流的结束节点，支持定义工作流最终输出的变量等信息。
                        </div>
                      </template>
                      <div class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                        @click="() => addNode('end')">
                        <a-avatar shape="square" :size="24" class="bg-red-700 rounded-lg">
                          <icon-filter />
                        </a-avatar>
                        <div class="text-gray-700 font-semibold">结束节点</div>
                      </div>
                    </a-tooltip>
                    </div>
                    <a-divider class="my-1" />

                    <!-- AI 能力 (AI Capabilities) -->
                    <div class="px-3 py-1 text-xs text-gray-400 font-semibold uppercase">
                      AI 能力
                    </div>
                    <div class="workflow-node-picker-grid">
                    <!-- 大语言模型节点 -->
                    <a-tooltip position="right" :content-style="{
                      backgroundColor: 'white',
                      padding: '8px 12px',
                      borderRadius: '6px',
                      boxShadow: '0 2px 8px rgba(0, 0, 0, 0.15)',
                      color: '#4B5563',
                    }">
                      <template #content>
                        <div class="text-xs max-w-[200px]">
                          调用大语言模型，根据输入参数和提示词生成回复
                        </div>
                      </template>
                      <div class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                        @click="() => addNode('llm')">
                        <a-avatar shape="square" :size="24" class="bg-sky-500 rounded-lg">
                          <icon-language />
                        </a-avatar>
                        <div class="text-gray-700 font-semibold">大语言模型</div>
                      </div>
                    </a-tooltip>
                    <!-- 知识库检索 -->
                    <a-tooltip position="right" :content-style="{
                      backgroundColor: 'white',
                      padding: '8px 12px',
                      borderRadius: '6px',
                      boxShadow: '0 2px 8px rgba(0, 0, 0, 0.15)',
                      color: '#4B5563',
                    }">
                      <template #content>
                        <div class="text-xs max-w-[200px]">
                          根据输入的参数，在选定的知识库中检索相关片段并召回，返回切片列表。
                        </div>
                      </template>
                      <div class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                        @click="() => addNode('dataset_retrieval')">
                        <a-avatar shape="square" :size="24" class="bg-violet-500 rounded-lg">
                          <icon-storage />
                        </a-avatar>
                        <div class="text-gray-700 font-semibold">知识库检索</div>
                      </div>
                    </a-tooltip>
                    <!-- 意图识别节点 -->
                    <a-tooltip position="right" :content-style="{
                      backgroundColor: 'white',
                      padding: '8px 12px',
                      borderRadius: '6px',
                      boxShadow: '0 2px 8px rgba(0, 0, 0, 0.15)',
                      color: '#4B5563',
                    }">
                      <template #content>
                        <div class="text-xs max-w-[200px]">
                          定义用户问题的分类条件，LLM能够根据分类描述执行不同的分支。
                        </div>
                      </template>
                      <div class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                        @click="() => addNode('question_classifier')">
                        <a-avatar shape="square" :size="24" class="bg-green-700 rounded-lg">
                          <icon-mind-mapping />
                        </a-avatar>
                        <div class="text-gray-700 font-semibold">意图识别</div>
                      </div>
                    </a-tooltip>
                    </div>
                    <a-divider class="my-1" />

                    <!-- 数据与执行 (Data & Execution) -->
                    <div class="px-3 py-1 text-xs text-gray-400 font-semibold uppercase">
                      数据与执行
                    </div>
                    <div class="workflow-node-picker-grid">
                    <!-- 模板转换 -->
                    <a-tooltip position="right" :content-style="{
                      backgroundColor: 'white',
                      padding: '8px 12px',
                      borderRadius: '6px',
                      boxShadow: '0 2px 8px rgba(0, 0, 0, 0.15)',
                      color: '#4B5563',
                    }">
                      <template #content>
                        <div class="text-xs max-w-[200px]">对多个字符串变量的格式进行处理。</div>
                      </template>
                      <div class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                        @click="() => addNode('template_transform')">
                        <a-avatar shape="square" :size="24" class="bg-emerald-400 rounded-lg">
                          <icon-branch />
                        </a-avatar>
                        <div class="text-gray-700 font-semibold">模板转换</div>
                      </div>
                    </a-tooltip>
                    <!-- 变量聚合器 -->
                    <a-tooltip position="right" :content-style="{
                      backgroundColor: 'white',
                      padding: '8px 12px',
                      borderRadius: '6px',
                      boxShadow: '0 2px 8px rgba(0, 0, 0, 0.15)',
                      color: '#4B5563',
                    }">
                      <template #content>
                        <div class="text-xs max-w-[200px]">
                          将多路分支的变量聚合为一个变量，以实现下游节点统一配置。
                        </div>
                      </template>
                      <div class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                        @click="() => addNode('variable_aggregator')">
                        <a-avatar shape="square" :size="24" class="bg-emerald-400 rounded-lg">
                          <icon-merge />
                        </a-avatar>
                        <div class="text-gray-700 font-semibold">变量聚合器</div>
                      </div>
                    </a-tooltip>
                    <!-- HTTP请求 -->
                    <a-tooltip position="right" :content-style="{
                      backgroundColor: 'white',
                      padding: '8px 12px',
                      borderRadius: '6px',
                      boxShadow: '0 2px 8px rgba(0, 0, 0, 0.15)',
                      color: '#4B5563',
                    }">
                      <template #content>
                        <div class="text-xs max-w-[200px]">配置外部API服务，并发起请求。</div>
                      </template>
                      <div class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                        @click="() => addNode('http_request')">
                        <a-avatar shape="square" :size="24" class="bg-rose-500 rounded-lg">
                          <icon-link />
                        </a-avatar>
                        <div class="text-gray-700 font-semibold">HTTP请求</div>
                      </div>
                    </a-tooltip>
                    <!-- Python代码执行 -->
                    <a-tooltip position="right" :content-style="{
                      backgroundColor: 'white',
                      padding: '8px 12px',
                      borderRadius: '6px',
                      boxShadow: '0 2px 8px rgba(0, 0, 0, 0.15)',
                      color: '#4B5563',
                    }">
                      <template #content>
                        <div class="text-xs max-w-[200px]">
                          编写代码处理输入输出变量来生成返回值。
                        </div>
                      </template>
                      <div class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                        @click="() => addNode('code')">
                        <a-avatar shape="square" :size="24" class="bg-cyan-500 rounded-lg">
                          <icon-code />
                        </a-avatar>
                        <div class="text-gray-700 font-semibold">Python代码执行</div>
                      </div>
                    </a-tooltip>
                    <!-- 文档提取器节点 -->
                    <a-tooltip position="right" :content-style="{
                      backgroundColor: 'white',
                      padding: '8px 12px',
                      borderRadius: '6px',
                      boxShadow: '0 2px 8px rgba(0, 0, 0, 0.15)',
                      color: '#4B5563',
                    }">
                      <template #content>
                        <div class="text-xs max-w-[200px]">
                          从上传的文件中提取文本内容，支持PDF、Word、Excel等多种格式
                        </div>
                      </template>
                      <div class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                        @click="() => addNode('document_extractor')">
                        <a-avatar shape="square" :size="24" class="bg-orange-500 rounded-lg">
                          <icon-file />
                        </a-avatar>
                        <div class="text-gray-700 font-semibold">文档提取器</div>
                      </div>
                    </a-tooltip>
                    <!-- 字段提取器节点 -->
                    <a-tooltip position="right" :content-style="{
                      backgroundColor: 'white',
                      padding: '8px 12px',
                      borderRadius: '6px',
                      boxShadow: '0 2px 8px rgba(0, 0, 0, 0.15)',
                      color: '#4B5563',
                    }">
                      <template #content>
                        <div class="text-xs max-w-[200px]">
                          从不同格式的数据中提取字段，支持JSON、XML、Text、CSV和Markdown格式
                        </div>
                      </template>
                      <div class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                        @click="() => addNode('field_extractor')">
                        <a-avatar shape="square" :size="24" class="bg-teal-600 rounded-lg">
                          <icon-filter />
                        </a-avatar>
                        <div class="text-gray-700 font-semibold">字段提取器</div>
                      </div>
                    </a-tooltip>
                    </div>
                    <a-divider class="my-1" />

                    <!-- 特殊节点 (Special Nodes) -->
                    <div class="px-3 py-1 text-xs text-gray-400 font-semibold uppercase">
                      特殊节点
                    </div>
                    <div class="workflow-node-picker-grid">
                    <a-tooltip position="right" :content-style="{
                      backgroundColor: 'white',
                      padding: '8px 12px',
                      borderRadius: '6px',
                      boxShadow: '0 2px 8px rgba(0, 0, 0, 0.15)',
                      color: '#4B5563',
                    }">
                      <template #content>
                        <div class="text-xs max-w-[200px]">
                          打开工作流内置画板，拼接图片、文字和色块，并输出画板工程数据。
                        </div>
                      </template>
                      <div class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                        @click="() => addNode('image_composer')">
                        <a-avatar shape="square" :size="24" class="bg-fuchsia-500 rounded-lg">
                          <icon-image />
                        </a-avatar>
                        <div class="text-gray-700 font-semibold">图片排版画板</div>
                      </div>
                    </a-tooltip>
                    </div>
                    <a-divider class="my-1" />

                    <!-- 扩展 (Extensions) -->
                    <div class="px-3 py-1 text-xs text-gray-400 font-semibold uppercase">扩展</div>
                    <div class="workflow-node-picker-grid">
                    <!-- 扩展工具 -->
                    <a-tooltip position="right" :content-style="{
                      backgroundColor: 'white',
                      padding: '8px 12px',
                      borderRadius: '6px',
                      boxShadow: '0 2px 8px rgba(0, 0, 0, 0.15)',
                      color: '#4B5563',
                    }">
                      <template #content>
                        <div class="text-xs max-w-[200px]">
                          添加工具广场内或自定义 API 工具，支持能力扩展和复用。
                        </div>
                      </template>
                      <div class="flex items-center px-3 py-2 gap-2 cursor-pointer hover:bg-gray-50"
                        @click="() => addNode('tool')">
                        <a-avatar shape="square" :size="24" class="bg-orange-500 rounded-lg">
                          <icon-tool />
                        </a-avatar>
                        <div class="text-gray-700 font-semibold">扩展工具</div>
                      </div>
                    </a-tooltip>
                    </div>
                  </div>
                </template>
              </a-trigger>
              <!-- 自适应布局&视口大小 -->
              <div class="flex items-center gap-3">
                <a-tooltip content="自适应布局">
                  <a-button size="small" type="text" class="!text-gray-700 rounded-lg" @click="() => autoLayout()">
                    <template #icon>
                      <icon-chat-service />
                    </template>
                  </a-button>
                </a-tooltip>
                <a-dropdown trigger="hover" @select="
                  (value: any) => {
                    // 调整视口大小并更新视口等级
                    zoomLevel = Number(value)
                    instance.zoomTo(value)
                  }
                ">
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
              <a-button type="text" size="small" class="px-2 rounded-lg" @click="
                () => {
                  // 清空当前选中节点并设置调试模式
                  selectedNode = null
                  isDebug = true
                  nodeInfoVisible = false
                }
              ">
                <template #icon>
                  <icon-play-arrow />
                </template>
                调试
              </a-button>
              <a-button type="text" size="small" class="px-2 rounded-lg" @click="
                () => {
                  selectedNode = null
                  isModelComparison = true
                  nodeInfoVisible = false
                  isDebug = false
                }
              ">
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
          :style="{ left: `${contextualPicker.clientX + 12}px`, top: `${contextualPicker.clientY + 12}px` }"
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
        <div v-if="nodeInfoVisible"
          class="absolute top-0 right-0 bottom-0 w-[400px] border-l z-50 bg-white overflow-hidden">
          <!-- 添加复制按钮到标题栏 -->
          <div class="flex items-center justify-between gap-3 p-3 border-b">
            <!-- 标题 -->
            <div class="text-lg font-bold text-gray-700">节点设置</div>
            <!-- 操作按钮区域 -->
            <div class="flex items-center gap-2">
              <!-- 复制按钮 - 只在非start和非end节点显示 -->
              <a-button v-if="selectedNode && selectedNode.type !== 'start' && selectedNode.type !== 'end'" type="text"
                size="mini" class="!text-gray-700" @click="copyNode">
                <template #icon>
                  <icon-copy />
                </template>
                复制
              </a-button>
              <!-- 关闭按钮 -->
              <a-button type="text" size="mini" class="!text-gray-700" @click="nodeInfoVisible = false">
                <template #icon>
                  <icon-close />
                </template>
              </a-button>
            </div>
          </div>
          <!-- 节点信息组件 -->
          <div class="h-[calc(100%-52px)] overflow-auto">
            <component :is="selectedNode ? getNodeInfoComponent(selectedNode.type) : null" :visible="nodeInfoVisible"
              :node="selectedNode" :loading="updateDraftGraphLoading" @update:visible="nodeInfoVisible = $event"
              @update-node="onUpdateNode" />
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

/* 确保Vue Flow节点按zIndex正确堆叠 */
.vue-flow__node {
  z-index: auto !important;
}

/* 添加新的CSS规则确保节点根据zIndex属性正确堆叠 */
:deep(.vue-flow__node) {
  z-index: auto !important;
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

/* 全局样式，修复节点堆叠问题 */
:global(.vue-flow__node) {
  z-index: auto !important;
}
</style>
