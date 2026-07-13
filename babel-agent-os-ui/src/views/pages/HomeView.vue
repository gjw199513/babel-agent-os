<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { getUserRuntimeConfigs } from '@/services/runtime'
import BrandLogo from '@/assets/images/brand/babel-agent-os-logo.png'
import { getWorkbenchPins, type WorkbenchPin, type WorkbenchPinType, unpinWorkbenchItem } from '@/utils/workbench-pins'

const router = useRouter()
const loading = ref(true)
const hasChatModel = ref(true)
const pins = ref<WorkbenchPin[]>([])

const pinTypeMeta: Record<WorkbenchPinType, { label: string; icon: string; className: string }> = {
  chat_service: { label: '对话式服务', icon: 'icon-message', className: 'pin-card--blue' },
  structured_service: { label: '结构化服务', icon: 'icon-chat-service', className: 'pin-card--green' },
  workflow: { label: '工作流', icon: 'icon-branch', className: 'pin-card--indigo' },
}

const quickStarts = [
  {
    title: '创建对话式服务',
    description: '面向多轮对话、专用 Agent、渠道发布和业务服务入口。',
    route: '/space/chat-services?create_type=app',
    icon: 'icon-message',
  },
  {
    title: '创建结构化服务',
    description: '面向表单、参数、文件和固定输入输出的结构化任务。',
    route: '/space/structured-services?create_type=assistant',
    icon: 'icon-chat-service',
  },
  {
    title: '创建工作流',
    description: '把模型、工具、知识库和业务步骤编排成可复用流程。',
    route: '/space/workflows?create_type=workflow',
    icon: 'icon-branch',
  },
  {
    title: 'Spec to Graph',
    description: '从需求文档生成工作流草稿，后续再进入画布细化。',
    route: '/space/workflows?create_type=code_project',
    icon: 'icon-mind-mapping',
  },
]

const groupedPins = computed(() => {
  const groups = [
    { type: 'chat_service' as const, title: '常用对话式服务', items: [] as WorkbenchPin[] },
    { type: 'structured_service' as const, title: '常用结构化服务', items: [] as WorkbenchPin[] },
    { type: 'workflow' as const, title: '常用工作流', items: [] as WorkbenchPin[] },
  ]
  groups.forEach((group) => {
    group.items = pins.value.filter((pin) => pin.type === group.type)
  })
  return groups.filter((group) => group.items.length > 0)
})

const loadPins = async () => {
  pins.value = await getWorkbenchPins()
}

const loadWorkbenchData = async () => {
  loading.value = true
  try {
    const [runtimeResp] = await Promise.allSettled([getUserRuntimeConfigs('chat_model'), loadPins()])
    if (runtimeResp.status === 'fulfilled') {
      hasChatModel.value = runtimeResp.value.data.length > 0
    }
  } finally {
    loading.value = false
  }
}

const navigateTo = (route: string) => {
  router.push(route)
}

const handleUnpin = async (pin: WorkbenchPin) => {
  await unpinWorkbenchItem(pin.type, pin.id)
  await loadPins()
}

onMounted(loadWorkbenchData)
</script>

