import { ref } from 'vue'
import type {
  CreateWorkflowRequest,
  GetWorkflowsWithPageResponse,
  UpdateDraftGraphRequest,
  UpdateWorkflowRequest,
} from '@/models/workflow'
import {
  cancelPublishWorkflow,
  createWorkflow,
  debugWorkflow,
  deleteWorkflow,
  getDraftGraph,
  getWorkflow,
  getWorkflowsWithPage,
  publishWorkflow,
  updateDraftGraph,
  updateWorkflow,
} from '@/services/workflow'
import { useRouter } from 'vue-router'
import { Message, Modal } from '@arco-design/web-vue'

// Coze 式投影：后端只持久化一个容器节点与其 parent_id 子节点；前端补出一个
// 独立的 body 子画布节点，使概览节点保持紧凑、局部实现与主流程解耦。
const CONTAINER_TYPES = new Set(['loop_container', 'iteration_container'])
const BODY_TYPES = new Set(['loop_body', 'iteration_body'])
const LEGACY_BODY_BOUNDARY_TYPES = new Set(['loop_start', 'loop_end', 'iteration_start', 'iteration_end'])
const CONTAINER_BODY_OFFSET = 200
const containerBodyId = (ownerId: string) => `container-body:${ownerId}`
const containerBodyType = (ownerType: string) => ownerType === 'iteration_container' ? 'iteration_body' : 'loop_body'
const containerLinkId = (ownerId: string) => `container-link:${ownerId}`
const bodyEntryLinkId = (ownerId: string, nodeId: string) => `container-entry:${ownerId}:${nodeId}`
const bodyExitLinkId = (ownerId: string, nodeId: string) => `container-exit:${ownerId}:${nodeId}`
const isSyntheticContainerEdge = (edge: Record<string, any>) =>
  String(edge.id).startsWith('container-link:')
  || String(edge.id).startsWith('container-entry:')
  || String(edge.id).startsWith('container-exit:')

// 简化的useWorkflow hook，用于结构化服务页面
export function useWorkflow() {
  const workflows = ref<any[]>([])
  const loading = ref(false)

  async function fetchWorkflows(params: { status?: string } = {}) {
    loading.value = true
    try {
      const resp = await getWorkflowsWithPage({
        current_page: 1,
        page_size: 50,
        status: params.status || '',
      })
      workflows.value = resp.data.list
      return resp.data.list
    } catch (error) {
      console.error('获取工作流列表失败', error)
    } finally {
      loading.value = false
    }
  }

  return {
    workflows,
    loading,
    fetchWorkflows,
  }
}

export const useGetWorkflowsWithPage = () => {
  // 1.定义hooks所需数据
  const loading = ref(false)
  const workflows = ref<GetWorkflowsWithPageResponse['data']['list']>([])
  const defaultPaginator = {
    current_page: 1,
    page_size: 20,
    total_page: 0,
    total_record: 0,
  }
  const paginator = ref({ ...defaultPaginator })

  // 2.定义加载数据函数
  const loadWorkflows = async (
    search_word: string = '',
    status: string = '',
    init: boolean = false,
  ) => {
    // 2.1 判断是否是初始化，并检查分页器
    if (init) {
      paginator.value = defaultPaginator
    } else if (paginator.value.current_page > paginator.value.total_page) {
      return
    }

    try {
      // 2.2 调用接口获取响应数据
      loading.value = true
      const resp = await getWorkflowsWithPage({
        current_page: paginator.value.current_page,
        page_size: paginator.value.page_size,
        search_word,
        status,
      })
      const data = resp.data

      // 2.3 更新分页器
      paginator.value = data.paginator

      // 2.4 判断是否存在更多数据
      if (paginator.value.current_page <= paginator.value.total_page) {
        paginator.value.current_page += 1
      }

      // 2.5 判断是追加或者是覆盖数据
      if (init) {
        workflows.value = data.list
      } else {
        workflows.value.push(...data.list)
      }
    } finally {
      loading.value = false
    }
  }

  return { loading, workflows, paginator, loadWorkflows }
}

