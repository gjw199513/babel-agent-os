<script setup lang="ts">
import WorkflowHoverHint from '@/components/WorkflowHoverHint.vue'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch, type PropType } from 'vue'
import { useI18n } from 'vue-i18n'
import { Message } from '@arco-design/web-vue'
import { Canvas, FabricImage, Rect, Textbox } from 'fabric/es'
import CompactVariableRow from '@/components/CompactVariableRow.vue'

type ComposerPreset = 'portrait' | 'square' | 'landscape'
type ComposerRole = 'text' | 'image' | 'shape'

type ComposerElement = {
  id: string
  name: string
  role: ComposerRole
  bindingRef?: string
  fallback?: string
}

const { t } = useI18n()
const props = defineProps({
  initialProject: {
    type: Object as PropType<Record<string, any> | null>,
    default: null,
  },
  embedded: {
    type: Boolean,
    default: false,
  },
  variableOptions: {
    type: Array as PropType<Record<string, any>[]>,
    default: () => [],
  },
})
const emits = defineEmits(['save'])

const canvasEl = ref<HTMLCanvasElement>()
const fileInputEl = ref<HTMLInputElement>()
const fabricCanvas = ref<Canvas>()
const selectedObject = ref<any | null>(null)
const zoom = ref(100)
const title = ref(t('imageComposer.defaultTitle'))
const artboardWidth = ref(720)
const artboardHeight = ref(1280)
const artboardBackground = ref('#050505')
const elements = ref<ComposerElement[]>([])
const history = ref<string[]>([])
const historyIndex = ref(-1)
const isRestoring = ref(false)

const selectedElement = computed(() => {
  const id = selectedObject.value?.composerId
  return elements.value.find((element) => element.id === id) ?? null
})
const textSelection = computed(() => selectedObject.value?.type === 'textbox')
const hasSelection = computed(() => Boolean(selectedObject.value))
const boundCount = computed(() => elements.value.filter((element) => element.bindingRef).length)
const previewScale = computed(() => Math.min(1, 220 / artboardWidth.value))
const zoomStyle = computed(() => ({
  width: `${artboardWidth.value * (zoom.value / 100)}px`,
  height: `${artboardHeight.value * (zoom.value / 100)}px`,
}))

const createId = () => `el_${Math.random().toString(36).slice(2, 9)}`
const serializeCanvas = (canvas: Canvas) => {
  return (canvas as any).toJSON([
    'composerId',
    'composerName',
    'composerRole',
    'bindingRef',
    'fallback',
  ])
}

const applyInteractiveControls = (object: any) => {
  object.set({
    selectable: true,
    evented: true,
    hasControls: true,
    hasBorders: true,
    lockMovementX: false,
    lockMovementY: false,
    lockScalingX: false,
    lockScalingY: false,
    lockRotation: false,
    lockScalingFlip: true,
    transparentCorners: false,
    cornerStyle: 'rect',
    cornerSize: 12,
    cornerColor: '#FFFFFF',
    cornerStrokeColor: '#5B5CFF',
    borderColor: '#5B5CFF',
    borderScaleFactor: 1.5,
    padding: 2,
  })
  object.setControlsVisibility?.({
    tl: true,
    tr: true,
    bl: true,
    br: true,
    ml: true,
    mt: true,
    mr: true,
    mb: true,
    mtr: true,
  })
}

const registerObject = (object: any, element: ComposerElement) => {
  object.set({
    composerId: element.id,
    composerName: element.name,
    composerRole: element.role,
    bindingRef: element.bindingRef || '',
    fallback: element.fallback || '',
    objectCaching: false,
  })
  applyInteractiveControls(object)
}

const syncObjectMetadata = (element: ComposerElement) => {
  const canvas = fabricCanvas.value
  if (!canvas) return
  const object = canvas.getObjects().find((item: any) => item.composerId === element.id) as any
  if (!object) return
  object.set({
    composerName: element.name,
    bindingRef: element.bindingRef || '',
    fallback: element.fallback || '',
  })
  canvas.requestRenderAll()
}

