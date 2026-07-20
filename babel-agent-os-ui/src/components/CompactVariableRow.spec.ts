import { mount } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'
import { nextTick } from 'vue'
import CompactVariableRow from './CompactVariableRow.vue'
import DateValuePicker from './DateValuePicker.vue'

const stubs = {
  'a-button': { template: '<button><slot name="icon" /><slot /></button>' },
  'a-modal': {
    props: ['visible', 'title'],
    template: '<div v-if="visible" class="test-modal"><slot /><slot name="footer" /></div>',
  },
  'a-input': {
    inheritAttrs: false,
    props: ['modelValue', 'size', 'placeholder'],
    template: '<input />',
  },
  'a-select': {
    inheritAttrs: false,
    props: [
      'modelValue',
      'size',
      'options',
      'allowSearch',
      'allowClear',
      'tagNowrap',
      'placeholder',
    ],
    template: '<select />',
  },
  'a-tree-select': {
    inheritAttrs: false,
    props: ['modelValue', 'size', 'data', 'allowSearch', 'allowClear', 'placeholder'],
    template: '<select />',
  },
  'a-tag': { template: '<span><slot /></span>' },
  'a-checkbox': { template: '<input type="checkbox" />' },
  'a-switch': { template: '<input type="checkbox" />' },
  'a-input-tag': { template: '<input />' },
  'a-input-number': { template: '<input type="number" />' },
  'a-textarea': { template: '<textarea />' },
  'a-date-picker': { template: '<input />' },
  WorkflowHoverHint: { template: '<span><slot /></span>' },
  StructuredValueEditor: {
    props: ['field', 'modelValue'],
    template: '<div class="test-structured-editor" />',
  },
  VariableTypePicker: { template: '<div />' },
  VariableSourceAction: {
    props: ['mode', 'literalLabel', 'referenceLabel'],
    template:
      "<button class=\"variable-source-action\" @click=\"$emit('change', mode === 'ref' ? 'literal' : 'ref')\">{{ mode === 'ref' ? literalLabel : referenceLabel }}</button>",
  },
  'icon-edit': { template: '<span />' },
  'icon-link': { template: '<span />' },
  'icon-down': { template: '<span />' },
  'icon-expand': { template: '<span />' },
  'icon-branch': { template: '<span />' },
  'icon-minus-circle': { template: '<span />' },
  'icon-drag-dot-vertical': { template: '<span />' },
}

const mountRow = (modelValue: Record<string, any>) =>
  mount(CompactVariableRow, {
    props: {
      modelValue,
      typeOptions: [{ label: 'STRING', value: 'string' }],
      referenceOptions: [{ label: '开始 / input', value: 'start/input' }],
      modeField: 'type',
      typeField: 'type',
      literalField: 'content',
      refField: 'ref',
    },
    global: { stubs },
  })

const mountDeclarationRow = (modelValue: Record<string, any>) =>
  mount(CompactVariableRow, {
    props: {
      modelValue,
      variant: 'declaration',
      typeOptions: [
        { label: 'String', value: 'string' },
        { label: 'Object', value: 'object' },
        { label: 'List Object', value: 'list[object]' },
      ],
      literalField: 'default_content',
      referenceOptions: [],
      modeField: 'valueType',
      typeField: 'type',
    },
    global: { stubs },
  })