export const useCreateWorkflow = () => {
  // 1.定义hooks所需数据
  const loading = ref(false)
  const router = useRouter()

  // 2.定义创建工作流处理器
  const handleCreateWorkflow = async (req: CreateWorkflowRequest) => {
    try {
      // 3.调用API接口创建工作流
      loading.value = true
      const resp = await createWorkflow(req)

      // 4.创建成功提示并跳转页面
      Message.success('创建工作流成功')
      await router.push({
        name: 'space-workflows-detail',
        params: {
          workflow_id: resp.data.id,
        },
      })
    } finally {
      loading.value = false
    }
  }

  return { loading, handleCreateWorkflow }
}

export const useUpdateWorkflow = () => {
  // 1.定义hooks所需数据
  const loading = ref(false)

  // 2.定义更新工作流处理器
  const handleUpdateWorkflow = async (workflow_id: string, req: UpdateWorkflowRequest) => {
    try {
      // 3.调用api接口更新工作流
      loading.value = true
      const resp = await updateWorkflow(workflow_id, req)
      Message.success(resp.message)
    } finally {
      loading.value = false
    }
  }

  return { loading, handleUpdateWorkflow }
}

export const useGetWorkflow = () => {
  // 1.定义hooks所需数据
  const loading = ref(false)
  const workflow = ref<Record<string, any>>({})

  // 2.定义或区间数据函数
  const loadWorkflow = async (workflow_id: string) => {
    try {
      // 3.调用API接口获取工作流基础信息
      loading.value = true
      const resp = await getWorkflow(workflow_id)
      workflow.value = resp.data
    } finally {
      loading.value = false
    }
  }

  return { loading, workflow, loadWorkflow }
}

export const useDeleteWorkflow = () => {
  const handleDeleteWorkflow = (workflow_id: string, callback?: () => void) => {
    Modal.warning({
      title: '要删除该工作流吗?',
      content:
        '删除工作流后，发布的WebChatService、开放API以及关联的社交媒体平台均无法使用该工作流，如果需要暂停工作流，可使用取消发布功能。',
      hideCancel: false,
      onOk: async () => {
        try {
          // 1.点击确定后向API接口发起请求
          const resp = await deleteWorkflow(workflow_id)
          Message.success(resp.message)
        } finally {
          // 2.调用callback函数指定回调功能
          callback && callback()
        }
      },
    })
  }

  return { handleDeleteWorkflow }
}