const captureHistory = () => {
  const canvas = fabricCanvas.value
  if (!canvas || isRestoring.value) return
  const state = JSON.stringify({
    canvas: serializeCanvas(canvas),
    elements: elements.value,
  })
  if (history.value[historyIndex.value] === state) return
  history.value = history.value.slice(0, historyIndex.value + 1)
  history.value.push(state)
  historyIndex.value = history.value.length - 1
}

const restoreHistory = async (index: number) => {
  const canvas = fabricCanvas.value
  const state = history.value[index]
  if (!canvas || !state) return
  const payload = JSON.parse(state)
  isRestoring.value = true
  elements.value = payload.elements ?? []
  await canvas.loadFromJSON(payload.canvas)
  canvas.getObjects().forEach((object: any) => {
    if (object.composerId) applyInteractiveControls(object)
  })
  canvas.renderAll()
  canvas.discardActiveObject()
  selectedObject.value = null
  historyIndex.value = index
  isRestoring.value = false
}

const bindCanvasEvents = (canvas: Canvas) => {
  canvas.on('selection:created', () => {
    selectedObject.value = canvas.getActiveObject() ?? null
  })
  canvas.on('selection:updated', () => {
    selectedObject.value = canvas.getActiveObject() ?? null
  })
  canvas.on('selection:cleared', () => {
    selectedObject.value = null
  })
  canvas.on('object:modified', captureHistory)
  canvas.on('object:removed', captureHistory)
}

const applyCanvasSize = () => {
  const canvas = fabricCanvas.value
  if (!canvas) return
  const scale = zoom.value / 100
  canvas.setDimensions({
    width: artboardWidth.value * scale,
    height: artboardHeight.value * scale,
  })
  canvas.setViewportTransform([scale, 0, 0, scale, 0, 0])
  canvas.set('backgroundColor', artboardBackground.value)
  canvas.requestRenderAll()
}

const objectToElement = (object: any): ComposerElement => ({
  id: object.composerId || createId(),
  name: object.composerName || object.name || 'element',
  role:
    object.composerRole ||
    (object.type === 'image' ? 'image' : object.type === 'textbox' ? 'text' : 'shape'),
  bindingRef: object.bindingRef || '',
  fallback: object.fallback || object.text || '',
})

const normalizeElementsFromCanvas = () => {
  const canvas = fabricCanvas.value
  if (!canvas) return
  elements.value = canvas
    .getObjects()
    .map((object: any) => objectToElement(object))
    .filter((element) => element.role !== 'shape' || element.name)
  canvas.getObjects().forEach((object: any) => {
    if (object.composerId) applyInteractiveControls(object)
  })
  elements.value.forEach((element) => syncObjectMetadata(element))
}

const loadProjectPayload = async (payload: Record<string, any>) => {
  const canvas = fabricCanvas.value
  if (!canvas) return
  title.value = payload.title ?? title.value
  artboardWidth.value = Number(payload.width ?? artboardWidth.value)
  artboardHeight.value = Number(payload.height ?? artboardHeight.value)
  artboardBackground.value = payload.background ?? artboardBackground.value
  elements.value = payload.elements ?? []
  applyCanvasSize()
  isRestoring.value = true
  if (payload.canvas) {
    await canvas.loadFromJSON(payload.canvas)
  } else {
    canvas.clear()
  }
  normalizeElementsFromCanvas()
  canvas.renderAll()
  isRestoring.value = false
  history.value = []
  historyIndex.value = -1
  captureHistory()
}

const addElement = (object: any, element: ComposerElement) => {
  const canvas = fabricCanvas.value
  if (!canvas) return
  elements.value.push(element)
  registerObject(object, element)
  canvas.add(object)
  canvas.setActiveObject(object)
  canvas.requestRenderAll()
  captureHistory()
}

