<script setup lang="ts">
import moment from 'moment/moment'
import { useDeleteWorkflow, useGetWorkflowsWithPage } from '@/hooks/use-workflow'
import { onMounted, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useAccountStore } from '@/stores/account'
import { useRoute, useRouter } from 'vue-router'
import CreateOrUpdateWorkflowModal from '@/views/space/workflows/components/CreateOrUpdateWorkflowModal.vue'
import { Message } from '@arco-design/web-vue'
import { createCodeFirstProject } from '@/services/spec-to-graph'
import { computed } from 'vue'
import WorkbenchListToolbar from '@/components/workbench/WorkbenchListToolbar.vue'
import WorkbenchAssetCard from '@/components/workbench/WorkbenchAssetCard.vue'
import WorkbenchAddCard from '@/components/workbench/WorkbenchAddCard.vue'

// 1.定义页面所需数据
const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const props = defineProps({
  createType: { type: String, default: '' },
})
const emits = defineEmits(['update:create-type'])
const createOrUpdateWorkflowModalVisible = ref(false)
const updateWorkflowId = ref('')
const accountStore = useAccountStore()
const {
  loading: getWorkflowsWithPageLoading,
  workflows,
  paginator,
  loadWorkflows,
} = useGetWorkflowsWithPage()
const { handleDeleteWorkflow } = useDeleteWorkflow()
const toolbarRef = ref<InstanceType<typeof WorkbenchListToolbar>>()
const codeProjectModalVisible = ref(false)
const codeProjectCreating = ref(false)
const codeProjectForm = reactive({
  name: '',
  requirement: '',
})
const selectedCategoryId = ref('')
const categoryAssetIds = ref<string[] | null>(null)
const visibleWorkflows = computed(() => categoryAssetIds.value === null ? workflows.value : workflows.value.filter((item) => categoryAssetIds.value?.includes(item.id)))
const setCategoryFilter = (assetIds: string[] | null) => { categoryAssetIds.value = assetIds }

const openWorkflowInNewTab = (workflowId: string) => {
  const { href } = router.resolve({
    name: 'space-workflows-detail',
    params: { workflow_id: workflowId },
  })
  window.open(href, '_blank', 'noopener,noreferrer')
}

const openCodeProjectModal = () => {
  codeProjectForm.name = ''
  codeProjectForm.requirement = ''
  codeProjectModalVisible.value = true
}

const createCodeProject = async () => {
  const requirement = codeProjectForm.requirement.trim()
  if (!requirement) {
    Message.warning('请先描述你想实现的功能')
    return
  }
  try {
    codeProjectCreating.value = true
    const response = await createCodeFirstProject({
      name: codeProjectForm.name.trim() || undefined,
      requirement,
    })
    await router.push({
      name: 'space-workflows-spec-to-graph',
      query: { project_id: response.data.project_id },
    })
  } catch {
    Message.error('创建项目失败，请稍后重试')
  } finally {
    codeProjectCreating.value = false
  }
}

// 2.定义滚动数据分页处理器
const handleScroll = async (event: UIEvent) => {
  // 1.获取滚动距离、可滚动的最大距离、客户端/浏览器窗口的高度
  const { scrollTop, scrollHeight, clientHeight } = event.target as HTMLElement

  // 2.判断是否滑动到底部
  if (scrollTop + clientHeight >= scrollHeight - 10) {
    if (getWorkflowsWithPageLoading.value) return
    await loadWorkflows(String(route.query?.search_word ?? ''), '')
  }
}

// 页面DOM加载完毕后执行
onMounted(async () => {
  // 初始化工作流数据数据
  await Promise.all([
    loadWorkflows(String(route.query?.search_word ?? ''), '', true),
  ])
})

watch(
  () => props.createType,
  (newValue) => {
    if (newValue === 'workflow') {
      updateWorkflowId.value = ''
      createOrUpdateWorkflowModalVisible.value = true
      emits('update:create-type', '')
    }
    if (newValue === 'code_project') {
      openCodeProjectModal()
      emits('update:create-type', '')
    }
  },
)

watch(
  () => route.query?.search_word,
  async () => await loadWorkflows(String(route.query?.search_word ?? ''), '', true),
)

watch(
  () => route.query?.create_type,
  async (createType) => {
    if (createType !== 'code_project') return
    openCodeProjectModal()
    await router.replace({ query: { ...route.query, create_type: undefined } })
  },
  { immediate: true },
)
</script>

