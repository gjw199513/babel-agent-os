import { beforeEach, describe, expect, it, vi } from 'vitest'

const { getDraftGraphMock } = vi.hoisted(() => ({
  getDraftGraphMock: vi.fn(),
}))

vi.mock('@/services/workflow', () => ({
  getDraftGraph: getDraftGraphMock,
}))

vi.mock('@arco-design/web-vue', () => ({
  Message: { success: vi.fn() },
  Modal: { warning: vi.fn() },
}))

import { useGetDraftGraph, useUpdateDraftGraph } from './use-workflow'

const containerId = '11111111-1111-4111-8111-111111111111'
const childId = '22222222-2222-4222-8222-222222222222'

const createPersistedGraph = (containerType: 'loop_container' | 'iteration_container') => ({
  nodes: [
    {
      id: containerId,
      node_type: containerType,
      title: '逐项处理',
      position: { x: 100, y: 80 },
      body_position: { x: 120, y: 300 },
      canvas_width: 700,
      canvas_height: 420,
      inputs: [],
      outputs: [],
    },
    {
      id: childId,
      node_type: 'code',
      title: '处理单项',
      position: { x: 48, y: 96 },
      parent_id: containerId,
      inputs: [],
      outputs: [],
    },
  ],
  edges: [],
})

describe.each([
  { containerType: 'loop_container' as const, bodyType: 'loop_body' },
  { containerType: 'iteration_container' as const, bodyType: 'iteration_body' },
])('$containerType persistence', ({ containerType, bodyType }) => {
  beforeEach(() => {
    getDraftGraphMock.mockReset()
    getDraftGraphMock.mockResolvedValue({ data: createPersistedGraph(containerType) })
  })

  it('restores the body frame and child ownership after refresh', async () => {
    const { nodes, loadDraftGraph } = useGetDraftGraph()

    await loadDraftGraph('workflow-id')

    const body = nodes.value.find((node) => node.id === `container-body:${containerId}`)
    const child = nodes.value.find((node) => node.id === childId)
    expect(body).toMatchObject({
      type: bodyType,
      position: { x: 120, y: 300 },
      style: { width: '700px', height: '420px' },
    })
    expect(child).toMatchObject({
      parentNode: `container-body:${containerId}`,
      data: { parent_id: containerId },
    })
  })

  it('keeps body position and child ownership in a transient Vue Flow snapshot', async () => {
    const { nodes, loadDraftGraph } = useGetDraftGraph()
    const { convertGraphToReq } = useUpdateDraftGraph()
    await loadDraftGraph('workflow-id')

    const transientNodes = nodes.value
      .filter((node) => node.id !== `container-body:${containerId}`)
      .map((node) =>
        node.id === childId
          ? { ...node, data: { ...node.data, parent_id: undefined } }
          : node,
      )
    const request = convertGraphToReq(transientNodes, [])

    expect(request.nodes.find((node) => node.id === containerId)?.body_position).toEqual({
      x: 120,
      y: 300,
    })
    expect(request.nodes.find((node) => node.id === childId)?.parent_id).toBe(containerId)
  })

  it('serializes the final container and body coordinates from auto layout', async () => {
    const { nodes, loadDraftGraph } = useGetDraftGraph()
    const { convertGraphToReq } = useUpdateDraftGraph()
    await loadDraftGraph('workflow-id')

    const autoLaidOutNodes = nodes.value.map((node) => {
      if (node.id === containerId) return { ...node, position: { x: 520, y: 180 } }
      if (node.id === `container-body:${containerId}`) {
        return { ...node, position: { x: 420, y: 336 } }
      }
      return node
    })
    const request = convertGraphToReq(autoLaidOutNodes, [])
    const container = request.nodes.find((node) => node.id === containerId)

    expect(container?.position).toEqual({ x: 520, y: 180 })
    expect(container?.body_position).toEqual({ x: 420, y: 336 })
  })
})
