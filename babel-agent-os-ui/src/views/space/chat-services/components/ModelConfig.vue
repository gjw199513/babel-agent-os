<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useUpdateDraftChatServiceConfig } from '@/hooks/use-chat-service'
import { useGetUserRuntimeConfigs } from '@/hooks/use-runtime-config'

const props = defineProps({
  chat_service_id: { type: String, default: '', required: true },
  model_config: {
    type: Object,
    default: () => {
      return {}
    },
    required: true,
  },
  dialog_round: { type: Number, default: 3, required: true },
})
const emits = defineEmits(['update:model_config'])

const { loading, configs, loadConfigs } = useGetUserRuntimeConfigs()
const { handleUpdateDraftChatServiceConfig } = useUpdateDraftChatServiceConfig()
const form = ref<Record<string, any>>({
  runtime_config_id: '',
  dialog_round: 3,
  parameters: {
    temperature: 0.7,
    max_tokens: 1024,
  },
})
const legacyModel = ref('')
const lastSavedConfig = ref('')

const chatConfigs = computed(() => configs.value.filter((config) => config.config_type === 'chat_model'))
const selectedConfig = computed(() => {
  return chatConfigs.value.find((config) => config.id === form.value.runtime_config_id)
})
const triggerLabel = computed(() => {
  if (selectedConfig.value) {
    return `${selectedConfig.value.display_name} · ${selectedConfig.value.model_name || '未填写模型 ID'}`
  }
  return legacyModel.value ? `旧模型配置 · ${legacyModel.value}` : '选择模型配置'
})

const buildRuntimeModelConfig = () => {
  if (!form.value.runtime_config_id) return null
  return {
    runtime_config_id: form.value.runtime_config_id,
    parameters: {
      temperature: form.value.parameters?.temperature ?? 0.7,
      max_tokens: form.value.parameters?.max_tokens ?? 1024,
    },
  }
}

const changeRuntimeConfig = () => {
  form.value.parameters = {
    temperature: form.value.parameters?.temperature ?? 0.7,
    max_tokens: form.value.parameters?.max_tokens ?? 1024,
  }
}

const hideModelTrigger = async () => {
  const modelConfig = buildRuntimeModelConfig()
  if (!modelConfig) return

  const snapshot = JSON.stringify({
    model_config: modelConfig,
    dialog_round: form.value.dialog_round,
  })
  if (snapshot === lastSavedConfig.value) return

  await handleUpdateDraftChatServiceConfig(props.chat_service_id, {
    model_config: modelConfig,
    dialog_round: form.value.dialog_round,
  })
  lastSavedConfig.value = snapshot
  emits('update:model_config', modelConfig)
}

watch(
  () => props.model_config,
  (newValue) => {
    const runtimeConfigId = newValue?.runtime_config_id || newValue?.config_id || ''
    form.value.runtime_config_id = runtimeConfigId
    form.value.parameters = {
      temperature: newValue?.parameters?.temperature ?? 0.7,
      max_tokens: newValue?.parameters?.max_tokens ?? 1024,
    }
    legacyModel.value = runtimeConfigId ? '' : newValue?.model || ''
    if (runtimeConfigId) {
      lastSavedConfig.value = JSON.stringify({
        model_config: buildRuntimeModelConfig(),
        dialog_round: form.value.dialog_round,
      })
    }
  },
  { immediate: true },
)

watch(
  () => props.dialog_round,
  (newValue) => {
    form.value.dialog_round = newValue
  },
  { immediate: true },
)

watch(
  chatConfigs,
  (newConfigs) => {
    if (!form.value.runtime_config_id && !legacyModel.value && newConfigs.length > 0) {
      form.value.runtime_config_id = newConfigs[0].id
    }
  },
  { immediate: true },
)

onMounted(() => {
  loadConfigs('chat_model')
})
</script>

<template>
  <a-trigger trigger="click" position="bl" :popup-translate="[0, 12]" @hide="hideModelTrigger">
    <div class="model-trigger">
      <div class="model-trigger__dot"></div>
      <div class="model-trigger__text">{{ triggerLabel }}</div>
      <icon-down />
    </div>
    <template #content>
      <div class="model-panel">
        <div class="model-panel__header">
          <div>
            <div class="model-panel__title">模型设置</div>
            <div class="model-panel__desc">从运行配置中选择对话式服务使用的 Chat 模型</div>
          </div>
          <a-tag color="arcoblue" size="small">{{ chatConfigs.length }} 个可用</a-tag>
        </div>

        <a-alert v-if="chatConfigs.length === 0" type="warning" class="mb-4">
          请先到运行配置中添加一个 Chat 模型。
        </a-alert>

        <div class="model-field">
          <div class="model-field__label">模型配置</div>
          <a-select
            v-model:model-value="form.runtime_config_id"
            :loading="loading"
            size="small"
            placeholder="请选择 Chat 模型配置"
            @change="changeRuntimeConfig"
          >
            <a-option v-for="config in chatConfigs" :key="config.id" :value="config.id">
              <div class="model-option">
                <div class="model-option__name">{{ config.display_name }}</div>
                <div class="model-option__meta">
                  {{ config.model_name || '未填写模型 ID' }}
                  <span v-if="config.extra?.provider_style"> · {{ config.extra.provider_style }}</span>
                </div>
              </div>
            </a-option>
          </a-select>
        </div>

        <div class="model-field">
          <div class="model-field__label">温度</div>
          <a-slider
            v-model:model-value="form.parameters.temperature"
            :min="0"
            :max="2"
            :step="0.1"
            show-input
          />
        </div>

        <div class="model-field">
          <div class="model-field__label">最大输出</div>
          <a-input-number
            v-model:model-value="form.parameters.max_tokens"
            :min="1"
            :max="128000"
            size="small"
            class="w-full"
          />
        </div>

        <div class="model-field">
          <div class="model-field__label">上下文轮数</div>
          <a-slider
            v-model:model-value="form.dialog_round"
            :default-value="3"
            :min="0"
            :max="100"
            :step="1"
            show-input
          />
        </div>
      </div>
    </template>
  </a-trigger>
</template>

<style scoped>
.model-trigger {
  display: inline-flex;
  max-width: 280px;
  align-items: center;
  gap: 6px;
  cursor: pointer;
  border: 1px solid #d7dce8;
  border-radius: 8px;
  background: #ffffff;
  padding: 6px 9px;
  color: #374151;
  font-size: 12px;
}

.model-trigger:hover {
  border-color: #8da2fb;
  background: #f7f8ff;
}

.model-trigger__dot {
  width: 7px;
  height: 7px;
  flex-shrink: 0;
  border-radius: 99px;
  background: #2563eb;
}

.model-trigger__text {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.model-panel {
  width: 440px;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  background: #ffffff;
  box-shadow: 0 18px 48px rgb(15 23 42 / 14%);
  padding: 18px;
}

.model-panel__header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 16px;
}

.model-panel__title {
  color: #111827;
  font-size: 15px;
  font-weight: 650;
}

.model-panel__desc {
  margin-top: 3px;
  color: #6b7280;
  font-size: 12px;
}

.model-field {
  margin-top: 14px;
}

.model-field__label {
  margin-bottom: 7px;
  color: #4b5563;
  font-size: 12px;
  font-weight: 600;
}

.model-option {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 2px;
  padding: 4px 0;
}

.model-option__name {
  color: #111827;
  font-size: 12px;
  font-weight: 600;
}

.model-option__meta {
  overflow: hidden;
  color: #6b7280;
  font-size: 11px;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>
