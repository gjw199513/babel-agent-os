<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { useLogout } from '@/hooks/use-auth'
import LayoutSidebar from './components/LayoutSidebar.vue'
import { useGetCurrentUser } from '@/hooks/use-account'
import { useCredentialStore } from '@/stores/credential'
import { useAccountStore } from '@/stores/account'
import SettingModal from '@/views/layouts/components/SettingModal.vue'
import BrandLogo from '@/assets/images/brand/babel-agent-os-logo.png'
import WorkbenchAssetVisual from '@/components/workbench/WorkbenchAssetVisual.vue'

// 1.定义页面所需数据
const { t } = useI18n()
const settingModalVisible = ref(false)
const router = useRouter()
const route = useRoute()
const credentialStore = useCredentialStore()
const accountStore = useAccountStore()
const { handleLogout: handleLogoutHook } = useLogout()
const { current_user, loadCurrentUser } = useGetCurrentUser()
const sidebarCollapsed = ref(localStorage.getItem('babel-agent-os-sidebar-collapsed') === '1')
const mobileViewport = ref(false)
const siderWidth = computed(() => {
  if (mobileViewport.value) return 88
  return sidebarCollapsed.value ? 72 : 240
})
const effectiveSidebarCollapsed = computed(() => sidebarCollapsed.value || mobileViewport.value)

const updateViewportMode = () => {
  mobileViewport.value = window.matchMedia('(max-width: 768px)').matches
}

const toggleSidebarCollapsed = () => {
  sidebarCollapsed.value = !sidebarCollapsed.value
  localStorage.setItem('babel-agent-os-sidebar-collapsed', sidebarCollapsed.value ? '1' : '0')
}

// 2.退出登录按钮
const handleLogout = async () => {
  // 2.1 发起请求退出登录
  await handleLogoutHook()

  // 2.2 清空授权凭证+账号信息
  credentialStore.clear()
  accountStore.clear()

  // 2.3 跳转到授权认证页面
  await router.replace({ name: 'auth-login' })
}

// 3.页面DOM加载完成时获取当前登录账号信息
onMounted(async () => {
  updateViewportMode()
  window.addEventListener('resize', updateViewportMode)
  await loadCurrentUser()
  accountStore.update(current_user.value)
})

onBeforeUnmount(() => window.removeEventListener('resize', updateViewportMode))
</script>

<template>
  <a-layout has-sider class="h-full app-shell">
    <!-- 侧边栏 -->
    <a-layout-sider :width="siderWidth" class="min-h-screen p-2 shadow-none sidebar-sider">
      <div class="h-full rounded-lg px-2 py-4 flex flex-col justify-between app-panel">
        <!-- 上半部分 -->
        <div class="">
          <!-- 顶部Logo -->
          <div
            :class="[
              'shell-brand-row',
              effectiveSidebarCollapsed ? 'shell-brand-row--collapsed' : '',
            ]"
          >
            <router-link
              :class="['shell-brand', effectiveSidebarCollapsed ? 'shell-brand--collapsed' : '']"
              to="/home"
            >
              <img class="shell-brand__mark" :src="BrandLogo" alt="Babel Agent OS" />
              <span v-if="!effectiveSidebarCollapsed" class="shell-brand__text">
                <strong>{{ t('common.productName') }}</strong>
                <small>Babel Agent OS</small>
              </span>
            </router-link>
            <a-tooltip
              :content="effectiveSidebarCollapsed ? '展开侧边栏' : '收起侧边栏'"
              position="right"
            >
              <a-button
                :class="[
                  'sidebar-collapse-button',
                  effectiveSidebarCollapsed ? 'sidebar-collapse-button--collapsed' : '',
                ]"
                type="text"
                shape="circle"
                @click="toggleSidebarCollapsed"
              >
                <template #icon>
                  <icon-menu-fold v-if="!effectiveSidebarCollapsed" />
                  <icon-menu-unfold v-else />
                </template>
              </a-button>
            </a-tooltip>
          </div>
          <!-- 侧边栏导航 -->
          <layout-sidebar :collapsed="effectiveSidebarCollapsed" />
        </div>
        <div class="flex flex-col gap-3">
          <!-- 账号设置 -->
          <a-dropdown position="tl">
            <div class="account-menu-trigger flex items-center p-2 gap-2 cursor-pointer rounded-lg">
              <!-- 头像 -->
              <WorkbenchAssetVisual
                :name="accountStore.account.name || accountStore.account.email"
                :image="accountStore.account.avatar"
                :size="32"
                :square="false"
              />
              <!-- 个人信息 -->
              <div v-if="!effectiveSidebarCollapsed" class="flex flex-col min-w-0">
                <div class="text-sm text-app truncate">{{ accountStore.account.name }}</div>
                <div class="text-xs text-app-secondary truncate">
                  {{ accountStore.account.email }}
                </div>
              </div>
            </div>
            <template #content>
              <a-doption @click="settingModalVisible = true">
                <template #icon>
                  <icon-settings />
                </template>
                {{ t('nav.accountSettings') }}
              </a-doption>
              <a-doption @click="handleLogout">
                <template #icon>
                  <icon-poweroff />
                </template>
                {{ t('nav.logout') }}
              </a-doption>
            </template>
          </a-dropdown>
        </div>
      </div>
    </a-layout-sider>
    <!-- 右侧内容 -->
    <a-layout-content class="min-w-0 min-h-0 flex flex-1 flex-col overflow-hidden">
      <router-view v-slot="{ Component }">
        <component :is="Component" :key="route.fullPath" />
      </router-view>
    </a-layout-content>
    <!-- 设置模态窗 -->
    <setting-modal v-model:visible="settingModalVisible" />
  </a-layout>
