<script setup lang="ts">
import moment from 'moment/moment'
import { useDeleteWorkflow, useGetWorkflowsWithPage } from '@/hooks/use-workflow'
import { onMounted, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useAccountStore } from '@/stores/account'
import { useRoute, useRouter } from 'vue-router'
import CreateOrUpdateWorkflowModal from '@/views/space/workflows/components/CreateOrUpdateWorkflowModal.vue'
import { Message } from '@arco-design/web-vue'
import { getWorkbenchPins, toggleWorkbenchPin } from '@/utils/workbench-pins'
import { createCodeFirstProject } from '@/services/spec-to-graph'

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
const pinnedWorkflowIds = ref<string[]>([])
const codeProjectModalVisible = ref(false)
const codeProjectCreating = ref(false)
const codeProjectForm = reactive({
  name: '',
  requirement: '',
})

const refreshPinnedState = async () => {
  pinnedWorkflowIds.value = (await getWorkbenchPins())
    .filter((pin) => pin.type === 'workflow')
    .map((pin) => pin.id)
}

const isPinned = (id: string) => pinnedWorkflowIds.value.includes(id)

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

const handleTogglePin = async (workflow: (typeof workflows.value)[number]) => {
  const pinned = await toggleWorkbenchPin({
    type: 'workflow',
    id: workflow.id,
    name: workflow.name,
    description: workflow.description,
    icon: workflow.icon,
    status: workflow.status,
    href: `/space/workflows/${workflow.id}`,
    meta: `${workflow.node_count} ${t('space.nodeCount')} · ${workflow.status === 'published' ? '已发布' : '草稿'}`,
    updatedAt: workflow.updated_at,
  })
  await refreshPinnedState()
  Message.success(pinned ? '已钉到首页' : '已从首页取消钉选')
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
    refreshPinnedState(),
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
    class="block h-full w-full scrollbar-w-none overflow-scroll"
    @scroll="handleScroll"
  >
    <!-- 底部工作流列表 -->
    <a-row :gutter="[20, 20]" class="flex-1">
      <!-- 有数据的UI状态 -->
      <a-col v-for="workflow in workflows" :key="workflow.id" :span="6">
        <a-card hoverable class="cursor-pointer rounded-lg">
          <!-- 顶部工作流名称 -->
          <div class="flex items-center gap-3 mb-3">
            <!-- 左侧图标 -->
            <a-avatar :size="40" shape="square" :image-url="workflow.icon" />
            <!-- 右侧信息 -->
            <div class="flex flex-1 justify-between">
              <div class="flex flex-col">
                <router-link
                  :to="{
                    name: 'space-workflows-detail',
                    params: { workflow_id: workflow.id },
                  }"
                  class="text-base text-gray-900 font-bold"
                >
                  {{ workflow.name }}
                  <icon-check-circle-fill
                    v-if="workflow.status === 'published'"
                    class="text-green-700"
                  />
                </router-link>
                <div class="text-xs text-gray-500 line-clamp-1">
                  {{ workflow.tool_call_name }} · {{ workflow.node_count }} {{ t('space.nodeCount') }}
                </div>
              </div>
              <a-button
                type="text"
                size="small"
                class="rounded-lg !text-gray-700"
                @click.stop="handleTogglePin(workflow)"
              >
                <template #icon>
                  <icon-star-fill v-if="isPinned(workflow.id)" />
                  <icon-star v-else />
                </template>
              </a-button>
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
            </div>
          </div>
          <!-- 工作流的描述信息 -->
          <div class="leading-[18px] text-gray-500 h-[72px] line-clamp-4 mb-2 break-all">
            {{ workflow.description }}
          </div>
          <!-- 对话式服务的归属者信息 -->
          <div class="flex items-center gap-1.5">
            <a-avatar :size="18" class="bg-blue-700">
              <icon-user />
            </a-avatar>
            <div class="text-xs text-gray-400">
              {{ accountStore.account.name }} · {{ t('space.recentEdit') }}
              {{ moment(workflow.updated_at * 1000).format('MM-DD HH:mm') }}
            </div>
          </div>
        </a-card>
      </a-col>
      <!-- 没数据的UI状态 -->
      <a-col v-if="workflows.length === 0" :span="24">
        <a-empty
          :description="t('space.emptyWorkflows')"
          class="h-[400px] flex flex-col items-center justify-center"
        />
      </a-col>
    </a-row>
    <!-- 加载器 -->
    <a-row v-if="paginator.total_page >= 2">
      <!-- 加载数据中 -->
      <a-col v-if="paginator.current_page <= paginator.total_page" :span="24" align="center">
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
      <a-form layout="vertical">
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
