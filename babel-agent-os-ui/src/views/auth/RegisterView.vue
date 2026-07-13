<script setup lang="ts">
import LoginForm from './components/RegisterForm.vue'
import PreferenceControls from '@/components/PreferenceControls.vue'
import BrandLogo from '@/assets/images/brand/babel-agent-os-logo.png'
import LoginBackground from '@/assets/images/brand/babel-library-login-bg.png'
</script>

<template>
  <div class="auth-page" :style="{ backgroundImage: `linear-gradient(90deg, rgba(7, 10, 18, 0.58), rgba(253, 251, 242, 0.2) 42%, rgba(253, 251, 242, 0.82)), url(${LoginBackground})` }">
    <div class="auth-brand">
      <img class="auth-logo" :src="BrandLogo" alt="Babel Agent OS" />
      <div>
        <div class="auth-brand__name">巴别塔 Agent OS</div>
        <div class="auth-brand__sub">Babel Agent OS</div>
      </div>
    </div>
    <div class="fixed top-4 right-4 z-50">
      <preference-controls compact surface />
    </div>
    <section class="auth-card">
      <login-form />
    </section>
  </div>
</template>

<style scoped>
.auth-page {
  position: relative;
  min-height: 100vh;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 40px 20px;
  background-position: center;
  background-size: cover;
}

.auth-brand {
  position: fixed;
  top: 24px;
  left: 24px;
  z-index: 2;
  display: flex;
  align-items: center;
  gap: 12px;
  color: #ffffff;
  text-shadow: 0 1px 12px rgba(0, 0, 0, 0.28);
}

.auth-logo {
  width: 44px;
  height: 44px;
  object-fit: cover;
  border-radius: 8px;
  box-shadow: 0 12px 30px rgba(0, 0, 0, 0.24);
}

.auth-brand__name {
  font-size: 16px;
  font-weight: 800;
}

.auth-brand__sub {
  color: rgba(255, 255, 255, 0.72);
  font-size: 12px;
  font-weight: 600;
}

.auth-card {
  position: relative;
  z-index: 1;
  width: min(420px, calc(100vw - 40px));
  padding: 34px;
  border: 1px solid rgba(30, 43, 250, 0.22);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.88);
  box-shadow: 0 24px 80px rgba(17, 17, 17, 0.12);
  backdrop-filter: blur(16px);
}
</style>
