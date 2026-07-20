import { beforeEach, describe, expect, it, vi } from 'vitest'

import {
  recordWorkflowContainerDebug,
  summarizeWorkflowContainerNodes,
  workflowContainerDebugStorageKey,
} from './workflow-container-debug'

const containerId = '11111111-1111-4111-8111-111111111111'
const bodyId = `container-body:${containerId}`
const childId = '22222222-2222-4222-8222-222222222222'

const createCanvasNodes = (containerType: 'loop_container' | 'iteration_container') => [
  {
    id: containerId,
    type: containerType,
    position: { x: 100, y: 80 },
    data: { body_position: { x: 100, y: 254 }, canvas_width: 700, canvas_height: 420 },
  },
  {
    id: bodyId,
    type: containerType === 'loop_container' ? 'loop_body' : 'iteration_body',
    position: { x: 100, y: 254 },
    style: { width: '700px', height: '420px' },
    data: { owner_id: containerId },
  },
  {
    id: childId,
    type: 'code',
    position: { x: 48, y: 96 },
    parentNode: bodyId,
    data: {
      parent_id: containerId,
      title: '不应进入日志',
      code: 'secret business code',
    },
  },
]

describe('workflow container debug logging', () => {
  beforeEach(() => {
    localStorage.clear()
    sessionStorage.clear()
    delete (window as any).__WORKFLOW_CONTAINER_DEBUG__
    vi.restoreAllMocks()
  })

  it.each(['loop_container', 'iteration_container'] as const)(
    'summarizes %s ownership and geometry without business content',
    (containerType) => {
      const summary = summarizeWorkflowContainerNodes(createCanvasNodes(containerType))

      expect(summary.issues).toEqual([])
      expect(summary.nodes).toHaveLength(3)
      expect(JSON.stringify(summary)).not.toContain('secret business code')
      expect(JSON.stringify(summary)).not.toContain('不应进入日志')
    },
  )

  it('reports missing body and mismatched child ownership', () => {
    const nodes = createCanvasNodes('loop_container')
      .filter((node) => node.id !== bodyId)
      .map((node) =>
        node.id === childId ? { ...node, data: { ...node.data, parent_id: 'wrong-owner' } } : node,
      )
    const summary = summarizeWorkflowContainerNodes(nodes)

    expect(summary.issues).toContain(`missing-body:${containerId}`)
    expect(summary.issues).toContain(`parent-mismatch:${childId}:${containerId}:wrong-owner`)
  })

  it('keeps the log sequence across a refresh-like global reset', () => {
    const infoSpy = vi.spyOn(console, 'info').mockImplementation(() => undefined)
    localStorage.setItem(workflowContainerDebugStorageKey, '1')
    recordWorkflowContainerDebug('before-refresh', { phase: 1 }, 'workflow-id')

    delete (window as any).__WORKFLOW_CONTAINER_DEBUG__
    recordWorkflowContainerDebug('after-refresh', { phase: 2 }, 'workflow-id')

    const api = (window as any).__WORKFLOW_CONTAINER_DEBUG__
    expect(api.logs.map((entry: any) => [entry.sequence, entry.event])).toEqual([
      [1, 'before-refresh'],
      [2, 'after-refresh'],
    ])
    expect(JSON.parse(api.export())).toHaveLength(2)
    expect(infoSpy).toHaveBeenCalledTimes(2)
  })

  it('does nothing while the debug switch is disabled', () => {
    const infoSpy = vi.spyOn(console, 'info').mockImplementation(() => undefined)

    recordWorkflowContainerDebug('disabled')

    expect((window as any).__WORKFLOW_CONTAINER_DEBUG__).toBeUndefined()
    expect(sessionStorage.length).toBe(0)
    expect(infoSpy).not.toHaveBeenCalled()
  })
})
