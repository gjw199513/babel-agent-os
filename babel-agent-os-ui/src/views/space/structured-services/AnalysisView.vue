<template>
  <div class="p-6 w-full">
    <div class="flex justify-between items-center mb-6">
      <div class="flex items-center gap-2">
        <a-button icon-only @click="router.back()">
          <icon-left />
        </a-button>
        <h1 class="text-2xl font-medium">{{ assistant?.name }} - 使用统计</h1>
      </div>
      <a-button type="outline" @click="handleEdit">编辑结构化服务</a-button>
    </div>

    <div class="bg-white rounded-lg shadow p-6">
      <a-spin :loading="loading">
        <div v-if="!assistant" class="flex flex-col items-center justify-center py-16">
          <p class="text-gray-500">加载中...</p>
        </div>
        <template v-else>
          <div class="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
            <div class="bg-blue-50 p-4 rounded-lg">
              <h3 class="text-lg font-medium mb-2">总执行次数</h3>
              <p class="text-3xl font-bold">{{ statistics.total_executions || 0 }}</p>
            </div>
            <div class="bg-green-50 p-4 rounded-lg">
              <h3 class="text-lg font-medium mb-2">成功率</h3>
              <p class="text-3xl font-bold">{{ statistics.success_rate || 0 }}%</p>
            </div>
            <div class="bg-orange-50 p-4 rounded-lg">
              <h3 class="text-lg font-medium mb-2">平均执行时间</h3>
              <p class="text-3xl font-bold">{{ statistics.avg_execution_time || 0 }}s</p>
            </div>
          </div>

          <h2 class="text-xl font-medium mb-4">执行历史</h2>
          <a-table :data="executions" :loading="loadingHistory" :pagination="pagination">
            <template #columns>
              <a-table-column title="执行时间" data-index="created_at">
                <template #cell="{ record }">
                  {{ formatDate(record.created_at * 1000) }}
                </template>
              </a-table-column>
              <a-table-column title="状态" data-index="status">
                <template #cell="{ record }">
                  <a-tag
                    :color="record.status === 'completed' ? 'green' : (record.status === 'failed' ? 'red' : 'gray')">
                    {{ record.status === 'completed' ? '成功' : (record.status === 'failed' ? '失败' : '处理中') }}
                  </a-tag>
                </template>
              </a-table-column>
              <a-table-column title="执行时间(秒)" data-index="execution_time">
                <template #cell="{ record }">
                  {{ record.execution_time ? record.execution_time.toFixed(2) : '-' }}
                </template>
              </a-table-column>
              <a-table-column title="操作">
                <template #cell="{ record }">
                  <a-button type="text" size="small" @click="handleViewExecution(record)">
                    查看
                  </a-button>
                </template>
              </a-table-column>
            </template>
          </a-table>
        </template>
      </a-spin>
    </div>

    <a-modal v-model:visible="executionModalVisible" title="执行详情" :footer="false" width="800px">
      <template v-if="currentExecution">
        <div class="mb-4">
          <h3 class="text-lg font-medium mb-2">输入数据</h3>
          <pre
            class="bg-gray-50 p-4 rounded-lg overflow-auto max-h-60">{{ JSON.stringify(currentExecution.input_data, null, 2) }}</pre>
        </div>
        <div>
          <h3 class="text-lg font-medium mb-2">输出数据</h3>
          <pre
            class="bg-gray-50 p-4 rounded-lg overflow-auto max-h-60">{{ JSON.stringify(currentExecution.output_data, null, 2) }}</pre>
        </div>
      </template>
    </a-modal>

    <create-or-update-structured-service-modal v-model:visible="createOrUpdateStructuredServiceModalVisible"
      v-model:structured_service_id="updateStructuredServiceId" :callback="refreshStructuredServiceInfo" />
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useGetStructuredService, useGetExecutions, useGetStatistics } from '@/hooks/use-structured-service'
import { formatDate } from '@/utils/format'
import CreateOrUpdateStructuredServiceModal from './components/CreateOrUpdateStructuredServiceModal.vue'

const route = useRoute()
const router = useRouter()
const { assistant, loading, fetchStructuredService } = useGetStructuredService()
const { executions, loadingHistory, pagination: execPagination, fetchExecutions } = useGetExecutions()
const { statistics, fetchStatistics } = useGetStatistics()

const structuredServiceId = computed(() => route.params.structured_service_id as string)
const executionModalVisible = ref(false)
const currentExecution = ref<any>(null)
const createOrUpdateStructuredServiceModalVisible = ref(false)
const updateStructuredServiceId = ref('')

const pagination = {
  total: 0,
  current: 1,
  pageSize: 10,
  onChange: (page: number) => {
    fetchExecutions(structuredServiceId.value, { page, size: pagination.pageSize })
  }
}

onMounted(async () => {
  await fetchStructuredService(structuredServiceId.value)
  await fetchExecutions(structuredServiceId.value, { page: 1, size: pagination.pageSize })
  await fetchStatistics(structuredServiceId.value)
})

const handleEdit = () => {
  updateStructuredServiceId.value = structuredServiceId.value
  createOrUpdateStructuredServiceModalVisible.value = true
}

const refreshStructuredServiceInfo = async () => {
  await fetchStructuredService(structuredServiceId.value)
}

const handleViewExecution = (execution: any) => {
  currentExecution.value = execution
  executionModalVisible.value = true
}
</script>
