import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import { nextTick } from 'vue'
import VariableBatchEditor from './VariableBatchEditor.vue'
import BooleanValueSelect from './BooleanValueSelect.vue'
import DateValuePicker from './DateValuePicker.vue'

const stubs = {
  'a-button': {
    props: ['type', 'size', 'status'],
    template: '<button @click="$emit(\'click\')"><slot name="icon" /><slot /></button>',
  },
  'a-modal': {
    props: ['visible', 'title'],
    emits: ['before-ok', 'cancel'],
    template:
      '<div v-if="visible" class="test-modal"><slot /><button class="test-save" @click="$emit(\'before-ok\', () => {})">save</button></div>',
  },
  'a-tabs': { props: ['activeKey'], template: '<div><slot /><slot name="extra" /></div>' },
  'a-tab-pane': {
    props: ['title'],
    template: '<div class="test-tab"><slot name="title" /><slot /></div>',
  },
  'a-input': { template: '<input />' },
  'a-select': { template: '<div />' },
  'a-tree-select': { template: '<div />' },
  'a-switch': { template: '<input type="checkbox" />' },
  'a-input-number': { template: '<input type="number" />' },
  'a-textarea': { template: '<textarea />' },
  'a-date-picker': { template: '<input />' },
  'a-checkbox': { template: '<input type="checkbox" />' },
  'a-tag': { template: '<span><slot /></span>' },
  WorkflowHoverHint: { template: '<span><slot /></span>' },
  VariableTypePicker: { template: '<div />' },
  VariableSourceAction: {
    props: ['mode', 'literalLabel', 'referenceLabel'],
    template:
      "<button class=\"variable-source-action\" @click=\"$emit('change', mode === 'ref' ? 'literal' : 'ref')\">{{ mode === 'ref' ? literalLabel : referenceLabel }}</button>",
  },
  'icon-plus': { template: '<span />' },
  'icon-edit': { template: '<span />' },
  'icon-minus-circle': { template: '<span />' },
}

describe('VariableBatchEditor', () => {
  it('opens add tabs and only shows batch editing when fields exist', async () => {
    const wrapper = mount(VariableBatchEditor, {
      props: { fields: [] },
      global: { stubs },
    })

    expect(wrapper.find('.variable-batch-actions__edit').exists()).toBe(false)
    await wrapper.find('.variable-batch-actions__add').trigger('click')
    expect(wrapper.find('.test-modal').exists()).toBe(true)
    expect(wrapper.findAll('.test-tab')).toHaveLength(1)

    await wrapper.find('.variable-batch-editor__add-tab').trigger('click')
    expect(wrapper.findAll('.test-tab').length).toBeGreaterThan(1)
  })

  it('appends added fields instead of replacing existing fields', async () => {
    const wrapper = mount(VariableBatchEditor, {
      props: {
        fields: [{ name: 'existing', type: 'string', content: 'keep me' }],
      },
      global: { stubs },
    })

    await wrapper.find('.variable-batch-actions__add').trigger('click')
    const vm = wrapper.vm as any
    vm.draftFields[0].name = 'new_field'
    await wrapper.find('.test-save').trigger('click')

    expect(wrapper.emitted('update:fields')?.[0]?.[0]).toEqual([
      { name: 'existing', type: 'string', content: 'keep me' },
      { name: 'new_field', type: 'string', content: '', ref: '' },
    ])
  })

  it('keeps field and JSON views synchronized in both directions', async () => {
    const wrapper = mount(VariableBatchEditor, {
      props: {
        fields: [{ name: 'first', type: 'string', content: 'hello' }],
      },
      global: { stubs },
    })

    await wrapper.find('.variable-batch-actions__edit').trigger('click')
    const vm = wrapper.vm as any
    vm.draftFields[0].name = 'renamed'
    await nextTick()
    expect(vm.jsonDraft).toContain('renamed')

    await wrapper.findAll('.variable-batch-editor__mode-tabs button')[1].trigger('click')
    vm.jsonDraft = '[{"name":"from_json","type":"int","content":2}]'
    await nextTick()
    expect(vm.draftFields[0]).toMatchObject({ name: 'from_json', type: 'int', content: 2 })

    await wrapper.findAll('.variable-batch-editor__mode-tabs button')[0].trigger('click')
    expect(wrapper.find('.test-tab').text()).toContain('from_json')
  })

  it('creates a variable-first field when upstream variables are available', async () => {
    const wrapper = mount(VariableBatchEditor, {
      props: {
        fields: [],
        referenceOptions: [{ label: '开始 / user_id', value: 'start/user_id', type: 'string' }],
      },
      global: { stubs },
    })

    await wrapper.find('.variable-batch-actions__add').trigger('click')
    const vm = wrapper.vm as any
    expect(vm.draftFields[0].valueType).toBe('ref')
    expect(wrapper.find('.variable-source-action').text()).toContain('常量')

    await wrapper.find('.variable-source-action').trigger('click')
    expect(vm.draftFields[0].valueType).toBe('literal')
  })

  it('uses an explicit true/false control for boolean defaults', async () => {
    const wrapper = mount(VariableBatchEditor, {
      props: {
        fields: [{ name: 'is_priority', type: 'boolean', content: 'false' }],
      },
      global: { stubs },
    })

    await wrapper.find('.variable-batch-actions__edit').trigger('click')
    const booleanControl = wrapper.findComponent(BooleanValueSelect)
    expect(booleanControl.exists()).toBe(true)
    expect(booleanControl.props('modelValue')).toBe(false)
  })

  it('uses a textarea for Text defaults', async () => {
    const wrapper = mount(VariableBatchEditor, {
      props: {
        fields: [{ name: 'notes', type: 'text', content: 'long text' }],
      },
      global: { stubs },
    })

    await wrapper.find('.variable-batch-actions__edit').trigger('click')
    expect(wrapper.find('textarea').exists()).toBe(true)
  })

  it('uses a date picker for DateTime defaults', async () => {
    const wrapper = mount(VariableBatchEditor, {
      props: {
        fields: [{ name: 'event_at', type: 'datetime', content: '2026-07-18 10:30' }],
      },
      global: { stubs },
    })

    await wrapper.find('.variable-batch-actions__edit').trigger('click')
    expect(wrapper.findComponent(DateValuePicker).props('type')).toBe('datetime')
  })
})