const addSmartTemplate = () => {
  const canvas = fabricCanvas.value
  if (!canvas) return
  isRestoring.value = true
  canvas.clear()
  elements.value = []
  applyCanvasSize()

  const heroBand = new Rect({
    left: 0,
    top: 0,
    width: artboardWidth.value,
    height: 500,
    fill: '#050505',
    objectCaching: false,
  })
  const imageSlot = new Rect({
    left: 0,
    top: 500,
    width: artboardWidth.value,
    height: 356,
    fill: '#F4F5F9',
    stroke: '#D9DEEA',
    strokeWidth: 0,
    rx: 0,
    ry: 0,
    objectCaching: false,
  })
  const footBand = new Rect({
    left: 0,
    top: 856,
    width: artboardWidth.value,
    height: artboardHeight.value - 856,
    fill: '#050505',
    objectCaching: false,
  })
  const heroElement = { id: createId(), name: 'top_block', role: 'shape' as const, fallback: '' }
  const titleElement = { id: createId(), name: 'title', role: 'text' as const, fallback: '文本' }
  const subtitleElement = {
    id: createId(),
    name: 'book_keyword',
    role: 'text' as const,
    fallback: '文本',
  }
  const imageElement = { id: createId(), name: 'img', role: 'image' as const, fallback: '' }
  const footElement = { id: createId(), name: 'bottom_block', role: 'shape' as const, fallback: '' }
  const titleObject = new Textbox('文本', {
    left: 64,
    top: 84,
    width: 420,
    fill: '#F6D58A',
    fontSize: 54,
    fontWeight: '700',
    fontFamily: 'Noto Sans SC, PingFang SC, sans-serif',
    objectCaching: false,
  })
  const subtitleObject = new Textbox('文本', {
    left: 66,
    top: 175,
    width: 390,
    fill: '#F7F7F7',
    fontSize: 30,
    fontFamily: 'Noto Sans SC, PingFang SC, sans-serif',
    objectCaching: false,
  })
  elements.value.push(heroElement, titleElement, subtitleElement, imageElement, footElement)
  registerObject(heroBand, heroElement)
  registerObject(titleObject, titleElement)
  registerObject(subtitleObject, subtitleElement)
  registerObject(imageSlot, imageElement)
  registerObject(footBand, footElement)
  canvas.add(heroBand, imageSlot, footBand, titleObject, subtitleObject)
  canvas.discardActiveObject()
  canvas.renderAll()
  isRestoring.value = false
  captureHistory()
}

const setPreset = (preset: ComposerPreset) => {
  const sizes: Record<ComposerPreset, { width: number; height: number }> = {
    portrait: { width: 720, height: 1280 },
    square: { width: 1080, height: 1080 },
    landscape: { width: 1280, height: 720 },
  }
  artboardWidth.value = sizes[preset].width
  artboardHeight.value = sizes[preset].height
  applyCanvasSize()
  captureHistory()
}

const addText = (
  name = `text_${elements.value.filter((element) => element.role === 'text').length + 1}`,
) => {
  const element = { id: createId(), name, role: 'text' as const, fallback: '文本' }
  const text = new Textbox('文本', {
    left: 80,
    top: 120 + elements.value.length * 16,
    width: 420,
    fill: '#F6D58A',
    fontSize: 44,
    fontWeight: '700',
    fontFamily: 'Noto Sans SC, PingFang SC, sans-serif',
    objectCaching: false,
  })
  addElement(text, element)
}

const addRectangle = () => {
  const element = {
    id: createId(),
    name: `shape_${elements.value.length + 1}`,
    role: 'shape' as const,
    fallback: '',
  }
  const rect = new Rect({
    left: 96,
    top: 260,
    width: 300,
    height: 180,
    fill: '#FFFFFF',
    opacity: 0.92,
    rx: 10,
    ry: 10,
    objectCaching: false,
  })
  addElement(rect, element)
}

const readFileAsDataURL = (file: File) =>
  new Promise<string>((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result))
    reader.onerror = reject
    reader.readAsDataURL(file)
  })

