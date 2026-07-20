<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AssetCategoryBar from './AssetCategoryBar.vue'

interface CategoryAsset { id: string; name: string }

const props = withDefaults(defineProps<{
  assetType: string
  assets: CategoryAsset[]
  modelValue?: string
  searchValue?: string
  searchPlaceholder?: string
  routeSearch?: boolean
  empty?: boolean
  emptyTitle?: string
  emptyDescription?: string
}>(), {
  modelValue: '',
  searchValue: undefined,
  searchPlaceholder: '输入关键词进行搜索',
  routeSearch: false,
  empty: false,
  emptyTitle: '添加内容',
  emptyDescription: '为当前分类添加内容',
})

const emit = defineEmits<{
  'update:modelValue': [value: string]
  'update:searchValue': [value: string]
  filter: [assetIds: string[] | null]
  search: [value: string]
}>()

const route = useRoute()
const router = useRouter()
const localSearchValue = ref('')
const routeSearchValue = ref('')
const categoryBarRef = ref<InstanceType<typeof AssetCategoryBar>>()

watch(
  () => String(route.query?.search_word || ''),
  (value) => {
    routeSearchValue.value = value
  },
  { immediate: true },
)

const searchValue = computed({
  get: () => props.routeSearch
    ? routeSearchValue.value
    : props.searchValue ?? localSearchValue.value,
  set: (value: string) => {
    if (props.routeSearch) {
      routeSearchValue.value = value
    } else {
      localSearchValue.value = value
      emit('update:searchValue', value)
    }
  },
})

const handleSearch = async (value = searchValue.value) => {
  const nextValue = value.trim()
  if (props.routeSearch) {
    const query = { ...route.query }
    if (nextValue) query.search_word = nextValue
    else delete query.search_word
    await router.push({ path: route.path, query })
  }
  emit('search', nextValue)
}

const handlePressEnter = () => handleSearch(searchValue.value)

const handleClear = () => {
  searchValue.value = ''
  return handleSearch('')
}

const openCategoryContentPicker = () => categoryBarRef.value?.openContentPicker()
defineExpose({ openCategoryContentPicker })
</script>

<template>
  <div class="workbench-list-filter">
    <div class="workbench-list-filter__row">
      <div class="workbench-list-filter__categories">
        <slot name="categories">
          <AssetCategoryBar
            ref="categoryBarRef"
            :model-value="modelValue"
            :asset-type="assetType"
            :assets="assets"
            @update:model-value="emit('update:modelValue', $event)"
            @filter="emit('filter', $event)"
          />
        </slot>
      </div>
      <a-input-search
        v-model="searchValue"
        class="workbench-list-search workbench-list-filter__search"
        :placeholder="searchPlaceholder"
        allow-clear
        @search="handleSearch"
        @press-enter="handlePressEnter"
        @clear="handleClear"
      />
    </div>
  </div>
</template>
