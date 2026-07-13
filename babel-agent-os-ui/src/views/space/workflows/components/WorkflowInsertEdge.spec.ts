import { mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'
import WorkflowInsertEdge from './WorkflowInsertEdge.vue'

describe('WorkflowInsertEdge', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('opens a shared picker intent with the exact edge endpoints', async () => {
    const dispatch = vi.spyOn(window, 'dispatchEvent')
    const wrapper = mount(WorkflowInsertEdge, {
      props: {
        id: 'edge-1',
        source: 'source-1',
        sourceHandleId: 'out',
        target: 'target-1',
        targetHandleId: 'in',
        sourceX: 0,
        sourceY: 0,
        targetX: 180,
        targetY: 0,
        sourcePosition: 'right',
        targetPosition: 'left',
        sourceNode: {},
        targetNode: {},
        type: 'insertable',
        markerStart: '',
        markerEnd: '',
        data: {},
        events: {},
      } as any,
      global: {
        stubs: {
          'base-edge': true,
          'edge-label-renderer': { template: '<div><slot /></div>' },
          'icon-plus': true,
        },
      },
    })

    await wrapper.get('button[aria-label="在线路中插入节点"]').trigger('click', { clientX: 120, clientY: 80 })

    expect(dispatch).toHaveBeenCalledWith(expect.objectContaining({
      type: 'workflow:insert-node-on-edge',
      detail: expect.objectContaining({
        source: 'source-1', sourceHandle: 'out', target: 'target-1', targetHandle: 'in',
      }),
    }))
  })

  it('recomputes its SVG path after Vue Flow updates endpoint coordinates', async () => {
    const wrapper = mount(WorkflowInsertEdge, {
      props: {
        id: 'edge-geometry',
        source: 'source-1',
        target: 'target-1',
        sourceX: 100,
        sourceY: 80,
        targetX: 280,
        targetY: 80,
        sourcePosition: 'right',
        targetPosition: 'left',
        sourceNode: {},
        targetNode: {},
        type: 'insertable',
        markerStart: '',
        markerEnd: '',
        data: {},
        events: {},
      } as any,
      global: {
        stubs: {
          'base-edge': { props: ['path'], template: '<path :d="path" />' },
          'edge-label-renderer': { template: '<div><slot /></div>' },
          'icon-plus': true,
        },
      },
    })

    const initialPath = wrapper.find('path').attributes('d')
    await wrapper.setProps({ targetX: 520, targetY: 240 })
    await nextTick()

    expect(wrapper.find('path').attributes('d')).not.toBe(initialPath)
  })
})