const addImageFile = async (file: File) => {
  const canvas = fabricCanvas.value
  if (!canvas) return
  const url = await readFileAsDataURL(file)
  const image = await FabricImage.fromURL(url)
  const maxWidth = artboardWidth.value * 0.82
  const maxHeight = artboardHeight.value * 0.42
  const scale = Math.min(
    maxWidth / (image.width || maxWidth),
    maxHeight / (image.height || maxHeight),
    1,
  )
  const element = {
    id: createId(),
    name: `img_${elements.value.filter((item) => item.role === 'image').length + 1}`,
    role: 'image' as const,
    fallback: url,
  }
  image.set({
    left: (artboardWidth.value - (image.width || maxWidth) * scale) / 2,
    top: artboardHeight.value * 0.34,
    scaleX: scale,
    scaleY: scale,
    objectCaching: false,
  })
  addElement(image, element)
}

const onImageInputChange = async (event: Event) => {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  await addImageFile(file)
  input.value = ''
}

const updateSelected = (key: string, value: string | number) => {
  const object = selectedObject.value
  if (!object) return
  object.set(key, value)
  fabricCanvas.value?.requestRenderAll()
  captureHistory()
}

const updateSelectedElement = (patch: Partial<ComposerElement>) => {
  if (!selectedElement.value) return
  Object.assign(selectedElement.value, patch)
  syncObjectMetadata(selectedElement.value)
  captureHistory()
}

const selectedBindingRow = computed<Record<string, any>>({
  get: () => ({
    name: selectedElement.value?.name || '',
    type: 'string',
    valueType: 'ref',
    content: '',
    ref: selectedElement.value?.bindingRef || '',
  }),
  set: (value) => updateSelectedElement({ bindingRef: String(value.ref || '') }),
})

const selectElement = (element: ComposerElement) => {
  const canvas = fabricCanvas.value
  if (!canvas) return
  const object = canvas.getObjects().find((item: any) => item.composerId === element.id)
  if (!object) return
  canvas.setActiveObject(object)
  selectedObject.value = object
  canvas.requestRenderAll()
}

const moveLayer = (direction: 'front' | 'back' | 'forward' | 'backward') => {
  const canvas = fabricCanvas.value
  const object = selectedObject.value
  if (!canvas || !object) return
  if (direction === 'front') canvas.bringObjectToFront(object)
  if (direction === 'back') canvas.sendObjectToBack(object)
  if (direction === 'forward') canvas.bringObjectForward(object)
  if (direction === 'backward') canvas.sendObjectBackwards(object)
  canvas.requestRenderAll()
  captureHistory()
}

const duplicateSelected = async () => {
  const canvas = fabricCanvas.value
  const object = selectedObject.value
  if (!canvas || !object) return
  const clone = await object.clone(['composerRole'])
  const element = {
    id: createId(),
    name: `${object.composerName || 'element'}_copy`,
    role: object.composerRole || 'text',
    fallback: object.text || object.fallback || '',
  }
  clone.set({
    left: (object.left ?? 0) + 24,
    top: (object.top ?? 0) + 24,
  })
  addElement(clone, element)
}

const deleteSelected = () => {
  const canvas = fabricCanvas.value
  const object = selectedObject.value
  if (!canvas || !object) return
  elements.value = elements.value.filter((element) => element.id !== object.composerId)
  canvas.remove(object)
  selectedObject.value = null
  canvas.requestRenderAll()
  captureHistory()
}

const buildProjectPayload = () => {
  const canvas = fabricCanvas.value
  if (!canvas) return {}
  return {
    title: title.value,
    width: artboardWidth.value,
    height: artboardHeight.value,
    background: artboardBackground.value,
    elements: elements.value,
    canvas: serializeCanvas(canvas),
  }
}

const exportPng = () => {
  const canvas = fabricCanvas.value
  if (!canvas) return
  const link = document.createElement('a')
  link.href = canvas.toDataURL({ format: 'png', multiplier: 1 })
  link.download = `${title.value || 'image-composer'}.png`
  link.click()
}

