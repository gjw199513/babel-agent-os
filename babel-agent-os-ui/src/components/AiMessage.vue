<script setup lang="ts">
import { computed, type PropType } from 'vue'
import MarkdownIt from 'markdown-it'
import DotFlashing from '@/components/DotFlashing.vue'
import AgentThought from './AgentThought.vue'
import WorkbenchAssetVisual from '@/components/workbench/WorkbenchAssetVisual.vue'
// 对话区域本身是浅色界面；使用通用入口会随系统深色偏好切换 GitHub Markdown
// 变量，导致浅色气泡中的表格和代码块变为深色背景。
import 'github-markdown-css/github-markdown-light.css'

// 1.定义自定义组件所需数据
const props = defineProps({
  app: {
    type: Object,
    default: () => {
      return {}
    },
    required: true,
  },
  enable_text_to_speech: { type: Boolean, default: false, required: false },
  message_id: { type: String, default: '', required: false },
  answer: { type: String, default: '', required: true },
  loading: { type: Boolean, default: false, required: false },
  latency: { type: Number, default: 0, required: false },
  total_token_count: { type: Number, default: 0, required: false },
  agent_thoughts: {
    type: Array as PropType<Record<string, any>[]>,
    default: () => [],
    required: true,
  },
  suggested_questions: { type: Array as PropType<string[]>, default: () => [], required: false },
  message_class: { type: String, default: '!bg-gray-100', required: false },
})
const emits = defineEmits(['selectSuggestedQuestion'])
const md = MarkdownIt()
const compiledMarkdown = computed(() => {
  return md.render(props.answer)
})
</script>

<template>
  <div class="group flex w-full min-w-0 gap-2">
    <!-- 左侧图标 -->
    <WorkbenchAssetVisual
      :name="props.app?.name || '对话式服务'"
      :image="props.app?.icon"
      :size="30"
      :square="false"
    />
    <!-- 右侧名称与消息 -->
    <div class="flex w-full min-w-0 flex-1 flex-col items-start gap-2">
      <!-- 对话式服务名称 -->
      <div class="text-gray-700 font-bold">{{ props.app?.name }}</div>
      <!-- 推理步骤 -->
      <agent-thought :agent_thoughts="props.agent_thoughts" :loading="props.loading" />
      <!-- AI消息 -->
      <div
        v-if="props.loading && props.answer.trim() === ''"
        :class="`${props.message_class} ai-message__content border border-gray-200 text-gray-700 px-4 py-3 rounded-2xl break-all`"
      >
        <dot-flashing />
      </div>
      <div
        v-else
        :class="`${props.message_class} ai-message__content markdown-body border border-gray-200 text-gray-700 px-4 py-3 rounded-2xl break-all`"
        v-html="compiledMarkdown"
      ></div>
      <!-- 消息展示与操作 -->
      <div class="w-full flex items-center justify-between">
        <!-- 消息数据额外展示 -->
        <a-space class="text-xs">
          <template #split>
            <a-divider direction="vertical" class="m-0" />
          </template>
          <div class="flex items-center gap-1 text-gray-500">
            <icon-check />
            {{ props.latency.toFixed(2) }}s
          </div>
          <div class="text-gray-500">{{ props.total_token_count }} Tokens</div>
        </a-space>
      </div>
      <!-- 建议问题列表 -->
      <div v-if="props.suggested_questions.length > 0" class="flex flex-col gap-2">
        <div
          v-for="(suggested_question, idx) in props.suggested_questions"
          :key="idx"
          class="px-4 py-1.5 border rounded-lg text-gray-700 cursor-pointer bg-white hover:bg-gray-50"
          @click="() => emits('selectSuggestedQuestion', suggested_question)"
        >
          {{ suggested_question }}
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.ai-message__content {
  width: 100%;
  min-width: 0;
  max-width: 100%;
  color-scheme: light;
  color: #1f2937;
  background-color: #fff;
  overflow-x: auto;
  overscroll-behavior-x: contain;
  scrollbar-color: rgb(var(--gray-4)) transparent;
  scrollbar-gutter: stable;
  scrollbar-width: thin;
}

.ai-message__content :deep(table) {
  color: #1f2937;
  background-color: #fff;
}

.ai-message__content :deep(th) {
  color: #1f2937;
  background-color: #f6f8fa;
}

.ai-message__content :deep(td) {
  color: #1f2937;
  background-color: #fff;
}

.ai-message__content :deep(tr:nth-child(2n) td) {
  background-color: #f8fafc;
}

.ai-message__content :deep(code) {
  color: #334155;
  background-color: #eef2f7;
}

.ai-message__content :deep(pre) {
  color: #1f2937;
  background-color: #f6f8fa;
}

.ai-message__content::-webkit-scrollbar {
  height: 8px;
}

.ai-message__content::-webkit-scrollbar-thumb {
  background: rgb(var(--gray-4));
  border: 2px solid transparent;
  border-radius: 999px;
  background-clip: content-box;
}

.ai-message__content::-webkit-scrollbar-thumb:hover {
  background-color: rgb(var(--gray-5));
}
</style>
