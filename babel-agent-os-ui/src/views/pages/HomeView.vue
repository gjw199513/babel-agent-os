<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Message } from '@arco-design/web-vue'
import { getUserRuntimeConfigs } from '@/services/runtime'
import BrandLogo from '@/assets/images/brand/babel-agent-os-logo.png'
import {
  createWorkbenchProject,
  deleteWorkbenchFavorite,
  getWorkbenchFavorites,
  getWorkbenchProjects,
  replaceWorkbenchProjectAssets,
  searchWorkbenchAssets,
  setWorkbenchFavorite,
} from '@/services/workbench'
import type { WorkbenchAsset, WorkbenchProject } from '@/models/workbench'
import WorkbenchAssetVisual from '@/components/workbench/WorkbenchAssetVisual.vue'
import WorkbenchProjectColorPicker from '@/components/workbench/WorkbenchProjectColorPicker.vue'
import { WORKBENCH_PROJECT_COLOR_PRESETS } from '@/components/workbench/project-color-presets'
import { openRouteInNewTab } from '@/utils/open-in-new-tab'

const router = useRouter()
const loading = ref(true)
const hasChatModel = ref(true)
const projects = ref<WorkbenchProject[]>([])
const favorites = ref<WorkbenchAsset[]>([])
const projectManagerVisible = ref(false)
const createProjectVisible = ref(false)
const createFavoriteVisible = ref(false)
const drawerLoading = ref(false)
const favoriteSaving = ref(false)
const activeProject = ref<WorkbenchProject | null>(null)
const assetResults = ref<WorkbenchAsset[]>([])
const favoriteSearch = ref('')
const favoriteType = ref('')
const selectedFavoriteKey = ref('')
const assetSearch = ref('')
const assetType = ref('')
const selectedRefs = ref<Set<string>>(new Set())
const createForm = reactive({ name: '', description: '', color: '#4F46E5' })

const assetTypes = [
  { value: '', label: '全部类型' },
  { value: 'chat_service', label: '对话式服务' },
  { value: 'structured_service', label: '结构化服务' },
  { value: 'workflow', label: '工作流' },
  { value: 'multi_agent', label: '多 Agent' },
  { value: 'prompt', label: 'Prompt' },
  { value: 'skill', label: 'Skill' },
  { value: 'dataset', label: '知识库' },
  { value: 'data_asset', label: '数据资产' },
  { value: 'tool_provider', label: '工具提供者' },
  { value: 'solution_asset', label: '解决方案资产' },
]

const favoriteKeys = computed(
  () => new Set(favorites.value.map((asset) => `${asset.asset_type}:${asset.asset_id}`)),
)
const selectedFavorite = computed(() =>
  assetResults.value.find(
    (asset) => `${asset.asset_type}:${asset.asset_id}` === selectedFavoriteKey.value,
  ),
)
const projectAssetKeys = computed(() => selectedRefs.value)

const loadWorkbenchData = async () => {
  loading.value = true
  try {
    const [runtimeResp, projectResp, favoriteResp] = await Promise.all([
      getUserRuntimeConfigs('chat_model'),
      getWorkbenchProjects(),
      getWorkbenchFavorites(),
    ])
    hasChatModel.value = runtimeResp.data.length > 0
    projects.value = projectResp.data || []
    favorites.value = favoriteResp.data || []
  } finally {
    loading.value = false
  }
}

const navigateTo = (route: string) => router.push(route)
const openFavorite = (href: string) => openRouteInNewTab(router, href)

const openProject = (project: WorkbenchProject) => {
  router.push({ name: 'pages-home-project-detail', params: { project_id: project.id } })
}

const openManager = async (project: WorkbenchProject) => {
  activeProject.value = project
  selectedRefs.value = new Set(
    (project.assets || []).map((asset) => `${asset.asset_type}:${asset.asset_id}`),
  )
  assetSearch.value = ''
  assetType.value = ''
  projectManagerVisible.value = true
  await loadAssetResults()
}

