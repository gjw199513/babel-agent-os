<script setup lang="ts">
import { useRoute } from 'vue-router'
import { useGetDraftChatServiceConfig } from '@/hooks/use-chat-service'
import PresetPromptTextarea from './components/PresetPromptTextarea.vue'
import PreviewDebugHeader from './components/PreviewDebugHeader.vue'
import AgentChatServiceAbility from './components/AgentChatServiceAbility.vue'
import PreviewDebugChat from './components/PreviewDebugChat.vue'
import ModelConfig from './components/ModelConfig.vue'
import { onMounted } from 'vue'

// 1.页面基础数据定义
const route = useRoute()
const props = defineProps({
  app: {
    type: Object,
    default: () => {
      return {}
    },
    required: true,
  },
})
const { draftChatServiceConfigForm, loadDraftChatServiceConfig } = useGetDraftChatServiceConfig()

// 2.页面DOM加载完毕时执行函数
onMounted(async () => {
  await loadDraftChatServiceConfig(String(route.params?.chat_service_id))
})
</script>

<template>
  <div class="flex-1 w-full min-h-0 bg-white">
    <div class="flex-1 grid grid-cols-[26fr_14fr] h-full w-full">
      <!-- 左侧对话式服务编排 -->
      <div class="bg-gray-50 flex flex-col h-full">
        <!-- 顶部标题 -->
        <div class="flex items-center h-16 border-b p-4 gap-4">
          <div class="text-lg text-gray-700">对话式服务编排</div>
          <!-- LLM模型配置 -->
          <model-config
            :dialog_round="draftChatServiceConfigForm.dialog_round"
            v-model:model_config="draftChatServiceConfigForm.model_config"
            :chat_service_id="String(route.params?.chat_service_id)"
          />
        </div>
        <!-- 底部编排区域 -->
        <div class="grid grid-cols-[13fr_13fr] overflow-hidden h-[calc(100vh-141px)]">
          <!-- 左侧人设与回复逻辑 -->
          <div class="border-r py-4">
            <preset-prompt-textarea
              v-model:preset_prompt="draftChatServiceConfigForm.preset_prompt"
              v-model:prompt_reference="draftChatServiceConfigForm.prompt_reference"
              :chat_service_id="String(route.params?.chat_service_id)"
            />
          </div>
          <!-- 右侧对话式服务能力 -->
          <agent-chat-service-ability
            v-model:draft_chat_service_config="draftChatServiceConfigForm"
            :chat_service_id="String(route.params?.chat_service_id)"
          />
        </div>
      </div>
      <!-- 右侧调试与会话 -->
      <div class="min-w-[404px]">
        <!-- 头部信息 -->
        <preview-debug-header
          :chat_service_id="String(route.params?.chat_service_id)"
          :long_term_memory="draftChatServiceConfigForm.long_term_memory"
        />
        <!-- 对话窗口 -->
        <preview-debug-chat
          :suggested_after_answer="draftChatServiceConfigForm.suggested_after_answer"
          :opening_questions="draftChatServiceConfigForm.opening_questions"
          :opening_statement="draftChatServiceConfigForm.opening_statement"
          :text_to_speech="draftChatServiceConfigForm.text_to_speech"
          :app="props.app"
          :chat_service_id="props.app?.id"
        />
      </div>
    </div>
  </div>
</template>

<style scoped></style>
