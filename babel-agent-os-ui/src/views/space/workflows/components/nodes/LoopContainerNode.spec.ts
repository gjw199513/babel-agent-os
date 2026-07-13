import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { describe, expect, it } from 'vitest'
import LoopContainerNode from './LoopContainerNode.vue'
import ContainerBodyNode from './ContainerBodyNode.vue'

describe('LoopContainerNode', () => {
  it('renders only the compact external overview and keeps its workflow handles', () => {
    const pinia = createPinia()
    setActivePinia(pinia)
    const wrapper = mount(LoopContainerNode, {
      props: {
        id: 'loop-1',
        type: 'loop_container',
        selected: false,
        selectable: true,
        draggable: true,
        connectable: true,
        deletable: true,
        dragging: false,
        resizing: false,
        zIndex: 0,
        events: {},
        position: { x: 0, y: 0 },
        dimensions: { width: 920, height: 540 },
        data: { title: '逐项审核商品', repeat_count: 3, selection_mode: 'max_score' },
      } as any,
      global: {
        plugins: [pinia],
        stubs: {
          'a-avatar': { template: '<span><slot /></span>' },
          'icon-loop': true,
          'workflow-node-debug-result': true,
          Handle: { template: '<i class="vue-flow__handle" />' },
        },
      },
    })

    expect(wrapper.find('.container-overview').text()).toContain('逐项审核商品')
    expect(wrapper.find('.container-overview').text()).toContain('outputs / selected')
    expect(wrapper.find('.container-overview').text()).toContain('循环体')
    expect(wrapper.find('.container-body').exists()).toBe(false)
    expect(wrapper.findAll('.vue-flow__handle')).toHaveLength(3)
  })

  it('renders the local body as an independent canvas node', () => {
    const wrapper = mount(ContainerBodyNode, {
      props: {
        id: 'container-body:loop-1', type: 'loop_body', selected: false, selectable: true,
        draggable: true, connectable: true, deletable: false, dragging: false, resizing: false,
        zIndex: 0, events: {}, position: { x: 0, y: 200 }, dimensions: { width: 920, height: 360 },
        data: { owner_id: 'loop-1', owner_type: 'loop_container' },
      } as any,
      global: {
        stubs: {
          'a-avatar': { template: '<span><slot /></span>' },
          'icon-loop': true,
          Handle: { template: '<i class="vue-flow__handle" />' },
        },
      },
    })

    expect(wrapper.find('.container-body').text()).toContain('循环体')
    expect(wrapper.find('.container-body').text()).toContain('局部子画布')
    expect(wrapper.findAll('.vue-flow__handle')).toHaveLength(3)
  })
})
