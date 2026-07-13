<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import moment from 'moment'
import { Message, type FormInstance, type ValidatedError } from '@arco-design/web-vue'
import type { UserRuntimeConfig, UserRuntimeConfigRequest } from '@/models/runtime'
import type { UserConfigurationTemplate } from '@/models/user-configuration'
import {
  useDeleteUserRuntimeConfig,
  useGetUserRuntimeConfigs,
  useSaveUserRuntimeConfig,
} from '@/hooks/use-runtime-config'
import { getUserConfigurationTemplates } from '@/services/user-configuration'

type ProviderStyle = 'openai' | 'openrouter' | 'anthropic' | 'gemini' | 'llama'

const { t } = useI18n()
const { loading, configs, loadConfigs } = useGetUserRuntimeConfigs()
const { loading: saveLoading, handleSaveConfig } = useSaveUserRuntimeConfig()
const { handleDeleteConfig } = useDeleteUserRuntimeConfig()

const modalVisible = ref(false)
const activeTab = ref<'models' | 'tools'>('models')
const formRef = ref<FormInstance>()
const editingConfigId = ref('')
const extraText = ref('{}')
const providerStyle = ref<ProviderStyle>('openai')
const apiKeyDisplayValue = ref('')
const configurationLoading = ref(false)
const configurationTemplates = ref<UserConfigurationTemplate[]>([])
const form = reactive<UserRuntimeConfigRequest>({
  config_type: 'chat_model',
  display_name: '',
  url: '',
  api_key: '',
  model_name: '',
  extra: {},
})

const configTypeOptions = [
  { label: '聊天模型', value: 'chat_model', desc: '用于对话式服务、工作流、Agent 的对话生成' },
  { label: 'Embedding', value: 'embedding', desc: '用于知识库检索和文本向量化' },
  { label: 'PDF', value: 'pdf', desc: '用于 PDF 解析、转换或识别服务' },
  { label: 'OCR', value: 'ocr', desc: '用于图片文字识别服务' },
]

const providerStyleOptions: { label: string; value: ProviderStyle }[] = [
  { label: 'OpenAI 兼容', value: 'openai' },
  { label: 'OpenRouter', value: 'openrouter' },
  { label: 'Anthropic', value: 'anthropic' },
  { label: 'Gemini', value: 'gemini' },
  { label: 'Llama / Ollama', value: 'llama' },
]

const tableData = computed(() => configs.value)
const supportsProviderStyle = computed(() => ['chat_model', 'embedding'].includes(form.config_type))
const selectedProviderStyle = computed(() => {
  return providerStyleOptions.find((item) => item.value === providerStyle.value) || providerStyleOptions[0]
})
const serviceUrlPlaceholder = computed(() => {
  if (!supportsProviderStyle.value) return t('runtimeConfigs.urlPlaceholder')
  if (providerStyle.value === 'openrouter') return '例如：https://openrouter.ai/api/v1'
  if (providerStyle.value === 'anthropic') return '例如：https://api.anthropic.com'
  if (providerStyle.value === 'gemini') return '例如：https://generativelanguage.googleapis.com'
  if (providerStyle.value === 'llama') return '例如：http://localhost:11434/v1'
  return '例如：https://api.openai.com/v1'
})
const modelNamePlaceholder = computed(() => {
  if (form.config_type === 'embedding') return '例如：text-embedding-3-small、bge-m3'
  if (providerStyle.value === 'openrouter') return '例如：openai/gpt-4o-mini、anthropic/claude-3.5-sonnet'
  if (providerStyle.value === 'anthropic') return '例如：claude-3-5-sonnet-latest'
  if (providerStyle.value === 'gemini') return '例如：gemini-1.5-pro、gemini-2.0-flash'
  if (providerStyle.value === 'llama') return '例如：llama3.1、qwen2.5:7b'
  return '例如：gpt-4o-mini、deepseek-chat、qwen-plus'
})

const normalizeProviderStyle = (value: unknown): ProviderStyle => {
  if (providerStyleOptions.some((item) => item.value === value)) return value as ProviderStyle
  return 'openai'
}