<template>
  <main class="workbench-page">
    <section class="workbench-hero">
      <img class="brand-mark" :src="BrandLogo" alt="Babel Agent OS" />
      <div class="hero-copy">
        <p class="hero-kicker">Babel Agent OS</p>
        <h1>巴别塔 Agent OS 工作台</h1>
      </div>
      <div class="hero-actions">
        <a-button type="primary" size="large" @click="navigateTo('/space/chat-services?create_type=app')">
          <template #icon><icon-plus /></template>
          创建对话式服务
        </a-button>
        <a-button size="large" @click="navigateTo('/space/workflows?create_type=code_project')">
          <template #icon><icon-branch /></template>
          Spec to Graph
        </a-button>
      </div>
    </section>

    <section v-if="!hasChatModel" class="setup-alert">
      <div class="setup-alert__icon"><icon-exclamation-circle /></div>
      <div>
        <h2>需要先配置聊天模型</h2>
        <p>对话式服务、工作流和多 Agent 能力都依赖模型运行配置。建议先添加一个聊天模型。</p>
      </div>
      <a-button type="primary" @click="navigateTo('/runtime-configs')">去配置</a-button>
    </section>

    <section v-if="pins.length > 0" class="workbench-section">
      <div class="section-heading">
        <div>
          <p>PINNED OBJECTS</p>
          <h2>常用对象</h2>
        </div>
      </div>

      <div v-for="group in groupedPins" :key="group.type" class="pin-group">
        <h3>{{ group.title }}</h3>
        <div class="pin-grid">
          <article
            v-for="pin in group.items"
            :key="`${pin.type}:${pin.id}`"
            :class="['pin-card', pinTypeMeta[pin.type].className]"
            @click="navigateTo(pin.href)"
          >
            <div class="pin-card__top">
              <div class="pin-card__identity">
                <a-avatar v-if="pin.icon" :size="40" shape="square" :image-url="pin.icon" />
                <div v-else class="pin-card__icon"><component :is="pinTypeMeta[pin.type].icon" /></div>
                <div class="min-w-0">
                  <div class="pin-card__type">{{ pinTypeMeta[pin.type].label }}</div>
                  <h4>{{ pin.name }}</h4>
                </div>
              </div>
              <a-button type="text" shape="circle" @click.stop="handleUnpin(pin)">
                <template #icon><icon-star-fill /></template>
              </a-button>
            </div>
            <p>{{ pin.description || '暂无描述' }}</p>
            <div class="pin-card__meta">{{ pin.meta || pin.status || '已钉到工作台' }}</div>
          </article>
        </div>
      </div>
    </section>

    <section v-else class="empty-workbench">
      <a-empty
        :loading="loading"
        description="还没有钉选常用对象。去服务或工作流列表，把真正常用的对象钉到首页。"
      />
      <div class="quick-grid">
        <button
          v-for="item in quickStarts"
          :key="item.title"
          type="button"
          class="quick-card"
          @click="navigateTo(item.route)"
        >
          <span><component :is="item.icon" /></span>
          <strong>{{ item.title }}</strong>
          <small>{{ item.description }}</small>
        </button>
      </div>
    </section>
  </main>
</template>

<style scoped>
.workbench-page {
  height: 100%;
  min-height: 100vh;
  overflow: auto;
  padding: 28px;
  background:
    linear-gradient(135deg, color-mix(in srgb, var(--app-primary) 8%, transparent), transparent 34%),
    radial-gradient(circle at 86% 8%, color-mix(in srgb, #c4914b 18%, transparent), transparent 28%),
    var(--app-bg);
  color: var(--app-text);
}

.workbench-hero {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  align-items: center;
  gap: 24px;
  min-height: 220px;
  padding: 32px;
  border: 1px solid var(--app-border);
  border-radius: 8px;
  background:
    linear-gradient(120deg, color-mix(in srgb, var(--app-surface) 88%, transparent), color-mix(in srgb, var(--app-primary) 7%, var(--app-surface))),
    var(--app-surface);
}

.brand-mark {
  width: 104px;
  height: 104px;
  border: 1px solid var(--app-border-strong);
  border-radius: 8px;
  object-fit: cover;
  background: var(--app-surface-elevated);
}

.hero-copy {
  max-width: 760px;
}

.hero-kicker,
.section-heading p {
  margin: 0 0 8px;
  color: var(--app-primary);
  font-size: 12px;
  font-weight: 800;
  letter-spacing: 0;
  text-transform: uppercase;
}

.hero-copy h1 {
  margin: 0;
  font-size: 34px;
  line-height: 1.18;
}

.hero-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 12px;
}

.setup-alert {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  align-items: center;
  gap: 16px;
  margin-top: 16px;
  padding: 18px 20px;
  border: 1px solid color-mix(in srgb, var(--app-warning) 44%, transparent);
  border-radius: 8px;
  background: color-mix(in srgb, var(--app-warning) 10%, var(--app-surface));
}

.setup-alert__icon {
  display: flex;
  width: 36px;
  height: 36px;
  align-items: center;
  justify-content: center;
  border-radius: 8px;
  background: color-mix(in srgb, var(--app-warning) 16%, transparent);
  color: var(--app-warning);
  font-size: 20px;
}

.setup-alert h2 {
  margin: 0 0 4px;
  font-size: 16px;
}

.setup-alert p {
  margin: 0;
  color: var(--app-text-muted);
}

.workbench-section,
.empty-workbench {
  margin-top: 28px;
}

.section-heading {
  margin-bottom: 16px;
}

.section-heading h2 {
  margin: 0;
  font-size: 20px;
}

.pin-group {
  margin-top: 20px;
}

.pin-group h3 {
  margin: 0 0 10px;
  color: var(--app-text-muted);
  font-size: 14px;
  font-weight: 700;
}

.pin-grid,
.quick-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 12px;
}

