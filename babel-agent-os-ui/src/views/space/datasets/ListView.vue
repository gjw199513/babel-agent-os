<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import moment from 'moment'
import type { ValidatedError } from '@arco-design/web-vue'
import {
  useCreateOrUpdateDataset,
  useDeleteDataset,
  useGetDataset,
  useGetDatasetsWithPage,
} from '@/hooks/use-dataset'
import { useUploadImage } from '@/hooks/use-upload-file'
import WorkbenchListToolbar from '@/components/workbench/WorkbenchListToolbar.vue'
import { openRouteInNewTab } from '@/utils/open-in-new-tab'
import WorkbenchAssetCard from '@/components/workbench/WorkbenchAssetCard.vue'
import WorkbenchAddCard from '@/components/workbench/WorkbenchAddCard.vue'

// 1.定义页面所需数据
const route = useRoute()
const router = useRouter()
const { t } = useI18n()
const props = defineProps({
  createType: { type: String, default: '' },
})
const emits = defineEmits(['update:create-type'])
let updateDatasetID = ''
const { dataset, loadDataset } = useGetDataset()
const { loading, datasets, paginator, loadDatasets } = useGetDatasetsWithPage()
const { image_url, handleUploadImage } = useUploadImage()
const {
  loading: submitLoading,
  form,
  formRef,
  saveDataset,
  showUpdateModal,
  updateShowUpdateModal,
} = useCreateOrUpdateDataset()
const { handleDelete } = useDeleteDataset()
const search_word = computed(() => {
  return String(route.query?.search_word ?? '')
})
const selectedCategoryId = ref('')
const toolbarRef = ref<InstanceType<typeof WorkbenchListToolbar>>()
const categoryAssetIds = ref<string[] | null>(null)
const visibleDatasets = computed(() => categoryAssetIds.value === null ? datasets.value : datasets.value.filter((item) => categoryAssetIds.value?.includes(item.id)))
const setCategoryFilter = (assetIds: string[] | null) => { categoryAssetIds.value = assetIds }
const openDatasetInNewTab = (datasetId: string) => openRouteInNewTab(router, {
  name: 'space-datasets-documents-list',
  params: { dataset_id: datasetId },
})

// 2.定义滚动数据分页处理器
const handleScroll = async (event: UIEvent) => {
  // 2.1 获取滚动距离、可滚动的最大距离、客户端/浏览器窗口的高度
  const { scrollTop, scrollHeight, clientHeight } = event.target as HTMLElement

  // 2.2 判断是否滑动到底部
  if (scrollTop + clientHeight >= scrollHeight - 10) {
    if (loading.value) return
    await loadDatasets(false, search_word.value)
  }
}

// 3.定义编辑知识库处理器
const handleUpdate = (dataset_id: string) => {
  updateShowUpdateModal(true, async () => {
    // 1.调用api获取知识库详情
    await loadDataset(dataset_id)
    updateDatasetID = dataset_id

    // 2.更新表单数据
    formRef.value?.resetFields()
    form.value.fileList = dataset.value.icon
      ? [{ uid: '1', name: t('space.datasetIcon'), url: dataset.value.icon }]
      : []
    form.value.icon = dataset.value.icon
    form.value.name = dataset.value.name
    form.value.description = dataset.value.description
  })
}

// 4.定义取消显示模态窗
const handleCancel = () => {
  updateShowUpdateModal(false, async () => {
    // 1.重置整个表单数据
    updateDatasetID = ''
    formRef.value?.resetFields()

    // 2.隐藏表单模态窗
    emits('update:create-type', '')
  })
}

// 5.定义提交模态窗处理器
const handleSubmit = async ({ errors }: { errors: Record<string, ValidatedError> | undefined }) => {
  // 1.如果出错则直接抛出
  if (errors) return

  // 2.调用保存知识库服务
  await saveDataset(updateDatasetID)

  // 3.关闭模态窗并且刷新数据
  handleCancel()
  await loadDatasets(true)
}

// 6.监听路由query的变化
watch(
  () => route.query?.search_word,
  (newValue) => loadDatasets(true, String(newValue)),
)

// 7.页面DOM加载后加载数据
onMounted(() => {
  loadDatasets(true, search_word.value)
})
</script>