const loadAssetResults = async () => {
  drawerLoading.value = true
  try {
    assetResults.value =
      (
        await searchWorkbenchAssets({
          search_word: projectManagerVisible.value ? assetSearch.value : favoriteSearch.value,
          asset_type: projectManagerVisible.value ? assetType.value : favoriteType.value,
          limit: 200,
        })
      ).data || []
  } finally {
    drawerLoading.value = false
  }
}

const openFavoriteCreator = async () => {
  favoriteSearch.value = ''
  favoriteType.value = ''
  selectedFavoriteKey.value = ''
  createFavoriteVisible.value = true
  await loadAssetResults()
}

const isFavorite = (asset: WorkbenchAsset) =>
  favoriteKeys.value.has(`${asset.asset_type}:${asset.asset_id}`)

const selectFavorite = (asset: WorkbenchAsset) => {
  if (!isFavorite(asset)) selectedFavoriteKey.value = `${asset.asset_type}:${asset.asset_id}`
}

const saveFavorite = async () => {
  if (!selectedFavorite.value) return
  favoriteSaving.value = true
  try {
    await setWorkbenchFavorite(
      selectedFavorite.value.asset_type,
      selectedFavorite.value.asset_id,
      true,
    )
    favorites.value = (await getWorkbenchFavorites()).data || []
    createFavoriteVisible.value = false
    Message.success('已添加到收藏')
  } finally {
    favoriteSaving.value = false
  }
}

const removeFavorite = async (asset: WorkbenchAsset) => {
  await deleteWorkbenchFavorite(asset.asset_type, asset.asset_id)
  favorites.value = favorites.value.filter(
    (item) => `${item.asset_type}:${item.asset_id}` !== `${asset.asset_type}:${asset.asset_id}`,
  )
  Message.success('已取消收藏')
}

const toggleAsset = (asset: WorkbenchAsset) => {
  const next = new Set(selectedRefs.value)
  const key = `${asset.asset_type}:${asset.asset_id}`
  if (next.has(key)) next.delete(key)
  else next.add(key)
  selectedRefs.value = next
}

const saveProjectAssets = async () => {
  if (!activeProject.value) return
  const assets = [...selectedRefs.value].map((key, index) => {
    const [asset_type, asset_id] = key.split(':')
    return { asset_type, asset_id, sort_order: index }
  })
  await replaceWorkbenchProjectAssets(activeProject.value.id, assets)
  Message.success('项目资产已更新')
  projectManagerVisible.value = false
  await loadWorkbenchData()
}

const createProject = async () => {
  const name = createForm.name.trim()
  if (!name) {
    Message.warning('请输入项目名称')
    return
  }
  const response = await createWorkbenchProject({
    name,
    description: createForm.description.trim(),
    color: createForm.color,
  })
  projects.value = [response.data, ...projects.value]
  createProjectVisible.value = false
  createForm.name = ''
  createForm.description = ''
  createForm.color = '#4F46E5'
  Message.success('项目已创建')
}

onMounted(loadWorkbenchData)
</script>