const saveProject = () => {
  emits('save', buildProjectPayload())
  Message.success(t('imageComposer.saveSuccess'))
}

const undo = () => {
  if (historyIndex.value <= 0) return
  restoreHistory(historyIndex.value - 1)
}

const redo = () => {
  if (historyIndex.value >= history.value.length - 1) return
  restoreHistory(historyIndex.value + 1)
}

onMounted(async () => {
  await nextTick()
  if (!canvasEl.value) return
  const canvas = new Canvas(canvasEl.value, {
    preserveObjectStacking: true,
    backgroundColor: artboardBackground.value,
    controlsAboveOverlay: true,
    enableRetinaScaling: false,
  })
  fabricCanvas.value = canvas
  bindCanvasEvents(canvas)
  applyCanvasSize()
  if (props.initialProject?.canvas) {
    await loadProjectPayload(props.initialProject)
  } else {
    addSmartTemplate()
  }
})

watch(zoom, () => {
  applyCanvasSize()
})

onBeforeUnmount(() => {
  fabricCanvas.value?.dispose()
})
</script>

<template>
  <div class="image-composer h-full min-h-0 overflow-hidden">
    <div class="composer-shell">
      <main class="stage-panel">
        <div class="topbar app-panel">
          <div class="topbar-title">
            <a-avatar shape="square" :size="28" class="composer-avatar">
              <icon-image />
            </a-avatar>
            <div class="min-w-0">
              <div class="font-semibold truncate">{{ title }}</div>
              <div class="text-[12px] text-gray-500">
                绑定 {{ boundCount }} 个参数，输出 data 图片
              </div>
            </div>
          </div>
          <a-space>
            <WorkflowHoverHint content="撤销">
              <a-button :disabled="historyIndex <= 0" @click="undo"
                ><template #icon><icon-undo /></template
              ></a-button>
            </WorkflowHoverHint>
            <WorkflowHoverHint content="重做">
              <a-button :disabled="historyIndex >= history.length - 1" @click="redo"
                ><template #icon><icon-redo /></template
              ></a-button>
            </WorkflowHoverHint>
            <a-divider direction="vertical" />
            <a-button :disabled="!hasSelection" @click="duplicateSelected">
              <template #icon><icon-copy /></template>
            </a-button>
            <a-button :disabled="!hasSelection" status="danger" @click="deleteSelected">
              <template #icon><icon-delete /></template>
            </a-button>
          </a-space>
          <a-space>
            <a-slider v-model="zoom" class="zoom-slider" :min="35" :max="140" :step="5" />
            <div class="zoom-value">{{ zoom }}%</div>
          </a-space>
        </div>

        <div class="stage-scroll">
          <div class="artboard-wrap" :style="zoomStyle">
            <canvas ref="canvasEl" />
          </div>
        </div>
      </main>

      <aside class="right-panel app-panel">
        <div class="panel-head">
          <div>
            <div class="panel-title">图片排版</div>
            <div class="panel-subtitle">引用上游参数替换文本和图片</div>
          </div>
          <a-button type="primary" @click="saveProject">
            <template #icon><icon-save /></template>
            保存
          </a-button>
        </div>

        <div class="panel-section">
          <div class="section-label">元素设置</div>
          <div class="element-list">
            <button
              v-for="element in elements"
              :key="element.id"
              class="element-item"
              :class="{ active: selectedElement?.id === element.id }"
              @click="selectElement(element)"
            >
              <span class="element-icon">
                <icon-font-colors v-if="element.role === 'text'" />
                <icon-image v-else-if="element.role === 'image'" />
                <icon-border v-else />
              </span>
              <span class="min-w-0 flex-1">
                <span class="block truncate font-medium">{{ element.name }}</span>
                <span class="block truncate text-[11px] text-gray-500">
                  {{
                    element.bindingRef
                      ? `引用 ${element.bindingRef.split('/')[1]}`
                      : '未绑定，使用默认值'
                  }}
                </span>
              </span>
            </button>
          </div>
        </div>

        <div class="panel-section" v-if="selectedElement">
          <div class="section-label">当前元素</div>
          <a-space direction="vertical" fill>
            <a-input
              :model-value="selectedElement.name"
              placeholder="元素名"
              @update:model-value="(value) => updateSelectedElement({ name: String(value) })"
            />
            <CompactVariableRow
              v-model="selectedBindingRow"
              variant="reference-only"
              :reference-options="props.variableOptions"
              :show-type="false"
              :show-mode="false"
              :show-delete="false"
              name-field="name"
              mode-field="valueType"
              type-field="type"
              literal-field="content"
              ref-field="ref"
            />
            <a-input
              :model-value="selectedElement.fallback"
              placeholder="默认值"
              @update:model-value="(value) => updateSelectedElement({ fallback: String(value) })"
            />
          </a-space>
        </div>

        <div class="panel-section" v-if="selectedObject">
          <div class="section-label">样式</div>
          <a-space direction="vertical" fill>
            <a-input
              :model-value="selectedObject.fill"
              @update:model-value="(value) => updateSelected('fill', String(value))"
            >
              <template #prefix>颜色</template>
            </a-input>
            <a-slider
              v-if="textSelection"
              :model-value="Number(selectedObject.fontSize || 32)"
              :min="12"
              :max="120"
              :step="1"
              show-input
              @change="(value) => updateSelected('fontSize', Number(value))"
            />
            <a-space fill>
              <a-button :disabled="!hasSelection" @click="moveLayer('front')">
                <template #icon><icon-to-top /></template>
              </a-button>
              <a-button :disabled="!hasSelection" @click="moveLayer('forward')">
                <template #icon><icon-arrow-up /></template>
              </a-button>
              <a-button :disabled="!hasSelection" @click="moveLayer('backward')">
                <template #icon><icon-arrow-down /></template>
              </a-button>
              <a-button :disabled="!hasSelection" @click="moveLayer('back')">
                <template #icon><icon-to-bottom /></template>
              </a-button>
            </a-space>
          </a-space>
        </div>

        <div class="panel-section">
          <div class="section-label">快速添加</div>
          <div class="quick-actions">
            <a-button @click="addText('title')"
              ><template #icon><icon-font-colors /></template>标题</a-button
            >
            <a-button @click="addText()"
              ><template #icon><icon-font-colors /></template>文本</a-button
            >
            <a-button @click="fileInputEl?.click()"
              ><template #icon><icon-image /></template>图片</a-button
            >
            <a-button @click="addRectangle"
              ><template #icon><icon-border /></template>色块</a-button
            >
          </div>
          <input
            ref="fileInputEl"
            class="hidden-input"
            type="file"
            accept="image/*"
            @change="onImageInputChange"
          />
        </div>

        <div class="panel-section">
          <div class="section-label">画布</div>
          <a-space direction="vertical" fill>
            <a-input v-model="title" placeholder="画板名称" />
            <a-radio-group
              type="button"
              default-value="portrait"
              @change="(value) => setPreset(value as ComposerPreset)"
            >
              <a-radio value="portrait">竖版</a-radio>
              <a-radio value="square">方图</a-radio>
              <a-radio value="landscape">横版</a-radio>
            </a-radio-group>
            <a-input v-model="artboardBackground" @change="applyCanvasSize">
              <template #prefix>背景</template>
            </a-input>
            <a-button @click="addSmartTemplate">套用默认排版</a-button>
          </a-space>
        </div>

        <div class="panel-section">
          <div class="section-label">输出</div>
          <div class="preview-card">
            <div
              class="preview-board"
              :style="{
                width: `${artboardWidth * previewScale}px`,
                height: `${artboardHeight * previewScale}px`,
                background: artboardBackground,
              }"
            />
            <div class="text-xs text-gray-500">
              运行后输出 <span class="font-semibold text-gray-700">data</span> 图片
            </div>
          </div>
          <a-button long @click="exportPng">
            <template #icon><icon-download /></template>
            下载图片
          </a-button>
        </div>
      </aside>
    </div>
  </div>
