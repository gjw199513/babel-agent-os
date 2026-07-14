<script setup lang="ts">
import type { Component } from 'vue'
import {
  IconBranch,
  IconCode,
  IconEdit,
  IconFile,
  IconFilter,
  IconHome,
  IconImage,
  IconLanguage,
  IconLink,
  IconLoop,
  IconStorage,
  IconSync,
  IconTool,
  IconUser,
} from '@arco-design/web-vue/es/icon'
import IconMergeCustom from '@/components/icons/IconMerge.vue'

type PickerScope = 'workflow' | 'loop'

interface NodeOption {
  type: string
  label: string
  description: string
  icon: Component
  color: string
  unavailableInLoop?: boolean
}

interface NodeGroup {
  label: string
  options: NodeOption[]
}

const props = withDefaults(defineProps<{ scope?: PickerScope }>(), {
  scope: 'workflow',
})

const emit = defineEmits<{ select: [nodeType: string] }>()

const nodeGroups: NodeGroup[] = [
  {
    label: '流程控制',
    options: [
      {
        type: 'start',
        label: '开始节点',
        description: '工作流的起始节点，支持定义工作流的起点输入等信息。',
        icon: IconHome,
        color: '#1d4ed8',
        unavailableInLoop: true,
      },
      {
        type: 'ifelse',
        label: '条件分支',
        description: '根据条件判断执行不同的分支路径。',
        icon: IconBranch,
        color: '#1d4ed8',
      },
      {
        type: 'loop_container',
        label: '循环体',
        description: '当前工作流内的局部子画布：按次数重复执行，可按评分选择结果。',
        icon: IconLoop,
        color: '#6d28d9',
        unavailableInLoop: true,
      },
      {
        type: 'iteration_container',
        label: '迭代体',
        description: '当前工作流内的局部子画布：按输入列表逐项执行并聚合输出。',
        icon: IconSync,
        color: '#0f766e',
        unavailableInLoop: true,
      },
      {
        type: 'human_in_loop',
        label: '人工确认',
        description: '在发送、写入或删除等外部动作之前要求用户明确确认。',
        icon: IconUser,
        color: '#d97706',
        unavailableInLoop: true,
      },
      {
        type: 'iteration',
        label: '迭代节点',
        description: '调用一个已发布的外部工作流，对列表数据逐项执行。',
        icon: IconSync,
        color: '#be185d',
        unavailableInLoop: true,
      },
      {
        type: 'loop',
        label: '循环节点',
        description: '调用一个已发布的外部工作流，按循环条件重复执行。',
        icon: IconLoop,
        color: '#7e22ce',
        unavailableInLoop: true,
      },
      {
        type: 'end',
        label: '结束节点',
        description: '工作流的结束节点，定义最终输出变量。',
        icon: IconFilter,
        color: '#b91c1c',
        unavailableInLoop: true,
      },
    ],
  },
  {
    label: 'AI 能力',
    options: [
      {
        type: 'llm',
        label: '大语言模型',
        description: '调用大语言模型，根据输入参数和提示词生成回复。',
        icon: IconLanguage,
        color: '#0ea5e9',
      },
      {
        type: 'dataset_retrieval',
        label: '知识库检索',
        description: '从选定知识库中召回相关片段。',
        icon: IconStorage,
        color: '#7c3aed',
      },
      {
        type: 'question_classifier',
        label: '意图识别',
        description: '按分类描述识别用户问题并进入对应分支。',
        icon: IconBranch,
        color: '#15803d',
      },
      {
        type: 'parameter_extractor',
        label: '参数提取器',
        description: '从自然语言中提取结构化字段，供后续节点引用。',
        icon: IconFilter,
        color: '#7c3aed',
      },
    ],
  },
  {
    label: '数据与执行',
    options: [
      {
        type: 'template_transform',
        label: '模板转换',
        description: '对多个字符串变量进行格式处理。',
        icon: IconBranch,
        color: '#10b981',
      },
      {
        type: 'variable_aggregator',
        label: '变量聚合器',
        description: '将多路分支变量聚合为下游统一输入。',
        icon: IconMergeCustom,
        color: '#10b981',
      },
      {
        type: 'variable_assigner',
        label: '变量赋值',
        description: '将字面值或上游变量写入新的工作流变量。',
        icon: IconEdit,
        color: '#d97706',
      },
      {
        type: 'http_request',
        label: 'HTTP 请求',
        description: '配置外部 API 服务并发起请求。',
        icon: IconLink,
        color: '#f43f5e',
      },
      {
        type: 'code',
        label: 'Python 代码执行',
        description: '编写代码并处理输入输出变量。',
        icon: IconCode,
        color: '#06b6d4',
      },
      {
        type: 'document_extractor',
        label: '文档提取器',
        description: '从 PDF、Word、Excel 等文件中提取文本。',
        icon: IconFile,
        color: '#f97316',
      },
      {
        type: 'field_extractor',
        label: '字段提取器',
        description: '从 JSON、XML、Text、CSV 或 Markdown 中提取字段。',
        icon: IconFilter,
        color: '#0f766e',
      },
    ],
  },
  {
    label: '特殊节点',
    options: [
      {
        type: 'image_composer',
        label: '图片排版画板',
        description: '拼接图片、文字和色块，并输出画板工程数据。',
        icon: IconImage,
        color: '#d946ef',
      },
    ],
  },
  {
    label: '扩展',
    options: [
      {
        type: 'tool',
        label: '扩展工具',
        description: '添加工具广场内或自定义 API 工具。',
        icon: IconTool,
        color: '#f97316',
      },
    ],
  },
]

