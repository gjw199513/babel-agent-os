<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import moment from 'moment'
import { useGetBuiltinTools, useGetCategories } from '@/hooks/use-builtin-tool'
import WorkbenchAssetVisual from '@/components/workbench/WorkbenchAssetVisual.vue'
import WorkbenchAssetCard from '@/components/workbench/WorkbenchAssetCard.vue'
import WorkbenchListToolbar from '@/components/workbench/WorkbenchListToolbar.vue'
import WorkbenchListHeader from '@/components/workbench/WorkbenchListHeader.vue'
import WorkbenchListCategoryChips from '@/components/workbench/WorkbenchListCategoryChips.vue'

// 1.定义页面所需数据
const { t } = useI18n()
const { categories, loadCategories } = useGetCategories()
const { loading: getBuiltinToolsLoading, builtin_tools, loadBuiltinTools } = useGetBuiltinTools()
const category = ref<string>('all')
const search_word = ref<string>('')
const showIdx = ref<number>(-1)
const packageBuiltinTools = computed(() => {
  return builtin_tools.value.flatMap((provider: any) => {
    const packages = new Map<string, any>()
    provider.tools.forEach((tool: any) => {
      const packageId = tool.package_id || ''
      if (!packageId) {
        packages.set(`${provider.name}:legacy`, { ...provider, tools: [tool] })
        return
      }
      const key = `${provider.name}:${packageId}`
      const current = packages.get(key)
      packages.set(key, {
        ...provider,
        ...(!current
          ? {
              name: key,
              provider_name: provider.name,
              label: tool.package_label || tool.label,
              description: tool.package_description || tool.package_purpose || provider.description,
              package_purpose: tool.package_purpose || '',
            }
          : {}),
        tools: [...(current?.tools || []), tool],
      })
    })
    return Array.from(packages.values())
  })
})
const filterBuiltinTools = computed(() => {
  return packageBuiltinTools.value.filter((item: any) => {
    // 分别检索分类信息+搜索词，只有同时符合的时候才返回数据
    const matchCategory = category.value === 'all' || item.category === category.value
    const keyword = search_word.value.toLowerCase().trim()
    const matchSearchWord =
      keyword === '' ||
      item.label.toLowerCase().includes(keyword) ||
      item.description.toLowerCase().includes(keyword) ||
      item.tools.some((tool: any) =>
        `${tool.label || ''} ${tool.description || ''}`.toLowerCase().includes(keyword),
      )

    return matchCategory && matchSearchWord
  })
})

// 2.页面DOM加载完毕时获取数据
onMounted(() => {
  loadCategories()
  loadBuiltinTools()
})
</script>