<template>
  <main class="workbench-page">
    <section class="workbench-hero">
      <div class="hero-brand">
        <img class="brand-mark" :src="BrandLogo" alt="Babel Agent OS" /><span>BABEL AGENT OS</span>
      </div>
      <div class="hero-copy">
        <p class="hero-kicker">PERSONAL WORKBENCH</p>
        <h1>把常用工作，放在手边</h1>
        <span>项目负责组织，收藏负责直达。</span>
      </div>
      <div class="hero-actions">
        <a-button type="primary" size="large" @click="createProjectVisible = true">
          <template #icon><icon-plus /></template>新建项目
        </a-button>
        <a-button size="large" @click="openFavoriteCreator">
          <template #icon><icon-star /></template>新建收藏
        </a-button>
      </div>
    </section>

    <section v-if="!hasChatModel" class="setup-alert">
      <div class="setup-alert__icon"><icon-exclamation-circle /></div>
      <div>
        <h2>还没有聊天模型</h2>
        <p>先配置运行环境，再使用对话服务、工作流和多 Agent。</p>
      </div>
      <a-button type="primary" @click="navigateTo('/runtime-configs')">去配置</a-button>
    </section>

    <section class="workbench-section projects-section">
      <div class="section-heading">
        <div>
          <p class="section-kicker">01 / PROJECTS</p>
          <h2>我的项目</h2>
        </div>
        <button type="button" class="section-action" @click="createProjectVisible = true">
          <icon-plus /> 新建项目
        </button>
      </div>
      <div v-if="projects.length" class="project-scroller">
        <article
          v-for="project in projects"
          :key="project.id"
          class="project-card"
          :style="{ '--project-accent': project.color }"
          @click="openProject(project)"
        >
          <div class="project-card__line" />
          <div class="project-card__top">
            <WorkbenchAssetVisual
              :name="project.name"
              :size="42"
              :style="{ '--asset-visual-from': project.color, '--asset-visual-to': project.color }"
            />
            <span class="project-card__count">{{ project.asset_count }} 项资产</span>
          </div>
          <h3>{{ project.name }}</h3>
          <p>{{ project.description || '还没有说明，点击进入项目开始整理。' }}</p>
          <button type="button" class="project-card__manage" @click.stop="openManager(project)">
            管理资产 <icon-right />
          </button>
        </article>
      </div>
      <div v-else class="empty-projects">
        <div class="empty-projects__mark"><icon-folder /></div>
        <div><strong>还没有项目</strong><span>先建立一个项目，把相关资源放在一起。</span></div>
        <a-button type="primary" @click="createProjectVisible = true">创建第一个项目</a-button>
      </div>
    </section>

    <section class="workbench-section favorites-section">
      <div class="section-heading">
        <div>
          <p class="section-kicker">02 / FAVORITES</p>
          <h2>
            我的收藏 <em>{{ favorites.length }}</em>
          </h2>
        </div>
        <button type="button" class="section-action" @click="openFavoriteCreator">
          <icon-plus /> 新建收藏
        </button>
      </div>
      <div v-if="favorites.length" class="favorite-grid">
        <article
          v-for="asset in favorites"
          :key="`${asset.asset_type}:${asset.asset_id}`"
          class="favorite-card"
          @click="openFavorite(asset.href)"
        >
          <WorkbenchAssetVisual :name="asset.name" :image="asset.icon" :size="42" />
          <div class="favorite-card__body">
            <strong>{{ asset.name }}</strong
            ><span>{{ asset.type_label }}</span>
            <p>{{ asset.description || '直接打开这个常用资源' }}</p>
          </div>
          <button
            type="button"
            class="favorite-card__remove"
            title="取消收藏"
            @click.stop="removeFavorite(asset)"
          >
            <icon-close />
          </button>
          <icon-right class="favorite-card__arrow" />
        </article>
      </div>
      <div v-else class="empty-favorites" @click="openFavoriteCreator">
        <div class="empty-favorites__icon"><icon-star /></div>
        <strong>还没有收藏</strong><span>把对话服务、资产、提示词或任何常用功能放到这里。</span
        ><a-button type="outline">添加第一个收藏</a-button>
      </div>
    </section>

    <a-drawer
      v-model:visible="projectManagerVisible"
      title="管理项目资产"
      :width="500"
      unmount-on-close
    >
      <div class="drawer-toolbar">
        <a-input
          v-model="assetSearch"
          allow-clear
          placeholder="搜索项目资产"
          @press-enter="loadAssetResults"
        /><a-select
          v-model="assetType"
          :options="assetTypes"
          style="width: 140px"
          @change="loadAssetResults"
        />
      </div>
      <a-spin :loading="drawerLoading" class="asset-search-list">
        <a-empty v-if="!assetResults.length" description="没有找到资产" />
        <label
          v-for="asset in assetResults"
          v-else
          :key="`${asset.asset_type}:${asset.asset_id}`"
          class="asset-search-row"
        >
          <a-checkbox
            :model-value="projectAssetKeys.has(`${asset.asset_type}:${asset.asset_id}`)"
            @change="toggleAsset(asset)"
          />
          <WorkbenchAssetVisual :name="asset.name" :image="asset.icon" :size="30" /><span
            ><strong>{{ asset.name }}</strong
            ><small>{{ asset.type_label }}</small></span
          >
        </label>
      </a-spin>
      <template #footer
        ><a-button @click="projectManagerVisible = false">取消</a-button
        ><a-button type="primary" @click="saveProjectAssets">保存项目</a-button></template
      >
    </a-drawer>

    <a-drawer
      v-model:visible="createFavoriteVisible"
      title="新建收藏"
      :width="560"
      unmount-on-close
    >
      <div class="favorite-drawer-intro">
        <div class="favorite-drawer-intro__icon"><icon-star /></div>
        <div>
          <strong>选择一个常用资源</strong
          ><span>支持对话服务、资产、提示词、工具和其他工作台资源。</span>
        </div>
      </div>
      <div class="drawer-toolbar favorite-toolbar">
        <a-input
          v-model="favoriteSearch"
          allow-clear
          placeholder="搜索名称或描述"
          @press-enter="loadAssetResults"
        /><a-select
          v-model="favoriteType"
          :options="assetTypes"
          style="width: 150px"
          @change="loadAssetResults"
        />
      </div>
      <a-spin :loading="drawerLoading" class="asset-search-list favorite-picker-list">
        <a-empty v-if="!assetResults.length" description="没有找到可收藏的资源" />
        <button
          v-for="asset in assetResults"
          v-else
          :key="`${asset.asset_type}:${asset.asset_id}`"
          type="button"
          class="favorite-picker-row"
          :class="{
            'is-selected': selectedFavoriteKey === `${asset.asset_type}:${asset.asset_id}`,
            'is-favorited': isFavorite(asset),
          }"
          :disabled="isFavorite(asset)"
          @click="selectFavorite(asset)"
        >
          <WorkbenchAssetVisual :name="asset.name" :image="asset.icon" :size="34" /><span
            ><strong>{{ asset.name }}</strong
            ><small>{{ asset.type_label }} · {{ asset.description || '暂无描述' }}</small></span
          ><icon-check v-if="isFavorite(asset)" /><icon-right v-else />
        </button>
      </a-spin>
      <template #footer
        ><a-button @click="createFavoriteVisible = false">取消</a-button
        ><a-button
          type="primary"
          :disabled="!selectedFavorite"
          :loading="favoriteSaving"
          @click="saveFavorite"
          >收藏到首页</a-button
        ></template
      >
    </a-drawer>

    <a-modal v-model:visible="createProjectVisible" title="新建项目" @before-ok="createProject">
      <a-form :model="createForm" layout="vertical">
        <a-form-item field="name" label="项目名称" required
          ><a-input v-model="createForm.name" placeholder="例如：客服自动化"
        /></a-form-item>
        <a-form-item field="description" label="项目说明"
          ><a-textarea
            v-model="createForm.description"
            :max-length="2000"
            show-word-limit
            placeholder="可选"
        /></a-form-item>
        <a-form-item field="color" label="项目颜色"
          ><WorkbenchProjectColorPicker
            v-model="createForm.color"
            :presets="WORKBENCH_PROJECT_COLOR_PRESETS"
        /></a-form-item>
      </a-form>
    </a-modal>
  </main>
