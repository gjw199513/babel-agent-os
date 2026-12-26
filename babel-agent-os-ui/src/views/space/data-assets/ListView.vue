<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Message, Modal } from '@arco-design/web-vue'
import { useI18n } from 'vue-i18n'
import {
  addDataAssetField,
  deleteDataAssetField,
  deleteDataAssetRow,
  getDataAssetRows,
  getDataAssets,
  getDataAssetReferences,
  renameDataAssetField,
  updateDataAssetRow,
} from '@/services/data-asset'
import type { DataAsset, DataAssetField } from '@/models/data-asset'
import WorkbenchListToolbar from '@/components/workbench/WorkbenchListToolbar.vue'
import WorkbenchAssetCard from '@/components/workbench/WorkbenchAssetCard.vue'
import WorkbenchAddCard from '@/components/workbench/WorkbenchAddCard.vue'
import WorkbenchListPage from '@/components/workbench/WorkbenchListPage.vue'
import { openRouteInNewTab } from '@/utils/open-in-new-tab'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const isDetailRoute = computed(() => Boolean(route.params.asset_id))
const assets = ref<DataAsset[]>([])
const activeId = ref('')
const rows = ref<Record<string, unknown>[]>([])
const loading = ref(false)
const toolbarRef = ref<InstanceType<typeof WorkbenchListToolbar>>()
const page = ref(1)
const total = ref(0)
const pageSize = 20
const selectedAsset = computed(() => assets.value.find((asset) => asset.id === activeId.value) || null)
const selectedCategoryId = ref('')
const categoryAssetIds = ref<string[] | null>(null)
const visibleAssets = computed(() => categoryAssetIds.value === null ? assets.value : assets.value.filter((item) => categoryAssetIds.value?.includes(item.id)))
const setCategoryFilter = (assetIds: string[] | null) => { categoryAssetIds.value = assetIds }
const openDataAssetInNewTab = (assetId: string) => openRouteInNewTab(router, {
  name: 'space-data-assets-detail',
  params: { asset_id: assetId },
})
const columns = computed(() => selectedAsset.value?.schema || [])
const editorVisible = ref(false)
const editorMode = ref<'cell' | 'rename' | 'add'>('cell')
const editorField = ref<DataAssetField | null>(null)
const editorRow = ref<Record<string, unknown> | null>(null)
const editorText = ref('')
const editorNumber = ref<number | undefined>(undefined)
const editorBoolean = ref(false)
const editorFieldName = ref('')
const editorFieldType = ref('text')
const editorSubmitting = ref(false)
const fieldTypeOptions = ['string', 'text', 'integer', 'decimal', 'float', 'boolean', 'date', 'time', 'datetime', 'json']
const editorTitle = computed(() => {
  if (editorMode.value === 'add') return t('dataAssets.addFieldTitle')
  if (editorMode.value === 'rename') return t('dataAssets.renameFieldTitle')
  return `${t('dataAssets.editValueTitle')} · ${editorField.value?.name || ''}`
})
const editorInputKind = computed(() => {
  if (editorField.value?.type === 'boolean') return 'boolean'
  if (['integer', 'decimal', 'float'].includes(editorField.value?.type || '')) return 'number'
  return 'text'
})

