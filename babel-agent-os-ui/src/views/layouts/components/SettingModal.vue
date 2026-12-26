<script setup lang="ts">
import { ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useAccountStore } from '@/stores/account'
import {
  useGetCurrentUser,
  useUpdateAvatar,
  useUpdateName,
  useUpdatePassword,
} from '@/hooks/use-account'
import { useUploadImage } from '@/hooks/use-upload-file'
import { usePreferenceStore } from '@/stores/preference'
import { themeRegistry, type ThemeDefinition } from '@/theme/registry'

// 1.定义自定义组件所需数据
const { t } = useI18n()
const props = defineProps({
  visible: { type: Boolean, required: true },
})
const emits = defineEmits(['update:visible'])
const updateName = ref(false)
const updatePassword = ref(false)
const accountStore = useAccountStore()
const preferenceStore = usePreferenceStore()
const { current_user, loadCurrentUser } = useGetCurrentUser()
const { handleUpdateAvatar } = useUpdateAvatar()
const { handleUpdateName } = useUpdateName()
const { handleUpdatePassword } = useUpdatePassword()
const { image_url, handleUploadImage } = useUploadImage()
const currentAvatarFile = () =>
  accountStore.account.avatar
    ? [{ uid: '1', name: t('settings.avatarFile'), url: accountStore.account.avatar }]
    : []
const accountForm = ref({
  fileList: currentAvatarFile(),
  name: accountStore.account.name,
  avatar: accountStore.account.avatar,
  password: '',
  email: accountStore.account.email,
})

const themePreviewStyle = (theme: ThemeDefinition) => ({
  '--theme-paper': theme.variables['--app-bg'],
  '--theme-surface': theme.variables['--app-surface'],
  '--theme-surface-muted': theme.variables['--app-surface-muted'],
  '--theme-text': theme.variables['--app-text'],
  '--theme-secondary': theme.variables['--app-text-secondary'],
  '--theme-primary': theme.variables['--app-primary'],
  '--theme-primary-soft': theme.variables['--app-primary-soft'],
  '--theme-border': theme.variables['--app-border'],
})

// 2.更新当前账号信息
const updateAccount = async () => {
  await loadCurrentUser()
  accountStore.update(current_user.value)
}

// 3.关闭模态窗处理器
const handleCancel = () => emits('update:visible', false)

// 4.监听模态窗关闭事件
watch(
  () => props.visible,
  (newValue) => {
    if (!newValue) {
      // 如果为关闭模态窗则重置表单，并关闭所有输入框
      updatePassword.value = false
      updateName.value = false
    }

    // 无论是开启还是关闭模态窗，均赋初始值，可以确保首次加载的时候数据正确展示
    accountForm.value = {
      fileList: currentAvatarFile(),
      name: accountStore.account.name,
      avatar: accountStore.account.avatar,
      password: '',
      email: accountStore.account.email,
    }
  },
)
</script>

