import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import DateValuePicker from './DateValuePicker.vue'

const DatePickerStub = {
  props: ['modelValue', 'format', 'valueFormat', 'showTime', 'size'],
  template:
    '<button class="date-picker" @click="$emit(\'update:model-value\', new Date(\'2026-07-18T10:30:00\'))">pick</button>',
}

describe('DateValuePicker', () => {
  it('normalizes legacy values and emits the Date format as a string', async () => {
    const wrapper = mount(DateValuePicker, {
      props: { modelValue: '2026-07-18T10:30:00', type: 'datetime' },
      global: { stubs: { 'a-date-picker': DatePickerStub } },
    })

    const picker = wrapper.findComponent(DatePickerStub)
    expect(picker.props('modelValue')).toBe('2026-07-18 10:30')
    expect(picker.props('showTime')).toBe(true)
    expect(picker.props('valueFormat')).toBe('YYYY-MM-DD HH:mm')

    await picker.trigger('click')
    expect(wrapper.emitted('update:modelValue')?.at(-1)).toEqual(['2026-07-18 10:30'])
  })
})