const loadAssets = async () => {
  const response = await getDataAssets()
  assets.value = response.data
  if (isDetailRoute.value) {
    activeId.value = String(route.params.asset_id || '')
    page.value = 1
    await loadRows()
  } else {
    activeId.value = ''
    rows.value = []
    total.value = 0
  }
}
const refreshPage = async () => {
  page.value = 1
  await loadAssets()
}
const loadRows = async () => {
  if (!activeId.value) return
  loading.value = true
  try {
    const response = await getDataAssetRows(activeId.value, { current_page: page.value, page_size: pageSize })
    rows.value = response.data.rows
    total.value = response.data.paginator.total_record
  } finally {
    loading.value = false
  }
}
const editCell = (row: Record<string, unknown>, field: DataAssetField) => {
  editorMode.value = 'cell'
  editorField.value = field
  editorRow.value = row
  const value = row[field.name]
  editorText.value = String(value ?? '')
  editorNumber.value = value === null || value === undefined || value === '' ? undefined : Number(value)
  editorBoolean.value = value === true || value === 'true' || value === 1
  editorVisible.value = true
}
const removeRow = (row: Record<string, unknown>) => {
  Modal.confirm({
    title: t('dataAssets.deleteRow'),
    content: t('dataAssets.deleteRowConfirm'),
    okText: t('common.delete'),
    cancelText: t('common.cancel'),
    okButtonProps: { status: 'danger' },
    maskClosable: false,
    onOk: async () => {
      await deleteDataAssetRow(activeId.value, String(row._id), Number(row._version))
      await refreshPage()
      Message.success(t('dataAssets.operationSuccess'))
    },
  })
}
const addField = () => {
  editorMode.value = 'add'
  editorField.value = null
  editorRow.value = null
  editorFieldName.value = ''
  editorFieldType.value = 'text'
  editorVisible.value = true
}
const renameField = (field: DataAssetField) => {
  editorMode.value = 'rename'
  editorField.value = field
  editorRow.value = null
  editorText.value = field.name
  editorVisible.value = true
}
const submitEditor = async () => {
  if (editorSubmitting.value) return
  editorSubmitting.value = true
  try {
    if (editorMode.value === 'add') {
      const name = editorFieldName.value.trim()
      if (!name) {
        Message.warning(t('dataAssets.fieldNameRequired'))
        return
      }
      await addDataAssetField(activeId.value, {
        name,
        type: editorFieldType.value,
        nullable: true,
        default: null,
        description: '',
      })
      editorVisible.value = false
      await refreshPage()
      Message.success(t('dataAssets.operationSuccess'))
      return
    }
    if (editorMode.value === 'rename') {
      const field = editorField.value
      const nextName = editorText.value.trim()
      if (!field || !nextName || nextName === field.name) return
      const execute = async () => {
        await renameDataAssetField(activeId.value, field.name, nextName)
        await refreshPage()
        Message.success(t('dataAssets.operationSuccess'))
      }
      const references = (await getDataAssetReferences(activeId.value, field.name)).data
      editorVisible.value = false
      if (references.length) {
        Modal.confirm({
          title: t('dataAssets.referenceWarning'),
          content: `${t('dataAssets.referenceWarningContent')} ${references.map((item) => item.name).join(', ')}`,
          okText: t('dataAssets.continueAction'),
          cancelText: t('common.cancel'),
          maskClosable: false,
          onOk: execute,
        })
      } else await execute()
      return
    }
    const field = editorField.value
    const row = editorRow.value
    if (!field || !row) return
    let value: unknown = editorText.value
    if (editorInputKind.value === 'number') value = editorNumber.value ?? null
    if (editorInputKind.value === 'boolean') value = editorBoolean.value
    await updateDataAssetRow(activeId.value, String(row._id), { [field.name]: value }, Number(row._version))
    editorVisible.value = false
    await refreshPage()
    Message.success(t('dataAssets.operationSuccess'))
  } finally {
    editorSubmitting.value = false
  }
}
const handleEditorCancel = () => {
  if (!editorSubmitting.value) editorVisible.value = false
}
const handleFieldMenu = (action: string | number, field: DataAssetField) => {
  if (String(action) === 'rename') return renameField(field)
  if (String(action) === 'delete') return removeField(field)
}
const removeField = (field: DataAssetField) => {
  const execute = async () => {
    await deleteDataAssetField(activeId.value, field.name)
    await refreshPage()
    Message.success(t('dataAssets.operationSuccess'))
  }
  getDataAssetReferences(activeId.value, field.name).then(({ data: references }) => {
    const content = references.length
      ? `${t('dataAssets.deleteFieldConfirm')} ${references.map((item) => item.name).join(', ')}`
      : t('dataAssets.deleteFieldConfirm')
    Modal.confirm({
      title: t('dataAssets.deleteField'),
      content,
      okText: t('dataAssets.deleteField'),
      cancelText: t('common.cancel'),
      okButtonProps: { status: 'danger' },
      maskClosable: false,
      onOk: execute,
    })
  })
}
onMounted(loadAssets)
</script>