<template>
  <a-modal :visible="visible" hide-title :footer="false" :width="1000" @cancel="handleCancel">
    <!-- 关闭按钮 -->
    <a-button
      type="text"
      class="!text-gray-700 absolute right-5 top-5"
      size="small"
      @click="handleCancel"
    >
      <template #icon>
        <icon-close />
      </template>
    </a-button>
    <!-- 内容容器 -->
    <div class="settings-layout flex min-h-[560px]">
      <!-- 左侧导航 -->
      <div class="settings-nav w-[200px] border-r pr-5">
        <!-- 导航版标题 -->
        <div class="settings-nav-title text-xl font-bold mb-5">{{ t('settings.title') }}</div>
        <!-- 导航列表 -->
        <div class="flex flex-col gap-2">
          <div
            class="settings-nav-item settings-nav-item-active cursor-pointer rounded-lg h-8 leading-8 px-4"
          >
            {{ t('settings.account') }}
          </div>
          <div class="settings-nav-item cursor-pointer rounded-lg h-8 leading-8 px-4">
            {{ t('settings.preferences') }}
          </div>
        </div>
      </div>
      <!-- 右侧内容 -->
      <div class="settings-content flex-1 px-8 overflow-y-auto max-h-[640px]">
        <!-- 右侧标题 -->
        <div class="settings-heading text-xl font-bold mb-5">{{ t('settings.account') }}</div>
        <!-- 账号表单 -->
        <a-form :model="{}" layout="vertical">
          <a-form-item field="avatar">
            <template #label>{{ t('settings.avatar') }}</template>
            <a-upload
              v-model:file-list="accountForm.fileList"
              list-type="picture-card"
              :limit="1"
              image-preview
              :custom-request="
                (option: any) => {
                  const uploadTask = async () => {
                    // 1.提取数据并发起请求获取响应内容
                    const { fileItem, onSuccess } = option
                    await handleUploadImage(fileItem.file as File)
                    accountForm.avatar = image_url
                    onSuccess(image_url)

                    // 2.更新账号头像
                    await handleUpdateAvatar(String(accountForm.avatar))

                    // 3.更新账号信息
                    await updateAccount()
                  }

                  uploadTask()

                  return {}
                }
              "
              :on-before-remove="
                async () => {
                  accountForm.avatar = ''
                  await handleUpdateAvatar('')
                  await updateAccount()
                  return true
                }
              "
            />
          </a-form-item>
          <a-form-item field="name">
            <template #label>
              <div class="flex items-center gap-1">
                {{ t('settings.nickname') }}
                <div class="text-red-700">*</div>
              </div>
            </template>
            <div v-if="updateName" class="flex items-center gap-2 w-full">
              <!-- 左侧输入框 -->
              <a-input
                v-model="accountForm.name"
                :placeholder="t('settings.nicknamePlaceholder')"
                :default-value="accountStore.account.name"
              />
              <!-- 取消&保存 -->
              <div class="flex items-center gap-1">
                <a-button
                  class="rounded-lg"
                  @click="
                    () => {
                      updateName = false
                      accountForm.name = accountStore.account.name
                    }
                  "
                >
                  {{ t('common.cancel') }}
                </a-button>
                <a-button
                  type="primary"
                  class="rounded-lg"
                  @click="
                    async () => {
                      // 发起请求更新账号名称
                      await handleUpdateName(accountForm.name)

                      // 成功更新则重新获取账号数据并隐藏输入框
                      await updateAccount()
                      updateName = false
                    }
                  "
                >
                  {{ t('common.save') }}
                </a-button>
              </div>
            </div>
            <div v-else class="flex items-center gap-1">
              <div class="">{{ accountStore.account.name }}</div>
              <a-button size="mini" type="text" class="!text-gray-700" @click="updateName = true">
                <template #icon>
                  <icon-edit />
                </template>
              </a-button>
            </div>
          </a-form-item>
          <a-form-item field="password">
            <template #label>
              <div class="flex items-center gap-1">
                {{ t('settings.password') }}
                <div class="text-red-700">*</div>
              </div>
            </template>
            <div v-if="updatePassword" class="flex items-center gap-2 w-full">
              <!-- 左侧输入框 -->
              <a-input-password
                v-model="accountForm.password"
                :placeholder="t('settings.passwordPlaceholder')"
              />
              <!-- 取消&保存 -->
              <div class="flex items-center gap-1">
                <a-button
                  class="rounded-lg"
                  @click="
                    () => {
                      updatePassword = false
                      accountForm.password = ''
                    }
                  "
                >
                  {{ t('common.cancel') }}
                </a-button>
                <a-button
                  type="primary"
                  class="rounded-lg"
                  @click="
                    async () => {
                      // 发起请求更新账号密码
                      await handleUpdatePassword(accountForm.password)

                      // 隐藏输入框并将输入框值清空
                      accountForm.password = ''
                      updatePassword = false
                    }
                  "
                >
                  {{ t('common.save') }}
                </a-button>
              </div>
            </div>
            <div v-else class="flex items-center gap-1">
              <div class="">******</div>
              <a-button
                size="mini"
                type="text"
                class="!text-gray-700"
                @click="updatePassword = true"
              >
                <template #icon>
                  <icon-edit />
                </template>
              </a-button>
            </div>
          </a-form-item>
          <a-form-item field="email" :label="t('settings.email')">
            <a-input readonly v-model="accountForm.email" />
          </a-form-item>
        </a-form>
        <a-divider />
        <div class="settings-heading text-xl font-bold mb-3">{{ t('settings.preferences') }}</div>
        <div class="settings-copy text-sm mb-4">{{ t('settings.themeHint') }}</div>
        <div
          class="theme-card-grid grid grid-cols-2 gap-3"
          role="radiogroup"
          :aria-label="t('common.theme')"
        >
          <a-button
            v-for="theme in themeRegistry"
            :key="theme.id"
            type="outline"
            :class="['theme-card', preferenceStore.themeId === theme.id ? 'theme-card-active' : '']"
            :aria-pressed="preferenceStore.themeId === theme.id"
            @click="preferenceStore.setTheme(theme.id)"
          >
            <div class="theme-card-specimen" :style="themePreviewStyle(theme)" aria-hidden="true">
              <div class="theme-card-specimen__topline">
                <span />
                <span />
                <span />
              </div>
              <div class="theme-card-specimen__body">
                <i />
                <div>
                  <b />
                  <em />
                </div>
              </div>
              <div class="theme-card-specimen__action" />
            </div>
            <div class="theme-card-body">
              <div class="theme-card-title">{{ t(theme.nameKey) }}</div>
              <div class="theme-card-desc">{{ t(theme.descriptionKey) }}</div>
              <div class="theme-card-meta">
                <span>{{ theme.mode === 'dark' ? 'Dark' : 'Light' }}</span>
                <span
                  class="theme-card-meta__dot"
                  :style="{ background: theme.variables['--app-primary'] }"
                />
                <span>{{ theme.traits.material }}</span>
              </div>
            </div>
          </a-button>
        </div>
        <div class="settings-runtime mt-4 text-xs">
          {{ t('settings.runtimeProfile') }}: {{ t(`runtime.${preferenceStore.runtimeProfile}`) }}
        </div>
      </div>
    </div>
  </a-modal>
