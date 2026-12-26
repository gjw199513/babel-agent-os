<template>
  <div :class="[$style.outputMermaid, textEffectClass]" class="p-3 rounded">
    <div class="mermaid-container">
      <!-- 图表渲染区域 -->
      <div
        :id="'mermaid-' + id"
        class="mermaid-output border p-2 rounded-md mt-2"
        :style="{
          maxWidth: (maxWidth || 800) + 'px',
          margin: '0 auto',
        }"
      >
        <!-- 渲染状态指示器 -->
        <div v-if="isLoading" class="flex justify-center items-center py-8">
          <a-spin />
        </div>

        <!-- 图表内容 -->
        <div v-show="!isLoading" class="mermaid-render-area" ref="mermaidRef"></div>

        <div
          v-if="!isLoading && error"
          class="mt-2 rounded border border-red-200 bg-red-50 p-2 text-red-700"
        >
          <div class="text-sm font-medium">Mermaid 渲染失败</div>
          <div class="mt-1 text-xs">{{ error }}</div>
          <pre
            class="mt-2 max-h-[180px] overflow-auto rounded bg-white p-2 text-xs text-gray-700"
            >{{ mermaidCode }}</pre>
        </div>
      </div>

      <!-- 操作按钮 -->
      <div v-if="showButtons" class="flex justify-end mt-3 gap-2">
        <!-- 刷新渲染按钮 -->
        <a-button
          :class="[$style.outputButton, buttonStyleClass]"
          size="mini"
          class="mr-1"
          @click="renderMermaid"
        >
          <template #icon><icon-refresh /></template>
          刷新图表
        </a-button>

        <!-- 复制代码按钮 -->
        <a-button
          v-if="showCopyButton"
          :class="[$style.outputButton, buttonStyleClass]"
          size="mini"
          class="mr-1"
          @click="copyMermaidCode"
        >
          <template #icon><icon-copy /></template>
          复制代码
        </a-button>

        <!-- 下载SVG按钮 -->
        <a-button
          v-if="showDownloadButton"
          :class="[$style.outputButton, buttonStyleClass]"
          size="mini"
          class="mr-1"
          @click="downloadSvg"
        >
          <template #icon><icon-download /></template>
          下载SVG
        </a-button>
      </div>
    </div>
  </div>
</template>

<script>
import { nextTick } from 'vue'
import { Message } from '@arco-design/web-vue'
import { IconRefresh, IconCopy, IconDownload } from '@arco-design/web-vue/es/icon'
import { getMermaidConfig } from '@/theme/adapters'
import { getStoredThemeId } from '@/stores/preference'

