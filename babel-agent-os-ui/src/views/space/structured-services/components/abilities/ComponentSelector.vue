<template>
  <div class="component-selector">
    <a-tabs default-active-key="backgrounds">
      <a-tab-pane key="backgrounds" title="背景组件">
        <div class="component-grid">
          <div v-for="component in components.backgrounds" :key="component.id" class="component-item"
            :class="{ 'selected': modelValue === component.id }" @click="selectComponent(component.id)">
            <div class="component-preview">
              <div class="preview-placeholder" :style="{ background: getCategoryColor(component.category) }">
                {{ component.id.split('-')[0] }}
              </div>
            </div>
            <div class="component-info">
              <div class="component-name">{{ component.name }}</div>
              <a-tag size="small" class="component-category">{{ component.category }}</a-tag>
            </div>
          </div>
        </div>
      </a-tab-pane>

      <a-tab-pane key="buttons" title="按钮样式">
        <div class="component-grid">
          <div v-for="component in components.buttons" :key="component.id" class="component-item"
            :class="{ 'selected': modelValue === component.id }" @click="selectComponent(component.id)">
            <div class="component-preview">
              <div class="preview-placeholder" :style="{ background: getCategoryColor(component.category) }">
                {{ component.id.split('-')[0] }}
              </div>
            </div>
            <div class="component-info">
              <div class="component-name">{{ component.name }}</div>
              <a-tag size="small" class="component-category">{{ component.category }}</a-tag>
            </div>
          </div>
        </div>
      </a-tab-pane>

      <a-tab-pane key="inputs" title="输入控件">
        <div class="component-grid">
          <div v-for="component in components.inputs" :key="component.id" class="component-item"
            :class="{ 'selected': modelValue === component.id }" @click="selectComponent(component.id)">
            <div class="component-preview">
              <div class="preview-placeholder" :style="{ background: getCategoryColor(component.category) }">
                {{ component.id.split('-')[0] }}
              </div>
            </div>
            <div class="component-info">
              <div class="component-name">{{ component.name }}</div>
              <a-tag size="small" class="component-category">{{ component.category }}</a-tag>
            </div>
          </div>
        </div>
      </a-tab-pane>

      <a-tab-pane key="cards" title="卡片效果">
        <div class="component-grid">
          <div v-for="component in components.cards" :key="component.id" class="component-item"
            :class="{ 'selected': modelValue === component.id }" @click="selectComponent(component.id)">
            <div class="component-preview">
              <div class="preview-placeholder" :style="{ background: getCategoryColor(component.category) }">
                {{ component.id.split('-')[0] }}
              </div>
            </div>
            <div class="component-info">
              <div class="component-name">{{ component.name }}</div>
              <a-tag size="small" class="component-category">{{ component.category }}</a-tag>
            </div>
          </div>
        </div>
      </a-tab-pane>

      <a-tab-pane key="effects" title="特效">
        <div class="component-grid">
          <div v-for="component in components.effects" :key="component.id" class="component-item"
            :class="{ 'selected': modelValue === component.id }" @click="selectComponent(component.id)">
            <div class="component-preview">
              <div class="preview-placeholder" :style="{ background: getCategoryColor(component.category) }">
                {{ component.id.split('-')[0] }}
              </div>
            </div>
            <div class="component-info">
              <div class="component-name">{{ component.name }}</div>
              <a-tag size="small" class="component-category">{{ component.category }}</a-tag>
            </div>
          </div>
        </div>
      </a-tab-pane>

      <a-tab-pane key="textEffects" title="文本效果">
        <div class="component-grid">
          <div v-for="component in components.textEffects" :key="component.id" class="component-item"
            :class="{ 'selected': modelValue === component.id }" @click="selectComponent(component.id)">
            <div class="component-preview">
              <div class="preview-placeholder" :style="{ background: getCategoryColor(component.category) }">
                {{ component.id.split('-')[0] }}
              </div>
            </div>
            <div class="component-info">
              <div class="component-name">{{ component.name }}</div>
              <a-tag size="small" class="component-category">{{ component.category }}</a-tag>
            </div>
          </div>
        </div>
      </a-tab-pane>
    </a-tabs>
  </div>
</template>

<script setup lang="ts">
import { defineProps, defineEmits } from 'vue';

interface ComponentItem {
  id: string;
  name: string;
  category: string;
}

interface ComponentsMap {
  backgrounds: ComponentItem[];
  buttons: ComponentItem[];
  inputs: ComponentItem[];
  cards: ComponentItem[];
  effects: ComponentItem[];
  textEffects: ComponentItem[];
}

const props = defineProps<{
  components: ComponentsMap;
  modelValue: string;
  activeTab?: string;
}>();

const emit = defineEmits<{
  (e: 'update:modelValue', value: string): void;
}>();

// 选择组件
function selectComponent(id: string) {
  emit('update:modelValue', id);
}

// 根据分类获取颜色
function getCategoryColor(category: string): string {
  const colorMap: Record<string, string> = {
    'elegant': 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
    'creative': 'linear-gradient(135deg, #43e97b 0%, #38f9d7 100%)',
    'professional': 'linear-gradient(135deg, #5b86e5 0%, #36d1dc 100%)',
    'playful': 'linear-gradient(135deg, #ff9a9e 0%, #fad0c4 100%)',
    'tech': 'linear-gradient(135deg, #243949 0%, #517fa4 100%)',
    'interactive': 'linear-gradient(135deg, #00cdac 0%, #8ddad5 100%)',
    'dynamic': 'linear-gradient(135deg, #ff3cac 0%, #2b86c5 100%)',
    'calm': 'linear-gradient(135deg, #5ee7df 0%, #b490ca 100%)',
    'vibrant': 'linear-gradient(135deg, #fc6076 0%, #ff9a44 100%)',
    'focus': 'linear-gradient(135deg, #007adf 0%, #00ecbc 100%)',
    'ai': 'linear-gradient(135deg, #5f72bd 0%, #9b23ea 100%)',
    'basic': 'linear-gradient(135deg, #bdc3c7 0%, #2c3e50 100%)'
  };

  return colorMap[category] || 'linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%)';
}
</script>

<style scoped>
.component-selector {
  padding: 16px 0;
}

.component-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(130px, 1fr));
  gap: 16px;
  margin-top: 16px;
}

.component-item {
  cursor: pointer;
  border-radius: 8px;
  overflow: hidden;
  border: 1px solid #e5e6eb;
  transition: all 0.2s ease;
}

.component-item:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
}

.component-item.selected {
  box-shadow: 0 0 0 2px rgb(var(--primary-6));
}

.component-preview {
  height: 80px;
  display: flex;
  align-items: center;
  justify-content: center;
  background-color: #f5f5f5;
}

.preview-placeholder {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  height: 100%;
  color: white;
  font-weight: bold;
  text-transform: uppercase;
}

.component-info {
  padding: 8px 12px;
  background-color: white;
}

.component-name {
  font-size: 14px;
  font-weight: 500;
  margin-bottom: 4px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.component-category {
  font-size: 11px;
}
</style>