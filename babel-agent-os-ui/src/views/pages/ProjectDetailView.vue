<script setup lang="ts">
import { ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Message, Modal } from '@arco-design/web-vue'
import { archiveWorkbenchProject, getWorkbenchProject, pinWorkbenchProject } from '@/services/workbench'
import type { WorkbenchProject } from '@/models/workbench'
import WorkbenchAssetVisual from '@/components/workbench/WorkbenchAssetVisual.vue'
import { useI18n } from 'vue-i18n'
import { getWorkbenchAssetTypeLabel, getWorkbenchAssetTypeTagColor } from '@/utils/workbench-asset-type'
import { openRouteInNewTab } from '@/utils/open-in-new-tab'

const route = useRoute()
const router = useRouter()
const { t } = useI18n()
const loading = ref(true)
const project = ref<WorkbenchProject | null>(null)
const actionLoading = ref<'pin' | 'delete' | ''>('')
let loadVersion = 0

const loadProject = async () => {
  const version = ++loadVersion
  loading.value = true
  project.value = null
  try {
    const nextProject = (await getWorkbenchProject(String(route.params.project_id))).data
    if (version === loadVersion) project.value = nextProject
  } finally {
    if (version === loadVersion) loading.value = false
  }
}

const openAsset = (href: string) => {
  if (href) openRouteInNewTab(router, href)
}

const pinProject = async () => {
  if (!project.value || actionLoading.value) return
  actionLoading.value = 'pin'
  try {
    project.value = (await pinWorkbenchProject(project.value.id)).data
    Message.success('项目已置顶到最前')
  } finally {
    actionLoading.value = ''
  }
}

const confirmDeleteProject = () => {
  if (!project.value || actionLoading.value) return
  Modal.confirm({
    title: '删除这个项目？',
    content: `删除“${project.value.name}”后，项目会从工作台移除，但项目里的原始资产不会被删除。`,
    okText: '删除项目',
    cancelText: '取消',
    okButtonProps: { status: 'danger' },
    onOk: async () => {
      if (!project.value) return
      actionLoading.value = 'delete'
      try {
        await archiveWorkbenchProject(project.value.id)
        Message.success('项目已删除')
        await router.push({ name: 'pages-home' })
      } finally {
        actionLoading.value = ''
      }
    },
  })
}

const assetTypeLabel = (assetType: string) => getWorkbenchAssetTypeLabel(assetType, t)
const assetTypeTagColor = (assetType: string) => getWorkbenchAssetTypeTagColor(assetType)

watch(() => route.params.project_id, loadProject, { immediate: true })
</script>

<template>
  <main class="project-detail-page">
    <a-spin :loading="loading" class="project-detail-spin">
      <template v-if="project">
        <header class="project-detail-header" :style="{ '--project-accent': project.color }">
          <div class="project-detail-header__identity">
            <WorkbenchAssetVisual
              :name="project.name"
              :size="64"
              :style="{ '--asset-visual-from': project.color, '--asset-visual-to': project.color }"
            />
            <div class="project-detail-header__copy">
              <p>项目</p>
              <h1>{{ project.name }}</h1>
              <span>{{ project.description || '项目资产集合' }}</span>
            </div>
          </div>
          <div class="project-detail-header__actions">
            <a-dropdown trigger="click" position="br" :popup-translate="[0, 8]">
              <a-button
                type="secondary"
                shape="circle"
                aria-label="项目操作"
                :loading="Boolean(actionLoading)"
              >
                <template #icon><icon-more /></template>
              </a-button>
              <template #content>
                <a-doption :disabled="Boolean(actionLoading)" @click="pinProject">
                  <template #icon><icon-pushpin :size="16" /></template>
                  置顶
                </a-doption>
                <a-doption class="project-detail-action-delete" :disabled="Boolean(actionLoading)" @click="confirmDeleteProject">
                  <template #icon><icon-delete :size="16" /></template>
                  删除项目
                </a-doption>
              </template>
            </a-dropdown>
          </div>
        </header>
        <section class="project-assets">
          <div class="project-assets__heading">
            <div>
              <p>PROJECT ASSETS</p>
              <h2>全部资产</h2>
            </div>
            <span>{{ project.assets?.length || 0 }} 项</span>
          </div>
          <a-empty v-if="!project.assets?.length" description="这个项目还没有资产" />
          <div v-else class="project-asset-list">
            <button
              v-for="asset in project.assets"
              :key="`${asset.asset_type}:${asset.asset_id}`"
              type="button"
              class="project-asset-row"
              :disabled="asset.available === false || !asset.href"
              @click="openAsset(asset.href)"
            >
              <WorkbenchAssetVisual :name="asset.name" :image="asset.icon" :size="34" />
              <span class="project-asset-row__main">
                <strong>{{ asset.name }}</strong>
                <span class="project-asset-row__meta">
                  <a-tag size="small" :color="assetTypeTagColor(asset.asset_type)">
                    {{ assetTypeLabel(asset.asset_type) }}
                  </a-tag>
                  <small>{{ asset.description || '暂无描述' }}</small>
                </span>
              </span>
              <span class="project-asset-row__status">{{ asset.available === false ? '不可用' : '打开详情' }}</span>
              <icon-right v-if="asset.available !== false" />
            </button>
          </div>
        </section>
      </template>
    </a-spin>
  </main>
