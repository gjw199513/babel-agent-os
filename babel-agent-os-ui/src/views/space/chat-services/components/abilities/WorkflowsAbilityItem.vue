<script setup lang="ts">
import { nextTick, type PropType, ref, watch } from 'vue'
import { useUpdateDraftChatServiceConfig } from '@/hooks/use-chat-service'
import { cloneDeep, isEqual } from 'lodash'
import { Message } from '@arco-design/web-vue'
import { useGetWorkflowsWithPage } from '@/hooks/use-workflow'
import WorkbenchAssetVisual from '@/components/workbench/WorkbenchAssetVisual.vue'

// 1.定义自定义组件所需数据
const props = defineProps({
  chat_service_id: { type: String, default: '', required: true },
  workflows: {
    type: Array as PropType<
      {
        id: string
        name: string
        icon: string
        description: string
      }[]
    >,
    default: () => [],
    required: true,
  },
})
const emits = defineEmits(['update:workflows'])
const { loading: updateDraftChatServiceConfigLoading, handleUpdateDraftChatServiceConfig } =
  useUpdateDraftChatServiceConfig()
const { loading, paginator, workflows: apiWorkflows, loadWorkflows } = useGetWorkflowsWithPage()
const workflowsModalVisible = ref(false)
const isWorkflowsInit = ref(false)
const activateWorkflows = ref<Record<string, any>[]>([])
const originWorkflows = ref<Record<string, any>[]>([])

// 2.定义滚动数据分页处理器
const handleScroll = async (event: UIEvent) => {
  // 2.1 获取滚动距离、可滚动的最大距离、客户端/浏览器窗口的高度
  const { scrollTop, scrollHeight, clientHeight } = event.target as HTMLElement

  // 2.2 判断是否滑动到底部
  if (scrollTop + clientHeight >= scrollHeight - 10) {
    if (loading.value) return
    await loadWorkflows('', 'published')
  }
}

// 3.定义判断工作流数据是否发生变化函数
const isWorkflowsModified = () => {
  return isEqual(activateWorkflows.value, originWorkflows.value)
}

// 4.定义取消模态窗处理器
const handleCancelWorkflowsModal = () => {
  // 4.1 隐藏模态窗
  workflowsModalVisible.value = false

  // 4.2 还原初始值
  activateWorkflows.value = originWorkflows.value
  isWorkflowsInit.value = false
}

// 7.工作流选择处理器
const handleSelectWorkflow = (idx: number) => {
  // 7.1 提取对应的工作流id
  const workflow = apiWorkflows.value[idx]

  // 7.2 检测id是否选中，如果是选中则删除
  if (activateWorkflows.value.some((activateWorkflow) => activateWorkflow.id === workflow.id)) {
    activateWorkflows.value = activateWorkflows.value.filter(
      (activateWorkflow) => activateWorkflow.id !== workflow.id,
    )
  } else {
    // 7.3 检测已关联的工作流数量
    if (activateWorkflows.value.length >= 5) {
      Message.warning('关联工作流已超过5个，无法继续关联')
      return
    }
    // 7.4 添加数据到激活工作流列表
    activateWorkflows.value.push({
      id: workflow.id,
      name: workflow.name,
      icon: workflow.icon,
      description: workflow.description,
    })
  }
}

const isWorkflowSelected = (workflowId: string) =>
  activateWorkflows.value.some((workflow) => workflow.id === workflowId)

// 8.提交更新关联工作流
const handleSubmitWorkflows = async () => {
  // 8.1 处理数据并完成API接口提交
  await handleUpdateDraftChatServiceConfig(props.chat_service_id, {
    workflows: activateWorkflows.value.map((activateWorkflow) => activateWorkflow.id),
  })

  // 8.2 接口更新更新成功，同步表单信息
  originWorkflows.value = activateWorkflows.value
  await nextTick()

  // 8.3 双向同步更新props中的数据
  emits('update:workflows', activateWorkflows.value)

  // 8.4 隐藏模态窗
  handleCancelWorkflowsModal()
}