export const useGetDraftGraph = () => {
  // 1.定义hooks所需数据
  const loading = ref(false)
  const nodes = ref<any[]>([])
  const edges = ref<any[]>([])

  // 2.定义加载数据函数
  const loadDraftGraph = async (workflow_id: string) => {
    try {
      // 3.调用api获取数据
      loading.value = true
      const resp = await getDraftGraph(workflow_id)
      const data = resp.data

      // 4. 后端的容器节点在前端投影为“概览节点 + 独立 body 子画布”；body 不写回 DSL。
      const persistedNodes = data.nodes || []
      const legacyBoundaryNodes = persistedNodes.filter((node: any) => LEGACY_BODY_BOUNDARY_TYPES.has(node.node_type))
      const legacyContextByNodeId = new Map(
        legacyBoundaryNodes
          .filter((node: any) => ['loop_start', 'iteration_start'].includes(node.node_type))
          .map((node: any) => [String(node.id), new Set((node.inputs || []).map((item: any) => item.name))]),
      )
      // 升级历史草稿：开始/结束占位节点只在旧 DSL 中存在。显示和下一次保存时
      // 都将其折叠为循环体边界；引用入口变量的子节点改读运行时上下文。
      const drawableNodes = persistedNodes.filter((node: any) => !LEGACY_BODY_BOUNDARY_TYPES.has(node.node_type))
      const bodyNodes = drawableNodes
        .filter((node: any) => CONTAINER_TYPES.has(node.node_type))
        .map((node: any) => ({
          id: containerBodyId(String(node.id)),
          type: containerBodyType(node.node_type),
          position: node.body_position || { x: node.position?.x || 0, y: (node.position?.y || 0) + CONTAINER_BODY_OFFSET },
          style: { width: `${node.canvas_width || 920}px`, height: `${node.canvas_height || 360}px` },
          selectable: true,
          draggable: true,
          data: {
            owner_id: String(node.id),
            owner_type: node.node_type,
            title: node.node_type === 'iteration_container' ? '迭代体' : '循环体',
            canvas_width: node.canvas_width || 920,
            canvas_height: node.canvas_height || 360,
          },
          zIndex: (node.zIndex || 0) - 1,
        }))
      const graphNodes = drawableNodes.map((node: any) => {
        const { id, node_type: type, position, parent_id, canvas_width, canvas_height, ...nodeData } = node
        const parentNode = parent_id ? containerBodyId(String(parent_id)) : undefined
        const inputs = (nodeData.inputs || []).map((input: any) => {
          const refNodeId = String(input.value?.content?.ref_node_id || '')
          const contextNames = legacyContextByNodeId.get(refNodeId)
          if (!contextNames?.has(input.value?.content?.ref_var_name)) return input
          return {
            ...input,
            value: { type: 'generated', content: null },
            meta: { ...(input.meta || {}), runtime_context: input.value.content.ref_var_name },
          }
        })
        return {
          id: String(id),
          type,
          position,
          parentNode,
          extent: parentNode ? 'parent' : undefined,
          expandParent: Boolean(parentNode),
          data: { ...nodeData, inputs, canvas_width, canvas_height },
        }
      })
      // Vue Flow 的 parent 必须先于 child 注册。
      nodes.value = [
        ...graphNodes.filter((node: any) => !node.parentNode),
        ...bodyNodes,
        ...graphNodes.filter((node: any) => node.parentNode),
      ]

      // 6.处理边数据
      const normalEdges = data.edges
        .filter((edge: any) => !legacyBoundaryNodes.some((node: any) => String(node.id) === String(edge.source) || String(node.id) === String(edge.target)))
        .map((edge: any) => {
        // 7.添加动画，并设置边的粗细+颜色
        return {
          ...edge,
          sourceHandle: edge.source_handle_id,
          animated: true,
          style: { strokeWidth: 2, stroke: '#9ca3af' },
        }
      })
      const bodyEdges = bodyNodes.flatMap((body: any) => {
        const childNodes = graphNodes.filter((node: any) => node.parentNode === body.id)
        const childIds = new Set(childNodes.map((node: any) => node.id))
        const childEdges = normalEdges.filter((edge: any) => childIds.has(edge.source) && childIds.has(edge.target))
        const sourceIds = new Set(childEdges.map((edge: any) => edge.source))
        const targetIds = new Set(childEdges.map((edge: any) => edge.target))
        const entry = childNodes.filter((node: any) => !targetIds.has(node.id))
        const exit = childNodes.filter((node: any) => !sourceIds.has(node.id))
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
          ...entry.map((node: any) => ({
            id: bodyEntryLinkId(body.data.owner_id, node.id), source: body.id, target: node.id,
            sourceHandle: 'body-entry', selectable: false, focusable: false, interactionWidth: 0,
            label: contextLabel, labelStyle: { fill: '#0e7490', fontSize: 11 },
            style: { strokeWidth: 2, stroke: '#06b6d4' },
          })),
          ...exit.map((node: any) => ({
            id: bodyExitLinkId(body.data.owner_id, node.id), source: node.id, target: body.id,
            targetHandle: 'body-exit', selectable: false, focusable: false, interactionWidth: 0,
            label: '本轮结果', labelStyle: { fill: '#0e7490', fontSize: 11 },
            style: { strokeWidth: 2, stroke: '#06b6d4' },
          })),
        ]
      })
      edges.value = [...normalEdges, ...bodyEdges]
    } finally {
      loading.value = false
    }
  }

  return { loading, nodes, edges, loadDraftGraph }
}

