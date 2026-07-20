import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import StructuredValueEditor from './StructuredValueEditor.vue'

const stubs = {
  'a-button': {
    emits: ['click'],
    template: '<button @click="$emit(\'click\', $event)"><slot name="icon" /><slot /></button>',
  },
  'a-textarea': { template: '<textarea />' },
  'a-input': { template: '<input />' },
  'a-input-number': { template: '<input type="number" />' },
  'a-input-tag': { template: '<input />' },
  'a-select': { inheritAttrs: false, template: '<select />' },
  'a-switch': { template: '<input type="checkbox" />' },
  'a-date-picker': { template: '<input />' },
  WorkflowHoverHint: { template: '<span><slot /></span>' },
  'icon-plus': { template: '<span />' },
  'icon-minus-circle': { template: '<span />' },
}

const mountEditor = (field: Record<string, any>, modelValue: any) =>
  mount(StructuredValueEditor, {
    props: { field, modelValue },
    global: { stubs },
  })

describe('StructuredValueEditor', () => {
  it('renders an object schema as field inputs', () => {
    const wrapper = mountEditor(
      {
        name: 'customer',
        type: 'Object',
        properties: {
          name: { type: 'string', description: '客户名称' },
        },
      },
      { name: 'Alice' },
    )

    expect(wrapper.find('.structured-flat-field').exists()).toBe(true)
    expect(wrapper.find('.structured-flat-field__name').text()).toBe('name')
    expect(wrapper.find('.structured-flat-field__description').text()).toBe('客户名称')
  })

  it('renders list object items with the object schema', () => {
    const wrapper = mountEditor(
      {
        name: 'contacts',
        type: 'list[object]',
        properties: {
          email: { type: 'string' },
        },
      },
      [{ email: 'a@example.com' }],
    )

    expect(wrapper.find('.structured-list-item').exists()).toBe(true)
    expect(wrapper.find('.structured-list-item .structured-flat-field__name').text()).toBe('email')
  })

  it('keeps an object in field mode when it has no schema', async () => {
    const wrapper = mountEditor({ name: 'payload', type: 'object' }, {})

    expect(wrapper.find('.structured-generic-fields').exists()).toBe(true)
    expect(wrapper.find('.structured-generic-fields .structured-empty').text()).toContain(
      '还没有添加字段',
    )
    expect(wrapper.find('.structured-json-input').exists()).toBe(false)

    await wrapper.find('[aria-label="添加字段"]').trigger('click')
    expect(wrapper.emitted('update:modelValue')?.at(-1)).toEqual([{ field_1: '' }])
  })

  it('keeps a list object in item mode when it has no schema', () => {
    const wrapper = mountEditor({ name: 'contacts', type: 'list[object]' }, [{}])

    expect(wrapper.find('.structured-list-item').exists()).toBe(true)
    expect(wrapper.find('.structured-generic-fields__add').exists()).toBe(true)
    expect(wrapper.find('.structured-json-input').exists()).toBe(false)
  })

  it('gives an empty list object a visible add-object action', () => {
    const wrapper = mountEditor({ name: 'contacts', type: 'list[object]' }, [])

    expect(wrapper.find('.structured-empty--list').text()).toContain('还没有添加对象')
    expect(wrapper.find('.structured-empty__action').text()).toContain('添加第一个对象')
  })

  it('can add another object after the first list item exists', async () => {
    const wrapper = mountEditor({ name: 'contacts', type: 'list[object]' }, [{}])

    expect(wrapper.find('.structured-list-add').text()).toContain('添加新对象')
    await wrapper.find('.structured-list-add').trigger('click')
    expect(wrapper.emitted('update:modelValue')?.at(-1)).toEqual([[{}, {}]])
  })
})
