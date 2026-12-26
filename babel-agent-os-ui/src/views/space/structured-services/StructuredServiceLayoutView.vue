<script setup lang="ts">
import WorkbenchAssetVisual from '@/components/workbench/WorkbenchAssetVisual.vue'
import moment from 'moment'
import { useRoute } from 'vue-router'
import { ref, computed, watch } from 'vue'
import { Message } from '@arco-design/web-vue'
import { useGetStructuredService } from '@/hooks/use-structured-service'
import { cancelPublishStructuredService, publishStructuredService } from '@/services/structured-service'

const route = useRoute()
const publishHistoryDrawerVisible = ref(false)
const publishing = ref(false)
const { loading, assistant, fetchStructuredService, refreshStructuredService } = useGetStructuredService()
const structuredServiceId = computed(() => String(route.params?.structured_service_id || ''))

const handlePublish = async () => {
  if (!structuredServiceId.value || publishing.value) return
  publishing.value = true
  try {
    await publishStructuredService(structuredServiceId.value)
    await refreshStructuredService(structuredServiceId.value)
    Message.success('发布结构化服务成功')
  } catch (error) {
    console.error('发布结构化服务失败', error)
    Message.error('发布结构化服务失败')
  } finally {
    publishing.value = false
  }
}

const handleCancelPublish = async () => {
  if (!structuredServiceId.value || publishing.value || assistant.value?.status === 'draft') return
  publishing.value = true
  try {
    await cancelPublishStructuredService(structuredServiceId.value)
    await refreshStructuredService(structuredServiceId.value)
    Message.success('已取消发布结构化服务')
  } catch (error) {
    console.error('取消发布结构化服务失败', error)
    Message.error('取消发布结构化服务失败')
  } finally {
    publishing.value = false
  }
}

// 处理导出结构化服务YAML
const handleExportStructuredServiceYaml = async () => {
  try {
    // 使用下载函数，此处需要实现
    Message.info('导出结构化服务YAML功能待实现')
  } catch (error) {
    console.error('导出结构化服务YAML失败', error)
    Message.error('导出结构化服务YAML失败')
  }
}

// 改进onMounted，添加更多日志和判断
const loadCurrentService = async (id: string) => {
  if (!id || id === 'undefined') {
    return
  }

  await fetchStructuredService(id)
}

watch(structuredServiceId, loadCurrentService, { immediate: true })
</script>

<template>
  <!-- 外层容器 -->
  <div class="min-h-screen flex flex-col h-full overflow-hidden">
    <!-- 顶部导航 -->
    <div class="h-[77px] flex-shrink-0 bg-gray-50 p-4 flex items-center justify-between relative border-b">
      <!-- 左侧结构化服务信息 -->
      <div class="flex items-center gap-2">
        <!-- 结构化服务容器 -->
        <div class="flex items-center gap-3">
          <!-- 结构化服务图标 -->
          <WorkbenchAssetVisual :name="assistant?.name || '结构化服务'" :image="assistant?.icon" :size="40" />
          <!-- 结构化服务信息 -->
          <div class="flex flex-col justify-between h-[40px]">
            <a-skeleton-line v-if="loading" :widths="[100]" />
            <div v-else class="text-gray-700 font-bold">{{ assistant?.name }}</div>
            <div v-if="loading" class="flex items-center gap-2">
              <a-skeleton-line :widths="[60]" :line-height="18" />
              <a-skeleton-line :widths="[60]" :line-height="18" />
              <a-skeleton-line :widths="[60]" :line-height="18" />
            </div>
            <div v-else class="flex items-center gap-2">
              <div class="flex items-center h-[18px] text-xs text-gray-500">
                <icon-user />
                个人空间
              </div>
              <div class="flex items-center h-[18px] text-xs text-gray-500">
                <icon-schedule />
                {{ assistant?.status === 'draft' ? '草稿' : '已发布' }}
              </div>
              <a-tag size="small" class="rounded h-[18px] leading-[18px] bg-gray-200 text-gray-500">
                已自动保存 {{ moment(Number(assistant?.created_at) * 1000).format('HH:mm:ss') }}
              </a-tag>
            </div>
          </div>
        </div>
      </div>
      <!-- 导航菜单 -->
      <div class="absolute left-1/2 -translate-x-1/2">
        <a-space :size="12">
          <router-link
            :to="{ name: 'space-structuredServices-detail', params: { structured_service_id: String(route.params?.structured_service_id) } }"
            class="text-base font-bold text-gray-500" active-class="!text-blue-700">
            编排
          </router-link>
          <router-link
            :to="{ name: 'space-structuredServices-published', params: { structured_service_id: String(route.params?.structured_service_id) } }"
            class="text-base font-bold text-gray-500" active-class="!text-blue-700">
            发布配置
          </router-link>
          <router-link
            :to="{ name: 'space-structuredServices-analysis', params: { structured_service_id: String(route.params?.structured_service_id) } }"
            class="text-base font-bold text-gray-500" active-class="!text-blue-700">
            统计分析
          </router-link>
        </a-space>
      </div>
      <!-- 右侧按钮信息 -->
      <div class="">
        <a-space :size="12">
          <a-button :disabled="loading" class="rounded-lg" @click="publishHistoryDrawerVisible = true">
            <template #icon>
              <icon-schedule />
            </template>
          </a-button>
          <a-button-group>
            <a-button :loading="publishing" :disabled="loading || publishing" type="primary" class="!rounded-tl-lg !rounded-bl-lg" @click="handlePublish">
              更新发布
            </a-button>
            <a-dropdown position="br">
              <a-button :disabled="loading || publishing" type="primary" class="!rounded-tr-lg !rounded-br-lg !w-5">
                <template #icon>
                  <icon-down />
                </template>
              </a-button>
              <template #content>
                <a-doption :disabled="assistant?.status === 'draft'" class="!text-red-700" @click="handleCancelPublish">
                  取消发布
                </a-doption>
                <a-doption @click="handleExportStructuredServiceYaml">
                  导出YAML
                </a-doption>
              </template>
            </a-dropdown>
          </a-button-group>
        </a-space>
      </div>
    </div>
    <!-- 底部内容区 -->
    <div v-if="loading" class="flex-1 flex items-center justify-center">
      <a-spin dot />
      <span class="ml-2">加载结构化服务数据中...</span>
    </div>
    <router-view v-else v-slot="{ Component }">
      <component :is="Component" :key="route.fullPath" :assistant="assistant || null" />
    </router-view>
  </div>
</template>

<style scoped></style>