.pin-card,
.quick-card {
  min-height: 176px;
  padding: 18px;
  border: 1px solid var(--app-border);
  border-radius: 8px;
  background: var(--app-surface);
  color: var(--app-text);
  cursor: pointer;
  transition: transform 0.16s ease, border-color 0.16s ease, box-shadow 0.16s ease;
}

.pin-card:hover,
.quick-card:hover {
  transform: translateY(-2px);
  border-color: var(--app-border-strong);
  box-shadow: 0 16px 34px rgba(17, 17, 17, 0.08);
}

.pin-card__top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.pin-card__identity {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 12px;
}

.pin-card__icon,
.quick-card span {
  display: flex;
  width: 40px;
  height: 40px;
  flex-shrink: 0;
  align-items: center;
  justify-content: center;
  border-radius: 8px;
  background: var(--pin-soft);
  color: var(--pin-color);
  font-size: 20px;
}

.pin-card__type {
  color: var(--pin-color);
  font-size: 12px;
  font-weight: 800;
}

.pin-card h4 {
  overflow: hidden;
  margin: 2px 0 0;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 17px;
}

.pin-card p {
  display: -webkit-box;
  overflow: hidden;
  min-height: 44px;
  margin: 16px 0 0;
  color: var(--app-text-muted);
  font-size: 13px;
  line-height: 1.65;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.pin-card__meta {
  margin-top: 16px;
  color: var(--app-text-subtle);
  font-size: 12px;
}

.pin-card--blue {
  --pin-color: #1e40af;
  --pin-soft: rgba(30, 64, 175, 0.1);
}

.pin-card--green {
  --pin-color: #047857;
  --pin-soft: rgba(4, 120, 87, 0.1);
}

.pin-card--indigo {
  --pin-color: #4338ca;
  --pin-soft: rgba(67, 56, 202, 0.1);
}

.empty-workbench {
  padding: 28px;
  border: 1px dashed var(--app-border-strong);
  border-radius: 8px;
  background: color-mix(in srgb, var(--app-surface) 74%, transparent);
}

.quick-grid {
  margin-top: 20px;
}

.quick-card {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  text-align: left;
}

.quick-card span {
  --pin-color: var(--app-primary);
  --pin-soft: var(--app-primary-soft);
}

.quick-card strong {
  margin-top: 14px;
  font-size: 16px;
}

.quick-card small {
  margin-top: 8px;
  color: var(--app-text-muted);
  font-size: 13px;
  line-height: 1.6;
}

@media (max-width: 900px) {
  .workbench-page {
    padding: 16px;
  }

  .workbench-hero,
  .setup-alert {
    grid-template-columns: 1fr;
  }

  .hero-actions {
    justify-content: flex-start;
  }
}
</style>
