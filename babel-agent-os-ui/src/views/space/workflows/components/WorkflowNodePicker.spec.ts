import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import WorkflowNodePicker from './WorkflowNodePicker.vue'

const mountPicker = (scope: 'workflow' | 'loop' = 'loop') =>
  mount(WorkflowNodePicker, {
    props: { scope },
    global: {
      stubs: {
        'a-divider': true,
        'a-tooltip': { template: '<div><slot /></div>' },
        'icon-loop': true,
      },
    },
  })

describe('WorkflowNodePicker loop scope', () => {
  it('keeps ordinary execution nodes selectable', async () => {
    const wrapper = mountPicker()
    const codeButton = wrapper
      .findAll('button')
      .find((button) => button.text().includes('Python 代码执行'))

    expect(codeButton).toBeDefined()
    expect(codeButton?.attributes('disabled')).toBeUndefined()
    await codeButton?.trigger('click')
    expect(wrapper.emitted('select')).toEqual([['code']])
  })

  it('renders nested loop controls as unavailable and never emits them', async () => {
    const wrapper = mountPicker()
    const loopButton = wrapper.findAll('button').find((button) => button.text().includes('循环体'))
    const iterationButton = wrapper
      .findAll('button')
      .find((button) => button.text().includes('迭代节点'))

    expect(loopButton?.attributes('disabled')).toBeDefined()
    expect(iterationButton?.attributes('disabled')).toBeDefined()
    await loopButton?.trigger('click')
    expect(wrapper.emitted('select')).toBeUndefined()
  })
})

describe('WorkflowNodePicker workflow scope', () => {
  it('hides the unfinished image composer entry without removing the node implementation', () => {
    const wrapper = mountPicker('workflow')

    expect(wrapper.text()).not.toContain('图片排版画板')
    expect(wrapper.findAll('button').some((button) => button.text().includes('图片排版画板'))).toBe(
      false,
    )
  })
})