</template>

<style scoped>
.shell-brand-row {
  display: flex;
  width: 100%;
  min-width: 0;
  align-items: center;
  gap: 6px;
  margin-bottom: 18px;
}

.shell-brand-row--collapsed {
  justify-content: center;
  gap: 4px;
}

.shell-brand {
  display: flex;
  flex: 1;
  min-width: 0;
  min-height: 52px;
  align-items: center;
  gap: 8px;
  padding: 6px 8px;
  border: 1px solid var(--app-border);
  border-radius: 8px;
  background: var(--app-surface-muted);
  color: var(--app-text);
  transition:
    background-color var(--app-duration-short) var(--app-ease-out),
    border-color var(--app-duration-short) var(--app-ease-out),
    transform var(--app-duration-short) var(--app-ease-out);
}

.shell-brand--collapsed {
  flex: 0 0 30px;
  justify-content: center;
  min-height: 34px;
  padding: 2px;
}

.shell-brand:hover {
  border-color: var(--app-border-strong);
  background: color-mix(in srgb, var(--app-primary) 8%, var(--app-surface));
}

.shell-brand__mark {
  width: 30px;
  height: 34px;
  flex-shrink: 0;
  border-radius: 8px;
  object-fit: cover;
  background: var(--app-surface);
}

.shell-brand--collapsed .shell-brand__mark {
  width: 28px;
  height: 30px;
}

.sidebar-sider {
  background: var(--app-bg-muted) !important;
  transition: width var(--app-duration-short) var(--app-ease-out);
}

.app-panel {
  min-width: 0;
  overflow-x: clip;
}

.sidebar-collapse-button {
  width: 30px;
  height: 30px;
  min-width: 30px;
  color: var(--app-text-muted);
  transition:
    background-color var(--app-duration-short) var(--app-ease-out),
    color var(--app-duration-short) var(--app-ease-out),
    transform var(--app-duration-short) var(--app-ease-out);
}

.sidebar-collapse-button:hover {
  background: var(--app-surface-muted);
  color: var(--app-primary);
}

.sidebar-collapse-button--collapsed {
  width: 22px;
  height: 30px;
  min-width: 22px;
}

.shell-brand__text {
  display: flex;
  min-width: 0;
  flex-direction: column;
}

.shell-brand__text strong,
.shell-brand__text small {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.account-menu-trigger {
  color: var(--app-text);
  transition:
    background-color var(--app-duration-short) var(--app-ease-out),
    color var(--app-duration-short) var(--app-ease-out);
}

.account-menu-trigger:hover {
  background: var(--app-surface-muted);
  color: var(--app-primary);
}

.text-app {
  color: var(--app-text);
}

.text-app-secondary {
  color: var(--app-text-secondary);
}

.shell-brand__text strong {
  font-size: 12px;
  letter-spacing: -0.02em;
  line-height: 18px;
}

.shell-brand__text small {
  color: var(--app-text-muted);
  font-size: 11px;
  line-height: 14px;
}

@media (max-width: 768px) {
  .shell-brand-row--collapsed {
    gap: 2px;
  }

  .shell-brand--collapsed {
    flex-basis: 24px;
    width: 24px;
    min-width: 24px;
  }

  .shell-brand--collapsed .shell-brand__mark {
    width: 22px;
    height: 26px;
  }

  .sidebar-collapse-button--collapsed {
    width: 14px;
    min-width: 14px;
    padding: 0;
  }

  .sidebar-collapse-button--collapsed :deep(svg) {
    width: 13px;
    height: 13px;
  }
}
</style>
