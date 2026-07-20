import { defineComponent } from 'vue'
import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import WorkbenchAssetVisual from './WorkbenchAssetVisual.vue'

const AAvatarStub = defineComponent({
  name: 'AAvatar',
  props: { imageUrl: { type: String, default: '' } },
  emits: ['error'],
  template: `
    <div data-test="avatar" :data-image-url="imageUrl" @error="$emit('error', $event)">
      <slot />
    </div>
  `,
})

const mountVisual = (props: Record<string, unknown> = {}) =>
  mount(WorkbenchAssetVisual, {
    props: { name: 'Google Search', ...props },
    global: { stubs: { 'a-avatar': AAvatarStub } },
  })

describe('WorkbenchAssetVisual', () => {
  it('generates initials when no image is provided', () => {
    const wrapper = mountVisual()

    expect(wrapper.find('.workbench-asset-visual__initials').text()).toBe('GS')
    expect(wrapper.get('[data-test="avatar"]').attributes('data-image-url')).toBe('')
  })

  it('prefers a user-provided image over generated initials', () => {
    const wrapper = mountVisual({ image: '/uploads/google.png' })

    expect(wrapper.get('[data-test="avatar"]').attributes('data-image-url')).toBe('/uploads/google.png')
    expect(wrapper.find('.workbench-asset-visual__initials').exists()).toBe(false)
  })

  it('maps names to varied deterministic backgrounds with a readable foreground', () => {
    const first = mountVisual({ name: 'Google Search' })
    const second = mountVisual({ name: '图像生成' })
    const firstStyle = first.get('[data-test="avatar"]').attributes('style')
    const secondStyle = second.get('[data-test="avatar"]').attributes('style')

    expect(firstStyle).toContain('--asset-visual-from:')
    expect(firstStyle).toContain('--asset-visual-foreground:')
    expect(secondStyle).not.toBe(firstStyle)
  })

  it('falls back to initials when the provided image fails to load', async () => {
    const wrapper = mountVisual({ image: '/uploads/missing.png' })

    await wrapper.get('[data-test="avatar"]').trigger('error')

    expect(wrapper.get('[data-test="avatar"]').attributes('data-image-url')).toBe('')
    expect(wrapper.find('.workbench-asset-visual__initials').text()).toBe('GS')
  })
})
