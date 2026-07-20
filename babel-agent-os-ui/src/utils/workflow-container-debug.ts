const DEBUG_STORAGE_KEY = 'workflow:container-debug'
const DEBUG_SESSION_KEY = 'workflow:container-debug:logs'
const DEBUG_GLOBAL_KEY = '__WORKFLOW_CONTAINER_DEBUG__'
const BODY_ID_PREFIX = 'container-body:'
const CONTAINER_TYPES = new Set(['loop_container', 'iteration_container'])
const BODY_TYPES = new Set(['loop_body', 'iteration_body'])
const MAX_LOG_ENTRIES = 400

type WorkflowContainerDebugEntry = {
  sequence: number
  timestamp: string
  event: string
  workflowId?: string
  details?: Record<string, unknown>
}

type WorkflowContainerDebugApi = {
  enabled: true
  logs: WorkflowContainerDebugEntry[]
  clear: () => void
  export: () => string
}

const getNodeType = (node: Record<string, any>) =>
  String(node.type || node.node_type || node.data?.node_type || '')

const getPosition = (position: unknown) => {
  const value = position as Record<string, unknown> | undefined
  return {
    x: Number(value?.x),
    y: Number(value?.y),
  }
}

const isFinitePosition = (position: { x: number; y: number }) =>
  Number.isFinite(position.x) && Number.isFinite(position.y)

const getDebugApi = (): WorkflowContainerDebugApi | null => {
  if (typeof window === 'undefined') return null
  const debugWindow = window as unknown as Record<string, any>
  const current = debugWindow[DEBUG_GLOBAL_KEY] as WorkflowContainerDebugApi | undefined
  if (current?.enabled && Array.isArray(current.logs)) return current

  let logs: WorkflowContainerDebugEntry[] = []
  try {
    const savedLogs = JSON.parse(window.sessionStorage.getItem(DEBUG_SESSION_KEY) || '[]')
    if (Array.isArray(savedLogs)) logs = savedLogs.slice(-MAX_LOG_ENTRIES)
  } catch {
    logs = []
  }
  const api: WorkflowContainerDebugApi = {
    enabled: true,
    logs,
    clear: () => {
      logs.splice(0, logs.length)
      window.sessionStorage.removeItem(DEBUG_SESSION_KEY)
    },
    export: () => JSON.stringify(logs, null, 2),
  }
  debugWindow[DEBUG_GLOBAL_KEY] = api
  return api
}

export const isWorkflowContainerDebugEnabled = () => {
  if (typeof window === 'undefined') return false
  try {
    return window.localStorage.getItem(DEBUG_STORAGE_KEY) === '1'
  } catch {
    return false
  }
}

export const summarizeWorkflowContainerNodes = (
  nodes: Record<string, any>[],
  options: { expectSyntheticBodies?: boolean } = {},
) => {
  const containerIds = new Set(
    nodes
      .filter((node) => CONTAINER_TYPES.has(getNodeType(node)))
      .map((node) => String(node.id)),
  )
  const relatedNodes = nodes.filter((node) => {
    const type = getNodeType(node)
    const parentNode = String(node.parentNode || '')
    const dataParentId = String(node.data?.parent_id || node.parent_id || '')
    return (
      CONTAINER_TYPES.has(type) ||
      BODY_TYPES.has(type) ||
      parentNode.startsWith(BODY_ID_PREFIX) ||
      containerIds.has(dataParentId)
    )
  })
  const summaries = relatedNodes.map((node) => {
    const type = getNodeType(node)
    const position = getPosition(node.position)
    return {
      id: String(node.id),
      type,
      position,
      parentNode: node.parentNode ? String(node.parentNode) : null,
      dataParentId: node.data?.parent_id || node.parent_id || null,
      ownerId: node.data?.owner_id || null,
      bodyPosition: node.data?.body_position || node.body_position || null,
      canvasWidth: node.data?.canvas_width || node.canvas_width || null,
      canvasHeight: node.data?.canvas_height || node.canvas_height || null,
      styleWidth: node.style?.width || null,
      styleHeight: node.style?.height || null,
      measuredWidth: node.dimensions?.width || null,
      measuredHeight: node.dimensions?.height || null,
      dragging: Boolean(node.dragging),
      selected: Boolean(node.selected),
      positionValid: isFinitePosition(position),
    }
  })
  const summaryById = new Map(summaries.map((node) => [node.id, node]))
  const issues: string[] = []

  summaries.forEach((node) => {
    if (!node.positionValid) issues.push(`invalid-position:${node.id}`)
    if (
      options.expectSyntheticBodies !== false &&
      CONTAINER_TYPES.has(node.type) &&
      !summaryById.has(`${BODY_ID_PREFIX}${node.id}`)
    ) {
      issues.push(`missing-body:${node.id}`)
    }
    if (BODY_TYPES.has(node.type) && !summaryById.has(String(node.ownerId || ''))) {
      issues.push(`missing-owner:${node.id}`)
    }
    if (node.parentNode?.startsWith(BODY_ID_PREFIX)) {
      const ownerId = node.parentNode.slice(BODY_ID_PREFIX.length)
      if (String(node.dataParentId || '') !== ownerId) {
        issues.push(`parent-mismatch:${node.id}:${ownerId}:${String(node.dataParentId || '')}`)
      }
    }
  })

  return { nodes: summaries, issues }
}

export const recordWorkflowContainerDebug = (
  event: string,
  details: Record<string, unknown> = {},
  workflowId?: string,
) => {
  if (!isWorkflowContainerDebugEnabled()) return
  const api = getDebugApi()
  if (!api) return

  const entry: WorkflowContainerDebugEntry = {
    sequence: (api.logs.at(-1)?.sequence || 0) + 1,
    timestamp: new Date().toISOString(),
    event,
    workflowId,
    details,
  }
  api.logs.push(entry)
  if (api.logs.length > MAX_LOG_ENTRIES) {
    api.logs.splice(0, api.logs.length - MAX_LOG_ENTRIES)
  }
  try {
    window.sessionStorage.setItem(DEBUG_SESSION_KEY, JSON.stringify(api.logs))
  } catch {
    // 浏览器禁用会话存储时仍保留控制台日志，不影响编辑器主流程。
  }
  console.info(`[WorkflowContainerDebug] ${event}`, entry)
}

export const workflowContainerDebugStorageKey = DEBUG_STORAGE_KEY