</template>

<style scoped>
.image-composer {
  color: var(--app-text);
}

.composer-shell {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 360px;
  gap: 12px;
  height: 100%;
  min-height: 0;
}

.right-panel,
.topbar {
  border: 1px solid var(--app-border);
}

.right-panel {
  min-height: 0;
  overflow-y: auto;
  padding: 14px;
  background:
    linear-gradient(180deg, rgba(248, 250, 252, 0.95), rgba(255, 255, 255, 0.98)),
    var(--app-surface);
}

.panel-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 14px;
  border-bottom: 1px solid var(--app-border);
}

.panel-title {
  color: #1f2937;
  font-size: 16px;
  font-weight: 800;
}

.panel-subtitle {
  margin-top: 3px;
  color: var(--app-text-muted);
  font-size: 12px;
}

.panel-section {
  padding: 14px 0;
  border-bottom: 1px solid var(--app-border);
}

.panel-section:last-child {
  border-bottom: 0;
}

.section-label {
  margin-bottom: 10px;
  color: #4b5563;
  font-size: 12px;
  font-weight: 800;
}

.stage-panel {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
}

.topbar {
  display: grid;
  grid-template-columns: minmax(220px, 1fr) auto minmax(180px, 260px);
  align-items: center;
  gap: 12px;
  padding: 10px 12px;
  background: var(--app-surface);
}