<template>
  <a-spin
    :loading="getWorkflowsWithPageLoading"
    class="workbench-list-content scrollbar-w-none"
    @scroll="handleScroll"
  >
    <WorkbenchListToolbar
      ref="toolbarRef"
      v-model="selectedCategoryId"
      asset-type="workflow"
      :assets="workflows.map((item) => ({ id: item.id, name: item.name }))"
      route-search
      :empty="visibleWorkflows.length === 0"
      @filter="setCategoryFilter"
    />
    <!-- 底部工作流列表 -->
    <a-row class="workbench-list-grid flex-1" :gutter="[20, 20]">
      <!-- 有数据的UI状态 -->
      <a-col v-for="workflow in visibleWorkflows" :key="workflow.id" :span="6">
        <WorkbenchAssetCard
          :name="workflow.name"
          :image="workflow.icon"
          :description="workflow.description"
          :meta="`${workflow.tool_call_name} · ${workflow.node_count} ${t('space.nodeCount')}`"
          :status="workflow.status === 'published' ? '已发布' : '草稿'"
          :status-color="workflow.status === 'published' ? 'green' : 'blue'"
          open-mode="new-tab"
          @open="openWorkflowInNewTab(workflow.id)"
        >
          <template #actions>
              <!-- 操作按钮 -->
              <a-dropdown position="br">
                <a-button type="text" size="small" class="rounded-lg !text-gray-700">
                  <template #icon>
                    <icon-more />
                  </template>
                </a-button>
                <template #content>
                  <a-doption
                    @click="
                      () => {
                        updateWorkflowId = workflow.id
                        createOrUpdateWorkflowModalVisible = true
                      }
                    "
                  >
                    {{ t('common.edit') }}
                  </a-doption>
                  <a-doption
                    class="text-red-700"
                    @click="
                      async () =>
                        await handleDeleteWorkflow(workflow.id, async () => {
                          await loadWorkflows(String(route.query?.search_word ?? ''), '', true)
                        })
                    "
                  >
                    {{ t('common.delete') }}
                  </a-doption>
                </template>
              </a-dropdown>
          </template>
          <template #footer>
            <a-avatar :size="18" class="bg-blue-700">
              <icon-user />
            </a-avatar>
            <div class="text-xs text-gray-400">
              {{ accountStore.account.name }} · {{ t('space.recentEdit') }}
              {{ moment(workflow.updated_at * 1000).format('MM-DD HH:mm') }}
            </div>
          </template>
        </WorkbenchAssetCard>
      </a-col>
      <a-col v-if="selectedCategoryId" :span="6">
        <WorkbenchAddCard title="添加工作流" @click="toolbarRef?.openCategoryContentPicker()" />
      </a-col>
      <!-- 没数据的UI状态 -->
      <a-col v-if="visibleWorkflows.length === 0 && !selectedCategoryId" :span="24">
        <a-empty
          :description="t('space.emptyWorkflows')"
          class="h-[400px] flex flex-col items-center justify-center"
        />
      </a-col>
    </a-row>
    <!-- 加载器 -->
    <a-row v-if="paginator.total_page >= 2 && (getWorkflowsWithPageLoading || paginator.current_page > paginator.total_page)">
      <!-- 加载数据中 -->
      <a-col v-if="getWorkflowsWithPageLoading" :span="24" align="center">
        <a-space class="my-4">
          <a-spin />
          <div class="text-gray-400">{{ t('common.loading') }}</div>
        </a-space>
      </a-col>
      <!-- 数据加载完成 -->
      <a-col v-else :span="24" align="center">
        <div class="text-gray-400 my-4">{{ t('common.loadedAll') }}</div>
      </a-col>
    </a-row>
    <!-- 新建/修改模态窗 -->
    <create-or-update-workflow-modal
      v-model:visible="createOrUpdateWorkflowModalVisible"
      v-model:workflow_id="updateWorkflowId"
      :callback="async () => await loadWorkflows(String(route.query?.search_word ?? ''), '', true)"
    />
    <a-modal
      v-model:visible="codeProjectModalVisible"
      title="从需求创建代码项目"
      :mask-closable="!codeProjectCreating"
      :closable="!codeProjectCreating"
      :footer="false"
    >
      <p class="mb-5 text-sm leading-6 text-gray-500">
        先写下你想实现的功能。项目创建后会进入需求对话，逐步确认输入、输出、规则和验收方式。
      </p>
      <a-form :model="codeProjectForm" layout="vertical">
        <a-form-item label="项目名称（可选）">
          <a-input v-model="codeProjectForm.name" placeholder="例如：订单金额核验" allow-clear />
        </a-form-item>
        <a-form-item label="需求描述" required>
          <a-textarea
            v-model="codeProjectForm.requirement"
            :auto-size="{ minRows: 7, maxRows: 12 }"
            placeholder="例如：我需要一个页面，录入多笔金额后自动计算平均值，并提示异常数据。"
          />
        </a-form-item>
      </a-form>
      <div class="-mt-1 text-xs text-gray-400">首次确认后会保存项目与对话记录，后续可以随时从资产继续编辑。</div>
      <div class="mt-6 flex justify-end gap-2">
        <a-button :disabled="codeProjectCreating" @click="codeProjectModalVisible = false">取消</a-button>
        <a-button type="primary" :loading="codeProjectCreating" @click="createCodeProject">开始需求讨论</a-button>
      </div>
    </a-modal>
  </a-spin>
</template>

<style scoped></style>
