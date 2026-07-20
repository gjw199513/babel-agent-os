<script setup lang="ts">
import { useRoute } from 'vue-router'
import SolutionAssetDetail from './SolutionAssetDetail.vue'

const route = useRoute()
const assetId = String(route.params.asset_id || '')
</script>

<template>
  <main class="solution-asset-detail-page">
    <header class="solution-asset-detail-page__header">
      <div class="solution-asset-detail-page__context">模板与方案 · 详情</div>
    </header>
    <section class="solution-asset-detail-page__body">
      <SolutionAssetDetail :asset-id="assetId" />
    </section>
  </main>
</template>

<style scoped>
.solution-asset-detail-page {
  display: flex;
  min-width: 0;
  min-height: 100%;
  flex-direction: column;
  overflow: auto;
  background: var(--app-surface-muted);
  color: var(--app-text);
}

.solution-asset-detail-page__header {
  display: flex;
  min-width: 0;
  align-items: center;
  justify-content: flex-start;
  gap: 16px;
  padding: 20px clamp(18px, 3vw, 44px) 10px;
}

.solution-asset-detail-page__context {
  flex: 0 0 auto;
  color: var(--app-text-subtle);
  font-size: 12px;
}

.solution-asset-detail-page__body {
  width: min(100%, 1440px);
  min-width: 0;
  margin: 0 auto;
  padding: 10px clamp(18px, 3vw, 44px) 44px;
}

@media (max-width: 560px) {
  .solution-asset-detail-page__header {
    align-items: flex-start;
    flex-direction: column;
    gap: 4px;
  }

  .solution-asset-detail-page__body {
    padding-top: 4px;
  }
}
</style>
