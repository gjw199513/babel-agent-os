<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { Message } from '@arco-design/web-vue'
import { useI18n } from 'vue-i18n'
import WorkbenchListHeader from '@/components/workbench/WorkbenchListHeader.vue'
import type { InstalledPackage } from '@/models/official-package'
import { getInstalledOfficialPackages, importOfficialPackage, redeemOfficialPackage } from '@/services/official-package'

const { t } = useI18n()
const redeemCode = ref('')
const selectedFile = ref<File | null>(null)
const loading = ref(false)
const listLoading = ref(false)
const installed = ref<InstalledPackage[]>([])
const fileInput = ref<HTMLInputElement>()

const loadInstalled = async () => {
  listLoading.value = true
  try {
    installed.value = (await getInstalledOfficialPackages()).data
  } finally {
    listLoading.value = false
  }
}

const finish = async (result: { data: InstalledPackage }) => {
  Message.success(t('officialPackages.installedSuccess', { name: result.data.package_id }))
  redeemCode.value = ''
  selectedFile.value = null
  await loadInstalled()
}

const redeem = async () => {
  if (!redeemCode.value.trim()) {
    Message.warning(t('officialPackages.redeemRequired'))
    return
  }
  loading.value = true
  try {
    await finish(await redeemOfficialPackage(redeemCode.value.trim()))
  } finally {
    loading.value = false
  }
}

const importPackage = async () => {
  if (!selectedFile.value) {
    Message.warning(t('officialPackages.fileRequired'))
    return
  }
  loading.value = true
  try {
    await finish(await importOfficialPackage(selectedFile.value))
  } finally {
    loading.value = false
  }
}

onMounted(loadInstalled)
</script>

<template>
  <div class="h-full overflow-auto p-6">
    <WorkbenchListHeader :title="t('officialPackages.title')" :description="t('officialPackages.description')" />
    <div class="mx-auto mt-5 max-w-4xl space-y-5">
      <a-card :title="t('officialPackages.redeemTitle')">
        <a-space direction="vertical" fill size="large">
          <a-input v-model="redeemCode" :placeholder="t('officialPackages.redeemPlaceholder')" allow-clear @press-enter="redeem" />
          <a-button type="primary" :loading="loading" @click="redeem">{{ t('officialPackages.redeemAction') }}</a-button>
        </a-space>
      </a-card>
      <a-card :title="t('officialPackages.importTitle')">
        <a-space direction="vertical" fill size="large">
          <input ref="fileInput" class="hidden" type="file" accept=".babelpkg,application/vnd.babel-agent-os.package+zip" @change="selectedFile = ($event.target as HTMLInputElement).files?.[0] || null" />
          <a-button @click="fileInput?.click()">{{ selectedFile?.name || t('officialPackages.chooseFile') }}</a-button>
          <a-button type="outline" :loading="loading" @click="importPackage">{{ t('officialPackages.importAction') }}</a-button>
        </a-space>
      </a-card>
      <a-card :title="t('officialPackages.installedTitle')" :loading="listLoading">
        <a-empty v-if="!installed.length" :description="t('officialPackages.empty')" />
        <a-list v-else>
          <a-list-item v-for="item in installed" :key="item.id">
            <a-list-item-meta :title="`${item.package_id} · v${item.version}`" :description="item.digest" />
            <template #actions>
              <a-tag :color="item.state === 'installed' ? 'green' : 'orange'">{{ item.state }}</a-tag>
              <span v-if="item.expires_at" class="text-xs text-gray-500">{{ item.expires_at }}</span>
            </template>
          </a-list-item>
        </a-list>
      </a-card>
    </div>
  </div>
</template>
