<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import moment from 'moment'
import {
  useDeleteSegment,
  useGetDocument,
  useGetSegmentsWithPage,
  useUpdateSegmentEnabled,
} from '@/hooks/use-dataset'
import CreateOrUpdateSegmentModal from './components/CreateOrUpdateSegmentModal.vue'
import WorkbenchAssetCard from '@/components/workbench/WorkbenchAssetCard.vue'
import WorkbenchListHeader from '@/components/workbench/WorkbenchListHeader.vue'

// 1.定义页面所需的基础数据
const route = useRoute()
const router = useRouter()
const createOrUpdateModalVisible = ref(false)
const updateSegmentID = ref('')
const { document, loadDocument } = useGetDocument()
const { loading, segments, paginator, loadSegments } = useGetSegmentsWithPage()
const { handleDelete } = useDeleteSegment()
const { handleUpdate: handleUpdateSegmentEnabled } = useUpdateSegmentEnabled()
const pageDescription = computed(() => document.value?.name
  ? `${document.value.segment_count} 个片段 · ${document.value.hit_count} 命中 · ${moment(document.value.updated_at * 1000).format('YYYY-MM-DD HH:mm')} 最后编辑`
  : '')

const handleSearchSegments = (value: string) => {
  router.push({
    path: route.path,
    query: { search_word: value },
  })
}

// 2.滚动数据分页处理器
const handleScroll = async (event: UIEvent) => {
  // 1.获取滚动距离、可滚动的最大距离、客户端/浏览器窗口的高度
  const { scrollTop, scrollHeight, clientHeight } = event.target as HTMLElement

  // 2.判断是否滑动到底部
  if (scrollTop + clientHeight >= scrollHeight - 10) {
    if (loading.value) {
      return
    }
    await loadSegments(
      String(route.params?.dataset_id),
      String(route.params?.document_id),
      false,
      String(route.query?.search_word ?? ''),
    )
  }
}

// 监听路由query的变化
watch(
  () => [route.params.dataset_id, route.params.document_id, route.query?.search_word],
  () =>
    loadDocument(String(route.params?.dataset_id), String(route.params?.document_id))
      .then(() => loadSegments(
        String(route.params?.dataset_id),
        String(route.params?.document_id),
        true,
        String(route.query?.search_word ?? ''),
      )),
)

// 3.页面DOM加载完毕时加载数据
onMounted(() => {
  loadDocument(String(route.params?.dataset_id), String(route.params?.document_id))
  loadSegments(
    String(route.params?.dataset_id),
    String(route.params?.document_id),
    true,
    String(route.query?.search_word ?? ''),
  )
})
</script>

<template>
  <div class="workbench-list-page segments-list-page">
    <WorkbenchListHeader
      :title="document?.name ? `${document.name} 的片段` : '文档片段'"
      :description="pageDescription"
      eyebrow="文档"
      icon="icon-file"
    />
    <div class="workbench-list-toolbar">
      <!-- 左侧操作 -->
      <a-space :size="12">
        <div class="flex items-center gap-2 h-8 leading-8 bg-white rounded-lg px-3 text-gray-700 border">
          <div v-if="document.enabled" class="w-2 h-2 bg-green-500 border border-green-700 rounded-sm"></div>
          <div v-else class="w-2 h-2 bg-gray-500 border border-gray-200 rounded-sm"></div>
          {{ document.enabled ? '可用' : '已禁用' }}
        </div>
        <a-button
          type="primary"
          class="rounded-lg"
          @click="
            () => {
              createOrUpdateModalVisible = true
              updateSegmentID = ''
            }
          "
        >
          <template #icon><icon-file /></template>
          添加片段
        </a-button>
      </a-space>
      <!-- 右侧搜索 -->
      <a-input-search
        :default-value="route.query?.search_word || ''"
        placeholder="请输入关键词搜索片段"
        class="workbench-list-search workbench-list-filter__search"
        @press-enter="(event: KeyboardEvent) => handleSearchSegments((event.target as HTMLInputElement).value)"
        @search="handleSearchSegments"
      />
    </div>
    <a-spin
      :loading="loading"
      class="workbench-list-content scrollbar-w-none"
      @scroll="handleScroll"
    >
      <!-- 片段列表 -->
      <a-row class="workbench-list-grid" :gutter="[20, 20]">
        <!-- 有数据的UI状态 -->
        <a-col v-for="segment in segments" :key="segment.id" :span="6">
          <WorkbenchAssetCard
            :name="`片段 #${segment.position.toString().padStart(3, '0')}`"
            :description="segment.content"
            :meta="`${segment.character_count} 字符 · ${segment.hit_count} 命中`"
            :status="segment.enabled ? '已启用' : '已禁用'"
            :status-color="segment.enabled ? 'green' : 'gray'"
            @click="() => { updateSegmentID = segment.id; createOrUpdateModalVisible = true }"
          >
            <template #actions>
              <a-switch
                v-model:model-value="segment.enabled"
                :disabled="segment.status !== 'completed'"
                type="round"
                size="small"
                @click.stop
                @change="
                  async (value: any) =>
                    await handleUpdateSegmentEnabled(
                      route.params?.dataset_id as string,
                      route.params?.document_id as string,
                      segment.id,
                      value as boolean,
                    )
                "
              />
            </template>
            <template #footer>
              <span>可编辑片段</span>
              <a-button
                type="text"
                size="mini"
                class="!text-gray-500"
                @click.stop="
                  async () =>
                    await handleDelete(
                      route.params?.dataset_id as string,
                      route.params?.document_id as string,
                      segment.id,
                      () =>
                        loadSegments(
                          String(route.params?.dataset_id),
                          String(route.params?.document_id),
                          true,
                          String(route.query?.search_word ?? ''),
                        ),
                    )
                "
              >
                <template #icon><icon-delete /></template>
              </a-button>
            </template>
          </WorkbenchAssetCard>
        </a-col>
        <!-- 没数据的UI状态 -->
        <a-col v-if="segments.length === 0" :span="24">
          <a-empty
            description="没有可用的文档片段"
            class="h-[400px] flex flex-col items-center justify-center"
          />
        </a-col>
      </a-row>
      <!-- 加载器 -->
      <a-row v-if="paginator.total_page >= 2 && (loading || paginator.current_page > paginator.total_page)">
        <!-- 加载数据中 -->
        <a-col v-if="loading" :span="24" align="center">
          <a-space class="my-4">
            <a-spin />
            <div class="text-gray-400">加载中</div>
          </a-space>
        </a-col>
        <!-- 数据加载完成 -->
        <a-col v-else :span="24" align="center">
          <div class="text-gray-400 my-4">数据已加载完成</div>
        </a-col>
      </a-row>
    </a-spin>
    <!-- 新建/修改模态窗 -->
    <create-or-update-segment-modal
      v-model:visible="createOrUpdateModalVisible"
      :dataset_id="route.params?.dataset_id as string"
      :document_id="route.params?.document_id as string"
      :segment_id="updateSegmentID"
      :callback="
        () =>
          loadSegments(
            String(route.params?.dataset_id),
            String(route.params?.document_id),
            true,
            String(route.query?.search_word ?? ''),
          )
      "
    />
  </div>
</template>

<style scoped></style>