const isDisabled = (option: NodeOption) => props.scope === 'loop' && option.unavailableInLoop

const selectOption = (option: NodeOption) => {
  if (!isDisabled(option)) emit('select', option.type)
}
</script>

<template>
  <div class="workflow-node-picker">
    <div v-if="scope === 'loop'" class="workflow-node-picker__notice">
      <icon-loop /> 循环体或迭代体内只允许普通执行节点；不可嵌套循环、迭代、人工确认或边界节点
    </div>
    <template v-for="(group, groupIndex) in nodeGroups" :key="group.label">
      <a-divider v-if="groupIndex > 0" class="my-1" />
      <div class="workflow-node-picker__group-title">{{ group.label }}</div>
      <div class="workflow-node-picker-grid">
        <button
          v-for="(option, optionIndex) in group.options"
          :key="option.type"
          type="button"
          class="workflow-node-picker__option"
          :class="[
            { 'workflow-node-picker__option--disabled': isDisabled(option) },
            optionIndex % 2 === 0
              ? 'workflow-node-picker__option--tooltip-left'
              : 'workflow-node-picker__option--tooltip-right',
          ]"
          :disabled="isDisabled(option)"
          :data-tooltip="
            isDisabled(option)
              ? '循环体或迭代体内不可用：请在外层工作流或子工作流中编排此节点。'
              : option.description
          "
          :aria-label="`${option.label}：${isDisabled(option) ? '循环体或迭代体内不可用' : option.description}`"
          @click="selectOption(option)"
        >
          <span class="workflow-node-picker__icon" :style="{ backgroundColor: option.color }">
            <component :is="option.icon" />
          </span>
          <span class="workflow-node-picker__label">{{ option.label }}</span>
          <span v-if="isDisabled(option)" class="workflow-node-picker__lock">不可用</span>
        </button>
      </div>
    </template>
  </div>
</template>

<style scoped>
.workflow-node-picker {
  width: 496px;
  max-width: calc(100vw - 32px);
  overflow: visible;
  border: 1px solid rgb(229 231 235);
  border-radius: 12px;
  background: white;
  padding: 8px 0;
  box-shadow: 0 16px 32px rgb(15 23 42 / 14%);
}

.workflow-node-picker__notice {
  display: flex;
  align-items: center;
  gap: 6px;
  margin: 0 10px 6px;
  border: 1px solid rgb(165 243 252);
  border-radius: 8px;
  background: rgb(236 254 255);
  padding: 7px 9px;
  color: rgb(14 116 144);
  font-size: 12px;
  line-height: 18px;
}

.workflow-node-picker__group-title {
  padding: 4px 12px;
  color: rgb(156 163 175);
  font-size: 12px;
  font-weight: 600;
  line-height: 18px;
}

.workflow-node-picker-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 2px 4px;
  padding: 0 4px;
}

.workflow-node-picker__option {
  position: relative;
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 8px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  padding: 8px 10px;
  color: rgb(55 65 81);
  cursor: pointer;
  text-align: left;
  transition: background-color 120ms ease;
}

.workflow-node-picker__option:hover:not(:disabled) {
  background: rgb(249 250 251);
}

.workflow-node-picker__option::after {
  position: absolute;
  z-index: 20;
  top: 50%;
  width: max-content;
  max-width: 260px;
  padding: 7px 10px;
  color: white;
  font-size: 12px;
  font-weight: 400;
  line-height: 18px;
  white-space: normal;
  pointer-events: none;
  content: attr(data-tooltip);
  background: rgb(31 41 55);
  border: 1px solid rgb(55 65 81);
  border-radius: 6px;
  box-shadow: 0 8px 18px rgb(15 23 42 / 18%);
  opacity: 0;
  transform: translateY(-50%);
  transition: opacity 120ms ease;
}

.workflow-node-picker__option--tooltip-left::after {
  right: calc(100% + 10px);
}

.workflow-node-picker__option--tooltip-right::after {
  left: calc(100% + 10px);
}

.workflow-node-picker__option:hover::after,
.workflow-node-picker__option:focus-visible::after {
  opacity: 1;
}

.workflow-node-picker__option--disabled {
  cursor: not-allowed;
  opacity: 0.42;
}

.workflow-node-picker__icon {
  display: inline-flex;
  flex: 0 0 auto;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  border-radius: 7px;
  color: white;
}

.workflow-node-picker__label {
  overflow: hidden;
  font-size: 14px;
  font-weight: 600;
  line-height: 20px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.workflow-node-picker__lock {
  margin-left: auto;
  font-size: 10px;
  white-space: nowrap;
}

@media (max-width: 440px) {
  .workflow-node-picker-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
