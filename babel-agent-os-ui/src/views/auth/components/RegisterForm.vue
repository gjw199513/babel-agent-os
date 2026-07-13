<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import { Message, type ValidatedError } from '@arco-design/web-vue'
import { usePasswordRegister } from '@/hooks/use-auth'
import { httpCode } from '@/config'
import { useRuntimeStore } from '@/stores/runtime'
import { useCredentialStore } from '@/stores/credential'
import { useAccountStore } from '@/stores/account'

// 1.定义自定义组件所需数据
const { t } = useI18n()
const errorMessage = ref('')
const loginForm = ref({ email: '', password: '' })
const router = useRouter()
const runtimeStore = useRuntimeStore()
const credentialStore = useCredentialStore()
const accountStore = useAccountStore()
const {
  loading: passwordRegisterLoading,
  handlePasswordRegister,
  registerResp,
} = usePasswordRegister()

// 2.账号密码注册
const handleSubmit = async ({ errors }: { errors: Record<string, ValidatedError> | undefined }) => {
  // 4.1 判断表单是否校验成功
  if (errors) return

  // 4.2 如果没有出错则发起请求进行注册
  try {
    // 4.3 发起账号密码注册，并且将loading设置为true
    await handlePasswordRegister(loginForm.value.email, loginForm.value.password)
    if (registerResp.value!.code == httpCode.fail) {
      credentialStore.clear()
      accountStore.clear()
      Message.error(registerResp.value!.message)
      await runtimeStore.loadBootstrapStatus(true)
      await router.replace({ path: '/auth/login' })
    } else {
      Message.success(t('auth.registerSuccess'))
      await runtimeStore.loadBootstrapStatus(true)
      await router.replace({ path: '/auth/login' })
    }
  } catch (error: any) {
    // 4.4 添加错误信息并清除密码
    errorMessage.value = error.message
    loginForm.value.password = ''
  }
}

onMounted(async () => {
  await runtimeStore.loadBootstrapStatus(true)
  if (!runtimeStore.canRegister) {
    credentialStore.clear()
    accountStore.clear()
    const accountName = runtimeStore.registeredAccountName
    Message.warning(accountName
      ? t('auth.localRegisterDisabledWithAccount', { account: accountName })
      : t('auth.localRegisterDisabled'))
    await router.replace({ path: '/auth/login' })
  }
})
</script>

<template>
  <div class="">
    <!-- 顶部标题 -->
    <div class="text-gray-900 font-bold text-2xl leading-8">{{ t('common.appName') }}</div>
    <p class="text-base leading-6 text-gray-600">{{ t('auth.tagline') }}</p>
    <!-- 错误提示占位符 -->
    <div class="h-8 text-red-700 leading-8 line-clamp-1">{{ errorMessage }}</div>
    <!-- 注册表单 -->
    <a-form
      :model="loginForm"
      @submit="handleSubmit"
      layout="vertical"
      size="large"
      class="flex flex-col w-full"
    >
      <a-form-item
        field="email"
        :rules="[{ type: 'email', required: true, message: t('auth.emailRuleRegister') }]"
        :validate-trigger="['change', 'blur']"
        hide-label
      >
        <a-input v-model="loginForm.email" size="large" :placeholder="t('auth.registerAccount')">
          <template #prefix>
            <icon-user />
          </template>
        </a-input>
      </a-form-item>
      <a-form-item
        field="password"
        :rules="[{ required: true, message: t('auth.passwordRequired') }]"
        :validate-trigger="['change', 'blur']"
        hide-label
      >
        <a-input-password v-model="loginForm.password" size="large" :placeholder="t('auth.password')">
          <template #prefix>
            <icon-lock />
          </template>
        </a-input-password>
      </a-form-item>
      <a-space :size="16" direction="vertical">
        <a-button
          :loading="passwordRegisterLoading"
          size="large"
          type="primary"
          html-type="submit"
          long
        >
          {{ t('auth.register') }}
        </a-button>
      </a-space>
    </a-form>
  </div>
</template>

<style scoped></style>