</template>

<style scoped>
.project-detail-page { box-sizing: border-box; height: 100%; min-height: 0; overflow: auto; padding: 24px 32px 48px; background: var(--app-bg); color: var(--app-text); }
.project-detail-spin { display: block; max-width: 980px; margin: 28px auto 0; }
.project-detail-header { display: flex; align-items: center; gap: 18px; padding: 24px; border: 1px solid color-mix(in srgb, var(--project-accent, var(--app-primary)) 28%, var(--app-border)); border-radius: 12px; background: var(--app-surface); }
.project-detail-header__identity { display: flex; min-width: 0; align-items: center; gap: 18px; }
.project-detail-header__copy { min-width: 0; }
.project-detail-header__actions { margin-left: auto; flex: 0 0 auto; }
.project-detail-header__actions :deep(.arco-btn) { border-color: var(--app-border); color: var(--app-text-muted); }
.project-detail-header__actions :deep(.arco-btn:hover) { border-color: var(--project-accent, var(--app-primary)); color: var(--project-accent, var(--app-primary)); }
:deep(.project-detail-action-delete) { color: var(--app-danger, #dc2626); }
.project-detail-header p, .project-assets__heading p { margin: 0 0 6px; color: var(--app-primary); font-size: 12px; font-weight: 800; letter-spacing: .08em; }
.project-detail-header h1 { margin: 0 0 6px; font-size: 28px; }
.project-detail-header span { color: var(--app-text-muted); }
.project-detail-icon { display: flex; width: 64px; height: 64px; align-items: center; justify-content: center; border-radius: 16px; font-size: 28px; }
.project-assets { margin-top: 20px; padding: 24px; border: 1px solid var(--app-border); border-radius: 12px; background: var(--app-surface); }
.project-assets__heading { display: flex; align-items: center; justify-content: space-between; margin-bottom: 16px; }
.project-assets__heading h2 { margin: 0; font-size: 20px; }
.project-assets__heading > span { color: var(--app-text-muted); font-size: 13px; }
.project-asset-list { display: grid; gap: 8px; }
.project-asset-row { display: flex; width: 100%; align-items: center; gap: 12px; padding: 12px 14px; border: 1px solid var(--app-border); border-radius: 10px; background: transparent; color: inherit; text-align: left; cursor: pointer; }
.project-asset-row:hover:not(:disabled) { border-color: var(--app-primary); background: var(--app-primary-soft); }
.project-asset-row:disabled { cursor: not-allowed; opacity: .55; }
.project-asset-row__icon { display: flex; width: 34px; height: 34px; align-items: center; justify-content: center; border-radius: 8px; background: var(--app-bg); color: var(--app-primary); }
.project-asset-row__main { display: grid; min-width: 0; flex: 1; gap: 4px; }
.project-asset-row__main strong { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.project-asset-row__meta { display: flex; min-width: 0; align-items: center; gap: 8px; }
.project-asset-row__main small, .project-asset-row__status { color: var(--app-text-muted); }
.project-asset-row__main small { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.project-asset-row__meta :deep(.arco-tag) { flex: 0 0 auto; }
.project-asset-row__status { font-size: 12px; }
</style>