<template>
  <a-layout v-if="isDetailRoute" class="h-full bg-transparent">
    <a-layout-header class="!h-auto px-8 pt-8 pb-5 bg-transparent">
      <div class="flex items-center justify-between">
        <div>
          <h1 class="text-2xl font-bold text-[var(--app-text)]">{{ t('dataAssets.title') }}</h1>
          <p class="mt-1 text-sm text-[var(--app-text-muted)]">{{ t('dataAssets.subtitle') }}</p>
        </div>
        <a-button v-if="isDetailRoute" type="primary" :disabled="!activeId" @click="addField">{{ t('dataAssets.addField') }}</a-button>
      </div>
    </a-layout-header>
    <a-layout-content class="min-h-0 px-8 pb-8">
        <a-card v-if="selectedAsset" class="min-h-0 h-full overflow-hidden" :bordered="false">
          <div class="mb-4 flex items-center justify-between">
            <div>
              <div class="text-lg font-semibold text-[var(--app-text)]">{{ selectedAsset.name }}</div>
              <div class="mt-1 flex items-center gap-2 text-xs text-[var(--app-text-muted)]">
                <span>{{ t('dataAssets.physicalTableName') }}</span>
                <code class="rounded bg-[var(--app-surface-muted)] px-1.5 py-0.5 text-[11px] text-[var(--app-text-secondary)]">{{ selectedAsset.physical_table_name }}</code>
              </div>
            </div>
            <div class="text-xs text-[var(--app-text-muted)]">{{ total }} {{ t('dataAssets.records') }}</div>
          </div>
          <a-spin :loading="loading" class="block h-[calc(100%-48px)]">
            <a-table :data="rows" :pagination="{ current: page, pageSize, total, showTotal: true }" @page-change="(next: number) => { page = next; loadRows() }">
              <template #columns>
                <a-table-column v-for="field in columns" :key="field.name" :title="field.name" :data-index="field.name">
                  <template #title>
                    <div class="flex items-center gap-1.5">
                      <span>{{ field.name }}</span>
                      <span class="text-xs font-normal text-[var(--app-text-muted)]">· {{ field.type }}</span>
                      <a-dropdown trigger="click" position="br" @select="(action) => { if (typeof action === 'string' || typeof action === 'number') handleFieldMenu(action, field) }">
                        <a-button type="text" size="mini" class="!h-6 !w-6 !p-0 text-[var(--app-text-muted)] hover:text-[var(--app-text)]" :aria-label="`${field.name} ${t('dataAssets.fieldActions')}`">
                          <template #icon><icon-more :size="14" /></template>
                        </a-button>
                        <template #content>
                          <a-doption value="rename">{{ t('dataAssets.renameField') }}</a-doption>
                          <a-doption value="delete" class="!text-red-500">{{ t('dataAssets.deleteField') }}</a-doption>
                        </template>
                      </a-dropdown>
                    </div>
                  </template>
                  <template #cell="{ record }">
                    <button class="max-w-[220px] truncate text-left text-[var(--app-text)] hover:text-[var(--app-primary)]" @click="editCell(record, field)">{{ String(record[field.name] ?? '') }}</button>
                  </template>
                </a-table-column>
                <a-table-column :title="t('dataAssets.actions')" :width="90">
                  <template #cell="{ record }"><a-button type="text" status="danger" size="small" @click="removeRow(record)">{{ t('common.delete') }}</a-button></template>
                </a-table-column>
              </template>
            </a-table>
          </a-spin>
        </a-card>
        <a-card v-else class="flex items-center justify-center" :bordered="false"><a-empty :description="t('dataAssets.empty')" /></a-card>
    </a-layout-content>
    <a-modal
      v-model:visible="editorVisible"
      :title="editorTitle"
      :ok-text="t('common.save')"
      :cancel-text="t('common.cancel')"
      :ok-loading="editorSubmitting"
      :width="480"
      @ok="submitEditor"
      @cancel="handleEditorCancel"
    >
      <a-form :model="{ fieldName: editorFieldName, fieldType: editorFieldType, text: editorText, number: editorNumber, boolean: editorBoolean }" layout="vertical" class="pt-2">
        <template v-if="editorMode === 'add'">
          <a-form-item :label="t('dataAssets.fieldNameLabel')" required>
            <a-input v-model="editorFieldName" :placeholder="t('dataAssets.fieldName')" allow-clear />
          </a-form-item>
          <a-form-item :label="t('dataAssets.fieldTypeLabel')" required>
            <a-select v-model="editorFieldType" :options="fieldTypeOptions" />
          </a-form-item>
        </template>
        <a-form-item v-else-if="editorMode === 'rename'" :label="t('dataAssets.fieldNameLabel')" required>
          <a-input v-model="editorText" :placeholder="t('dataAssets.fieldName')" allow-clear />
        </a-form-item>
        <a-form-item v-else :label="t('dataAssets.valueLabel')">
          <a-input
            v-if="editorInputKind === 'text'"
            v-model="editorText"
            :placeholder="t('dataAssets.valuePlaceholder')"
            allow-clear
          />
          <a-input-number
            v-else-if="editorInputKind === 'number'"
            v-model="editorNumber"
            class="w-full"
            :placeholder="t('dataAssets.valuePlaceholder')"
          />
          <a-switch v-else v-model="editorBoolean" />
        </a-form-item>
      </a-form>
    </a-modal>
  </a-layout>
  <WorkbenchListPage
    v-else
    :title="t('dataAssets.title')"
    :description="t('dataAssets.subtitle')"
    :eyebrow="t('nav.assets')"
    icon="icon-storage"
    :show-header="false"
    flush
  >
    <template #toolbar>
      <WorkbenchListToolbar
        ref="toolbarRef"
        v-model="selectedCategoryId"
        asset-type="data_asset"
        :assets="assets.map((item) => ({ id: item.id, name: item.name }))"
        route-search
        :empty="visibleAssets.length === 0"
        @filter="setCategoryFilter"
      />
    </template>
    <div class="workbench-list-grid">
      <WorkbenchAssetCard
        v-for="asset in visibleAssets"
        :key="asset.id"
        :name="asset.name"
        :meta="`${asset.schema.length} ${t('dataAssets.fields')}`"
        open-mode="new-tab"
        @open="openDataAssetInNewTab(asset.id)"
      >
        <template #footer>
          <code class="data-asset-card__table" :title="asset.physical_table_name">{{ asset.physical_table_name }}</code>
        </template>
      </WorkbenchAssetCard>
      <WorkbenchAddCard
        v-if="selectedCategoryId"
        title="添加数据资产"
        @click="toolbarRef?.openCategoryContentPicker()"
      />
    </div>
    <div v-if="!visibleAssets.length && !selectedCategoryId" class="workbench-list-empty">
      <a-empty :description="t('dataAssets.empty')" />
    </div>
  </WorkbenchListPage>
</template>

<style scoped>
.data-asset-library :deep(.arco-card-body) {
  height: 100%;
  padding: 14px;
}

.data-asset-card__table {
  width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.data-asset-card__table {
  color: var(--app-text-muted);
  font-size: 10px;
}

.data-asset-card__meta {
  margin-top: auto;
  color: var(--app-text-subtle);
  font-size: 11px;
}
</style>
