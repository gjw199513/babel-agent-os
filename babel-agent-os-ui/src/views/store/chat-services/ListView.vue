<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  useAddBuiltinChatServiceToSpace,
  useGetBuiltinChatServiceCategories,
  useGetBuiltinChatServices,
} from '@/hooks/use-builtin-chat-service'
import moment from 'moment/moment'
import WorkbenchAssetCard from '@/components/workbench/WorkbenchAssetCard.vue'
import WorkbenchListToolbar from '@/components/workbench/WorkbenchListToolbar.vue'
import WorkbenchListHeader from '@/components/workbench/WorkbenchListHeader.vue'
import WorkbenchListCategoryChips from '@/components/workbench/WorkbenchListCategoryChips.vue'

// 1.定义页面所需数据
const { t } = useI18n()
const category = ref('all')
const search_word = ref('')
const { categories, loadBuiltinChatServiceCategories } = useGetBuiltinChatServiceCategories()
const { loading: getBuiltinChatServicesLoading, chatServices, loadBuiltinChatServices } = useGetBuiltinChatServices()
const { handleAddBuiltinChatServiceToSpace } = useAddBuiltinChatServiceToSpace()
const filterChatServices = computed(() => {
  return chatServices.value.filter((item) => {
    // 分别检索分类信息+搜索词，只有同时符合的时候才返回数据
    const matchCategory = category.value === 'all' || item.category === category.value
    const matchSearchWord =
      search_word.value === '' || item.name.toLowerCase().includes(search_word.value)

    return matchCategory && matchSearchWord
  })
})

onMounted(() => {
  loadBuiltinChatServiceCategories()
  loadBuiltinChatServices()
})
</script>

<template>
  <a-spin :loading="getBuiltinChatServicesLoading" class="workbench-list-content scrollbar-w-none">
    <div class="workbench-list-layout">
      <div class="workbench-list-layout__header">
        <WorkbenchListHeader :title="t('store.appStore')" :eyebrow="t('nav.square')" icon="icon-common" />
      </div>
      <div class="workbench-list-layout__content">
        <WorkbenchListToolbar
          asset-type="store-chat-service"
          :assets="[]"
          :search-value="search_word"
          :search-placeholder="t('store.searchChatService')"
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
        <a-col v-for="app in filterChatServices" :key="app.id" :span="6">
          <WorkbenchAssetCard
            :name="app.name"
            :image="app.icon"
            :description="app.description"
            :meta="`${app.model_config.provider} · ${app.model_config.model}`"
          >
            <template #actions>
              <a-dropdown position="br">
                <a-button type="text" size="small" class="rounded-lg !text-gray-700" @click.stop>
                  <template #icon><icon-more /></template>
                </a-button>
                <template #content>
                  <a-doption @click="async () => await handleAddBuiltinChatServiceToSpace(app.id)">
                    {{ t('store.addToWorkspace') }}
                  </a-doption>
                </template>
              </a-dropdown>
            </template>
            <template #footer>
              <div class="flex min-w-0 items-center gap-1.5">
                <a-avatar :size="18" class="bg-blue-700"><icon-user /></a-avatar>
                <span class="truncate">
                  {{ t('common.productName') }} · {{ t('store.publishedAt') }}
                  {{ moment(app.created_at * 1000).format('MM-DD HH:mm') }}
                </span>
              </div>
            </template>
          </WorkbenchAssetCard>
        </a-col>
        <!-- 没数据的UI状态 -->
        <a-col v-if="filterChatServices.length === 0" :span="24">
          <a-empty
            :description="t('store.emptyChatServices')"
            class="h-[400px] flex flex-col items-center justify-center"
          />
        </a-col>
        </a-row>
      </div>
    </div>
  </a-spin>
</template>

<style scoped></style>
