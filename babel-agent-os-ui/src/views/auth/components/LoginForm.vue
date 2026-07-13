<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import { useCredentialStore } from '@/stores/credential'
import { Message, type ValidatedError } from '@arco-design/web-vue'
import { usePasswordLogin } from '@/hooks/use-auth'
import { useProvider } from '@/hooks/use-oauth'
import { useRuntimeStore } from '@/stores/runtime'

// 1.定义自定义组件所需数据
const { t } = useI18n()
const errorMessage = ref('')
const loginForm = ref({ email: '', password: '' })
const credentialStore = useCredentialStore()
const runtimeStore = useRuntimeStore()
const router = useRouter()
const { loading: passwordLoginLoading, authorization, handlePasswordLogin } = usePasswordLogin()
const { loading: providerLoading, redirect_url, handleProvider } = useProvider()

// 2.定义忘记密码点击事件
const forgetPassword = () => Message.error(t('auth.forgotPasswordTip'))

// 3.定义github第三方授权认证登录
const githubLogin = async () => {
  // 3.1 调用处理器获取提供者重定向地址
  await handleProvider('github')

  // 3.2 跳转到重定向地址
  window.location.href = redirect_url.value
}

// 4.账号密码登录
const handleSubmit = async ({ errors }: { errors: Record<string, ValidatedError> | undefined }) => {
  // 4.1 判断表单是否校验成功
  if (errors) return

  // 4.2 如果没有出错则发起请求进行登录
  try {
    // 4.3 发起账号密码登录，并且将loading设置为true
    await handlePasswordLogin(loginForm.value.email, loginForm.value.password)
    Message.success(t('auth.loginSuccess'))
    credentialStore.update(authorization.value)
    await router.replace({ path: '/home' })
  } catch (error: any) {
    // 4.4 添加错误信息并清除密码
    errorMessage.value = error.message
    loginForm.value.password = ''
  }
}

// 5.跳转到注册页
const register = async () => {
  await router.replace({ path: '/auth/register' })
}

onMounted(async () => {
  await runtimeStore.loadBootstrapStatus(true)
})
</script>

<template>
  <div class="">
    <!-- 顶部标题 -->
    <div class="text-gray-900 font-bold text-2xl leading-8">{{ t('common.appName') }}</div>
    <p class="text-base leading-6 text-gray-600">{{ t('auth.tagline') }}</p>
    <!-- 错误提示占位符 -->
    <div class="h-8 text-red-700 leading-8 line-clamp-1">{{ errorMessage }}</div>
    <!-- 登录表单 -->
    <a-form
      :model="loginForm"
      @submit="handleSubmit"
      layout="vertical"
      size="large"
      class="flex flex-col w-full"
    >
      <a-form-item
        field="email"
        :rules="[{ required: true, message: t('auth.accountRequired') }]"
        :validate-trigger="['change', 'blur']"
        hide-label
      >
        <a-input v-model="loginForm.email" size="large" :placeholder="t('auth.loginAccount')">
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
        <a-input-password
          v-model="loginForm.password"
          size="large"
          :placeholder="t('auth.password')"
        >
          <template #prefix>
            <icon-lock />
          </template>
        </a-input-password>
      </a-form-item>
      <a-space :size="16" direction="vertical">
        <div class="flex justify-between">
          <a-checkbox>{{ t('auth.rememberPassword') }}</a-checkbox>
          <a-link @click="forgetPassword">{{ t('auth.forgotPassword') }}</a-link>
        </div>
        <a-button
          :loading="passwordLoginLoading"
          size="large"
          type="primary"
          html-type="submit"
          long
        >
          {{ t('auth.login') }}
        </a-button>
        <!--        <a-divider>第三方授权</a-divider>-->
        <!--        <a-button :loading="providerLoading" size="large" type="dashed" long @click="githubLogin">-->
        <!--          <template #icon>-->
        <!--            <icon-github />-->
        <!--          </template>-->
        <!--          Github-->
        <!--        </a-button>-->
      </a-space>
      <br />
      <a-space v-if="runtimeStore.canRegister" :size="16" direction="vertical">
        <div class="flex justify-center">
          <a-link @click="register">{{ t('auth.registerLink') }}</a-link>
        </div>
      </a-space>
      <!--      <div v-else class="text-xs text-gray-500 text-center">{{ t('auth.localRegisterDisabled') }}</div>-->
    </a-form>
  </div>
</template>

<style scoped></style>
