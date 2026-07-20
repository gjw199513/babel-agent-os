<script setup lang="ts">
import moment from 'moment/moment'
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import type { SolutionAsset } from '@/models/spec-to-graph'
import { getSolutionAssets } from '@/services/spec-to-graph'
import WorkbenchListToolbar from '@/components/workbench/WorkbenchListToolbar.vue'
import WorkbenchAssetCard from '@/components/workbench/WorkbenchAssetCard.vue'
import WorkbenchAddCard from '@/components/workbench/WorkbenchAddCard.vue'
import { openRouteInNewTab } from '@/utils/open-in-new-tab'

const route = useRoute()
const router = useRouter()
const assets = ref<SolutionAsset[]>([])
const loading = ref(false)
const toolbarRef = ref<InstanceType<typeof WorkbenchListToolbar>>()
const selectedCategoryId = ref('')
const categoryAssetIds = ref<string[] | null>(null)
const visibleAssets = computed(() => categoryAssetIds.value === null
  ? assets.value
  : assets.value.filter((item) => categoryAssetIds.value?.includes(item.id)))
const paginator = ref({
  current_page: 1,
  page_size: 20,
  total_page: 0,
  total_record: 0,
})

const setCategoryFilter = (assetIds: string[] | null) => {
  categoryAssetIds.value = assetIds
}

const resetPaginator = () => {
  paginator.value = {
    current_page: 1,
    page_size: 20,
    total_page: 0,
    total_record: 0,
  }
}

const loadAssets = async (init = false) => {
  if (init) resetPaginator()
  else if (paginator.value.current_page > paginator.value.total_page) return

  try {
    loading.value = true
    const resp = await getSolutionAssets({
      current_page: paginator.value.current_page,
      page_size: paginator.value.page_size,
      search_word: String(route.query?.search_word ?? ''),
    })
    paginator.value = resp.data.paginator
    if (paginator.value.current_page <= paginator.value.total_page) paginator.value.current_page += 1
    assets.value = init ? resp.data.list : [...assets.value, ...resp.data.list]
  } finally {
    loading.value = false
  }
}

const handleScroll = async (event: UIEvent) => {
  const { scrollTop, scrollHeight, clientHeight } = event.target as HTMLElement
  if (scrollTop + clientHeight >= scrollHeight - 10 && !loading.value) await loadAssets(false)
}

const openAssetInNewTab = (assetId: string) => openRouteInNewTab(router, {
  name: 'space-assets-detail',
  params: { asset_id: assetId },
})

const openWorkflowInNewTab = (workflowId?: string) => {
  if (!workflowId) return
  const { href } = router.resolve({ name: 'space-workflows-detail', params: { workflow_id: workflowId } })
  window.open(href, '_blank', 'noopener,noreferrer')
}

onMounted(() => loadAssets(true))
watch(() => route.query?.search_word, () => loadAssets(true))
</script>

<template>
  <a-spin :loading="loading" class="workbench-list-content scrollbar-w-none" @scroll="handleScroll">
    <WorkbenchListToolbar
      ref="toolbarRef"
      v-model="selectedCategoryId"
      asset-type="solution_asset"
      :assets="assets.map((item) => ({ id: item.id, name: item.name }))"
      route-search
      :empty="visibleAssets.length === 0"
      @filter="setCategoryFilter"
    />
    <a-row class="workbench-list-grid" :gutter="[20, 20]">
      <a-col v-for="asset in visibleAssets" :key="asset.id" :span="6">
        <WorkbenchAssetCard
          :name="asset.name"
          :description="asset.description || '暂无描述'"
          :meta="`${asset.source_type || 'text'} · v${asset.version?.version_number || 1} · ${asset.version?.node_summaries?.length || 0} 个节点 · ${asset.asset_type}${asset.source_type === 'code_first' ? ` · ${asset.metadata?.phase || '代码项目'}` : ''}`"
          :status="asset.status"
          :status-color="asset.status === 'draft' ? 'orange' : 'green'"
          open-mode="new-tab"
          @open="openAssetInNewTab(asset.id)"
        >
          <template #footer>
            <span>{{ moment(asset.updated_at * 1000).format('MM-DD HH:mm') }}</span>
          </template>
          <template #footer-action>
            <a-link
              v-if="asset.workflow_id"
              title="打开工作流详情"
              @click.stop="openWorkflowInNewTab(asset.workflow_id)"
            >
              打开工作流
            </a-link>
          </template>
        </WorkbenchAssetCard>
      </a-col>

      <a-col v-if="selectedCategoryId" :span="6">
        <WorkbenchAddCard title="添加模板与方案" @click="toolbarRef?.openCategoryContentPicker()" />
      </a-col>

      <a-col v-if="visibleAssets.length === 0 && !selectedCategoryId" :span="24">
        <a-empty description="暂无模板与方案" class="h-[400px] flex flex-col items-center justify-center" />
      </a-col>
    </a-row>

    <a-row v-if="paginator.total_page >= 2 && (loading || paginator.current_page > paginator.total_page)">
      <a-col v-if="loading" :span="24" align="center">
        <a-space class="my-4"><a-spin /><div class="text-gray-400">加载中</div></a-space>
      </a-col>
      <a-col v-else :span="24" align="center"><div class="my-4 text-gray-400">已加载全部</div></a-col>
    </a-row>
  </a-spin>
</template>