</template>

<style scoped>
.workbench-page {
  min-height: 100%;
  overflow-y: auto;
  overflow-x: clip;
  padding: 24px 32px 56px;
  background: var(--app-bg);
  color: var(--app-text);
}
.workbench-hero {
  position: relative;
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  align-items: center;
  gap: 24px;
  min-width: 0;
  min-height: 148px;
  padding: 24px 28px;
  overflow: clip;
  border: 1px solid color-mix(in oklch, var(--app-primary) 25%, var(--app-border));
  border-radius: var(--app-radius-lg);
  background: var(--app-surface);
  box-shadow: var(--app-shadow-whisper);
}
.workbench-hero::after {
  position: absolute;
  right: 18px;
  bottom: 12px;
  width: 180px;
  height: 110px;
  border: 1px solid color-mix(in oklch, var(--app-primary) 18%, transparent);
  border-radius: 50%;
  content: '';
  opacity: 0.72;
  pointer-events: none;
}
.hero-brand {
  display: grid;
  justify-items: center;
  gap: 8px;
  width: 88px;
  color: var(--app-primary);
  font-size: 9px;
  font-weight: 800;
  letter-spacing: 0.14em;
}
.brand-mark {
  width: 72px;
  height: 72px;
  border-radius: var(--app-radius-lg);
  object-fit: cover;
  box-shadow: var(--app-shadow-whisper);
}
.hero-copy,
.hero-actions {
  position: relative;
  z-index: 1;
  min-width: 0;
}
.hero-kicker,
.section-kicker {
  margin: 0 0 7px;
  color: var(--app-primary);
  font-size: 11px;
  font-weight: 850;
  letter-spacing: 0.16em;
}
.hero-copy h1 {
  margin: 0 0 7px;
  font-family: var(--font-display);
  font-size: 29px;
  font-weight: 760;
  letter-spacing: -0.04em;
}
.hero-copy span {
  color: var(--app-text-muted);
  font-size: 14px;
}
.hero-actions {
  display: flex;
  gap: 10px;
}
.hero-actions :deep(.arco-btn) {
  min-width: 128px;
  border-radius: var(--app-radius-sm);
}
.setup-alert {
  display: grid;
  grid-template-columns: auto 1fr auto;
  gap: 14px;
  align-items: center;
  margin-top: 16px;
  padding: 14px 18px;
  border: 1px solid color-mix(in srgb, var(--app-warning) 44%, transparent);
  border-radius: 14px;
  background: color-mix(in srgb, var(--app-warning) 10%, var(--app-surface));
}
.setup-alert h2 {
  margin: 0 0 4px;
  font-size: 15px;
}
.setup-alert p {
  margin: 0;
  color: var(--app-text-muted);
}
.setup-alert__icon {
  color: var(--app-warning);
  font-size: 20px;
}
.workbench-section {
  margin-top: 32px;
}
.section-heading {
  display: flex;
  align-items: end;
  justify-content: space-between;
  margin-bottom: 14px;
}
.section-heading h2 {
  margin: 0;
  font-family: var(--font-display);
  font-size: 24px;
  letter-spacing: -0.035em;
}
.section-heading h2 em {
  margin-left: 6px;
  color: var(--app-text-subtle);
  font-size: 13px;
  font-style: normal;
  font-weight: 500;
}
.section-action {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  border: 0;
  background: transparent;
  color: var(--app-primary);
  font-size: 13px;
  cursor: pointer;
}
.section-action:hover {
  color: color-mix(in oklch, var(--app-primary) 76%, var(--app-text));
}
.project-scroller {
  display: flex;
  gap: 14px;
  overflow-x: auto;
  padding: 2px 3px 14px;
  scroll-snap-type: x proximity;
  scrollbar-width: thin;
}
.project-card {
  position: relative;
  flex: 0 0 clamp(250px, 28vw, 330px);
  min-height: 184px;
  padding: 19px;
  overflow: hidden;
  border: 1px solid
    color-mix(in oklch, var(--project-accent, var(--app-primary)) 24%, var(--app-border));
  border-radius: var(--app-radius-lg);
  background: var(--app-surface);
  cursor: pointer;
  scroll-snap-align: start;
  transition:
    border-color var(--app-duration-short) var(--app-ease-out),
    box-shadow var(--app-duration-short) var(--app-ease-out),
    transform var(--app-duration-short) var(--app-ease-out);
}
.project-card:hover {
  border-color: var(--project-accent, var(--app-primary));
  box-shadow: var(--app-shadow-raised);
  transform: translateY(-2px);
}
.project-card__line {
  position: absolute;
  inset: 0 auto 0 0;
  width: 4px;
  background: var(--project-accent, var(--app-primary));
}
.project-card__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.project-card__count {
  color: var(--app-text-subtle);
  font-size: 11px;
}
.project-card h3 {
  margin: 17px 0 6px;
  font-size: 18px;
}
.project-card p {
  display: -webkit-box;
  min-height: 38px;
  margin: 0;
  overflow: hidden;
  color: var(--app-text-muted);
  font-size: 13px;
  line-height: 1.55;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}
