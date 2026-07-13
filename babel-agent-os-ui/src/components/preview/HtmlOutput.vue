<template>
  <div class="html-output-container">
    <!-- HTML内容显示 -->
    <div v-if="shouldRenderInIframe" class="html-iframe-container">
      <iframe :id="elementId" :srcdoc="iframeHtml" class="html-iframe" frameborder="0" scrolling="no"
        onload="this.style.height = (this.contentWindow.document.body.scrollHeight + 30) + 'px'; this.contentWindow.document.body.style.overflow='visible';">
      </iframe>
    </div>
    <div v-else :id="elementId" class="html-content-direct"
      v-html="formattedHtml"></div>

    <!-- 操作按钮 -->
    <div v-if="showButtons" class="flex items-center gap-2 mt-2">
      <a-button v-if="showCopyButton" type="outline" size="mini" @click="copyHtmlContent">
        <template #icon>
          <icon-copy />
        </template>
        复制HTML
      </a-button>
      <a-button v-if="showDownloadButton" type="outline" status="success" size="mini" @click="downloadHtmlFile">
        <template #icon>
          <icon-download />
        </template>
        下载HTML
      </a-button>
      <a-button v-if="showExportImageButton" type="outline" status="warning" size="mini" @click="exportHtmlAsImage">
        <template #icon>
          <icon-image />
        </template>
        导出图片
      </a-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { Message } from '@arco-design/web-vue'
import { domToPng } from 'modern-screenshot'

// 定义props
const props = defineProps({
  value: {
    type: null,
    required: true
  },
  type: {
    type: String,
    default: 'string'
  },
  showCopyButton: {
    type: Boolean,
    default: true
  },
  showDownloadButton: {
    type: Boolean,
    default: true
  },
  showExportImageButton: {
    type: Boolean,
    default: true
  },
  renderInIframe: {
    type: Boolean,
    default: false
  },
  buttonStyleClass: {
    type: String,
    default: ''
  }
})

// 为window添加全局属性和方法的类型声明
declare global {
  interface Window {
    _htmlContents: Record<string, string>
    copyHtmlContent: (id: string) => void
    downloadHtmlFile: (id: string) => void
    exportHtmlAsImage: (id: string) => void
  }
}

// 生成唯一ID
const elementId = computed(() => `html-${Date.now()}-${Math.floor(Math.random() * 1000)}`)

// 计算是否显示按钮
const showButtons = computed(() => props.showCopyButton || props.showDownloadButton || props.showExportImageButton)

const normalizedHtmlValue = computed(() => normalizeHtmlValue(props.value))

// 处理HTML内容
const cleanHtml = computed(() => stripLanguageIdentifier(normalizedHtmlValue.value, 'html'))

// 判断是否为完整HTML文档
const isFullHtmlDocument = computed(() => {
  const html = cleanHtml.value.trim()
  return html.startsWith('<!DOCTYPE') ||
    html.startsWith('<html') ||
    html.includes('<head') ||
    html.includes('<body')
})

const shouldRenderInIframe = computed(() => props.renderInIframe || isFullHtmlDocument.value)

// 提取HTML文档的head和body内容
const extractedHeadContent = computed(() => {
  if (!isFullHtmlDocument.value) return ''

  const headMatch = cleanHtml.value.match(/<head[^>]*>([\s\S]*?)<\/head>/i)
  if (!headMatch || !headMatch[1]) return ''

  const extractedContent = headMatch[1]
  const styleMatches = extractedContent.match(/<style[^>]*>[\s\S]*?<\/style>/gi) || []
  const scriptMatches = extractedContent.match(/<script[^>]*>[\s\S]*?<\/script>/gi) || []

  return [...styleMatches, ...scriptMatches].join('\n')
})

