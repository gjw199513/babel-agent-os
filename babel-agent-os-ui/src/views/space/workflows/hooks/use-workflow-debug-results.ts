import { computed, ref } from 'vue'
import { Message } from '@arco-design/web-vue'
import {
  debugWorkflowNode,
  getWorkflowNodeDebugHistories,
} from '@/services/workflow'
import type { WorkflowNodeDebugRecord } from '@/models/workflow'
import { useAccountStore } from '@/stores/account'
import { localCache, LocalCacheNamespace } from '@/utils/local-cache'

export type WorkflowNodeDebugResult = {
  record_id?: string
  status: string
  outputs?: Record<string, any>
  inputs?: Record<string, any>
  error?: string
  latency?: number
  is_pinned?: boolean
}

const nodeDebugResults = ref<Record<string, WorkflowNodeDebugResult>>({})
const pinnedNodeDebugRecords = ref<Record<string, WorkflowNodeDebugRecord>>({})
const nodeDebugHistories = ref<Record<string, WorkflowNodeDebugRecord[]>>({})
const lastDebugInputs = ref<Record<string, any> | null>(null)
const nodeDebugLoading = ref<Record<string, boolean>>({})
const pinnedNodeDebugCount = computed(() => Object.keys(pinnedNodeDebugRecords.value).length)

const recordToResult = (record: WorkflowNodeDebugRecord): WorkflowNodeDebugResult => ({
  record_id: record.id,
  status: record.status,
  inputs: record.inputs,
  outputs: record.outputs,
  error: record.error,
  latency: record.latency,
  is_pinned: record.is_pinned,
})

export const useWorkflowDebugResults = () => {
  const accountStore = useAccountStore()

  const getPinCacheScope = (workflowId: string) => {
    return localCache.createScope({
      accountId: accountStore.account.id || 'anonymous',
      workflowId,
    })
  }

  const getPinCacheKey = (workflowId: string, nodeId: string) => {
    return localCache.createKey({
      accountId: accountStore.account.id || 'anonymous',
      workflowId,
      nodeId,
      resourceType: 'node-debug-pin',
    })
  }

  const normalizePinnedRecord = (record: WorkflowNodeDebugRecord): WorkflowNodeDebugRecord => ({
    ...record,
    is_pinned: true,
  })

  const buildPinnedRecordFromResult = (
    workflowId: string,
    nodeId: string,
    result: WorkflowNodeDebugResult,
  ): WorkflowNodeDebugRecord => ({
    id: result.record_id || `${nodeId}-${Date.now()}`,
    workflow_id: workflowId,
    workflow_result_id: null,
    node_id: nodeId,
    node_type: '',
    node_title: nodeId,
    inputs: result.inputs || {},
    outputs: result.outputs || {},
    status: result.status,
    error: result.error || '',
    latency: Number(result.latency || 0),
    run_scope: 'node',
    run_inputs: result.inputs || {},
    is_pinned: true,
    updated_at: Math.floor(Date.now() / 1000),
    created_at: Math.floor(Date.now() / 1000),
  })

  const clearNodeDebugResults = () => {
    nodeDebugResults.value = {}
  }

  const setNodeDebugResult = (nodeId: string, result: WorkflowNodeDebugResult) => {
    nodeDebugResults.value = {
      ...nodeDebugResults.value,
      [nodeId]: result,
    }
  }

  const setLastDebugInputs = (inputs: Record<string, any>) => {
    lastDebugInputs.value = inputs
  }

  const loadPinnedNodeDebugRecords = async (workflowId: string) => {
    const records = await localCache.list<WorkflowNodeDebugRecord>(
      LocalCacheNamespace.workflowDebug,
      { scopePrefix: getPinCacheScope(workflowId) },
    )
    const pinnedRecords: Record<string, WorkflowNodeDebugRecord> = {}
    const resultRecords: Record<string, WorkflowNodeDebugResult> = {}
    records.forEach((item) => {
      const record = normalizePinnedRecord(item.value)
      pinnedRecords[record.node_id] = record
      resultRecords[record.node_id] = recordToResult(record)
    })
    pinnedNodeDebugRecords.value = pinnedRecords
    nodeDebugResults.value = {
      ...nodeDebugResults.value,
      ...resultRecords,
    }
  }

  const runNodeDebugToHere = async (workflowId: string, nodeId: string) => {
    if (!lastDebugInputs.value) {
      Message.info('请先在工作流调试面板运行一次，节点调试会复用那次输入')
      return null
    }
    try {
      nodeDebugLoading.value = { ...nodeDebugLoading.value, [nodeId]: true }
      const resp = await debugWorkflowNode(workflowId, nodeId, lastDebugInputs.value)
      setNodeDebugResult(nodeId, recordToResult(resp.data))
      await loadNodeDebugHistories(workflowId, nodeId)
      Message.success('节点调试完成')
      return resp.data
    } finally {
      nodeDebugLoading.value = { ...nodeDebugLoading.value, [nodeId]: false }
    }
  }

  const loadNodeDebugHistories = async (workflowId: string, nodeId: string) => {
    const resp = await getWorkflowNodeDebugHistories(workflowId, nodeId)
    nodeDebugHistories.value = {
      ...nodeDebugHistories.value,
      [nodeId]: resp.data,
    }
    return resp.data
  }

  const pinNodeDebugResult = async (workflowId: string, nodeId: string, recordId?: string) => {
    const historyRecord = recordId
      ? nodeDebugHistories.value[nodeId]?.find((record) => record.id === recordId)
      : null
    const currentResult = nodeDebugResults.value[nodeId]
    const nextRecord =
      historyRecord ||
      (currentResult ? buildPinnedRecordFromResult(workflowId, nodeId, currentResult) : null)

    if (!nextRecord) {
      Message.warning('暂无可盯住的节点结果')
      return null
    }

    const record = normalizePinnedRecord(nextRecord)

    await localCache.set<WorkflowNodeDebugRecord>(
      LocalCacheNamespace.workflowDebug,
      getPinCacheKey(workflowId, nodeId),
      record,
      {
        scope: getPinCacheScope(workflowId),
        schemaVersion: 1,
      },
    )
    pinnedNodeDebugRecords.value = {
      ...pinnedNodeDebugRecords.value,
      [nodeId]: record,
    }
    setNodeDebugResult(nodeId, recordToResult(record))
    Message.success(`已盯住节点结果，当前共 ${pinnedNodeDebugCount.value} 个`)
    return record
  }

  const unpinNodeDebugResult = async (workflowId: string, nodeId: string) => {
    await localCache.remove(LocalCacheNamespace.workflowDebug, getPinCacheKey(workflowId, nodeId))
    const nextPinnedRecords = { ...pinnedNodeDebugRecords.value }
    delete nextPinnedRecords[nodeId]
    pinnedNodeDebugRecords.value = nextPinnedRecords
    const current = nodeDebugResults.value[nodeId]
    if (current) {
      setNodeDebugResult(nodeId, { ...current, is_pinned: false })
    }
    Message.success(`已取消盯住，当前共 ${pinnedNodeDebugCount.value} 个`)
  }

  return {
    nodeDebugResults,
    pinnedNodeDebugRecords,
    nodeDebugHistories,
    lastDebugInputs,
    nodeDebugLoading,
    pinnedNodeDebugCount,
    clearNodeDebugResults,
    setNodeDebugResult,
    setLastDebugInputs,
    loadPinnedNodeDebugRecords,
    runNodeDebugToHere,
    loadNodeDebugHistories,
    pinNodeDebugResult,
    unpinNodeDebugResult,
  }
}