export const useUpdateDraftGraph = () => {
  // 1.定义hooks所需数据
  const loading = ref(false)

  // 2.定义更新草稿图配置处理器
  const handleUpdateDraftGraph = async (
    workflow_id: string,
    req: UpdateDraftGraphRequest,
    is_notify: boolean = true,
  ) => {
    try {
      // 3.调用api接口更新草稿图配置
      loading.value = true
      const resp = await updateDraftGraph(workflow_id, req)
      is_notify && Message.success(resp.message)
    } finally {
      loading.value = false
    }
  }

  // 3.定义图配置数据转请求数据函数
  const convertGraphToReq = (
    nodes: Record<string, any>[],
    edges: Record<string, any>[],
  ): UpdateDraftGraphRequest => {
    const bodyById = new Map(
      nodes.filter((node) => BODY_TYPES.has(String(node.type)))
        .map((node) => [String(node.id), node]),
    )
    return {
      nodes: nodes
        .filter((node) => !BODY_TYPES.has(String(node.type)) && !LEGACY_BODY_BOUNDARY_TYPES.has(String(node.type)))
        .map((node) => {
        const parentBody = node.parentNode ? bodyById.get(String(node.parentNode)) : undefined
        const isContainer = CONTAINER_TYPES.has(String(node.type))
        return {
          id: node.id,
          node_type: node.type,
          position: node.position,
          parent_id: parentBody?.data?.owner_id || node.data?.parent_id || null,
          canvas_width: isContainer
            ? Number.parseInt(String(node.data?.canvas_width || 920), 10)
            : undefined,
          canvas_height: isContainer
            ? Math.max(240, Number.parseInt(String(node.data?.canvas_height || 360), 10))
            : undefined,
          body_position: isContainer && bodyById.get(containerBodyId(String(node.id)))
            ? bodyById.get(containerBodyId(String(node.id)))?.position
            : undefined,
          ...node.data,
        }
      }),
      edges: edges.filter((edge) => !isSyntheticContainerEdge(edge)).map((edge) => {
        return {
          id: edge.id,
          source: edge.source,
          source_type: edge.source_type,
          // 新增起点连接句柄，实现一个节点有多个连接句柄
          source_handle_id: edge?.source_handle_id || edge?.sourceHandle || null,
          target: edge.target,
          target_type: edge.target_type,
        }
      }),
    }
  }

  return { loading, convertGraphToReq, handleUpdateDraftGraph }
}

export const usePublishWorkflow = () => {
  // 1.定义hooks所需数据
  const loading = ref(false)

  // 2.定义发布工作流处理器
  const handlePublishWorkflow = async (workflow_id: string, callback?: () => void | Promise<void>) => {
    try {
      // 3.调用api接口发布工作流
      loading.value = true
      const resp = await publishWorkflow(workflow_id)
      Message.success(resp.message)
      await callback?.()
    } finally {
      loading.value = false
    }
  }

  return { loading, handlePublishWorkflow }
}

export const useCancelPublishWorkflow = () => {
  // 1.定义hooks所需数据
  const loading = ref(false)

  // 2.定义取消发布处理器
  const handleCancelPublish = async (workflow_id: string) => {
    try {
      // 3.调用api取消发布工作流
      loading.value = true
      const resp = await cancelPublishWorkflow(workflow_id)
      Message.success(resp.message)
    } finally {
      loading.value = false
    }
  }

  return { loading, handleCancelPublish }
}

export const useDebugWorkflow = () => {
  // 1.定义hooks所需数据
  const loading = ref(false)
  const error = ref('')

  // 2.定义调试会话处理器
  const handleDebugWorkflow = async (
    workflow_id: string,
    inputs: Record<string, any>,
    onData: (event_response: Record<string, any>) => void,
  ) => {
    try {
      loading.value = true
      error.value = ''
      const resp = await debugWorkflow(workflow_id, inputs, onData)

      // 2.1 判断响应内容是否存在，如果存在则表示该接口为非流式输出，意味着接口出错
      if (resp !== undefined) {
        error.value = resp['message'] || '工作流运行失败'
        // 显示统一错误提示
        if (resp['message']) {
          // 检查是否包含特定错误信息，如必填参数错误
          if (resp['message'].includes('工作流参数生成出错') ||
            resp['message'].includes('为必填参数')) {
            // 提取更友好的错误信息
            const errorMsg = resp['message'].split('工作流参数生成出错，')[1] || resp['message']
            Message.error(errorMsg)
          } else {
            Message.error(resp['message'])
          }
        }
        return false
      }
      return !error.value
    } catch (err: any) {
      // 捕获并处理其他类型的错误
      const errorMsg = err?.message || '工作流运行失败'
      error.value = errorMsg

      // 显示统一错误提示
      if (!err?.notified) {
        Message.error(errorMsg)
      }
      return false
    } finally {
      loading.value = false
    }
  }

  return { loading, error, handleDebugWorkflow }
}