// 提取HTML文档的body内容
const bodyContent = computed(() => {
  if (!isFullHtmlDocument.value) return cleanHtml.value

  let content = cleanHtml.value
  const bodyMatch = content.match(/<body[^>]*>([\s\S]*?)<\/body>/i)

  if (bodyMatch && bodyMatch[1]) {
    return bodyMatch[1]
  } else if (isFullHtmlDocument.value) {
    // 如果是完整HTML文档但无法提取body内容，则移除html、head标签
    content = content.replace(/<html[^>]*>[\s\S]*?<\/html>/i, (match) => {
      return match
        .replace(/<html[^>]*>/i, '')
        .replace(/<\/html>/i, '')
        .replace(/<head[^>]*>[\s\S]*?<\/head>/i, '')
    })

    // 如果仍然有body标签，提取内容
    const newBodyMatch = content.match(/<body[^>]*>([\s\S]*?)<\/body>/i)
    if (newBodyMatch && newBodyMatch[1]) {
      return newBodyMatch[1]
    } else {
      // 移除剩余的body标签（如果有）
      return content.replace(/<body[^>]*>/i, '').replace(/<\/body>/i, '')
    }
  }

  return content
})

// 格式化后的HTML内容
const formattedHtml = computed(() => {
  if (isFullHtmlDocument.value) {
    return cleanHtml.value
  } else {
    return bodyContent.value
  }
})

// 生成iframe的HTML内容
const iframeHtml = computed(() => {
  return `
    <!DOCTYPE html>
    <html>
      <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <style>
          html, body {
            margin: 0;
            padding: 0;
            overflow: visible;
            width: 100%;
            background-color: #ffffff;
          }
          * {
            max-width: 100%;
            box-sizing: border-box;
          }
          img {
            max-width: 100%;
            height: auto;
          }
          table {
            width: 100%;
            table-layout: fixed;
          }
        </style>
        ${extractedHeadContent.value}
      </head>
      <body style="margin:0; padding:0; background-color: #ffffff;">
        ${bodyContent.value}
      </body>
    </html>
  `
})

// 在组件挂载时存储HTML内容
onMounted(() => {
  // 初始化HTML内容存储对象
  window._htmlContents = window._htmlContents || {}
  window._htmlContents[elementId.value] = normalizedHtmlValue.value
})

// 复制HTML内容
function copyHtmlContent() {
  try {
    navigator.clipboard
      .writeText(normalizedHtmlValue.value)
      .then(() => {
        Message.success('已复制HTML内容到剪贴板')
      })
      .catch((error) => {
        console.error('剪贴板API错误:', error)
        // 兼容方案
        const textarea = document.createElement('textarea')
        textarea.value = normalizedHtmlValue.value
        document.body.appendChild(textarea)
        textarea.select()
        document.execCommand('copy')
        document.body.removeChild(textarea)
        Message.success('已复制HTML内容到剪贴板')
      })
  } catch (error) {
    console.error('复制HTML内容失败:', error)
    Message.error('复制HTML内容失败')
  }
}

