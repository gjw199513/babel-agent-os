<script setup lang="ts">
import LongTermMemoryAbilityItem from './abilities/LongTermMemoryAbilityItem.vue'
import OpeningAbilityItem from './abilities/OpeningAbilityItem.vue'
import SuggestedAfterAnswerAbilityItem from './abilities/SuggestedAfterAnswerAbilityItem.vue'
import ReviewConfigAbilityItem from './abilities/ReviewConfigAbilityItem.vue'
import DatasetsAbilityItem from './abilities/DatasetsAbilityItem.vue'
import ToolsAbilityItem from './abilities/ToolsAbilityItem.vue'
import WorkflowsAbilityItem from './abilities/WorkflowsAbilityItem.vue'
import SkillsAbilityItem from './abilities/SkillsAbilityItem.vue'

// 1.定义自定义组件所需数据
const props = defineProps({
  chat_service_id: { type: String, default: '', required: true },
  draft_chat_service_config: { type: Object, required: true },
})
const emits = defineEmits(['update:draft_chat_service_config'])
const defaultActivateKeys = [
  'tools',
  'workflows',
  'datasets',
  'long_term_memory',
  'opening',
  'suggested_after_answer',
  'review_config',
  'skills',
]
</script>

<template>
  <div class="flex flex-col h-[calc(100vh-141px)]">
    <!-- 对话式服务能力标题 -->
    <div class="p-4 text-gray-700 font-bold">对话式服务能力</div>
    <!-- 对话式服务能力列表 -->
    <div class="flex-1 overflow-scroll scrollbar-w-none">
      <a-collapse :bordered="false" :default-active-key="defaultActivateKeys">
        <template #expand-icon="{ active }">
          <icon-down v-if="active" />
          <icon-right v-else />
        </template>
        <!-- 扩展工具组件 -->
        <tools-ability-item
          :tools="props.draft_chat_service_config.tools"
          @update:tools="
            (tools) =>
              emits('update:draft_chat_service_config', {
                ...props.draft_chat_service_config,
                tools: tools,
              })
          "
          :chat_service_id="props.chat_service_id"
        />
        <!-- 工作流组件 -->
        <workflows-ability-item
          :workflows="props.draft_chat_service_config.workflows"
          @update:workflows="
            (workflows) =>
              emits('update:draft_chat_service_config', {
                ...props.draft_chat_service_config,
                workflows,
              })
          "
          :chat_service_id="props.chat_service_id"
        />
        <skills-ability-item
          :chat_service_id="props.chat_service_id"
          :skill_reference_mode="props.draft_chat_service_config.skill_reference_mode || 'auto'"
          :skill_references="props.draft_chat_service_config.skill_references || []"
          @update:skill_reference_mode="(skill_reference_mode) => emits('update:draft_chat_service_config', { ...props.draft_chat_service_config, skill_reference_mode })"
          @update:skill_references="(skill_references) => emits('update:draft_chat_service_config', { ...props.draft_chat_service_config, skill_references })"
        />
        <!-- 知识库组件 -->
        <datasets-ability-item
          :retrieval_config="props.draft_chat_service_config.retrieval_config"
          @update:retrieval_config="
            (retrieval_config) =>
              emits('update:draft_chat_service_config', {
                ...props.draft_chat_service_config,
                retrieval_config,
              })
          "
          :datasets="props.draft_chat_service_config.datasets"
          @update:datasets="
            (datasets) =>
              emits('update:draft_chat_service_config', {
                ...draft_chat_service_config,
                datasets,
              })
          "
          :chat_service_id="props.chat_service_id"
        />
        <!-- 长期记忆召回 -->
        <long-term-memory-ability-item
          :long_term_memory="props.draft_chat_service_config.long_term_memory"
          @update:long_term_memory="
            (long_term_memory) =>
              emits('update:draft_chat_service_config', {
                ...props.draft_chat_service_config,
                long_term_memory,
              })
          "
          :chat_service_id="props.chat_service_id"
        />
        <!-- 对话开场白 -->
        <opening-ability-item
          :opening_questions="props.draft_chat_service_config.opening_questions"
          @update:opening_questions="
            (opening_questions) =>
              emits('update:draft_chat_service_config', {
                ...props.draft_chat_service_config,
                opening_questions,
              })
          "
          :opening_statement="props.draft_chat_service_config.opening_statement"
          @update:opening_statement="
            (opening_statement) =>
              emits('update:draft_chat_service_config', {
                ...props.draft_chat_service_config,
                opening_statement,
              })
          "
          :chat_service_id="props.chat_service_id"
        />
        <!-- 回答后生成建议问题 -->
        <suggested-after-answer-ability-item
          :suggested_after_answer="props.draft_chat_service_config.suggested_after_answer"
          @update:suggested_after_answer="
            (suggested_after_answer) =>
              emits('update:draft_chat_service_config', {
                ...props.draft_chat_service_config,
                suggested_after_answer,
              })
          "
          :chat_service_id="props.chat_service_id"
        />
        <!-- 内容审核 -->
        <review-config-ability-item
          :review_config="props.draft_chat_service_config.review_config"
          :chat_service_id="props.chat_service_id"
        />
      </a-collapse>
    </div>
  </div>
</template>

<style>
.app-ability-item {
  .arco-collapse-item-header {
    background-color: transparent;
    border: none;
  }

  .arco-collapse-item-content {
    padding-left: 16px;
  }
}
</style>
