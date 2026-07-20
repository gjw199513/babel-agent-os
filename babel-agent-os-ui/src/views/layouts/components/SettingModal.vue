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
import PreferenceControls from '@/components/PreferenceControls.vue'
import { usePreferenceStore } from '@/stores/preference'
import { themeRegistry } from '@/theme/registry'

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
const currentAvatarFile = () => accountStore.account.avatar
  ? [{ uid: '1', name: t('settings.avatarFile'), url: accountStore.account.avatar }]
  : []
const accountForm = ref({
  fileList: currentAvatarFile(),
  name: accountStore.account.name,
  avatar: accountStore.account.avatar,
  password: '',
  email: accountStore.account.email,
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
    <div class="flex min-h-[560px]">
      <!-- 左侧导航 -->
      <div class="w-[200px] border-r pr-5">
        <!-- 导航版标题 -->
        <div class="text-xl font-bold text-gray-900 mb-5">{{ t('settings.title') }}</div>
        <!-- 导航列表 -->
        <div class="flex flex-col gap-2">
          <div
            class="cursor-pointer bg-gray-100 hover:bg-gray-200 rounded-lg h-8 leading-8 text-gray-700 hover:text-gray-900 px-4"
          >
            {{ t('settings.account') }}
          </div>
          <div class="cursor-pointer hover:bg-gray-200 rounded-lg h-8 leading-8 text-gray-700 hover:text-gray-900 px-4">
            {{ t('settings.preferences') }}
          </div>
        </div>
      </div>
      <!-- 右侧内容 -->
      <div class="flex-1 px-8 overflow-y-auto max-h-[640px]">
        <!-- 右侧标题 -->
        <div class="text-xl font-bold text-gray-700 mb-5">{{ t('settings.account') }}</div>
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
              <a-input-password v-model="accountForm.password" :placeholder="t('settings.passwordPlaceholder')" />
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
        <div class="text-xl font-bold text-gray-700 mb-3">{{ t('settings.preferences') }}</div>
        <div class="text-sm text-gray-500 mb-4">{{ t('settings.themeHint') }}</div>
        <div class="mb-4">
          <preference-controls />
        </div>
        <div class="grid grid-cols-2 gap-3">
          <a-button
            v-for="theme in themeRegistry"
            :key="theme.id"
            type="outline"
            :class="[
              'theme-card',
              preferenceStore.themeId === theme.id ? 'theme-card-active' : '',
            ]"
            @click="preferenceStore.setTheme(theme.id)"
          >
            <div class="theme-card-swatches">
              <span
                v-for="swatch in theme.swatches"
                :key="swatch"
                :style="{ backgroundColor: swatch }"
              />
            </div>
            <div class="theme-card-body">
              <div class="theme-card-title">{{ t(theme.nameKey) }}</div>
              <div class="theme-card-desc">{{ t(theme.descriptionKey) }}</div>
            </div>
          </a-button>
        </div>
        <div class="mt-4 text-xs text-gray-500">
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
  min-height: 86px;
  padding: 10px;
  text-align: left;
  background: var(--app-surface);
  border: 1px solid var(--app-border);
  border-radius: 8px;
  color: var(--app-text);
  transition:
    border-color 0.2s ease,
    background 0.2s ease;
}

.theme-card:hover,
.theme-card-active {
  background: var(--app-surface-muted);
  border-color: var(--app-primary);
}

.theme-card-swatches {
  display: grid;
  flex-shrink: 0;
  grid-template-columns: repeat(2, 18px);
  grid-template-rows: repeat(2, 18px);
  overflow: hidden;
  width: 36px;
  height: 36px;
  border: 1px solid var(--app-border);
  border-radius: 8px;
}

.theme-card-body {
  min-width: 0;
}

.theme-card-title {
  margin-bottom: 4px;
  font-weight: 600;
  color: var(--app-text);
}

.theme-card-desc {
  display: -webkit-box;
  overflow: hidden;
  color: var(--app-text-muted);
  font-size: 12px;
  line-height: 18px;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}
</style>
