<template>
  <div class="template-selector">
    <div class="grid grid-cols-2 gap-4">
      <template v-for="template in templates" :key="template.id">
        <div class="template-card relative cursor-pointer overflow-hidden rounded-lg border transition-all duration-300"
          :class="{
            'border-primary-light ring-2 ring-primary': modelValue === template.id,
            'border-gray-200 hover:border-primary-light': modelValue !== template.id
          }" @click="selectTemplate(template.id)">
          <!-- 模板预览 -->
          <div class="preview-area relative overflow-hidden" :style="{ backgroundColor: template.bgColor }">
            <img v-if="template.preview" :src="template.preview" alt="模板预览" class="size-full object-cover" />
            <div v-else class="flex size-full flex-col items-center justify-center p-3">
              <!-- 模拟表单 -->
              <div class="mb-2 w-full rounded bg-white/70 p-1"></div>
              <div class="mb-2 h-6 w-full rounded bg-white/70"></div>
              <div class="mb-2 h-6 w-3/4 rounded bg-white/70"></div>
              <div class="mt-2 h-10 w-1/3 self-end rounded bg-gray-800/70"></div>
            </div>

            <!-- 推荐标签 -->
            <div v-if="template.recommended" class="absolute right-0 top-0 bg-primary px-2 py-1 text-xs text-white">
              推荐
            </div>
          </div>

          <!-- 模板信息 -->
          <div class="info-area bg-white p-3">
            <div class="flex items-center justify-between">
              <h4 class="m-0 text-sm font-medium">{{ template.name }}</h4>
              <a-tag :color="getCategoryColor(template.category)" class="text-xs">{{ template.category }}</a-tag>
            </div>
            <p class="mt-1 text-xs text-gray-500">{{ template.description }}</p>
          </div>
        </div>
      </template>
    </div>
  </div>
</template>

<script setup>
import { defineProps, defineEmits } from 'vue';

const props = defineProps({
  modelValue: {
    type: String,
    required: true
  },
  primaryColor: {
    type: String,
    default: '#165dff'
  }
});

const emit = defineEmits(['update:modelValue']);

// 预设模板列表
const templates = [
  {
    id: 'standard',
    name: '标准模板',
    description: '简洁通用的表单布局，适合大多数场景',
    category: 'basic',
    bgColor: '#f5f7fa',
    components: {
      background: 'aurora-background',
      buttonStyle: 'ripple-button',
      inputStyle: 'standard-input'
    },
    preview: null,
    recommended: true
  },
  {
    id: 'professional',
    name: '专业模板',
    description: '适合企业和专业场景，布局紧凑清晰',
    category: 'professional',
    bgColor: '#e3e8f0',
    components: {
      background: 'pattern-background',
      buttonStyle: 'gradient-button',
      inputStyle: 'standard-input'
    },
    preview: null
  },
  {
    id: 'creative',
    name: '创意模板',
    description: '活泼生动的设计，适合创意和设计场景',
    category: 'creative',
    bgColor: '#eefff2',
    components: {
      background: 'liquid-background',
      buttonStyle: 'rainbow-button',
      inputStyle: 'placeholders-and-vanish-input'
    },
    preview: null
  },
  {
    id: 'educational',
    name: '教育模板',
    description: '适合教育和学习场景，布局清晰易懂',
    category: 'educational',
    bgColor: '#f0f5ff',
    components: {
      background: 'interactive-grid-pattern',
      buttonStyle: 'ripple-button',
      inputStyle: 'standard-input'
    },
    preview: null
  }
];

// 根据分类获取颜色
function getCategoryColor(category) {
  const colorMap = {
    'basic': 'blue',
    'professional': 'cyan',
    'creative': 'green',
    'educational': 'purple',
    'technical': 'orange'
  };

  return colorMap[category] || 'gray';
}

// 选择模板
function selectTemplate(templateId) {
  emit('update:modelValue', templateId);
}
</script>

<style scoped>
.template-selector {
  padding: 16px 0;
}

.preview-area {
  height: 160px;
}

.template-card {
  max-width: 100%;
  transition: all 0.3s ease;
}

.template-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
}

:deep(.arco-tag) {
  margin-right: 0;
}
</style>