// 下载HTML文件
function downloadHtmlFile() {
  try {
    // 创建完整的HTML文档
    const fullHtmlContent = `<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>导出的HTML文档</title>
    <style>
        body {
            font-family: Arial, sans-serif;
            line-height: 1.6;
            margin: 0;
            padding: 20px;
            max-width: 800px;
            margin: 0 auto;
        }
        img {
            max-width: 100%;
            height: auto;
        }
        table {
            width: 100%;
            border-collapse: collapse;
        }
        table, th, td {
            border: 1px solid #ddd;
            padding: 8px;
        }
        pre {
            background-color: #f5f5f5;
            padding: 10px;
            border-radius: 4px;
            overflow-x: auto;
        }
        code {
            background-color: #f5f5f5;
            padding: 2px 4px;
            border-radius: 3px;
            font-family: monospace;
        }
    </style>
</head>
<body>
${isFullHtmlDocument.value ? bodyContent.value : normalizedHtmlValue.value}
</body>
</html>`

    const blob = new Blob([fullHtmlContent], { type: 'text/html' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `exported-document-${Date.now()}.html`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)

    Message.success('HTML文件已下载')
  } catch (error) {
    console.error('下载HTML文件失败:', error)
    Message.error('下载HTML文件失败')
  }
}

// 导出HTML为图片
async function exportHtmlAsImage() {
  try {
    // 通知用户导出正在进行
    Message.loading({
      content: '正在处理图片导出请求...',
      duration: 2000,
    })

    let targetElement: HTMLElement | null = null;

    if (isFullHtmlDocument.value) {
      // 如果是完整HTML文档，需要从iframe中获取内容
      const iframe = document.getElementById(elementId.value) as HTMLIFrameElement;
      if (iframe && iframe.contentDocument && iframe.contentDocument.body) {
        targetElement = iframe.contentDocument.body;
      }
    } else {
      // 如果是直接内容，获取对应元素
      targetElement = document.getElementById(elementId.value);
    }

    if (!targetElement) {
      Message.error('无法找到要导出的HTML元素');
      return;
    }

    try {
      // 使用modern-screenshot将DOM转换为PNG
      const dataUrl = await domToPng(targetElement, {
        // 可选配置
        scale: 2, // 提高清晰度
        quality: 0.95, // 高质量
        backgroundColor: '#ffffff', // 白色背景
        debug: false, // 不显示调试信息
        width: targetElement.scrollWidth,
        height: targetElement.scrollHeight,
      });

      // 创建下载链接
      const a = document.createElement('a');
      a.href = dataUrl;
      a.download = `html-export-${Date.now()}.png`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);

      // 显示成功消息
      Message.success('图片已成功下载');
    } catch (error) {
      console.error('导出图片失败:', error);
      Message.error('导出图片失败，请检查HTML内容');

      // 如果modern-screenshot失败，提供回退方案
      fallbackExportImage();
    }
  } catch (error) {
    console.error('导出图片失败:', error);
    Message.error('导出图片失败');

    // 如果整个过程失败，提供回退方案
    fallbackExportImage();
  }
}

// 回退方案：打开新窗口展示内容供用户截图
function fallbackExportImage() {
  setTimeout(() => {
    try {
      // 打开新窗口展示内容供用户截图
      const win = window.open('', '_blank');
      if (win) {
        win.document.write(`
        <!DOCTYPE html>
        <html>
        <head>
            <title>HTML导出 - 请手动截图</title>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <style>
                body {
                    font-family: Arial, sans-serif;
                    padding: 20px;
                    max-width: 1000px;
                    margin: 0 auto;
                }
                .instructions {
                    background-color: #f0f9ff;
                    border: 1px solid #bae6fd;
                    padding: 15px;
                    margin-bottom: 20px;
                    border-radius: 6px;
                }
                .content {
                    border: 1px dashed #ccc;
                    padding: 20px;
                    margin-top: 20px;
                    background-color: white;
                }
                img { max-width: 100%; }
                table { width: 100%; border-collapse: collapse; }
                table, th, td { border: 1px solid #ddd; padding: 8px; }
            </style>
        </head>
        <body>
            <div class="instructions">
                <h2>请手动截图此页面</h2>
                <p>自动导出失败，请使用以下方法手动截图：</p>
                <ul>
                    <li>Windows: 使用 Win+Shift+S 进行区域截图</li>
                    <li>Mac: 使用 Cmd+Shift+4 进行区域截图</li>
                    <li>或使用其他截图工具捕获下方内容</li>
                </ul>
            </div>
            <div class="content">${normalizedHtmlValue.value}</div>
        </body>
        </html>
        `);
        win.document.close();
        Message.info('自动导出失败，已打开预览窗口供手动截图');
      } else {
        Message.error('无法打开新窗口，请检查您的浏览器设置');
      }
    } catch (e) {
      Message.error('无法创建预览窗口');
    }
  }, 1000);
}

// Helper function to strip language identifiers like ```html ... ```
function normalizeHtmlValue(value: any): string {
  if (value === undefined || value === null) return ''
  if (typeof value === 'string') return value
  if (typeof value === 'number' || typeof value === 'boolean') return String(value)
  if (typeof value === 'object') {
    const candidate = value.content ?? value.value ?? value.html ?? value.text ?? value.data
    if (candidate !== undefined && candidate !== null && candidate !== value) {
      return normalizeHtmlValue(candidate)
    }
    try {
      return JSON.stringify(value, null, 2)
    } catch {
      return String(value)
    }
  }
  return String(value)
}