export default {
  name: 'MermaidOutput',
  components: {
    IconRefresh,
    IconCopy,
    IconDownload,
  },
  props: {
    id: {
      type: String,
      default: () => 'mermaid-' + Date.now(),
    },
    textEffectClass: String,
    maxWidth: Number,
    loading: Boolean,
    value: String,
    type: String,
    showCopyButton: {
      type: Boolean,
      default: true,
    },
    showDownloadButton: {
      type: Boolean,
      default: true,
    },
    buttonStyleClass: String,
    theme: {
      type: String,
      default: null,
    },
    showButtons: {
      type: Boolean,
      default: true,
    },
  },
  data() {
    return {
      isLoading: true,
      rendered: false,
      mermaidCode: '',
      error: null,
      isDestroyed: false,
    }
  },
  watch: {
    value: {
      handler(newValue) {
        if (newValue) {
          this.mermaidCode = this.processMermaidCode(newValue)
          this.renderMermaid()
        }
      },
      immediate: true,
    },
  },
  mounted() {
    this.isDestroyed = false
    window.addEventListener('babel-theme-change', this.handleThemeChange)
    this.initializeMermaid()

    // 确保在DOM更新后渲染
    nextTick(() => {
      if (this.value) {
        this.mermaidCode = this.processMermaidCode(this.value)
        this.renderMermaid()
      } else {
        this.isLoading = false
      }
    })
  },
  beforeUnmount() {
    this.isDestroyed = true
    window.removeEventListener('babel-theme-change', this.handleThemeChange)
  },
  methods: {
    handleThemeChange() {
      this.initializeMermaid()
      if (this.mermaidCode) {
        this.renderMermaid()
      }
    },

    initializeMermaid() {
      try {
        // 确保mermaid已加载
        if (typeof window.mermaid !== 'undefined') {
          const themeConfig = getMermaidConfig(getStoredThemeId())
          const mermaidConfig = {
            ...themeConfig,
            startOnLoad: false,
            ...(this.theme && this.theme !== 'default' ? { theme: this.theme } : {}),
          }
          window.mermaid.initialize(mermaidConfig)
        } else {
          console.error('Mermaid库未加载')
          this.error = 'Mermaid库未加载'
        }
      } catch (error) {
        console.error('初始化Mermaid失败:', error)
        this.error = error.message
      }
    },

    processMermaidCode(code) {
      if (!code) return ''

      // 处理可能的markdown代码块
      let processedCode = code

      // 处理```mermaid标记的内容
      if (processedCode.includes('```mermaid')) {
        const mermaidMatch = processedCode.match(/```mermaid\s*([\s\S]*?)```/)
        if (mermaidMatch && mermaidMatch[1]) {
          processedCode = mermaidMatch[1].trim()
        }
      }

      // 规范化换行符
      processedCode = processedCode.replace(/\r\n/g, '\n').replace(/\r/g, '\n')

      // 检测图表类型并确保正确声明
      const graphTypePattern =
        /^(graph|flowchart|sequenceDiagram|classDiagram|stateDiagram|erDiagram|gantt|pie|journey|gitGraph)\b/i
      const typeMatch = processedCode.match(graphTypePattern)

      if (!typeMatch) {
        // 无类型声明，默认添加graph TD
        processedCode = 'graph TD\n' + processedCode
      }

      return processedCode
    },

    async renderMermaid() {
      if (this.isDestroyed) return

      if (!this.mermaidCode) {
        console.warn('没有Mermaid代码可渲染')
        this.isLoading = false
        return
      }

      this.error = null

      try {
        // 确保DOM元素存在
        await nextTick()
        if (this.isDestroyed) return

        const renderElement = this.$refs.mermaidRef
        if (!renderElement) {
          console.error('渲染元素不存在')
          this.error = '渲染元素不存在'
          this.isLoading = false
          return
        }

        this.isLoading = true
        await nextTick()
        if (this.isDestroyed) return

        // 清空渲染区域
        renderElement.innerHTML = ''

        // 确保mermaid已加载
        if (typeof window.mermaid === 'undefined') {
          console.error('Mermaid库未加载')
          this.error = 'Mermaid库未加载'
          this.isLoading = false
          return
        }

        // 生成唯一ID
        const uniqueId = `mermaid-${this.id}-${Date.now()}`

        try {
          // 使用mermaid的render API
          const { svg } = await window.mermaid.render(uniqueId, this.mermaidCode)
          if (this.isDestroyed || !renderElement.isConnected) return

          if (svg) {
            renderElement.innerHTML = svg
            this.rendered = true
          } else {
            throw new Error('未获取到SVG')
          }
        } catch (error) {
          console.error('Mermaid API渲染错误:', error)

          // 备用方法：使用DOM渲染
          try {
            // 创建临时div并添加mermaid类
            const tempDiv = document.createElement('div')
            tempDiv.className = 'mermaid'
            tempDiv.textContent = this.mermaidCode

            // 将临时div添加到渲染区域
            renderElement.innerHTML = ''
            renderElement.appendChild(tempDiv)

            // 使用mermaid.run()方法渲染
            await window.mermaid.run({
              nodes: [tempDiv],
            })
            if (this.isDestroyed || !renderElement.isConnected) return

            this.rendered = true
          } catch (backupError) {
            console.error('备用渲染方法也失败:', backupError)
            renderElement.innerHTML = `
              <div class="text-red-500 p-2 border border-red-300 rounded">
                <p class="font-medium">渲染错误</p>
                <p class="text-sm">${backupError.message || '未知错误'}</p>
                <pre class="text-xs mt-2 bg-gray-50 p-1 overflow-auto">${this.mermaidCode}</pre>
              </div>
            `
            this.error = backupError.message || '渲染失败'
          }
        }
      } catch (error) {
        console.error('Mermaid处理失败:', error)
        if (this.$refs.mermaidRef) {
          this.$refs.mermaidRef.innerHTML = `
            <div class="text-red-500 p-2 border border-red-300 rounded">
              <p class="font-medium">处理错误</p>
              <p class="text-sm">${error.message || '未知错误'}</p>
            </div>
          `
        }
        this.error = error.message || '处理失败'
      } finally {
        if (!this.isDestroyed) {
          this.isLoading = false
        }
      }
    },

    copyMermaidCode() {
      if (!this.mermaidCode) return

      try {
        navigator.clipboard
          .writeText(this.mermaidCode)
          .then(() => {
            Message.success('已复制到剪贴板')
          })
          .catch((err) => {
            console.error('剪贴板API错误:', err)
            // 兼容方案
            const textarea = document.createElement('textarea')
            textarea.value = this.mermaidCode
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
    },

    async downloadSvg() {
      try {
        // 等待渲染完成
        await nextTick()

        // 查找SVG元素
        const renderElement = this.$refs.mermaidRef
        if (!renderElement) {
          console.error('找不到图表元素')
          Message.error('找不到图表元素')
          return
        }

        const svgElement = renderElement.querySelector('svg')
        if (!svgElement) {
          // 如果图表尚未渲染，尝试重新渲染
          if (!this.rendered) {
            await this.renderMermaid()

            // 再次检查SVG元素
            const newSvgElement = renderElement.querySelector('svg')
            if (!newSvgElement) {
              console.error('图表渲染失败，无法下载')
              Message.error('图表渲染失败，无法下载')
              return
            }
          } else {
            console.error('未找到SVG元素，无法下载')
            Message.error('未找到SVG元素，无法下载')
            return
          }
        }

        // 获取更新后的SVG元素
        const targetSvg = renderElement.querySelector('svg')
        if (!targetSvg) {
          console.error('未找到SVG元素，无法下载')
          Message.error('未找到SVG元素，无法下载')
          return
        }

        // 克隆SVG以便修改
        const svgClone = targetSvg.cloneNode(true)

        // 设置样式和属性
        const svgData = new XMLSerializer().serializeToString(svgClone)
        const svgBlob = new Blob([svgData], { type: 'image/svg+xml;charset=utf-8' })
        const svgUrl = URL.createObjectURL(svgBlob)

        // 创建下载链接
        const downloadLink = document.createElement('a')
        downloadLink.href = svgUrl
        downloadLink.download = `mermaid-chart-${Date.now()}.svg`
        document.body.appendChild(downloadLink)
        downloadLink.click()
        document.body.removeChild(downloadLink)

        // 释放URL
        URL.revokeObjectURL(svgUrl)

        Message.success('SVG图表已下载')
      } catch (error) {
        console.error('下载SVG失败:', error)
        Message.error('下载SVG失败')
      }
    },
  },
}
</script>

<style module>
.outputMermaid {
  background-color: var(--app-surface);
  width: 100%;
  max-width: 100%;
  padding: 15px;
  border-radius: var(--app-radius);
  border: 1px solid var(--app-border);
  position: relative;
  color: var(--app-text);
}

.outputButton {
  font-size: 12px;
  padding: 2px 8px;
  border-radius: var(--app-radius);
}
</style>