.project-card__manage {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin-top: 12px;
  padding: 0;
  border: 0;
  background: transparent;
  color: var(--app-primary);
  font-size: 12px;
  cursor: pointer;
}
.project-card__manage:hover {
  text-decoration: underline;
}
.empty-projects,
.empty-favorites {
  display: grid;
  justify-items: center;
  gap: 9px;
  padding: 34px 24px;
  border: 1px dashed color-mix(in srgb, var(--app-primary) 30%, var(--app-border));
  border-radius: 16px;
  background: color-mix(in srgb, var(--app-surface) 74%, transparent);
  text-align: center;
}
.empty-projects {
  grid-template-columns: auto 1fr auto;
  align-items: center;
  justify-items: start;
  text-align: left;
}
.empty-projects__mark,
.empty-favorites__icon {
  display: grid;
  width: 46px;
  height: 46px;
  place-items: center;
  border-radius: 14px;
  background: color-mix(in srgb, var(--app-primary) 10%, var(--app-surface));
  color: var(--app-primary);
  font-size: 21px;
}
.empty-projects div:nth-child(2) {
  display: grid;
  gap: 4px;
}
.empty-projects span,
.empty-favorites span {
  color: var(--app-text-muted);
  font-size: 13px;
}
.favorite-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(270px, 1fr));
  gap: 12px;
}
.favorite-card {
  position: relative;
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 12px;
  min-height: 108px;
  padding: 16px 38px 16px 16px;
  border: 1px solid var(--app-border);
  border-radius: var(--app-radius-lg);
  background: var(--app-surface);
  cursor: pointer;
  transition:
    border-color var(--app-duration-short) var(--app-ease-out),
    box-shadow var(--app-duration-short) var(--app-ease-out),
    transform var(--app-duration-short) var(--app-ease-out);
}
.favorite-card:hover {
  border-color: var(--app-primary);
  box-shadow: var(--app-shadow-raised);
  transform: translateY(-1px);
}
.favorite-card__body {
  display: grid;
  min-width: 0;
  gap: 4px;
}
.favorite-card__body strong,
.favorite-card__body span,
.favorite-card__body p {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.favorite-card__body span {
  color: var(--app-primary);
  font-size: 11px;
}
.favorite-card__body p {
  margin: 0;
  color: var(--app-text-muted);
  font-size: 12px;
}
.favorite-card__arrow {
  position: absolute;
  right: 13px;
  color: var(--app-text-subtle);
}
.favorite-card__remove {
  position: absolute;
  top: 10px;
  right: 9px;
  display: none;
  width: 22px;
  height: 22px;
  padding: 0;
  border: 0;
  border-radius: 50%;
  background: var(--app-bg);
  color: var(--app-text-muted);
  cursor: pointer;
}
.favorite-card:hover .favorite-card__remove {
  display: grid;
  place-items: center;
}
.favorite-card:hover .favorite-card__arrow {
  display: none;
}
.favorite-card__remove:hover {
  color: var(--app-danger);
}
.empty-favorites {
  min-height: 180px;
  cursor: pointer;
}
.empty-favorites strong {
  font-size: 15px;
}
.empty-favorites .arco-btn {
  margin-top: 5px;
  border-radius: var(--app-radius-sm);
}
.drawer-toolbar {
  display: flex;
  gap: 8px;
  margin-bottom: 14px;
}
.drawer-toolbar .arco-input-wrapper {
  flex: 1;
  min-width: 0;
}
.asset-search-list {
  display: block;
  min-height: 160px;
}
.asset-search-row,
.favorite-picker-row {
  display: flex;
  width: 100%;
  align-items: center;
  gap: 10px;
  padding: 11px 4px;
  border: 0;
  border-bottom: 1px solid var(--app-border);
  background: transparent;
  color: inherit;
  text-align: left;
}
.asset-search-row {
  cursor: pointer;
}
.asset-search-row span:last-child,
.favorite-picker-row span {
  display: grid;
  min-width: 0;
  flex: 1;
  gap: 3px;
}
.asset-search-row small,
.favorite-picker-row small {
  overflow: hidden;
  color: var(--app-text-muted);
  text-overflow: ellipsis;
  white-space: nowrap;
}
.favorite-drawer-intro {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 20px;
  padding: 14px;
  border-radius: var(--app-radius-md);
  background: color-mix(in oklch, var(--app-primary) 7%, var(--app-surface));
}
.favorite-drawer-intro__icon {
  display: grid;
  width: 36px;
  height: 36px;
  place-items: center;
  border-radius: var(--app-radius-sm);
  background: var(--app-primary);
  color: var(--app-primary-foreground);
}
.favorite-drawer-intro div:last-child {
  display: grid;
  gap: 3px;
}
.favorite-drawer-intro span {
  color: var(--app-text-muted);
  font-size: 12px;
}
.favorite-picker-row {
  border: 1px solid transparent;
  border-radius: var(--app-radius-sm);
  cursor: pointer;
}
.favorite-picker-row:hover,
.favorite-picker-row.is-selected {
  border-color: color-mix(in oklch, var(--app-primary) 34%, var(--app-border));
  background: color-mix(in oklch, var(--app-primary) 7%, var(--app-surface));
}
.favorite-picker-row.is-favorited {
  color: var(--app-text-subtle);
  cursor: not-allowed;
}
.favorite-picker-row.is-favorited > :last-child {
  color: var(--app-success);
}
.favorite-toolbar {
  margin-bottom: 10px;
}
@media (max-width: 900px) {
  .workbench-page {
    padding: 16px 16px 40px;
  }
  .workbench-hero {
    grid-template-columns: auto 1fr;
    gap: 16px;
  }
  .hero-actions {
    grid-column: 1 / -1;
  }
  .hero-actions :deep(.arco-btn) {
    flex: 1;
  }
  .empty-projects {
    grid-template-columns: auto 1fr;
  }
  .empty-projects > .arco-btn {
    grid-column: 2;
  }
  .favorite-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
@media (max-width: 580px) {
  .workbench-hero {
    grid-template-columns: 1fr;
  }
  .hero-brand {
    width: auto;
    grid-template-columns: auto auto;
    justify-content: start;
  }
  .hero-actions {
    grid-column: auto;
    width: 100%;
    flex-direction: column;
  }
  .hero-actions :deep(.arco-btn) {
    width: 100%;
    min-width: 0;
  }
  .setup-alert {
    grid-template-columns: auto 1fr;
    gap: 10px;
    padding: 12px;
  }
  .setup-alert > :last-child {
    grid-column: 2;
    justify-self: start;
  }
  .favorite-grid {
    grid-template-columns: 1fr;
  }
  .empty-projects {
    grid-template-columns: 1fr;
    justify-items: center;
    text-align: center;
  }
  .empty-projects > .arco-btn {
    grid-column: auto;
  }
  .empty-projects div:nth-child(2) {
    text-align: center;
  }
}
</style>