function stripLanguageIdentifier(content: any, format: string): string {
  if (!content || !format) {
    return content ? String(content) : ''
  }

  // 对内容进行预处理，避免丢失内容
  let processedContent = String(content).trim()

  const lowerFormat = format.toLowerCase()

  // 扩展正则以匹配更多模式：
  // 1. ```format\ncontent\n```
  // 2. ```format content```
  // 3. ```format\ncontent```
  // 4. <pre><code class="language-format">content</code></pre>

  // 先检查是否有Markdown代码块标记
  const markdownRegex = new RegExp(
    `^\`\`\`${lowerFormat}(?:\\s*\\n)?([\\s\\S]*?)(?:\\n)?\`\`\`$`,
    'i',
  )
  const markdownMatch = processedContent.match(markdownRegex)

  if (markdownMatch && markdownMatch[1]) {
    return markdownMatch[1].trim()
  }

  // 检查是否有HTML代码块标记
  const htmlRegex = new RegExp(
    `<pre><code(?:\\s+class="language-${lowerFormat}")?>([\\s\\S]*?)</code></pre>`,
    'i',
  )
  const htmlMatch = processedContent.match(htmlRegex)

  if (htmlMatch && htmlMatch[1]) {
    return htmlMatch[1].trim()
  }

  // 如果没有找到特定的格式标记，且内容包含HTML标签，则假定它是HTML
  if (lowerFormat === 'html') {
    const hasHtmlTags = processedContent.includes('<') && processedContent.includes('>')
    const containsHtmlElement = /<([a-z][a-z0-9]*)\b[^>]*>(.*?)<\/\1>/i.test(processedContent)

    if (hasHtmlTags) {
      return processedContent
    }
  }

  return processedContent // 返回原始内容
}
</script>

<style scoped>
/* HTML内容的基本样式 */
.html-content-direct {
  width: 100%;
  border: 1px solid #f0f0f0;
  padding: 10px;
  overflow: visible;
  background-color: #ffffff;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
  line-height: 1.6;
}

.html-content-direct :deep(h1),
.html-content-direct :deep(h2),
.html-content-direct :deep(h3),
.html-content-direct :deep(h4),
.html-content-direct :deep(h5),
.html-content-direct :deep(h6) {
  color: #1d2129;
  font-weight: 600;
  margin-top: 1em;
  margin-bottom: 0.5em;
}

.html-content-direct :deep(h1) {
  font-size: 1.5em;
}

.html-content-direct :deep(h2) {
  font-size: 1.3em;
}

.html-content-direct :deep(h3) {
  font-size: 1.17em;
}

.html-content-direct :deep(h4) {
  font-size: 1.05em;
}

.html-content-direct :deep(p) {
  margin-bottom: 1em;
}

.html-content-direct :deep(ul),
.html-content-direct :deep(ol) {
  padding-left: 2em;
  margin-bottom: 1em;
}

.html-content-direct :deep(li) {
  margin-bottom: 0.5em;
}

.html-content-direct :deep(pre) {
  background-color: #f5f5f5;
  padding: 1em;
  border-radius: 4px;
  overflow-x: auto;
  font-family: monospace;
  font-size: 0.9em;
  margin: 1em 0;
}

.html-content-direct :deep(code) {
  background-color: #f5f5f5;
  padding: 0.2em 0.4em;
  border-radius: 3px;
  font-family: monospace;
  font-size: 0.9em;
}

/* 新增样式用于HTML输出容器 */
.html-output-container {
  width: 100%;
  border: 1px solid var(--app-border);
  padding: 10px;
  margin-bottom: 10px;
  border-radius: var(--app-radius);
  box-shadow: 0 2px 8px color-mix(in srgb, var(--app-text) 6%, transparent);
  background-color: var(--app-surface);
}

/* iframe样式 - 自适应高度 */
.html-iframe {
  display: block;
  width: 100%;
  min-height: 100px;
  border: none;
  background-color: #ffffff;
  transition: height 0.3s ease;
  overflow: visible;
}
</style>
