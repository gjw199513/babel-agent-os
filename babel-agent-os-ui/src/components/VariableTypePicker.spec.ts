import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import { nextTick } from 'vue'
import VariableTypePicker from './VariableTypePicker.vue'

describe('VariableTypePicker', () => {
  it('opens List as a second-level generic picker', async () => {
    const wrapper = mount(VariableTypePicker, {
      attachTo: document.body,
      props: {
        modelValue: 'string',
        options: [
          { label: 'String', value: 'string' },
          { label: 'Int', value: 'int' },
          { label: 'List String', value: 'list[string]' },
          { label: 'List Object', value: 'list[object]' },
        ],
      },
    })

    await wrapper.find('.variable-type-picker__trigger').trigger('click')
    expect(document.body.querySelector('.variable-type-picker__secondary')).toBeNull()
    await document.body.querySelector<HTMLElement>('.variable-type-picker__option--parent')?.click()
    await nextTick()
    const secondary = () => document.body.querySelector<HTMLElement>('.variable-type-picker__secondary')
    expect(secondary()?.textContent).toContain('String')
    expect(secondary()?.textContent).toContain('Object')

    const objectOption = document.body.querySelectorAll<HTMLElement>(
      '.variable-type-picker__secondary .variable-type-picker__option',
    )[1]
    objectOption.click()
    expect(wrapper.emitted('update:modelValue')?.at(-1)).toEqual(['list[object]'])
    wrapper.unmount()
  })
})