.topbar-title {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.composer-avatar {
  background: linear-gradient(135deg, #ff4fb8, #625bff);
}

.stage-scroll {
  position: relative;
  flex: 1;
  min-height: 0;
  overflow: auto;
  padding: 28px;
  background:
    linear-gradient(to right, rgba(93, 99, 239, 0.08) 1px, transparent 1px),
    linear-gradient(to bottom, rgba(93, 99, 239, 0.08) 1px, transparent 1px), #f5f6fb;
  background-size: 24px 24px;
}

.artboard-wrap {
  margin: 0 auto;
  transform-origin: top center;
  box-shadow: 0 18px 60px rgba(15, 23, 42, 0.16);
  transition: transform 0.16s ease;
}

.artboard-wrap :deep(.canvas-container) {
  outline: 1px solid #5b5cff;
  background: var(--app-surface);
}

.zoom-slider {
  width: 150px;
}

.zoom-value {
  min-width: 46px;
  color: var(--app-text-muted);
  font-variant-numeric: tabular-nums;
  text-align: right;
}

.element-list,
.quick-actions {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.element-item {
  display: flex;
  width: 100%;
  align-items: center;
  gap: 10px;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  padding: 9px 10px;
  background: #fff;
  color: #374151;
  text-align: left;
  transition:
    border-color 0.15s ease,
    box-shadow 0.15s ease,
    transform 0.15s ease;
}

.element-item:hover,
.element-item.active {
  border-color: #6366f1;
  box-shadow: 0 8px 20px rgba(99, 102, 241, 0.12);
}

.element-item.active {
  transform: translateY(-1px);
}

.element-icon {
  display: flex;
  width: 28px;
  height: 28px;
  align-items: center;
  justify-content: center;
  border-radius: 8px;
  background: #eef2ff;
  color: #4f46e5;
  flex-shrink: 0;
}

.preview-card {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
}

.preview-board {
  max-width: 110px;
  border: 1px solid #e5e7eb;
  border-radius: 6px;
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.12);
}

.hidden-input {
  display: none;
}

@media (max-width: 1180px) {
  .composer-shell {
    grid-template-columns: minmax(0, 1fr);
  }

  .right-panel {
    display: none;
  }

  .topbar {
    grid-template-columns: 1fr;
  }
}
</style>
