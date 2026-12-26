<script setup lang="ts">
import LoginForm from './components/RegisterForm.vue'
import PreferenceControls from '@/components/PreferenceControls.vue'
import BrandLogo from '@/assets/images/brand/babel-agent-os-logo.png'
import LoginBackground from '@/assets/images/brand/babel-library-login-bg.png'
</script>

<template>
  <div class="auth-page" :style="{ backgroundImage: `url(${LoginBackground})` }">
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
  overflow: clip;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 40px 20px;
  background-position: center;
  background-size: cover;
}

.auth-page::before {
  position: absolute;
  inset: 0;
  z-index: 0;
  background: linear-gradient(
    90deg,
    color-mix(in oklch, var(--app-text) 58%, transparent),
    color-mix(in oklch, var(--app-bg) 20%, transparent) 42%,
    color-mix(in oklch, var(--app-bg) 82%, transparent)
  );
  content: '';
}

.auth-brand {
  position: fixed;
  top: 24px;
  left: 24px;
  z-index: 2;
  display: flex;
  align-items: center;
  gap: 12px;
  color: var(--app-auth-brand);
  text-shadow: 0 1px 12px color-mix(in oklch, var(--app-text) 28%, transparent);
}

.auth-logo {
  width: 44px;
  height: 44px;
  object-fit: cover;
  border-radius: 8px;
  box-shadow: var(--app-shadow-raised);
}

.auth-brand__name {
  font-size: 16px;
  font-weight: 800;
}

.auth-brand__sub {
  color: color-mix(in oklch, var(--app-auth-brand) 72%, transparent);
  font-size: 12px;
  font-weight: 600;
}

.auth-card {
  position: relative;
  z-index: 1;
  width: min(420px, calc(100vw - 40px));
  padding: 34px;
  border: var(--app-rule-width) solid var(--app-border);
  border-radius: var(--app-radius-lg);
  background: color-mix(in oklch, var(--app-surface) 92%, transparent);
  box-shadow: var(--app-shadow-raised);
  backdrop-filter: blur(16px);
}
</style>