<template>
  <a-spin
    :loading="loading"
    class="workbench-list-content scrollbar-w-none"
    @scroll="handleScroll"
  >
    <WorkbenchListToolbar
      ref="toolbarRef"
      v-model="selectedCategoryId"
      asset-type="dataset"
      :assets="datasets.map((item) => ({ id: item.id, name: item.name }))"
      route-search
      :empty="visibleDatasets.length === 0"
      @filter="setCategoryFilter"
    />
    <!-- 底部知识库列表 -->
    <a-row class="workbench-list-grid flex-1" :gutter="[20, 20]">
      <!-- 有数据的UI状态 -->
      <a-col v-for="dataset in visibleDatasets" :key="dataset.id" :span="6">
        <WorkbenchAssetCard
          :name="dataset.name"
          :image="dataset.icon"
          :description="dataset.description"
          :meta="`${dataset.document_count} ${t('space.documents')} · ${Math.round(dataset.character_count / 1000)} ${t('space.thousandChars')} · ${dataset.related_app_count} ${t('space.relatedChatServices')}`"
          open-mode="new-tab"
          @open="openDatasetInNewTab(dataset.id)"
        >
          <template #actions>
              <a-dropdown position="br">
                <a-button type="text" size="small" class="rounded-lg !text-gray-700" @click.stop>
                  <template #icon>
                    <icon-more />
                  </template>
                </a-button>
                <template #content>
                  <a-doption @click="() => handleUpdate(dataset.id)">{{ t('common.settings') }}</a-doption>
                  <a-doption
                    class="!text-red-500"
                    @click="() => handleDelete(dataset.id, () => loadDatasets(true))"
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
              {{ t('space.ownerName') }} · {{ t('space.recentEdit') }}
              {{ moment(dataset.created_at * 1000).format('MM-DD HH:mm') }}
            </div>
          </template>
        </WorkbenchAssetCard>
      </a-col>
      <a-col v-if="selectedCategoryId" :span="6">
        <WorkbenchAddCard title="添加知识库" @click="toolbarRef?.openCategoryContentPicker()" />
      </a-col>
      <!-- 没数据的UI状态 -->
      <a-col v-if="visibleDatasets.length === 0 && !selectedCategoryId" :span="24">
        <a-empty
          :description="t('space.emptyDatasets')"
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
          <div class="text-gray-400">{{ t('common.loading') }}</div>
        </a-space>
      </a-col>
      <!-- 数据加载完成 -->
      <a-col v-else :span="24" align="center">
        <div class="text-gray-400 my-4">{{ t('common.loadedAll') }}</div>
      </a-col>
    </a-row>
    <!-- 新建/修改模态窗 -->
    <a-modal
      :width="520"
      :visible="props.createType === 'dataset' || showUpdateModal"
      hide-title
      :footer="false"
      modal-class="rounded-xl"
      @cancel="handleCancel"
    >
      <!-- 顶部标题 -->
      <div class="flex items-center justify-between">
        <div class="text-lg font-bold text-gray-700">
          {{ props.createType === 'dataset' ? t('space.newDataset') : t('space.updateDataset') }}
        </div>
        <a-button type="text" class="!text-gray-700" size="small" @click="handleCancel">
          <template #icon>
            <icon-close />
          </template>
        </a-button>
      </div>
      <!-- 中间表单 -->
      <div class="pt-6">
        <a-form ref="formRef" :model="form" @submit="handleSubmit" layout="vertical">
          <a-form-item
            field="fileList"
            hide-label
          >
            <a-upload
              :limit="1"
              list-type="picture-card"
              accept="image/png, image/jpeg"
              class="!w-auto mx-auto"
              v-model:file-list="form.fileList"
              image-preview
              :custom-request="
                (option: any) => {
                  // 1.从option中获取数据
                  const { fileItem, onSuccess, onError } = option

                  // 2.使用普通异步函数完成上传
                  const uploadTask = async () => {
                    try {
                      await handleUploadImage(fileItem.file as File)
                      form.icon = image_url
                      onSuccess(image_url)
                    } catch (error) {
                      onError(error)
                    }
                  }
                  uploadTask()

                  return { abort: () => {} }
                }
              "
              :on-before-remove="
                async () => {
                  form.icon = ''
                  return true
                }
              "
            />
          </a-form-item>
          <a-form-item
            field="name"
            :label="t('space.datasetName')"
            asterisk-position="end"
            :rules="[{ required: true, message: t('space.datasetNameRequired') }]"
          >
            <a-input
              v-model="form.name"
              :placeholder="t('space.datasetNamePlaceholder')"
              show-word-limit
              :max-length="60"
            />
          </a-form-item>
          <a-form-item field="description" :label="t('space.datasetDescription')" asterisk-position="end">
            <a-textarea
              v-model="form.description"
              :auto-size="{ minRows: 4, maxRows: 6 }"
              :placeholder="t('space.datasetDescriptionPlaceholder')"
            />
          </a-form-item>
          <!-- 底部按钮 -->
          <div class="flex items-center justify-between">
            <div class=""></div>
            <a-space :size="16">
              <a-button class="rounded-lg" @click="handleCancel">{{ t('common.cancel') }}</a-button>
              <a-button
                :loading="submitLoading"
                type="primary"
                html-type="submit"
                class="rounded-lg"
              >
                {{ t('common.save') }}
              </a-button>
            </a-space>
          </div>
        </a-form>
      </div>
    </a-modal>
  </a-spin>
</template>

<style scoped></style>