</template>

<style scoped>
.theme-card {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  justify-content: flex-start;
  width: 100%;
  height: auto;
  min-height: 116px;
  padding: 10px;
  text-align: left;
  background: var(--app-surface);
  border: 1px solid var(--app-border);
  border-radius: var(--app-radius-md);
  color: var(--app-text);
  transition:
    border-color var(--app-duration-short) var(--app-ease-out),
    background-color var(--app-duration-short) var(--app-ease-out),
    transform var(--app-duration-short) var(--app-ease-out);
}

.theme-card:hover,
.theme-card-active {
  background: var(--app-surface-muted);
  border-color: var(--app-primary);
}

.theme-card:hover {
  transform: translateY(-1px);
}

.theme-card:active {
  transform: translateY(0);
}

.theme-card:focus-visible {
  outline: var(--app-rule-width) solid var(--app-focus);
  outline-offset: 3px;
}

.theme-card[aria-pressed='true'] {
  box-shadow: inset 0 0 0 var(--app-rule-width) var(--app-primary);
}

.theme-card-specimen {
  display: grid;
  flex-shrink: 0;
  align-content: space-between;
  width: 104px;
  min-height: 78px;
  padding: 8px;
  overflow: hidden;
  background: var(--theme-paper);
  border: 1px solid var(--theme-border);
  border-radius: var(--app-radius-sm);
  color: var(--theme-text);
}

.theme-card-specimen__topline,
.theme-card-specimen__body {
  display: flex;
  align-items: center;
}

.theme-card-specimen__topline {
  justify-content: flex-end;
  gap: 3px;
}

.theme-card-specimen__topline span {
  width: 4px;
  height: 4px;
  border-radius: 50%;
  background: var(--theme-primary);
}

.theme-card-specimen__body {
  gap: 6px;
}

.theme-card-specimen__body > i {
  width: 18px;
  height: 18px;
  flex: 0 0 auto;
  background: var(--theme-primary);
  border-radius: var(--app-radius-xs);
}

.theme-card-specimen__body div {
  display: grid;
  gap: 4px;
  min-width: 0;
  flex: 1;
}

.theme-card-specimen__body b,
.theme-card-specimen__body em {
  display: block;
  height: 4px;
  border-radius: 2px;
  background: var(--theme-text);
}

.theme-card-specimen__body em {
  width: 68%;
  background: var(--theme-secondary);
}

.theme-card-specimen__action {
  width: 38%;
  height: 7px;
  background: var(--theme-primary);
  border-radius: 2px;
}

.theme-card-body {
  min-width: 0;
  flex: 1;
}

.theme-card-title {
  margin-bottom: 4px;
  font-weight: 650;
  color: var(--app-text);
}

.theme-card-desc {
  display: -webkit-box;
  overflow: hidden;
  color: var(--app-text-secondary);
  font-size: var(--text-xs);
  line-height: 17px;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.theme-card-meta {
  display: flex;
  align-items: center;
  gap: 5px;
  margin-top: 7px;
  color: var(--app-text-tertiary);
  font-family: var(--font-mono);
  font-size: 10px;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}

.theme-card-meta__dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
}

.settings-nav-title,
.settings-heading {
  color: var(--app-text);
}

.settings-nav {
  border-color: var(--app-divider) !important;
}

.settings-nav-item {
  color: var(--app-text-secondary);
  transition:
    background-color var(--app-duration-short) var(--app-ease-out),
    color var(--app-duration-short) var(--app-ease-out);
}

.settings-nav-item:hover,
.settings-nav-item-active {
  background: var(--app-surface-muted);
  color: var(--app-text);
}

.settings-nav-item-active {
  box-shadow: inset 3px 0 0 var(--app-primary);
}

.settings-copy,
.settings-runtime {
  color: var(--app-text-secondary);
}

.settings-content :deep(.arco-divider) {
  border-color: var(--app-divider);
}

@media (max-width: 768px) {
  .theme-card-grid {
    grid-template-columns: 1fr;
  }

  .theme-card-specimen {
    width: 92px;
  }
}
</style>
