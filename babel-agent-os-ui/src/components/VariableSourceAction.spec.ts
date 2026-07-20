import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import VariableSourceAction from './VariableSourceAction.vue'

const stubs = {
  'icon-link': { template: '<span />' },
  'icon-edit': { template: '<span />' },
}

describe('VariableSourceAction', () => {
  it('shows the active source clearly and switches when the other option is clicked', async () => {
    const wrapper = mount(VariableSourceAction, {
      props: { mode: 'ref', literalLabel: '常量', referenceLabel: '变量' },
      global: { stubs },
    })

    const options = wrapper.findAll('.variable-source-action__option')
    expect(options).toHaveLength(2)
    expect(options[0].text()).toBe('变量')
    expect(options[0].classes()).toContain('is-active')
    expect(options[1].classes()).not.toContain('is-active')

    await options[1].trigger('click')
    expect(wrapper.emitted('change')?.[0]).toEqual(['literal'])
  })
})
