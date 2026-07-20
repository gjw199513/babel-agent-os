import { mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import { describe, expect, it } from 'vitest'
import VariableReferenceTextarea from './VariableReferenceTextarea.vue'

const referenceOptions = [
  {
    label: '开始',
    isGroup: true,
    options: [
      { label: 'request_text', value: 'start/request_text' },
      { label: 'payload', value: 'start/payload' },
    ],
  },
]

const setEditorValue = async (wrapper: ReturnType<typeof mount>, value: string) => {
  const editor = wrapper.find('.variable-reference-editor__input')
  editor.element.textContent = value
  await editor.trigger('input')
}

describe('VariableReferenceTextarea', () => {
  it('opens current-node variable suggestions after typing two braces', async () => {
    const wrapper = mount(VariableReferenceTextarea, {
      props: { modelValue: '客户请求：', referenceOptions },
    })
    await setEditorValue(wrapper, '客户请求：{{')
    await nextTick()

    expect(wrapper.find('.variable-reference-editor__suggestions').exists()).toBe(true)
    expect(wrapper.findAll('.variable-reference-editor__suggestion')).toHaveLength(2)
  })

  it('filters suggestions and inserts plain template text', async () => {
    const wrapper = mount(VariableReferenceTextarea, {
      props: { modelValue: '{{', referenceOptions },
    })
    const editor = wrapper.find('.variable-reference-editor__input')

    await editor.trigger('focus')
    await setEditorValue(wrapper, '{{pay')
    await nextTick()
    await wrapper.find('.variable-reference-editor__suggestion').trigger('click')

    expect(wrapper.emitted('update:modelValue')?.at(-1)).toEqual(['{{ payload }}'])
    await editor.trigger('blur')
    await wrapper.setProps({ modelValue: '{{ payload }}' })
    await nextTick()
    expect(wrapper.find('.variable-reference-editor__token').text()).toBe('{{ payload }}')
  })

  it('marks unknown references without changing the submitted string', async () => {
    const wrapper = mount(VariableReferenceTextarea, {
      props: { modelValue: '结果：{{ missing }}', referenceOptions },
    })

    await nextTick()

    expect(wrapper.find('.variable-reference-editor__token.is-unknown').text()).toBe(
      '{{ missing }}',
    )
    expect(wrapper.find('.variable-reference-editor__input').element.textContent).toBe(
      '结果：{{ missing }}',
    )
  })

  it('keeps variable highlighting in the editable surface so bindings remain visible', async () => {
    const wrapper = mount(VariableReferenceTextarea, {
      props: { modelValue: '{{ request_text }}\n{{ payload }}', referenceOptions },
    })
    const editor = wrapper.find('.variable-reference-editor__input')

    await editor.trigger('focus')

    expect(wrapper.classes()).toContain('is-focused')
    expect(wrapper.find('.variable-reference-editor__token').exists()).toBe(true)
    expect(wrapper.find('.variable-reference-editor__hint').text()).toContain(
      '可直接编辑双括号内容',
    )
    expect(editor.element.textContent).toBe('{{ request_text }}\n{{ payload }}')
  })

  it('keeps the usage hint below the editable surface and explains keyboard selection', () => {
    const wrapper = mount(VariableReferenceTextarea, {
      props: { modelValue: '{{ request_text }}\n{{ payload }}', referenceOptions },
    })

    expect(
      wrapper.find('.variable-reference-editor__surface .variable-reference-editor__hint').exists(),
    ).toBe(false)
    expect(wrapper.find('.variable-reference-editor__hint').text()).toContain('↑↓ 切换')
    expect(wrapper.find('.variable-reference-editor__hint').text()).toContain('Enter 确认')
  })
})
