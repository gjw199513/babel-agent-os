import { defineComponent, nextTick } from 'vue'
import { mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const { route, routerPush } = vi.hoisted(() => ({
  route: { path: '/space/workflows', query: { search_word: 'existing' } },
  routerPush: vi.fn(),
}))

vi.mock('vue-router', async (importOriginal) => {
  const actual = await importOriginal<typeof import('vue-router')>()
  return {
    ...actual,
    useRoute: () => route,
    useRouter: () => ({ push: routerPush }),
  }
})

import WorkbenchListToolbar from './WorkbenchListToolbar.vue'

const InputSearchStub = defineComponent({
  name: 'InputSearchStub',
  props: { modelValue: { type: String, default: '' } },
  emits: ['update:modelValue', 'search', 'press-enter', 'clear'],
  template: '<input :value="modelValue" @input="$emit(\'update:modelValue\', $event.target.value)" />',
})

const mountToolbar = () =>
  mount(WorkbenchListToolbar, {
    props: {
      assetType: 'workflow',
      assets: [],
      routeSearch: true,
    },
    global: {
      stubs: {
        'a-input-search': InputSearchStub,
        AssetCategoryBar: true,
      },
    },
  })

describe('WorkbenchListToolbar route search', () => {
  beforeEach(() => {
    route.path = '/space/workflows'
    route.query = { search_word: 'existing' }
    routerPush.mockReset()
  })

  it('keeps the typed query until it is submitted', async () => {
    const wrapper = mountToolbar()
    const input = wrapper.find('input')

    await input.setValue('next query')

    expect((input.element as HTMLInputElement).value).toBe('next query')
    expect(routerPush).not.toHaveBeenCalled()
  })

  it('submits with Enter and removes the query when cleared', async () => {
    const wrapper = mountToolbar()
    const input = wrapper.find('input')
    const search = wrapper.findComponent(InputSearchStub)

    await input.setValue('next query')
    search.vm.$emit('press-enter')
    await nextTick()

    expect(routerPush).toHaveBeenCalledWith({
      path: '/space/workflows',
      query: { search_word: 'next query' },
    })

    search.vm.$emit('clear')
    await nextTick()

    expect(routerPush).toHaveBeenLastCalledWith({
      path: '/space/workflows',
      query: {},
    })
  })
})