<template>
  <a-spin
    :loading="getBuiltinToolsLoading"
    class="workbench-list-content scrollbar-w-none"
  >
    <div class="workbench-list-layout">
      <div class="workbench-list-layout__header">
        <WorkbenchListHeader :title="t('store.toolStore')" :eyebrow="t('nav.square')" icon="icon-common" />
      </div>
      <div class="workbench-list-layout__content">
        <WorkbenchListToolbar
          asset-type="store-tool"
          :assets="[]"
          :search-value="search_word"
          :search-placeholder="t('store.searchTool')"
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
        <a-col v-for="(builtinTool, idx) in filterBuiltinTools" :key="builtinTool.name" :span="6">
          <WorkbenchAssetCard
            :name="builtinTool.label || builtinTool.name"
            :description="builtinTool.description"
            :meta="`${t('store.provider')} ${builtinTool.name} · ${builtinTool.tools.length} ${t('space.tools')}`"
            open-mode="drawer"
            @open="showIdx = idx"
          >
            <template #description>
              <span>{{ builtinTool.description || '暂无描述' }}</span>
              <span v-if="builtinTool.package_purpose" class="mt-1 block truncate text-xs text-blue-700" :title="builtinTool.package_purpose">
                用途：{{ builtinTool.package_purpose }}
              </span>
            </template>
            <template #footer>
              <div class="flex min-w-0 items-center gap-1.5">
                <a-avatar :size="18" class="bg-blue-700"><icon-user /></a-avatar>
                <span class="truncate">
                  {{ t('common.productName') }} · {{ t('store.publishedAt') }}
                  {{ moment(builtinTool.created_at * 1000).format('MM-DD HH:mm') }}
                </span>
              </div>
            </template>
          </WorkbenchAssetCard>
        </a-col>
        <!-- 没数据的UI状态 -->
        <a-col v-if="filterBuiltinTools.length === 0" :span="24">
          <a-empty
            :description="t('store.emptyTools')"
            class="h-[400px] flex flex-col items-center justify-center"
          />
        </a-col>
        </a-row>
      </div>
      <!-- 卡片抽屉 -->
      <a-drawer
        :visible="showIdx != -1"
        :width="350"
        :footer="false"
        :title="t('store.toolDetail')"
        :drawer-style="{ background: 'var(--app-bg-muted)' }"
        @cancel="showIdx = -1"
      >
        <!-- 外部容器，用于判断showIdx是否为-1，为-1的时候就不显示 -->
        <div v-if="showIdx != -1" class="">
          <!-- 顶部提供商名称 -->
          <div class="flex items-center gap-3 mb-3">
            <!-- 左侧图标 -->
            <WorkbenchAssetVisual
              :name="filterBuiltinTools[showIdx].label || filterBuiltinTools[showIdx].name"
              :size="48"
            />
            <!-- 右侧工具信息 -->
            <div class="flex flex-col">
              <div class="text-base text-gray-900 font-bold">
                {{ filterBuiltinTools[showIdx].label }}
              </div>
              <div class="text-xs text-gray-500 line-clamp-1">
                {{ t('store.provider') }} {{ filterBuiltinTools[showIdx].name }} ·
                {{ filterBuiltinTools[showIdx].tools.length }} {{ t('space.tools') }}
              </div>
            </div>
          </div>
          <!-- 提供商的描述信息 -->
          <div class="leading-[18px] text-gray-500 mb-2">
            {{ filterBuiltinTools[showIdx].description }}
          </div>
          <div v-if="filterBuiltinTools[showIdx].package_purpose" class="text-xs text-blue-700 mb-2">
            用途：{{ filterBuiltinTools[showIdx].package_purpose }}
          </div>
          <!-- 分隔符 -->
          <hr class="my-4" />
          <!-- 提供者工具 -->
          <div class="flex flex-col gap-2">
            <div class="text-xs text-gray-500">
              {{ t('space.includesTools', { count: filterBuiltinTools[showIdx].tools.length }) }}
            </div>
            <!-- 工具列表 -->
            <a-card
              v-for="tool in filterBuiltinTools[showIdx].tools"
              :key="tool.name"
              class="cursor-pointer flex flex-col rounded-xl"
            >
              <!-- 工具名称 -->
              <div class="font-bold text-gray-900 mb-2">{{ tool.label }}</div>
              <!-- 工具描述 -->
              <div class="text-gray-500 text-xs">{{ tool.description }}</div>
              <!-- 工具参数 -->
              <div v-if="tool.inputs.length > 0" class="">
                <!-- 分隔符 -->
                <div class="flex items-center gap-2 my-4">
                  <div class="text-xs font-bold text-gray-500">{{ t('store.params') }}</div>
                  <hr class="flex-1" />
                </div>
                <!-- 参数列表 -->
                <div class="flex flex-col gap-4">
                  <div v-for="input in tool.inputs" :key="input.name" class="flex flex-col gap-2">
                    <!-- 上半部分 -->
                    <div class="flex items-center gap-2 text-xs">
                      <div class="text-gray-900 font-bold">{{ input.name }}</div>
                      <div class="text-gray-500">{{ t(`types.${input.type}`) }}</div>
                      <div v-if="input.required" class="text-red-700">{{ t('store.required') }}</div>
                    </div>
                    <!-- 参数描述信息 -->
                    <div class="text-xs text-gray-500">{{ input.description }}</div>
                  </div>
                </div>
              </div>
            </a-card>
          </div>
        </div>
      </a-drawer>
    </div>
  </a-spin>
</template>

<style scoped></style>
