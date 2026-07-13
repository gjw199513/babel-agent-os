<script setup lang="ts">
import { computed } from 'vue';
import type { PropType } from 'vue';
import PreviewAttachment from '@/components/preview/PreviewAttachment.vue'

// 定义文档类型接口
interface Document {
  name: string;
  type: string;
  url?: string;
}

// 1.定义自定义组件所需数据
const props = defineProps({
  id: { type: String, default: '' },
  account: {
    type: Object,
    default: () => {
      return {}
    },
    required: true,
  },
  query: { type: String, default: '' },
  displayQuery: { type: String, default: '' },
  image_urls: { type: Array, default: () => [] },
  documents: { type: Array as PropType<Document[]>, default: () => [] },
  // 保留file_urls用于内部处理，但不在UI中直接显示
  file_urls: { type: Array, default: () => [] },
  agent_thoughts: { type: Array, default: () => [] },
  latency: { type: Number, default: 0 },
  created_at: { type: Number, default: 0 },
})
// 过滤掉包含解析内容标记的文本
const filterDisplayContent = (text: string) => {
  if (!text) return '';

  // 如果文本包含解析标记，只显示解析标记之前的内容
  if (text.includes('[文档:') || text.includes('[图片(')) {
    // 查找第一个出现的解析标记的位置
    const docIndex = text.indexOf('[文档:');
    const imgIndex = text.indexOf('[图片(');

    // 找到最先出现的标记
    let cutIndex = -1;
    if (docIndex !== -1 && imgIndex !== -1) {
      cutIndex = Math.min(docIndex, imgIndex);
    } else if (docIndex !== -1) {
      cutIndex = docIndex;
    } else if (imgIndex !== -1) {
      cutIndex = imgIndex;
    }

    if (cutIndex !== -1) {
      return text.substring(0, cutIndex).trim();
    }
  }

  return text;
};

// 计算用于显示的查询文本
const displayText = computed(() => {
  // 如果有displayQuery，优先使用它
  if (props.displayQuery) {
    return props.displayQuery;
  }

  // 过滤系统提示内容
  const query = props.query || '';
  const systemPromptPattern = /^注意：本次对话中有同名文件.*原始文件名。\n\n/;
  return query.replace(systemPromptPattern, '');
});

const documentsWithUrl = computed(() => {
  return props.documents.map((doc, idx) => ({
    ...doc,
    url: doc.url || String(props.file_urls[idx] || ''),
  }))
})

</script>

<template>
  <div class="message-card human p-4 bg-blue-50 rounded-lg text-blue-600" :id="id">
    <div class="message-content">
      <div class="whitespace-pre-wrap">
        <!-- 使用displayText显示消息内容 -->
        {{ displayText }}

        <!-- 附件区域 - 图片和文档 -->
        <div v-if="props.image_urls.length > 0 || props.documents.length > 0"
          class="flex flex-wrap gap-2 items-start mt-3">
          <!-- 图片预览 -->
          <template v-for="(image_url, idx) in props.image_urls" :key="`img-${idx}`">
            <div class="relative group">
              <a-image :src="String(image_url)" :width="180" height="120" fit="cover"
                class="rounded-lg overflow-hidden border border-gray-200" />
              <div
                class="pointer-events-none absolute bottom-0 left-0 w-full py-1 px-2 bg-black/40 text-white text-xs rounded-b-lg opacity-70">
                图片附件
              </div>
            </div>
          </template>

          <!-- 文档附件 -->
          <template v-for="(doc, idx) in documentsWithUrl" :key="`doc-${idx}`">
            <preview-attachment :file="doc" />
          </template>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped></style>
