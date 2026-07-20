<script setup lang="ts">
import { computed, ref } from 'vue'
import { Message } from '@arco-design/web-vue'
import {
  createWorkbenchCategory,
  getWorkbenchCategories,
  replaceWorkbenchCategoryAssets,
} from '@/services/workbench'
import type { WorkbenchCategory } from '@/models/workbench'

interface CategoryAsset { id: string; name: string; assetType?: string }
type CategoryAssetValue = string | { asset_type: string; asset_id: string }
const props = defineProps<{ assetType: string; assets: CategoryAsset[]; modelValue?: string }>()
const emit = defineEmits<{ 'update:modelValue': [value: string]; filter: [assetIds: string[] | null] }>()
const categories = ref<WorkbenchCategory[]>([])
const addCategoryVisible = ref(false)
const contentPickerVisible = ref(false)
const newName = ref('')
const newCategoryAssetIds = ref<string[]>([])
const categoryContentAssetIds = ref<string[]>([])
const selectedCategory = computed(() => categories.value.find((category) => category.id === props.modelValue))
const assetKey = (asset: CategoryAsset) => asset.assetType ? `${asset.assetType}:${asset.id}` : asset.id
const categoryAssetKeys = (category: WorkbenchCategory) => {
  if (category.asset_refs?.length) {
    return category.asset_refs.map((ref) => props.assets.some((asset) => asset.assetType)
      ? `${ref.asset_type}:${ref.asset_id}`
      : ref.asset_id)
  }
  return category.asset_ids
}
const resolveAssetValue = (key: string): CategoryAssetValue => {
  const asset = props.assets.find((item) => assetKey(item) === key)
  return asset?.assetType
    ? { asset_type: asset.assetType, asset_id: asset.id }
    : asset?.id || key
}

const loadCategories = async () => {
  categories.value = (await getWorkbenchCategories(props.assetType)).data || []
}
const selectCategory = (id: string) => {
  emit('update:modelValue', id)
  const category = categories.value.find((item) => item.id === id)
  emit('filter', category ? categoryAssetKeys(category) : null)
}
const openAddCategory = () => {
  newName.value = ''
  newCategoryAssetIds.value = []
  addCategoryVisible.value = true
}
const addCategory = async () => {
  const name = newName.value.trim()
  if (!name || !newCategoryAssetIds.value.length) return
  const response = await createWorkbenchCategory(props.assetType, name)
  await replaceWorkbenchCategoryAssets(response.data.id, newCategoryAssetIds.value.map(resolveAssetValue))
  newName.value = ''
  newCategoryAssetIds.value = []
  await loadCategories()
  addCategoryVisible.value = false
  selectCategory(response.data.id)
  Message.success('分类已创建')
}
const handleAddCategory = async (done: (closed: boolean) => void) => {
  if (!newName.value.trim()) {
    Message.warning('请输入分类名称')
    done(false)
    return
  }
  if (!newCategoryAssetIds.value.length) {
    Message.warning('请至少选择一项分类内容')
    done(false)
    return
  }
  try {
    await addCategory()
    done(true)
  } catch {
    Message.error('分类创建失败')
    done(false)
  }
}
const saveCategoryContents = async (done: (closed: boolean) => void) => {
  if (!selectedCategory.value) {
    Message.warning('请先选择分类')
    done(false)
    return
  }
  try {
    await replaceWorkbenchCategoryAssets(
      selectedCategory.value.id,
      categoryContentAssetIds.value.map(resolveAssetValue),
    )
    await loadCategories()
    contentPickerVisible.value = false
    selectCategory(selectedCategory.value.id)
    Message.success('分类内容已更新')
    done(true)
  } catch {
    Message.error('分类内容更新失败')
    done(false)
  }
}
const openContentPicker = () => {
  if (!selectedCategory.value) {
    Message.warning('请先选择分类')
    return
  }
  categoryContentAssetIds.value = [...categoryAssetKeys(selectedCategory.value)]
  contentPickerVisible.value = true
}
defineExpose({ openContentPicker })
void loadCategories().catch(() => {
  categories.value = []
})
</script>

<template>
  <div class="category-shell">
    <div class="category-bar">
      <button type="button" :class="['category-chip', { active: !modelValue }]" @click="selectCategory('')">全部</button>
      <button v-for="category in categories" :key="category.id" type="button" :class="['category-chip', { active: modelValue === category.id }]" @click="selectCategory(category.id)">{{ category.name }}</button>
      <button type="button" class="category-add-trigger" @click="openAddCategory">
        <icon-plus />
        <span>新增分类</span>
      </button>
    </div>

    <a-modal
      v-model:visible="addCategoryVisible"
      title="新增分类"
      :width="520"
      @before-ok="handleAddCategory"
    >
      <a-form :model="{ name: newName, assetIds: newCategoryAssetIds }" layout="vertical">
        <a-form-item label="分类名称" required>
          <a-input v-model="newName" placeholder="输入分类名称" allow-clear />
        </a-form-item>
        <a-form-item label="选择分类内容" required>
          <a-select
            v-model="newCategoryAssetIds"
            multiple
            allow-search
            allow-clear
            :placeholder="assets.length ? '选择要加入该分类的内容' : '当前没有可添加内容'"
          >
            <a-option v-for="asset in assets" :key="assetKey(asset)" :value="assetKey(asset)">{{ asset.name }}</a-option>
          </a-select>
        </a-form-item>
      </a-form>
    </a-modal>

    <a-modal
      v-model:visible="contentPickerVisible"
      title="添加分类内容"
      :width="520"
      @before-ok="saveCategoryContents"
    >
      <a-form :model="{ name: selectedCategory?.name || '', assetIds: categoryContentAssetIds }" layout="vertical">
        <a-form-item label="当前分类">
          <a-input :model-value="selectedCategory?.name || ''" disabled />
        </a-form-item>
        <a-form-item label="选择要添加的内容" required>
          <a-select
            v-model="categoryContentAssetIds"
            multiple
            allow-search
            allow-clear
            :placeholder="assets.length ? '选择要加入该分类的内容' : '当前没有可添加内容'"
          >
            <a-option v-for="asset in assets" :key="assetKey(asset)" :value="assetKey(asset)">{{ asset.name }}</a-option>
          </a-select>
        </a-form-item>
      </a-form>
    </a-modal>
  </div>
</template>

<style scoped>
.category-shell {
  display: flex;
  flex: 0 0 max-content;
  flex-direction: column;
  min-width: max-content;
}

.category-bar {
  display: flex;
  flex: 0 0 max-content;
  flex-wrap: nowrap;
  align-items: center;
  gap: 8px;
  min-width: max-content;
  white-space: nowrap;
}

.category-chip {
  flex: 0 0 auto;
  border: 1px solid var(--app-border);
  border-radius: 999px;
  background: var(--app-surface);
  color: var(--app-text-muted);
  cursor: pointer;
}

.category-chip {
  padding: 5px 11px;
}

.category-chip.active {
  border-color: var(--app-primary);
  background: var(--app-primary-soft);
  color: var(--app-primary);
}

.category-add-trigger {
  display: inline-flex;
  flex: 0 0 auto;
  align-items: center;
  gap: 4px;
  padding: 5px 10px;
  border: 1px dashed var(--app-primary);
  border-radius: 999px;
  background: transparent;
  color: var(--app-primary);
  cursor: pointer;
  font-size: 12px;
}

.category-add-trigger:hover {
  background: var(--app-primary-soft);
}

</style>
