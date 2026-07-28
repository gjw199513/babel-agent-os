<script setup lang="ts">
import { useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'

const route = useRoute()
const { t } = useI18n()
defineProps<{ collapsed?: boolean }>()

const navIconSize = 16

const isActive = (patterns: string[]) => patterns.some((pattern) => route.path.startsWith(pattern))
const isWorkflowActive = () => {
  if (isActive(['/space/workflows/multi-agent'])) return false
  return route.path === '/space/workflows' || route.path.startsWith('/space/workflows/')
}
</script>

<template>
  <div :class="['sidebar-nav flex flex-col gap-4', collapsed ? 'sidebar-nav--collapsed' : '']">
    <div class="sidebar-section">
      <router-link
        to="/home"
        :title="t('nav.home')"
        :class="['sidebar-link', isActive(['/home']) ? 'sidebar-link-active' : '']"
      >
        <icon-home :size="navIconSize" class="sidebar-nav-icon" />
        <span v-if="!collapsed">{{ t('nav.home') }}</span>
      </router-link>
    </div>

    <div class="sidebar-section">
      <div v-if="!collapsed" class="sidebar-section-title">{{ t('nav.services') }}</div>
      <router-link
        to="/space/chat-services"
        :title="t('space.chatServices')"
        :class="[
          'sidebar-link',
          isActive(['/space/chat-services', '/space/chat-services']) ? 'sidebar-link-active' : '',
        ]"
      >
        <icon-message :size="navIconSize" class="sidebar-nav-icon" />
        <span v-if="!collapsed">{{ t('space.chatServices') }}</span>
      </router-link>
      <router-link
        to="/space/structured-services"
        :title="t('space.structuredServices')"
        :class="[
          'sidebar-link',
          isActive(['/space/structured-services']) ? 'sidebar-link-active' : '',
        ]"
      >
        <icon-chat-service :size="navIconSize" class="sidebar-nav-icon" />
        <span v-if="!collapsed">{{ t('space.structuredServices') }}</span>
      </router-link>
    </div>

    <div class="sidebar-section">
      <div v-if="!collapsed" class="sidebar-section-title">{{ t('nav.orchestration') }}</div>
      <router-link
        to="/space/workflows"
        :title="t('space.workflows')"
        :class="[
          'sidebar-link',
          isWorkflowActive() ? 'sidebar-link-active' : '',
        ]"
      >
        <icon-branch :size="navIconSize" class="sidebar-nav-icon" />
        <span v-if="!collapsed">{{ t('space.workflows') }}</span>
      </router-link>
      <router-link
        to="/space/agent-orchestration"
        :title="t('space.agentOrchestration')"
        :class="[
          'sidebar-link',
          isActive(['/space/agent-orchestration', '/space/workflows/multi-agent']) ? 'sidebar-link-active' : '',
        ]"
      >
        <icon-mind-mapping :size="navIconSize" class="sidebar-nav-icon" />
        <span v-if="!collapsed">{{ t('space.agentOrchestration') }}</span>
      </router-link>
    </div>

    <div class="sidebar-section">
      <div v-if="!collapsed" class="sidebar-section-title">{{ t('nav.assets') }}</div>
      <router-link
        to="/prompts"
        :title="t('nav.promptManager')"
        :class="['sidebar-link', isActive(['/prompts']) ? 'sidebar-link-active' : '']"
      >
        <icon-code-block :size="navIconSize" class="sidebar-nav-icon" />
        <span v-if="!collapsed">{{ t('nav.promptManager') }}</span>
      </router-link>
      <router-link
        to="/skills"
        :title="t('nav.skillManager')"
        :class="['sidebar-link', isActive(['/skills']) ? 'sidebar-link-active' : '']"
      >
        <icon-command :size="navIconSize" class="sidebar-nav-icon" />
        <span v-if="!collapsed">{{ t('nav.skillManager') }}</span>
      </router-link>
      <router-link
        to="/space/datasets"
        :title="t('space.datasets')"
        :class="['sidebar-link', isActive(['/space/datasets']) ? 'sidebar-link-active' : '']"
      >
        <icon-storage :size="navIconSize" class="sidebar-nav-icon" />
        <span v-if="!collapsed">{{ t('space.datasets') }}</span>
      </router-link>
      <router-link
        to="/space/data-assets"
        :title="t('space.dataAssets')"
        :class="['sidebar-link', isActive(['/space/data-assets']) ? 'sidebar-link-active' : '']"
      >
        <icon-storage :size="navIconSize" class="sidebar-nav-icon" />
        <span v-if="!collapsed">{{ t('space.dataAssets') }}</span>
      </router-link>
      <router-link
        to="/space/tools"
        :title="t('space.tools')"
        :class="['sidebar-link', isActive(['/space/tools']) ? 'sidebar-link-active' : '']"
      >
        <icon-tool :size="navIconSize" class="sidebar-nav-icon" />
        <span v-if="!collapsed">{{ t('space.tools') }}</span>
      </router-link>
      <router-link
        to="/space/templates-solutions"
        :title="t('space.templatesSolutions')"
        :class="[
          'sidebar-link',
          isActive(['/space/templates-solutions', '/space/assets']) ? 'sidebar-link-active' : '',
        ]"
      >
        <icon-file :size="navIconSize" class="sidebar-nav-icon" />
        <span v-if="!collapsed">{{ t('space.templatesSolutions') }}</span>
      </router-link>
    </div>

    <div class="sidebar-section">
      <div v-if="!collapsed" class="sidebar-section-title">{{ t('nav.integrations') }}</div>
      <router-link
        to="/openapi"
        :title="t('nav.openApi')"
        :class="['sidebar-link', route.path === '/openapi' ? 'sidebar-link-active' : '']"
      >
        <icon-code-square :size="navIconSize" class="sidebar-nav-icon" />
        <span v-if="!collapsed">{{ t('nav.openApi') }}</span>
      </router-link>
      <router-link
        to="/openapi/api-keys"
        :title="t('nav.credentials')"
        :class="['sidebar-link', isActive(['/openapi/api-keys']) ? 'sidebar-link-active' : '']"
      >
        <icon-safe :size="navIconSize" class="sidebar-nav-icon" />
        <span v-if="!collapsed">{{ t('nav.credentials') }}</span>
      </router-link>
      <router-link
        to="/runtime-configs"
        :title="t('nav.modelRuntime')"
        :class="['sidebar-link', isActive(['/runtime-configs']) ? 'sidebar-link-active' : '']"
      >
        <icon-settings :size="navIconSize" class="sidebar-nav-icon" />
        <span v-if="!collapsed">{{ t('nav.modelRuntime') }}</span>
      </router-link>
      <router-link
        to="/packages/redeem"
        :title="t('officialPackages.title')"
        :class="['sidebar-link', isActive(['/packages/redeem']) ? 'sidebar-link-active' : '']"
      >
        <icon-file-zip :size="navIconSize" class="sidebar-nav-icon" />
        <span v-if="!collapsed">{{ t('officialPackages.title') }}</span>
      </router-link>
    </div>

    <div class="sidebar-section">
      <div v-if="!collapsed" class="sidebar-section-title">{{ t('nav.explore') }}</div>
      <router-link
        to="/store/tools"
        :title="t('store.toolStore')"
        :class="['sidebar-link', isActive(['/store/tools']) ? 'sidebar-link-active' : '']"
      >
        <icon-tool :size="navIconSize" class="sidebar-nav-icon" />
        <span v-if="!collapsed">{{ t('store.toolStore') }}</span>
      </router-link>
      <router-link
        to="/store/multi-agent"
        :title="t('store.multiAgentStore')"
        :class="['sidebar-link', isActive(['/store/multi-agent']) ? 'sidebar-link-active' : '']"
      >
        <icon-mind-mapping :size="navIconSize" class="sidebar-nav-icon" />
        <span v-if="!collapsed">{{ t('store.multiAgentStore') }}</span>
      </router-link>
    </div>
  </div>
