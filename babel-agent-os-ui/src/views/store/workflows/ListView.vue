<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  useAddBuiltinWorkflowToSpace,
  useGetBuiltinWorkflowCategories,
  useGetBuiltinWorkflows,
} from '@/hooks/use-builtin-workflow'
import moment from 'moment/moment'
import WorkbenchAssetCard from '@/components/workbench/WorkbenchAssetCard.vue'
import WorkbenchListToolbar from '@/components/workbench/WorkbenchListToolbar.vue'
import WorkbenchListHeader from '@/components/workbench/WorkbenchListHeader.vue'
import WorkbenchListCategoryChips from '@/components/workbench/WorkbenchListCategoryChips.vue'

// 1.定义页面所需数据
const { t } = useI18n()
const category = ref('all')
const search_word = ref('')
const { categories, loadBuiltinWorkflowCategories } = useGetBuiltinWorkflowCategories()
const {
  loading: getBuiltinWorkflowsLoading,
  workflows,
  loadBuiltinWorkflows,
} = useGetBuiltinWorkflows()
const { handleAddBuiltinWorkflowToSpace } = useAddBuiltinWorkflowToSpace()

// 添加在filterWorkflows计算属性之前的额外检查
const ensureFilterableWorkflows = computed(() => {
  // 确保workflows.value是数组，如果不是则返回空数组
  return Array.isArray(workflows.value) ? workflows.value : []
})

// 添加日期格式化辅助函数，处理可能的Invalid date问题
const formatDate = (timestamp: number | string | undefined, format: string) => {
  if (!timestamp) return t('store.unknownDate')

  // 检查是否是合法时间戳
  const date = moment(Number(timestamp) * 1000)
  return date.isValid() ? date.format(format) : t('store.unknownDate')
}

const filterWorkflows = computed(() => {
  return ensureFilterableWorkflows.value.filter((item) => {
    // 分别检索分类信息+搜索词，只有同时符合的时候才返回数据
    const matchCategory = category.value === 'all' || item.category === category.value
    const matchSearchWord =
      search_word.value === '' || item.name.toLowerCase().includes(search_word.value.toLowerCase())

    return matchCategory && matchSearchWord
  })
})

onMounted(() => {
  loadBuiltinWorkflowCategories()
  loadBuiltinWorkflows()
})
</script>

<template>
  <a-spin :loading="getBuiltinWorkflowsLoading" class="workbench-list-content scrollbar-w-none">
    <div class="workbench-list-layout">
      <div class="workbench-list-layout__header">
        <WorkbenchListHeader :title="t('store.workflowStore')" :eyebrow="t('nav.square')" icon="icon-flow-chart" />
      </div>
      <div class="workbench-list-layout__content">
        <WorkbenchListToolbar
          asset-type="store-workflow"
          :assets="[]"
          :search-value="search_word"
          :search-placeholder="t('store.searchWorkflow')"
          @update:search-value="search_word = $event"
        >
          <template #categories>
            <WorkbenchListCategoryChips
              :items="categories.map((item) => ({ id: item.category, name: item.name }))"
              :model-value="category"
              @update:model-value="category = $event"
            />
          </template>
        </WorkbenchListToolbar>
        <a-row class="workbench-list-grid" :gutter="[20, 20]">
        <!-- 有数据的UI状态 -->
        <a-col v-for="workflow in filterWorkflows" :key="workflow.id" :span="6">
          <WorkbenchAssetCard
            :name="workflow.name"
            :image="workflow.icon"
            :description="workflow.description"
            :meta="workflow.source_repo ? `GitHub 工作流 · ${workflow.github_tool_id || '单工具工作流'}` : formatDate(workflow.created_at, 'YYYY-MM-DD')"
          >
            <template #actions>
              <a-dropdown position="br">
                <a-button type="text" size="small" class="rounded-lg !text-gray-700" @click.stop>
                  <template #icon><icon-more /></template>
                </a-button>
                <template #content>
                  <a-doption @click="async () => await handleAddBuiltinWorkflowToSpace(workflow.id)">
                    {{ t('store.addToWorkspace') }}
                  </a-doption>
                </template>
              </a-dropdown>
            </template>
            <template #footer>
              <div class="flex min-w-0 items-center gap-1.5">
                <a-avatar :size="18" class="bg-blue-600"><icon-user /></a-avatar>
                <span class="truncate">
                  {{ t('common.productName') }} · {{ t('store.publishedAt') }}
                  {{ formatDate(workflow.created_at, 'MM-DD HH:mm') }}
                </span>
              </div>
            </template>
          </WorkbenchAssetCard>
        </a-col>
        <!-- 没数据的UI状态 -->
        <a-col v-if="filterWorkflows.length === 0" :span="24">
          <a-empty
            :description="t('store.emptyWorkflows')"
            class="h-[400px] flex flex-col items-center justify-center"
          />
        </a-col>
        </a-row>
      </div>
    </div>
  </a-spin>
</template>

<style scoped></style>
