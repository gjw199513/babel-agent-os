<script setup lang="ts">
import { type PropType } from 'vue'
import { useI18n } from 'vue-i18n'
import { useUpdateDraftChatServiceConfig } from '@/hooks/use-chat-service'

// 1.定义自定义组件所需数据
const props = defineProps({
  chat_service_id: { type: String, default: '', required: true },
  long_term_memory: {
    type: Object as PropType<{ enable: boolean }>,
    default: () => {
      return { enable: false }
    },
    required: true,
  },
})
const emits = defineEmits(['update:long_term_memory'])
const { handleUpdateDraftChatServiceConfig } = useUpdateDraftChatServiceConfig()
const { t } = useI18n()

const updateMemoryEnabled = async (value: unknown) => {
  const enabled = value === true || value === 1 || value === '1' || value === 'true'
  if (enabled === props.long_term_memory?.enable) return

  emits('update:long_term_memory', { enable: enabled })
  await handleUpdateDraftChatServiceConfig(props.chat_service_id, {
    long_term_memory: { enable: enabled },
  })
}
</script>

<template>
  <div class="">
    <a-collapse-item key="long_term_memory" class="app-ability-item">
      <template #header>
        <div class="text-gray-700 font-bold">{{ t('chatServiceFiles.memory') }}</div>
      </template>
      <template #extra>
        <a-dropdown @select="updateMemoryEnabled">
          <a-button size="mini" class="rounded-lg flex items-center gap-1 px-1" @click.stop>
            {{ props.long_term_memory.enable ? t('chatServiceFiles.enabled') : t('chatServiceFiles.disabled') }}
            <icon-down />
          </a-button>
          <template #content>
            <a-doption value="true" class="text-xs py-1.5 text-gray-700">
              {{ t('chatServiceFiles.enabled') }}
            </a-doption>
            <a-doption value="false" class="text-xs py-1.5 text-red-700">
              {{ t('chatServiceFiles.disabled') }}
            </a-doption>
          </template>
        </a-dropdown>
      </template>
      <div class="text-xs text-gray-500 leading-[22px]">
        {{ t('chatServiceFiles.memoryToggleHint') }}
      </div>
    </a-collapse-item>
  </div>
</template>

<style scoped></style>