</template>

<style scoped>
.sidebar-section {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.sidebar-section-title {
  padding: 0 8px;
  color: var(--app-text-muted);
  font-size: 12px;
  font-weight: 700;
  line-height: 20px;
}

.sidebar-link {
  position: relative;
  display: flex;
  align-items: center;
  gap: 8px;
  height: 32px;
  padding: 0 8px;
  border-radius: 8px;
  color: var(--app-text-secondary);
  font-size: 14px;
  line-height: 32px;
  transition: all 0.18s ease;
}

.sidebar-link:hover {
  background: color-mix(in srgb, var(--app-surface-muted) 48%, transparent);
  color: var(--app-text);
}

.sidebar-link-active {
  background: var(--app-surface-muted);
  color: var(--app-text);
  font-weight: 600;
}

.sidebar-link-active::before {
  content: '';
  position: absolute;
  left: 0;
  width: 3px;
  height: 16px;
  border-radius: 999px;
  background: var(--app-primary);
}

.sidebar-nav-icon {
  width: 16px;
  height: 16px;
  min-width: 16px;
  font-size: 16px;
  line-height: 16px;
  flex-shrink: 0;
}

.sidebar-nav--collapsed {
  gap: 10px;
}

.sidebar-nav--collapsed .sidebar-section {
  gap: 6px;
}

.sidebar-nav--collapsed .sidebar-link {
  justify-content: center;
  width: 40px;
  height: 36px;
  margin: 0 auto;
  padding: 0;
}

.sidebar-nav--collapsed .sidebar-link-active::before {
  left: -4px;
}

.sidebar-nav :deep(.sidebar-nav-icon svg),
.sidebar-nav :deep(.sidebar-nav-icon.arco-icon),
.sidebar-nav :deep(.sidebar-nav-icon .arco-icon-svg) {
  width: 16px;
  height: 16px;
}
</style>
