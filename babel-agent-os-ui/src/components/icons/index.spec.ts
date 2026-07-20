import { createApp, defineComponent } from 'vue'
import ArcoVue from '@arco-design/web-vue'
import ArcoVueIcon from '@arco-design/web-vue/es/icon'
import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import CustomIcons, { IconDelete } from './index'

const arcoNameCollisions = [
  ['icon-file-audio', 'IconFileAudio'],
  ['icon-video-camera', 'IconVideoCamera'],
  ['icon-file', 'IconFile'],
  ['icon-image', 'IconImage'],
  ['icon-code-block', 'IconCodeBlock'],
  ['icon-delete', 'IconDelete'],
  ['icon-upload', 'IconUpload'],
  ['icon-exclamation-circle', 'IconExclamationCircle'],
  ['icon-empty', 'IconEmpty'],
  ['icon-tool', 'IconTool'],
  ['icon-home', 'IconHome'],
] as const

describe('custom icon registration', () => {
  it('does not shadow Arco functional icon names', () => {
    const app = createApp(defineComponent({ template: '<div />' }))
    app.use(ArcoVueIcon)

    const arcoComponents = new Map(
      arcoNameCollisions.map(([customName, arcoName]) => {
        expect(app.component(customName)).toBeUndefined()
        expect(app.component(arcoName)).toBeDefined()
        return [arcoName, app.component(arcoName)]
      }),
    )

    app.use(CustomIcons)

    arcoNameCollisions.forEach(([customName, arcoName]) => {
      expect(app.component(customName)).toBeUndefined()
      expect(app.component(arcoName)).toBe(arcoComponents.get(arcoName))
    })
    expect(app.component('babel-icon-delete')).toBe(IconDelete)
    expect(app.component('icon-flow-chart')).toBeDefined()
  })

  it('renders the standard Arco delete icon inside icon buttons', () => {
    const wrapper = mount(
      defineComponent({
        template: `
          <a-button type="text" size="mini" aria-label="delete">
            <template #icon><icon-delete /></template>
          </a-button>
        `,
      }),
      {
        global: {
          plugins: [ArcoVue, ArcoVueIcon, CustomIcons],
        },
      },
    )

    expect(wrapper.get('svg').classes()).toContain('arco-icon')
    expect(wrapper.find('.arco-btn-icon').element).toBeTruthy()
  })
})
