import { mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import { describe, expect, it } from 'vitest'
import PythonCodeEditor from './PythonCodeEditor.vue'

describe('PythonCodeEditor', () => {
  it('opens as a full-screen editor and applies edited code explicitly', async () => {
    const wrapper = mount(PythonCodeEditor, {
      props: { visible: true, code: 'def main(params):\n    return params' },
    })
    await nextTick()

    expect(wrapper.find('.python-code-editor-modal').exists()).toBe(true)
    expect(wrapper.text()).toContain('Python')

    await wrapper.find('.python-code-editor-modal__apply').trigger('click')

    expect(wrapper.emitted('update:code')?.[0]).toEqual(['def main(params):\n    return params'])
    expect(wrapper.emitted('update:visible')?.[0]).toEqual([false])
    wrapper.unmount()
  })

  it('keeps cancellation from changing the code value', async () => {
    const wrapper = mount(PythonCodeEditor, {
      props: { visible: true, code: 'def main(params):\n    return params' },
    })
    await nextTick()

    await wrapper.find('.python-code-editor-modal__close').trigger('click')

    expect(wrapper.emitted('update:code')).toBeUndefined()
    expect(wrapper.emitted('update:visible')?.[0]).toEqual([false])
    wrapper.unmount()
  })

  it('surfaces Python parser errors in the editor status', async () => {
    const wrapper = mount(PythonCodeEditor, {
      props: { visible: true, code: 'def main(params)\n    return params' },
    })
    await nextTick()
    await nextTick()

    expect(wrapper.text()).toContain('个语法问题')
    wrapper.unmount()
  })
})