// 10.监听草稿配置关联的工作流列表
watch(
  () => props.workflows,
  (newValue) => {
    // 10.1 检测数据是否初始化
    if (!isWorkflowsInit.value || !isWorkflowsModified()) {
      // 10.2 判断草稿配置是否已传递配置
      if (newValue && newValue.length > 0) {
        // 10.3 赋初始值
        const initData = props.workflows.map((workflow) => {
          return {
            id: workflow.id,
            name: workflow.name,
            icon: workflow.icon,
            description: workflow.description,
          }
        })
        activateWorkflows.value = cloneDeep(initData)
        originWorkflows.value = cloneDeep(initData)

        // 10.4 修改初始化状态
        isWorkflowsInit.value = true
      }
    }
  },
  { immediate: true, deep: true },
)

// 12.监听知识库模态窗显示or隐藏
watch(
  () => workflowsModalVisible.value,
  async (newValue) => {
    // 12.1 显示状态，重新加载数据，获取最新的知识库列表
    if (newValue) {
      await loadWorkflows('', 'published', true)
    } else {
      // 12.2 隐藏状态，清空数据
      apiWorkflows.value.splice(0, apiWorkflows.value.length)
    }
  },
)
</script>

<template>
  <div class="">
    <a-collapse-item key="workflows" class="app-ability-item">
      <template #header>
        <div class="text-gray-700 font-bold">工作流</div>
      </template>
      <template #extra>
        <a-button
          size="mini"
          type="text"
          class="!text-gray-700"
          @click.stop="workflowsModalVisible = true"
        >
          <template #icon>
            <icon-plus />
          </template>
        </a-button>
      </template>
      <div v-if="props.workflows?.length > 0" class="flex flex-col gap-1">
        <div
          v-for="workflow in props.workflows"
          :key="workflow.id"
          class="group flex cursor-pointer items-center justify-between rounded-lg border border-gray-200 bg-white p-3 transition-all hover:-translate-y-px hover:border-blue-300 hover:shadow-sm"
          role="button"
          tabindex="0"
          @click="workflowsModalVisible = true"
          @keydown.enter="workflowsModalVisible = true"
          @keydown.space.prevent="workflowsModalVisible = true"
        >
          <!-- 左侧工作流信息 -->
          <div class="flex items-center gap-2">
            <!-- 图标 -->
            <WorkbenchAssetVisual :name="workflow.name" :image="workflow.icon" :size="36" />
            <!-- 名称与描述信息 -->
            <div class="flex flex-col flex-1 gap-1 h-9">
              <div class="text-gray-700 font-bold leading-[18px] line-clamp-1 break-all">
                {{ workflow.name }}
                <span
                  class="ml-1 inline-flex items-center gap-1 rounded-full bg-blue-100 px-1.5 py-0.5 align-middle text-[10px] font-medium text-blue-700"
                >
                  <icon-check />
                  已绑定
                </span>
              </div>
              <div class="text-gray-500 text-xs line-clamp-1 break-all">
                {{ workflow.description }}
              </div>
            </div>
          </div>
          <!-- 右侧操作按钮 -->
          <a-button
            size="mini"
            type="text"
            class="flex-shrink-0 !text-red-700 rounded"
            title="移除工作流"
            @click.stop="
              async () => {
                const newWorkflows = props.workflows.filter((item) => item.id !== workflow.id)
                await handleUpdateDraftChatServiceConfig(props.chat_service_id, {
                  workflows: newWorkflows.map((item) => item.id),
                })
                isWorkflowsInit = false
                emits('update:workflows', newWorkflows)
              }
            "
          >
            <template #icon><icon-delete :size="16" /></template>
          </a-button>
        </div>
      </div>
      <div
        v-else
        class="rounded-lg border border-dashed border-gray-200 bg-gray-50 px-3 py-3 text-xs leading-[22px] text-gray-500"
      >
        <div>工作流可以组合多个步骤，形成稳定的业务流程。</div>
        <a-button
          size="mini"
          type="text"
          class="mt-1 !px-0 !text-blue-700"
          @click="workflowsModalVisible = true"
        >
          选择工作流
          <template #icon><icon-right /></template>
        </a-button>
      </div>
    </a-collapse-item>
    <!-- 工作流模态窗 -->
    <a-drawer
      v-model:visible="workflowsModalVisible"
      :header="false"
      :footer="false"
      width="520px"
      unmount-on-close
      @cancel="handleCancelWorkflowsModal"
    >
      <!-- 顶部标题 -->
      <div class="mb-4 flex items-center justify-between">
        <div>
          <div class="text-lg font-bold text-gray-700">选择工作流</div>
          <div class="mt-1 text-xs text-gray-400">点击工作流即可切换关联状态</div>
        </div>
        <a-button
          type="text"
          class="!text-gray-700"
          size="small"
          @click="handleCancelWorkflowsModal"
        >
          <template #icon>
            <icon-close />
          </template>
        </a-button>
      </div>
      <div class="mb-4 rounded-lg border border-blue-100 bg-blue-50/60 px-3 py-2.5">
        <div class="flex items-center justify-between text-xs">
          <span class="font-semibold text-blue-800">当前已选</span>
          <span class="text-blue-600">{{ activateWorkflows.length }} / 5 个工作流</span>
        </div>
        <div v-if="activateWorkflows.length" class="mt-2 flex flex-wrap gap-1.5">
          <span
            v-for="workflow in activateWorkflows"
            :key="workflow.id"
            class="inline-flex max-w-full items-center gap-1 rounded-full bg-white px-2 py-1 text-xs text-blue-800"
          >
            <icon-check class="flex-shrink-0" />
            <span class="truncate">{{ workflow.name }}</span>
          </span>
        </div>
        <div v-else class="mt-1 text-xs text-blue-600">暂未关联工作流</div>
      </div>
      <!-- 中间工作流容器 -->
      <div class="h-[calc(100vh-180px)] mb-4 overflow-scroll scrollbar-w-none">
        <a-spin
          :loading="loading"
          class="block h-full w-full scrollbar-w-none overflow-scroll"
          @scroll="handleScroll"
        >
          <!-- 工作流列表 -->
          <div class="flex flex-col gap-2">
            <!-- 有数据UI状态 -->
            <div
              v-for="(workflow, idx) in apiWorkflows"
              :key="workflow.id"
              :class="[
                'flex items-center gap-2 rounded-lg border px-3 py-2 cursor-pointer transition-colors hover:border-blue-300 hover:bg-blue-50/60',
                isWorkflowSelected(workflow.id)
                  ? 'border-blue-500 bg-blue-50 ring-1 ring-blue-200'
                  : 'border-gray-200',
              ]"
              @click="() => handleSelectWorkflow(idx)"
            >
              <WorkbenchAssetVisual :name="workflow.name" :image="workflow.icon" :size="24" />
              <div class="line-clamp-1 text-gray-500 flex-1">{{ workflow.name }}</div>
              <span
                v-if="isWorkflowSelected(workflow.id)"
                class="inline-flex flex-shrink-0 items-center gap-1 rounded-full bg-blue-100 px-2 py-1 text-xs font-medium text-blue-700"
              >
                <icon-check />
                已关联
              </span>
              <span v-else class="flex-shrink-0 text-xs text-gray-400">关联</span>
            </div>
            <!-- 无数据UI状态 -->
            <a-empty
              v-if="apiWorkflows.length === 0"
              description="没有可用的工作流"
              class="h-[400px] flex flex-col items-center justify-center"
            />
          </div>
          <!-- 加载器 -->
          <a-row
            v-if="
              paginator.total_page >= 2 &&
              (loading || paginator.current_page > paginator.total_page)
            "
          >
            <!-- 加载数据中 -->
            <a-col v-if="loading" :span="24" class="!text-center">
              <a-space class="my-4">
                <a-spin />
                <div class="text-gray-400">加载中</div>
              </a-space>
            </a-col>
            <!-- 数据加载完成 -->
            <a-col v-else :span="24" class="!text-center">
              <div class="text-gray-400 my-4">数据已加载完成</div>
            </a-col>
          </a-row>
        </a-spin>
      </div>
      <!-- 底部选中工作流及按钮 -->
      <div class="flex items-center justify-between">
        <!-- 左侧提示文字 -->
        <div class="text-xs text-gray-500">点击列表项即可选择或取消</div>
        <!-- 按钮组 -->
        <a-space :size="12">
          <a-button class="rounded-lg" @click="handleCancelWorkflowsModal">取消</a-button>
          <a-button
            :loading="updateDraftChatServiceConfigLoading"
            type="primary"
            class="rounded-lg"
            @click="handleSubmitWorkflows"
          >
            保存选择
          </a-button>
        </a-space>
      </div>
    </a-drawer>
  </div>
</template>

<style></style>