const resetForm = () => {
  editingConfigId.value = ''
  providerStyle.value = 'openai'
  apiKeyDisplayValue.value = ''
  form.config_type = 'chat_model'
  form.display_name = ''
  form.url = ''
  form.api_key = ''
  form.model_name = ''
  form.extra = {}
  extraText.value = '{}'
}

const loadConfigurationTemplates = async () => {
  try {
    configurationLoading.value = true
    const response = await getUserConfigurationTemplates()
    configurationTemplates.value = response.data
  } catch {
    // The configuration area is additive. A failed load must not block model
    // configuration, and no hidden system values are ever substituted here.
    configurationTemplates.value = []
  } finally {
    configurationLoading.value = false
  }
}

const openCreateModal = () => {
  resetForm()
  modalVisible.value = true
}

const openEditModal = (record: UserRuntimeConfig) => {
  editingConfigId.value = record.id
  form.config_type = record.config_type
  form.display_name = record.display_name
  form.url = record.url
  form.api_key = record.api_key || ''
  apiKeyDisplayValue.value = form.api_key || ''
  form.model_name = record.model_name
  form.extra = { ...(record.extra || {}) }
  providerStyle.value = normalizeProviderStyle(form.extra.provider_style)
  const { provider_style: _, ...editableExtra } = form.extra
  extraText.value = JSON.stringify(editableExtra, null, 2)
  modalVisible.value = true
}

const submit = async ({ errors }: { errors: Record<string, ValidatedError> | undefined }) => {
  if (errors) return

  let extra: Record<string, any> = {}
  try {
    extra = extraText.value.trim() ? JSON.parse(extraText.value) : {}
  } catch {
    Message.error(t('runtimeConfigs.extraInvalid'))
    return
  }

  if (!extra || Array.isArray(extra) || typeof extra !== 'object') {
    Message.error(t('runtimeConfigs.extraInvalid'))
    return
  }

  const req: UserRuntimeConfigRequest = {
    config_type: form.config_type,
    display_name: form.display_name,
    url: form.url,
    model_name: form.model_name,
    extra: supportsProviderStyle.value
      ? {
          ...extra,
          provider_style: providerStyle.value,
        }
      : extra,
  }
  if (!editingConfigId.value || form.api_key !== apiKeyDisplayValue.value) req.api_key = form.api_key

  await handleSaveConfig(editingConfigId.value, req)
  modalVisible.value = false
  await loadConfigs()
}

onMounted(async () => {
  await Promise.all([loadConfigs(), loadConfigurationTemplates()])
})
</script>

