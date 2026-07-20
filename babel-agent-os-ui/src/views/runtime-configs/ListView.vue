<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import moment from 'moment'
import { Message, type FormInstance, type ValidatedError } from '@arco-design/web-vue'
import type { UserRuntimeConfig, UserRuntimeConfigRequest } from '@/models/runtime'
import type {
  UserConfigurationProfile,
  UserConfigurationProfileRequest,
  UserConfigurationTemplate,
} from '@/models/user-configuration'
import {
  useDeleteUserRuntimeConfig,
  useGetUserRuntimeConfigs,
  useSaveUserRuntimeConfig,
} from '@/hooks/use-runtime-config'
import {
  createUserConfigurationProfile,
  deleteUserConfigurationProfile,
  getUserConfigurationProfiles,
  getUserConfigurationTemplates,
  updateUserConfigurationProfile,
} from '@/services/user-configuration'
import WorkbenchListHeader from '@/components/workbench/WorkbenchListHeader.vue'

type ProviderStyle = 'openai' | 'anthropic' | 'gemini' | 'ollama'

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
const configurationProfiles = ref<UserConfigurationProfile[]>([])
const toolsModalVisible = ref(false)
const profileEditing = ref(false)
const selectedTemplate = ref<UserConfigurationTemplate | null>(null)
const editingProfileId = ref('')
const profileSaving = ref(false)
const profileForm = reactive({
  display_name: '',
  enabled: true,
  values: {} as Record<string, any>,
})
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
  { label: 'Anthropic', value: 'anthropic' },
  { label: 'Gemini', value: 'gemini' },
  { label: 'Ollama', value: 'ollama' },
]

const tableData = computed(() => configs.value)
const supportsProviderStyle = computed(() => ['chat_model', 'embedding'].includes(form.config_type))
const selectedProviderStyle = computed(() => {
  return providerStyleOptions.find((item) => item.value === providerStyle.value) || providerStyleOptions[0]
})
const serviceUrlPlaceholder = computed(() => {
  if (!supportsProviderStyle.value) return t('runtimeConfigs.urlPlaceholder')
  if (providerStyle.value === 'anthropic') return '例如：https://api.anthropic.com'
  if (providerStyle.value === 'gemini') return '例如：https://generativelanguage.googleapis.com'
  if (providerStyle.value === 'ollama') return '例如：http://localhost:11434/v1'
  return '例如：https://api.openai.com/v1'
})
const modelNamePlaceholder = computed(() => {
  if (form.config_type === 'embedding') return '例如：text-embedding-3-small、bge-m3'
  if (providerStyle.value === 'anthropic') return '例如：claude-3-5-sonnet-latest'
  if (providerStyle.value === 'gemini') return '例如：gemini-1.5-pro、gemini-2.0-flash'
  if (providerStyle.value === 'ollama') return '例如：llama3.1、qwen2.5:7b'
  return '例如：gpt-4o-mini、deepseek-chat、qwen-plus'
})