describe('CompactVariableRow modal editing', () => {
  it('keeps the row compact and opens the editor modal', async () => {
    const wrapper = mountRow({ name: 'rawText', type: 'string', content: '保留的常量', ref: '' })

    expect(wrapper.findAll('.compact-variable-mode')).toHaveLength(0)
    expect(wrapper.find('.compact-variable-summary-name__primary').text()).toBe('rawText')
    expect(wrapper.find('.compact-variable-type-tag').text()).toContain('String')

    await wrapper.find('.compact-variable-edit').trigger('click')
    expect(wrapper.find('.compact-variable-editor').exists()).toBe(true)
  })

  it('normalizes reference options for Arco TreeSelect and keeps the stored path', async () => {
    const wrapper = mountRow({
      name: 'risk_score',
      type: 'ref',
      original_type: 'float',
      ref: 'start/risk_score',
      content: null,
    })
    await wrapper.setProps({ editMode: 'inline' })
    const tree = wrapper.findComponent(stubs['a-tree-select'])
    const data = tree.props('data') as any[]
    expect(data[0]).toMatchObject({ key: 'start/input', title: '开始 / input' })
    expect(tree.props('modelValue')).toBe('start/risk_score')
  })

  it('locates the referenced source when selecting a variable', async () => {
    const option = document.createElement('div')
    option.className = 'arco-tree-node'
    option.dataset.key = 'start/input'
    option.scrollIntoView = vi.fn()
    document.body.appendChild(option)
    const wrapper = mountRow({
      name: 'risk_score',
      type: 'ref',
      original_type: 'float',
      ref: 'start/input',
      content: null,
    })
    await wrapper.setProps({ editMode: 'inline' })

    const tree = wrapper.findComponent(stubs['a-tree-select'])
    await tree.vm.$emit('change', 'start/input')
    await nextTick()

    expect(option.scrollIntoView).toHaveBeenCalledWith({ block: 'nearest', behavior: 'smooth' })
    expect(option.classList.contains('workflow-reference-option-current')).toBe(true)

    await tree.vm.$emit('popup-visible-change', true)
    await nextTick()
    expect(option.scrollIntoView).toHaveBeenCalledTimes(2)
    option.remove()
  })

  it('keeps variables as the default source for an empty inline value and exposes constants as an action', async () => {
    const wrapper = mountRow({ name: 'user_id', type: 'string', content: '', ref: '' })
    await wrapper.setProps({ editMode: 'inline' })

    expect(wrapper.find('.variable-source-action').text()).toContain('常量')
    expect(wrapper.findComponent(stubs['a-tree-select']).exists()).toBe(true)

    await wrapper.find('.variable-source-action').trigger('click')
    expect(wrapper.emitted('update:modelValue')?.at(-1)?.[0]).toMatchObject({
      type: 'string',
      content: '',
    })
  })

  it('uses the structured editor for Start-node Object defaults', async () => {
    const wrapper = mountDeclarationRow({
      name: 'customer',
      type: 'object',
      default_content: '{"name":"Alice"}',
      properties: { name: { type: 'string' } },
    })

    await wrapper.find('.compact-variable-edit').trigger('click')
    const defaultToggle = wrapper.find('.compact-variable-structured-default__toggle')
    expect(defaultToggle.exists()).toBe(true)
    expect(defaultToggle.text()).toContain('已填写 1 个字段')
    expect(wrapper.findComponent(stubs.StructuredValueEditor).exists()).toBe(false)

    await defaultToggle.trigger('click')
    const structuredEditor = wrapper.findComponent(stubs.StructuredValueEditor)
    expect(structuredEditor.exists()).toBe(true)
    expect(structuredEditor.props('modelValue')).toEqual({ name: 'Alice' })
    expect(structuredEditor.props('field')).toMatchObject({
      type: 'object',
      properties: { name: { type: 'string' } },
    })
  })

  it('uses a textarea for Text values in both inline and modal editing', async () => {
    const inline = mountRow({ name: 'notes', type: 'text', content: 'long text', ref: '' })
    await inline.setProps({ editMode: 'inline' })
    expect(inline.find('.compact-variable-text').exists()).toBe(true)

    const modal = mountDeclarationRow({
      name: 'notes',
      type: 'text',
      default_content: 'long text',
    })
    await modal.find('.compact-variable-edit').trigger('click')
    expect(modal.find('.compact-variable-editor textarea').exists()).toBe(true)
  })

  it('uses a date picker for Date defaults', async () => {
    const modal = mountDeclarationRow({
      name: 'event_date',
      type: 'date',
      default_content: '2026-07-18',
    })
    await modal.find('.compact-variable-edit').trigger('click')
    expect(modal.findComponent(DateValuePicker).props('type')).toBe('date')
  })
})