<template>
  <div class="h-full overflow-hidden bg-gray-50 px-6 py-6">
    <div class="mb-5 flex items-center justify-between">
      <div>
        <div class="text-lg font-medium text-gray-900">{{ t('runtimeConfigs.title') }}</div>
        <div class="mt-1 text-xs text-gray-500">{{ t('runtimeConfigs.subtitle') }}</div>
      </div>
    </div>

    <a-tabs v-model:active-key="activeTab" class="runtime-config-tabs" animation>
      <a-tab-pane key="models" :title="t('runtimeConfigs.modelsTab')">
        <div class="mb-4 flex justify-end">
          <a-button type="primary" class="rounded-lg" @click="openCreateModal">
            <template #icon>
              <icon-plus />
            </template>
            {{ t('runtimeConfigs.add') }}
          </a-button>
        </div>
        <a-table
          :data="tableData"
          :loading="loading"
          :pagination="false"
          :bordered="{ wrapper: false }"
          row-key="id"
          hoverable
        >
          <template #columns>
            <a-table-column
              :title="t('runtimeConfigs.displayName')"
              data-index="display_name"
              :width="220"
              header-cell-class="rounded-tl-lg !bg-gray-200 text-gray-700"
            />
            <a-table-column :title="t('runtimeConfigs.type')" data-index="config_type" :width="140" />
            <a-table-column :title="t('runtimeConfigs.providerStyle')" :width="140">
              <template #cell="{ record }">
                <span v-if="['chat_model', 'embedding'].includes(record.config_type)" class="capitalize text-gray-700">
                  {{ record.extra?.provider_style || 'openai' }}
                </span>
                <span v-else class="text-gray-400">-</span>
              </template>
            </a-table-column>
            <a-table-column :title="t('runtimeConfigs.modelName')" data-index="model_name" :width="180">
              <template #cell="{ record }">
                <span class="text-gray-700">{{ record.model_name || '-' }}</span>
              </template>
            </a-table-column>
            <a-table-column :title="t('runtimeConfigs.url')" data-index="url">
              <template #cell="{ record }">
                <div class="line-clamp-1 text-gray-700">{{ record.url || '-' }}</div>
              </template>
            </a-table-column>
            <a-table-column :title="t('runtimeConfigs.apiKey')" data-index="api_key" :width="180">
              <template #cell="{ record }">
                <span class="font-mono text-xs text-gray-700">{{ record.api_key || '-' }}</span>
              </template>
            </a-table-column>
            <a-table-column :title="t('runtimeConfigs.updatedAt')" data-index="updated_at" :width="180">
              <template #cell="{ record }">
                {{ moment(record.updated_at * 1000).format('YYYY-MM-DD HH:mm:ss') }}
              </template>
            </a-table-column>
            <a-table-column
              :title="t('common.actions')"
              data-index="actions"
              :width="120"
              header-cell-class="rounded-tr-lg !bg-gray-200 text-gray-700"
            >
              <template #cell="{ record }">
                <a-space :size="0">
                  <template #split>
                    <a-divider direction="vertical" />
                  </template>
                  <a-button type="text" size="mini" @click="openEditModal(record)">
                    {{ t('common.edit') }}
                  </a-button>
                  <a-button
                    type="text"
                    status="danger"
                    size="mini"
                    @click="handleDeleteConfig(record.id, () => loadConfigs())"
                  >
                    {{ t('common.delete') }}
                  </a-button>
                </a-space>
              </template>
            </a-table-column>
          </template>
        </a-table>
      </a-tab-pane>

      <a-tab-pane key="tools" :title="t('runtimeConfigs.toolsTab')">
        <div class="mb-4 flex items-center justify-between rounded-xl border border-slate-200 bg-white px-5 py-4 shadow-sm">
          <div>
            <div class="text-sm font-semibold text-slate-900">{{ t('runtimeConfigs.toolsTitle') }}</div>
            <div class="mt-1 text-xs text-slate-500">{{ t('runtimeConfigs.toolsSubtitle') }}</div>
          </div>
          <a-button size="small" @click="loadConfigurationTemplates">
            <template #icon><icon-refresh /></template>
            {{ t('runtimeConfigs.refresh') }}
          </a-button>
        </div>

        <a-spin :loading="configurationLoading" class="block">
          <div v-if="configurationTemplates.length" class="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            <article
              v-for="template in configurationTemplates"
              :key="template.id"
              class="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
            >
              <div class="flex items-start justify-between gap-3">
                <div>
                  <h2 class="text-base font-semibold text-slate-900">{{ template.display_name }}</h2>
                  <p class="mt-1 text-xs leading-5 text-slate-500">{{ template.description }}</p>
                </div>
                <a-tag color="arcoblue">{{ t('runtimeConfigs.readOnly') }}</a-tag>
              </div>
              <div class="mt-5 space-y-3 border-t border-slate-100 pt-4">
                <div v-for="field in template.fields" :key="field.key" class="rounded-lg bg-slate-50 px-3 py-2.5">
                  <div class="flex items-center gap-2 text-sm font-medium text-slate-700">
                    {{ field.display_name }}
                    <span v-if="field.required" class="text-red-500">*</span>
                  </div>
                  <p v-if="field.description" class="mt-1 text-xs leading-5 text-slate-500">{{ field.description }}</p>
                </div>
              </div>
              <div class="mt-5 text-xs text-slate-400">{{ t('runtimeConfigs.toolsNotOpen') }}</div>
            </article>
          </div>
          <a-empty v-else :description="t('runtimeConfigs.toolsEmpty')" class="rounded-xl border border-dashed border-slate-300 bg-white py-16" />
        </a-spin>
      </a-tab-pane>
    </a-tabs>

    <a-modal
      v-model:visible="modalVisible"
      :title="editingConfigId ? t('runtimeConfigs.edit') : t('runtimeConfigs.create')"
      :ok-loading="saveLoading"
      :width="680"
      @before-ok="
        async (done) => {
          const errors = await formRef?.validate()
          await submit({ errors })
          done(!modalVisible)
        }
      "
      @cancel="resetForm"
    >
      <a-form ref="formRef" :model="form" layout="vertical">
        <a-form-item
          field="display_name"
          :label="t('runtimeConfigs.displayName')"
          :rules="[{ required: true, message: t('runtimeConfigs.displayNameRequired') }]"
        >
          <a-input v-model="form.display_name" :placeholder="t('runtimeConfigs.displayNamePlaceholder')" />
        </a-form-item>
        <a-form-item
          field="config_type"
          :label="t('runtimeConfigs.type')"
          :rules="[{ required: true, message: t('runtimeConfigs.typeRequired') }]"
        >
          <div class="grid grid-cols-2 gap-3">
            <button
              v-for="item in configTypeOptions"
              :key="item.value"
              type="button"
              class="rounded-lg border px-4 py-3 text-left transition"
              :class="form.config_type === item.value
                ? 'border-blue-500 bg-blue-50 text-blue-700 shadow-sm'
                : 'border-gray-200 bg-white text-gray-700 hover:border-gray-300 hover:bg-gray-50'"
              @click="form.config_type = item.value"
            >
              <div class="text-sm font-medium">{{ item.label }}</div>
              <div class="mt-1 text-xs leading-5 text-gray-500">{{ item.desc }}</div>
            </button>
          </div>
        </a-form-item>
        <a-form-item
          v-if="supportsProviderStyle"
          field="provider_style"
          :label="t('runtimeConfigs.providerStyle')"
        >
          <div>
            <a-radio-group v-model="providerStyle" type="button" class="w-full">
              <a-radio v-for="item in providerStyleOptions" :key="item.value" :value="item.value">
                {{ item.label }}
              </a-radio>
            </a-radio-group>
            <div class="mt-2 text-xs text-gray-500">
              {{ t('runtimeConfigs.providerStyleHint', { provider: selectedProviderStyle.label }) }}
            </div>
          </div>
        </a-form-item>
        <a-form-item field="url" :label="t('runtimeConfigs.url')">
          <a-input v-model="form.url" :placeholder="serviceUrlPlaceholder" />
        </a-form-item>
        <a-form-item field="api_key" :label="t('runtimeConfigs.apiKey')">
          <a-input-password
            v-model="form.api_key"
            :placeholder="t('runtimeConfigs.apiKeyPlaceholder')"
          />
          <div v-if="editingConfigId" class="mt-2 text-xs text-gray-500">
            {{ t('runtimeConfigs.apiKeyMaskedHint') }}
          </div>
        </a-form-item>
        <a-form-item field="model_name" :label="t('runtimeConfigs.modelName')">
          <a-input v-model="form.model_name" :placeholder="modelNamePlaceholder" />
        </a-form-item>
        <details class="rounded-lg border border-gray-200 bg-gray-50 px-4 py-3">
          <summary class="cursor-pointer text-sm font-medium text-gray-700">
            {{ t('runtimeConfigs.advanced') }}
          </summary>
          <a-form-item :label="t('runtimeConfigs.extra')" class="mt-3 !mb-0">
            <a-textarea v-model="extraText" :auto-size="{ minRows: 4, maxRows: 8 }" />
          </a-form-item>
        </details>
      </a-form>
    </a-modal>
  </div>
</template>

<style scoped>
.runtime-config-tabs :deep(.arco-tabs-nav-tab) {
  font-weight: 600;
}
</style>
