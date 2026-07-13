<template>
  <div :class="[$style.outputCode]" class="p-3 rounded">
    <!-- JSON操作按钮 -->
    <div class="flex justify-end mb-3">
      <a-button :class="[$style.outputButton, buttonStyleClass]" size="mini" @click="copyToClipboard">
        复制JSON
      </a-button>
    </div>

    <pre class="hljs json json-container p-2"
      style="white-space: pre-wrap !important; display: block !important">
      <code style="white-space: pre-wrap !important; display: block !important;"
        v-html="formattedJsonHtml"></code>
    </pre>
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
  // 按钮样式
  buttonStyleClass?: string
}

const props = defineProps<Props>()

// 格式化JSON字符串
const formattedJson = computed(() => {
  if (props.value === undefined || props.value === null) {
    return '{}'
  }

  if (typeof props.value === 'string') {
    try {
      // 去除可能的语言标识符
      let cleanJson = props.value

      // 移除 ```json 或 ``` 标记
      if (cleanJson.startsWith('```json')) {
        cleanJson = cleanJson.substring(7)
      } else if (cleanJson.startsWith('```')) {
        cleanJson = cleanJson.substring(3)
      }

      if (cleanJson.endsWith('```')) {
        cleanJson = cleanJson.substring(0, cleanJson.length - 3)
      }

      cleanJson = cleanJson.trim()

      // 尝试解析JSON
      const parsed = JSON.parse(cleanJson)
      return JSON.stringify(parsed, null, 2)
    } catch (e) {
      // 如果解析失败，返回原始字符串
      return props.value
    }
  }

  if (typeof props.value === 'object') {
    try {
      return JSON.stringify(props.value, null, 2)
    } catch (e) {
      return String(props.value)
    }
  }

  return String(props.value)
})

// 格式化并高亮显示的JSON HTML
const formattedJsonHtml = computed(() => {
  try {
    return getFormattedJSONHTML(formattedJson.value)
  } catch (e) {
    return formattedJson.value
  }
})

// 生成完整的JSON HTML包含高亮效果
function getFormattedJSONHTML(jsonData: any): string {
  try {
    let jsonString = typeof jsonData === 'string' ? jsonData : JSON.stringify(jsonData, null, 2)

    // 使用正则表达式添加自定义高亮
    const coloredJson = jsonString
      .replace(
        /("(\\u[a-zA-Z0-9]{4}|\\[^u]|[^\\"])*"(\s*:)?|\b(true|false|null)\b|-?\d+(?:\.\d*)?(?:[eE][+-]?\d+)?)/g,
        (match) => {
          // 字符串
          if (/^"/.test(match)) {
            // 键名
            if (/:$/.test(match)) {
              return `<span class="json-key">${match}</span>`
            }
            // 字符串值
            return `<span class="json-string">${match}</span>`
          }
          // 数字
          if (/^-?\d+(?:\.\d*)?(?:[eE][+-]?\d+)?$/.test(match)) {
            return `<span class="json-number">${match}</span>`
          }
          // 布尔值或null
          if (/^(true|false|null)$/.test(match)) {
            return `<span class="json-${match}">${match}</span>`
          }
          return match
        },
      )
      // 保留换行符，转换为HTML的<br>标签
      .replace(/\n/g, '<br>')
      // 保留缩进空格，使用非断空格来保持格式
      .replace(/ {2}/g, '&nbsp;&nbsp;')

    return coloredJson
  } catch (error) {
    console.error('JSON格式化HTML出错:', error)

    // 如果出错，尝试使用基本的HTML转义
    try {
      const jsonString = typeof jsonData === 'string' ? jsonData : JSON.stringify(jsonData, null, 2)

      // 基本HTML转义，同时保留换行和缩进
      return jsonString
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#039;')
        .replace(/\n/g, '<br>')
        .replace(/ {2}/g, '&nbsp;&nbsp;')
    } catch (e) {
      return String(jsonData)
    }
  }
}

// 复制内容到剪贴板
function copyToClipboard(): void {
  try {
    navigator.clipboard
      .writeText(formattedJson.value)
      .then(() => {
        Message.success('已复制到剪贴板')
      })
      .catch((error) => {
        console.error('剪贴板API错误:', error)
        // 兼容方案：创建一个临时文本区域进行复制
        const textarea = document.createElement('textarea')
        textarea.value = formattedJson.value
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
  background-color: var(--app-surface);
  border: 1px solid var(--app-border);
  color: var(--app-text);
}

.outputButton {
  color: var(--app-text);
  background: var(--app-surface-muted);
  border-color: var(--app-border);
}

:global(.json-container) {
  border: 1px dashed var(--app-border-strong);
  border-radius: var(--app-radius);
  background: var(--app-surface-muted);
  color: var(--app-text);
}

/* 自定义JSON高亮样式 */
:global(.json-key) {
  color: #a626a4;
}

:global(.json-string) {
  color: #50a14f;
}

:global(.json-number) {
  color: #986801;
}

:global(.json-true), :global(.json-false) {
  color: #0184bc;
}

:global(.json-null) {
  color: #e45649;
}
</style>
