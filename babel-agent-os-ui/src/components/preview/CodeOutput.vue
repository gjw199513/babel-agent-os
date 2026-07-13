<template>
  <div :class="$style.outputCode" class="p-3 rounded">
    <pre><code>{{ formattedCode }}</code></pre>
    <div class="flex justify-end mt-2 border-t pt-2" :class="$style.outputCodeFooter">
      <a-button :class="[$style.outputButton, buttonStyleClass]" size="mini" @click="copyToClipboard">
        复制
      </a-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { Message } from '@arco-design/web-vue'

interface Props {
  // 输出值
  value: any
  // 输出类型
  type: string
  // 是否自动复制
  autoCopy?: boolean
  // 按钮样式
  buttonStyleClass?: string
}

const props = defineProps<Props>()

// 格式化代码输出
const formattedCode = computed(() => {
  if (props.value === undefined || props.value === null) {
    return '// 无代码数据'
  }

  if (typeof props.value === 'string') {
    let codeValue = props.value

    // 移除可能的代码围栏符号
    if (codeValue.startsWith('```')) {
      const endOfFirstLine = codeValue.indexOf('\n')
      if (endOfFirstLine !== -1) {
        // 移除第一行的 ```xxx 语言标记
        codeValue = codeValue.substring(endOfFirstLine + 1)
      }

      // 移除末尾的 ```
      if (codeValue.endsWith('```')) {
        codeValue = codeValue.substring(0, codeValue.length - 3)
      }
    }

    return codeValue.trim()
  }

  // 如果是对象，尝试格式化为JSON字符串
  if (typeof props.value === 'object') {
    try {
      return JSON.stringify(props.value, null, 2)
    } catch (e) {
      return String(props.value)
    }
  }

  // 默认转为字符串
  return String(props.value)
})

// 复制内容到剪贴板
function copyToClipboard(): void {
  try {
    navigator.clipboard
      .writeText(formattedCode.value)
      .then(() => {
        Message.success('已复制到剪贴板')
      })
      .catch((error) => {
        console.error('剪贴板API错误:', error)
        // 兼容方案：创建一个临时文本区域进行复制
        const textarea = document.createElement('textarea')
        textarea.value = formattedCode.value
        document.body.appendChild(textarea)
        textarea.select()
        document.execCommand('copy')
        document.body.removeChild(textarea)
        Message.success('已复制到剪贴板')
      })
  } catch (error) {
    console.error('复制失败:', error)
    Message.error('复制失败')
  }
}
</script>

<style module>
.outputCode {
  background-color: var(--color-bg-2);
}

.outputCode pre {
  margin: 0;
  white-space: pre-wrap;
  word-break: break-word;
  font-family: monospace;
  font-size: 0.9em;
  line-height: 1.5;
  overflow-x: auto;
}

.outputCodeFooter {
  margin-top: 10px;
}

.outputButton {
  color: var(--color-text-2);
  background: var(--color-fill-2);
  border-color: var(--color-border-2);
}
</style>