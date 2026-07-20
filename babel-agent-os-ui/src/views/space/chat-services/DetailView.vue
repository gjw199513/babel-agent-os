<script setup lang="ts">
import { useRoute } from 'vue-router'
import { useGetDraftChatServiceConfig } from '@/hooks/use-chat-service'
import AgentFilesEditor from './components/AgentFilesEditor.vue'
import PreviewDebugHeader from './components/PreviewDebugHeader.vue'
import AgentChatServiceAbility from './components/AgentChatServiceAbility.vue'
import PreviewDebugChat from './components/PreviewDebugChat.vue'
import ModelConfig from './components/ModelConfig.vue'
import { onMounted } from 'vue'
import CliPolicyPanel from './components/CliPolicyPanel.vue'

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
  <div class="flex h-full min-h-0 w-full flex-1 flex-col bg-white">
    <div
      class="grid h-full min-h-0 w-full flex-1 grid-cols-[minmax(0,26fr)_minmax(404px,14fr)] overflow-hidden"
    >
      <!-- 左侧对话式服务编排 -->
      <div class="flex h-full min-h-0 min-w-0 flex-col bg-gray-50">
        <!-- 顶部标题 -->
        <div class="flex items-center h-16 border-b p-4 gap-4">
          <div class="text-lg text-gray-700">对话式服务编排</div>
          <!-- LLM模型配置 -->
          <model-config
            :dialog_round="draftChatServiceConfigForm.dialog_round"
            v-model:model_config="draftChatServiceConfigForm.model_config"
            :chat_service_id="String(route.params?.chat_service_id)"
          />
          <CliPolicyPanel :chat-service-id="String(route.params?.chat_service_id)" />
        </div>
        <!-- 底部编排区域 -->
        <div class="grid min-h-0 flex-1 grid-cols-[13fr_13fr] overflow-hidden">
          <!-- 左侧 Agent 文件 -->
          <div class="min-h-0 border-r py-4">
            <agent-files-editor
              :chat-service-id="String(route.params?.chat_service_id)"
              :tools="draftChatServiceConfigForm.tools"
              :workflows="draftChatServiceConfigForm.workflows"
              :skill-references="draftChatServiceConfigForm.skill_references || []"
              :long-term-memory-enabled="
                draftChatServiceConfigForm.long_term_memory?.enable !== false
              "
              @update:skill-references="
                (skill_references) =>
                  (draftChatServiceConfigForm.skill_references = skill_references)
              "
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
      <div class="min-h-0 min-w-0 overflow-hidden">
        <!-- 头部信息 -->
        <preview-debug-header />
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