const normalizeProviderStyle = (value: unknown): ProviderStyle => {
  // ``llama`` was the old UI label for Ollama. Normalize existing records
  // while keeping the persisted provider set limited to the four supported
  // chat providers.
  if (value === 'llama') return 'ollama'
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

const loadConfigurationProfiles = async () => {
  try {
    const response = await getUserConfigurationProfiles()
    configurationProfiles.value = response.data
  } catch {
    configurationProfiles.value = []
  }
}

const refreshToolConfigurations = async () => {
  await Promise.all([loadConfigurationTemplates(), loadConfigurationProfiles()])
}

const profilesForTemplate = (template: UserConfigurationTemplate) => {
  return configurationProfiles.value.filter((profile) => profile.namespace === template.namespace)
}

const fieldDefaultValue = (field: UserConfigurationTemplate['fields'][number]) => {
  return field.default_value?.value ?? ''
}

const fieldOptions = (field: UserConfigurationTemplate['fields'][number]) => {
  const options = field.validation?.options
  if (!Array.isArray(options)) return []
  return options.map((option: any) => typeof option === 'object'
    ? { value: option.value, label: option.label ?? option.value }
    : { value: option, label: option })
}

const resetProfileForm = () => {
  editingProfileId.value = ''
  profileForm.display_name = ''
  profileForm.enabled = true
  profileForm.values = {}
}

const openToolsTemplate = (template: UserConfigurationTemplate) => {
  selectedTemplate.value = template
  profileEditing.value = false
  resetProfileForm()
  toolsModalVisible.value = true
}

const startCreateProfile = () => {
  resetProfileForm()
  profileEditing.value = true
  for (const field of selectedTemplate.value?.fields || []) {
    profileForm.values[field.key] = fieldDefaultValue(field)
  }
}

const startEditProfile = (profile: UserConfigurationProfile) => {
  resetProfileForm()
  editingProfileId.value = profile.id
  profileForm.display_name = profile.display_name
  profileForm.enabled = profile.enabled
  profileForm.values = {}
  for (const field of selectedTemplate.value?.fields || []) {
    const raw = profile.values?.[field.key]
    profileForm.values[field.key] = raw && typeof raw === 'object' && 'value' in raw
      ? (raw as { value: unknown }).value
      : (raw ?? fieldDefaultValue(field))
    if (raw && typeof raw === 'object' && (raw as { masked?: boolean }).masked) profileForm.values[field.key] = ''
  }
  profileEditing.value = true
}

const submitProfile = async () => {
  if (!selectedTemplate.value || !profileForm.display_name.trim()) {
    Message.error('请输入配置名称')
    return
  }
  const values: Record<string, unknown> = {}
  for (const field of selectedTemplate.value.fields) {
    const value = profileForm.values[field.key]
    if (field.required && !editingProfileId.value && (value === undefined || value === '')) {
      Message.error(`请填写${field.display_name}`)
      return
    }
    // A masked secret left blank on edit means “keep the existing value”.
    if (editingProfileId.value && field.sensitive && value === '') continue
    values[field.key] = value
  }
  const request: UserConfigurationProfileRequest = {
    display_name: profileForm.display_name.trim(),
    enabled: profileForm.enabled,
    values,
  }
  try {
    profileSaving.value = true
    if (editingProfileId.value) await updateUserConfigurationProfile(editingProfileId.value, request)
    else await createUserConfigurationProfile({ ...request, namespace: selectedTemplate.value.namespace })
    Message.success('工具配置已保存')
    await loadConfigurationProfiles()
    profileEditing.value = false
    resetProfileForm()
  } finally {
    profileSaving.value = false
  }
}

const removeProfile = async (profile: UserConfigurationProfile) => {
  try {
    await deleteUserConfigurationProfile(profile.id)
    Message.success('配置已删除')
    await loadConfigurationProfiles()
  } catch {
    // request helper already displays the server error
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
  const editableExtra = { ...form.extra }
  delete editableExtra.provider_style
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
  await Promise.all([loadConfigs(), loadConfigurationTemplates(), loadConfigurationProfiles()])
})
</script>

<template>
  <div class="workbench-list-page runtime-config-page">
    <WorkbenchListHeader
      :title="t('runtimeConfigs.title')"
      :description="t('runtimeConfigs.subtitle')"
      :eyebrow="t('nav.runtimeConfigs')"
      icon="icon-settings"
    />

    <a-tabs v-model:active-key="activeTab" class="runtime-config-tabs min-h-0 flex-1" animation>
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
          <a-button size="small" @click="refreshToolConfigurations">
            <template #icon><icon-refresh /></template>
            {{ t('runtimeConfigs.refresh') }}
          </a-button>
        </div>

        <a-spin :loading="configurationLoading" class="block">
          <div v-if="configurationTemplates.length" class="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            <article
              v-for="template in configurationTemplates"
              :key="template.id"
              class="group rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition hover:-translate-y-0.5 hover:border-blue-300 hover:shadow-md"
            >
              <div class="flex items-start justify-between gap-3">
                <div>
                  <h2 class="text-base font-semibold text-slate-900">{{ template.display_name }}</h2>
                  <p class="mt-1 text-xs leading-5 text-slate-500">{{ template.description }}</p>
                </div>
                <a-tag color="arcoblue">{{ profilesForTemplate(template).length }} 个配置</a-tag>
              </div>
              <div class="mt-5 flex items-center justify-between border-t border-slate-100 pt-4">
                <div class="text-xs text-slate-500">
                  {{ template.fields.length }} 个配置项 · 支持多套命名配置
                </div>
                <a-button type="primary" size="small" @click="openToolsTemplate(template)">
                  {{ t('runtimeConfigs.manage') }}
                </a-button>
              </div>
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

    <a-modal
      v-model:visible="toolsModalVisible"
      :title="selectedTemplate?.display_name || t('runtimeConfigs.toolsTitle')"
      :width="760"
      :footer="false"
      @cancel="profileEditing = false"
    >
      <div class="max-h-[calc(100vh-220px)] overflow-y-auto pr-2">
      <div v-if="selectedTemplate && !profileEditing" class="space-y-4">
        <div class="flex items-center justify-between rounded-lg bg-slate-50 px-4 py-3">
          <div>
            <div class="text-sm font-medium text-slate-800">命名配置</div>
            <div class="mt-1 text-xs text-slate-500">同一个工具可以保存多套配置，使用工具时选择其中一套。</div>
          </div>
          <a-button type="primary" size="small" @click="startCreateProfile">
            <template #icon><icon-plus /></template>
            新建配置
          </a-button>
        </div>
        <div v-if="profilesForTemplate(selectedTemplate).length" class="space-y-3">
          <div
            v-for="profile in profilesForTemplate(selectedTemplate)"
            :key="profile.id"
            class="flex items-center justify-between rounded-xl border border-slate-200 px-4 py-3"
          >
            <div>
              <div class="flex items-center gap-2 text-sm font-semibold text-slate-800">
                {{ profile.display_name }}
                <a-tag size="small" :color="profile.enabled ? 'green' : 'gray'">{{ profile.enabled ? '使用中' : '已停用' }}</a-tag>
              </div>
              <div class="mt-1 text-xs text-slate-500">{{ selectedTemplate.fields.length }} 个配置项已绑定</div>
            </div>
            <a-space>
              <a-button size="small" @click="startEditProfile(profile)">编辑</a-button>
              <a-button size="small" status="danger" @click="removeProfile(profile)">删除</a-button>
            </a-space>
          </div>
        </div>
        <a-empty v-else description="还没有配置，先创建一套吧" class="py-10" />
      </div>

      <a-form v-else-if="selectedTemplate" :model="profileForm" layout="vertical">
        <div class="mb-4 flex items-center justify-between">
          <a-button type="text" size="small" @click="profileEditing = false">
            <template #icon><icon-left /></template>
            返回配置列表
          </a-button>
          <a-switch v-model="profileForm.enabled"><template #checked>启用</template><template #unchecked>停用</template></a-switch>
        </div>
        <a-form-item field="display_name" label="配置名称" :rules="[{ required: true, message: '请输入配置名称' }]">
          <a-input v-model="profileForm.display_name" placeholder="例如：我的飞书主账号" />
        </a-form-item>
        <div class="grid gap-3 md:grid-cols-2">
          <a-form-item v-for="field in selectedTemplate.fields" :key="field.key" :field="field.key" :label="field.display_name" :extra="field.description">
            <a-select v-if="field.input_type === 'select'" v-model="profileForm.values[field.key]" :placeholder="field.placeholder || '请选择'">
              <a-option v-for="option in fieldOptions(field)" :key="option.value" :value="option.value">
                {{ option.label }}
              </a-option>
            </a-select>
            <a-input-number v-else-if="field.value_type === 'number'" v-model="profileForm.values[field.key]" />
            <a-textarea v-else-if="field.input_type === 'textarea' || field.input_type === 'paragraph'" v-model="profileForm.values[field.key]" :placeholder="field.placeholder" :auto-size="{ minRows: 3, maxRows: 6 }" />
            <a-input-password v-else-if="field.sensitive || field.input_type === 'password'" v-model="profileForm.values[field.key]" :placeholder="field.placeholder || '请输入后保存'" />
            <a-input v-else v-model="profileForm.values[field.key]" :placeholder="field.placeholder" />
          </a-form-item>
        </div>
        <div class="mt-3 flex justify-end gap-2 border-t border-slate-100 pt-4">
          <a-button @click="profileEditing = false">取消</a-button>
          <a-button type="primary" :loading="profileSaving" @click="submitProfile">保存配置</a-button>
        </div>
      </a-form>
      </div>
    </a-modal>
  </div>
</template>

<style scoped>
.runtime-config-tabs :deep(.arco-tabs-nav-tab) {
  font-weight: 600;
}
</style>
