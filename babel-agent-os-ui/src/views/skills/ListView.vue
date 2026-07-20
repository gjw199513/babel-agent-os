<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Message, Modal } from '@arco-design/web-vue'
import MarkdownIt from 'markdown-it'
import hljs from 'highlight.js/lib/common'
import 'github-markdown-css/github-markdown-light.css'
import 'highlight.js/styles/github-dark.css'
import moment from 'moment'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import type { Skill, SkillFile, SkillReference, SkillVersion } from '@/models/skill'
import {
  archiveSkill,
  commitSkillVersion,
  getSkill,
  getSkillDiff,
  getSkillVersions,
  getSkills,
  openSkillFolder,
  rollbackSkillVersion,
  saveSkillDraft,
  scanSkillLlm,
  scanSkillStatic,
  setDefaultSkillVersion,
  updateSkill,
  uploadSkill,
} from '@/services/skill'
import WorkbenchListToolbar from '@/components/workbench/WorkbenchListToolbar.vue'
import WorkbenchAssetCard from '@/components/workbench/WorkbenchAssetCard.vue'
import WorkbenchAddCard from '@/components/workbench/WorkbenchAddCard.vue'
import WorkbenchListHeader from '@/components/workbench/WorkbenchListHeader.vue'

const { t, locale } = useI18n()
const route = useRoute()
const router = useRouter()
const isDetailRoute = computed(() => Boolean(route.params.skill_id))
const loading = ref(false)
const detailLoading = ref(false)
const actionLoading = ref(false)
const skills = ref<Skill[]>([])
const selectedCategoryId = ref('')
const toolbarRef = ref<InstanceType<typeof WorkbenchListToolbar>>()
const categoryAssetIds = ref<string[] | null>(null)
const visibleSkills = computed(() => categoryAssetIds.value === null ? skills.value : skills.value.filter((item) => categoryAssetIds.value?.includes(item.id)))
const setCategoryFilter = (assetIds: string[] | null) => { categoryAssetIds.value = assetIds }
const openSkillInNewTab = (skillId: string) => {
  const { href } = router.resolve({ name: 'skills-detail', params: { skill_id: skillId } })
  window.open(href, '_blank', 'noopener,noreferrer')
}
const current = ref<Skill | null>(null)
const versions = ref<SkillVersion[]>([])
const selectedSkillId = ref('')
const selectedFile = ref('SKILL.md')
const editorContent = ref('')
const commitMessage = ref('')
const displayName = ref('')
const uploadName = ref('')
const searchWord = ref('')
const uploadInput = ref<HTMLInputElement>()
const folderInput = ref<HTMLInputElement>()
const diffDrawerVisible = ref(false)
const diffLoading = ref(false)
const diffFromVersionId = ref('')
const diffToVersionId = ref('')
const diffMarkdown = ref('')
const riskDetailVisible = ref(false)
const riskFileVisible = ref(false)
const focusedFinding = ref<Record<string, any> | null>(null)
const focusedLine = ref(0)
const selectedFileUrl = ref('')
const hoveredFilePath = ref('')
const filePathTooltipPosition = ref({ left: 12, top: 12 })
const expandedPaths = ref<Set<string>>(new Set())
const descriptionExpanded = ref(false)
const openPanels = ref<Set<string>>(new Set(['security', 'versions']))
const markdownRenderer = new MarkdownIt({ html: false, linkify: true, typographer: true, breaks: true })

type FileTreeNode = {
  path: string
  name: string
  isFolder: boolean
  file?: SkillFile
  children?: Map<string, FileTreeNode>
}

const fileMap = computed(() => new Map((current.value?.draft_files || []).map((file) => [file.path, file])))
const selectedFileRecord = computed(() => fileMap.value.get(selectedFile.value))
const selectedFileExtension = computed(() => {
  const name = selectedFile.value.toLowerCase()
  const extension = name.split('.').pop() || ''
  return extension === name ? '' : extension
})
const selectedFileKind = computed(() => {
  const extension = selectedFileExtension.value
  if (['md', 'markdown', 'mdx'].includes(extension) || selectedFile.value === 'SKILL.md') return 'markdown'
  if (['json', 'yaml', 'yml', 'toml', 'xml'].includes(extension)) return 'structured'
  if (['js', 'jsx', 'ts', 'tsx', 'vue', 'html', 'htm', 'css', 'scss', 'less', 'py', 'go', 'rs', 'java', 'kt', 'c', 'h', 'cpp', 'cc', 'cxx', 'swift', 'rb', 'php', 'sh', 'bash', 'zsh', 'sql'].includes(extension)) return 'code'
  if (['png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp', 'svg', 'ico'].includes(extension)) return 'image'
  if (['mp4', 'webm', 'ogg', 'mov', 'm4v', 'avi'].includes(extension)) return 'video'
  if (['mp3', 'wav', 'flac', 'aac', 'm4a'].includes(extension)) return 'audio'
  if (['txt', 'csv', 'tsv', 'log', 'env', 'ini', 'conf', 'properties'].includes(extension) || !extension) return 'text'
  return 'binary'
})
const selectedFileTypeLabel = computed(() => {
  const labels: Record<string, string> = {
    audio: t('skillManager.audioFile'),
    binary: t('skillManager.binaryFile'),
    code: t('skillManager.codeFile'),
    image: t('skillManager.imageFile'),
    markdown: t('skillManager.markdownFile'),
    structured: t('skillManager.structuredFile'),
    text: t('skillManager.textFile'),
    video: t('skillManager.videoFile'),
  }
  return labels[selectedFileKind.value] || t('skillManager.binaryFile')
})
const selectedFileText = computed(() => {
  if (!['markdown', 'structured', 'code', 'text'].includes(selectedFileKind.value)) return ''
  const source = decodeFile(selectedFileRecord.value)
  if (selectedFileKind.value !== 'structured' || !selectedFileExtension.value || !['json'].includes(selectedFileExtension.value)) return source
  try {
    return JSON.stringify(JSON.parse(source), null, 2)
  } catch {
    return source
  }
})
const selectedFileLines = computed(() => selectedFileText.value.split(/\r?\n/))
const renderedSelectedMarkdown = computed(() => markdownRenderer.render(selectedFileText.value || ''))
const selectedFileLanguage = computed(() => {
  const languages: Record<string, string> = {
    bash: 'bash', c: 'c', cc: 'cpp', cpp: 'cpp', css: 'css', cxx: 'cpp', go: 'go', h: 'c', html: 'xml', htm: 'xml', java: 'java', js: 'javascript', jsx: 'javascript', json: 'json', kt: 'kotlin', less: 'less', php: 'php', py: 'python', rb: 'ruby', rs: 'rust', scss: 'scss', sh: 'bash', sql: 'sql', swift: 'swift', ts: 'typescript', tsx: 'typescript', vue: 'xml', xml: 'xml', yaml: 'yaml', yml: 'yaml', zsh: 'bash',
  }
  return languages[selectedFileExtension.value] || ''
})
const highlightedSelectedCode = computed(() => {
  if (!selectedFileText.value) return ''
  try {
    if (selectedFileLanguage.value && hljs.getLanguage(selectedFileLanguage.value)) {
      return hljs.highlight(selectedFileText.value, { language: selectedFileLanguage.value }).value
    }
    return hljs.highlightAuto(selectedFileText.value).value
  } catch {
    return selectedFileText.value
  }
})
const selectedFileMimeType = computed(() => {
  const mimeTypes: Record<string, string> = {
    aac: 'audio/aac', avi: 'video/x-msvideo', bmp: 'image/bmp', flac: 'audio/flac', gif: 'image/gif', ico: 'image/x-icon', jpeg: 'image/jpeg', jpg: 'image/jpeg', m4a: 'audio/mp4', m4v: 'video/mp4', mov: 'video/quicktime', mp3: 'audio/mpeg', mp4: 'video/mp4', png: 'image/png', svg: 'image/svg+xml', wav: 'audio/wav', webm: 'video/webm', webp: 'image/webp',
  }
  return mimeTypes[selectedFileExtension.value] || 'application/octet-stream'
})
const focusedFilePath = computed(() => {
  const sourcePath = String(focusedFinding.value?.file || '').replaceAll('\\', '/')
  if (!sourcePath) return ''
  if (fileMap.value.has(sourcePath)) return sourcePath
  return Array.from(fileMap.value.keys()).find((path) => sourcePath.endsWith('/' + path)) || sourcePath
})
const focusedFileRecord = computed(() => fileMap.value.get(focusedFilePath.value))
const focusedFileLines = computed(() => decodeFile(focusedFileRecord.value).split(/\r?\n/))
const treeNodes = computed(() => {
  const root = new Map<string, FileTreeNode>()
  for (const file of current.value?.draft_files || []) {
    const parts = file.path.split('/')
    let children = root
    let path = ''
    parts.forEach((part, index) => {
      path = path ? path + '/' + part : part
      const isFolder = index < parts.length - 1
      let node = children.get(part)
      if (!node) {
        node = {
          path,
          name: part,
          isFolder,
          file: isFolder ? undefined : file,
          children: isFolder ? new Map<string, FileTreeNode>() : undefined,
        }
        children.set(part, node)
      }
      if (isFolder) children = node.children!
    })
  }
  const flattened: Array<FileTreeNode & { depth: number }> = []
  const visit = (children: Map<string, FileTreeNode>, depth: number) => {
    const nodes = Array.from(children.values()).sort((left, right) => {
      if (left.isFolder !== right.isFolder) return left.isFolder ? -1 : 1
      return left.name.localeCompare(right.name)
    })
    nodes.forEach((node) => {
      flattened.push({ ...node, depth })
      if (node.isFolder && expandedPaths.value.has(node.path)) visit(node.children!, depth + 1)
    })
  }
  visit(root, 0)
  return flattened
})
const allFolderPaths = computed(() => {
  const paths = new Set<string>()
  for (const file of current.value?.draft_files || []) {
    const parts = file.path.split('/')
    let path = ''
    parts.slice(0, -1).forEach((part) => {
      path = path ? path + '/' + part : part
      paths.add(path)
    })
  }
  return paths
})
const defaultVersion = computed(() => versions.value.find((version) => version.is_default))
const references = computed<SkillReference[]>(() => current.value?.references || [])
const staticFindings = computed(() => current.value?.static_scan_report?.findings || [])
const llmFindings = computed(() => current.value?.llm_scan_report?.findings || [])
const allFindings = computed(() => [
  ...staticFindings.value.map((finding: Record<string, any>) => ({ ...finding, source: 'static' })),
  ...llmFindings.value.map((finding: Record<string, any>) => ({ ...finding, source: 'llm' })),
])
const riskLevel = computed(() => {
  const levels = [current.value?.static_scan_report?.risk_level, current.value?.llm_scan_report?.risk_level]
  if (levels.includes('critical')) return 'critical'
  if (levels.includes('high')) return 'high'
  if (levels.includes('medium')) return 'medium'
  if (levels.includes('low')) return 'low'
  return 'none'
})
const riskScore = computed(() => Math.max(current.value?.static_scan_report?.risk_score || 0, current.value?.llm_scan_report?.risk_score || 0))
const decodeFile = (file?: SkillFile) => {
  if (!file) return ''
  return new TextDecoder().decode(Uint8Array.from(atob(file.content), (char) => char.charCodeAt(0)))
}

const revokeSelectedFileUrl = () => {
  if (selectedFileUrl.value.startsWith('blob:')) URL.revokeObjectURL(selectedFileUrl.value)
  selectedFileUrl.value = ''
}

const refreshSelectedFileUrl = () => {
  revokeSelectedFileUrl()
  if (!selectedFileRecord.value || !['image', 'video', 'audio'].includes(selectedFileKind.value)) return
  const bytes = Uint8Array.from(atob(selectedFileRecord.value.content), (char) => char.charCodeAt(0))
  selectedFileUrl.value = URL.createObjectURL(new Blob([bytes], { type: selectedFileMimeType.value }))
}

watch([selectedFileRecord, selectedFileKind], refreshSelectedFileUrl, { immediate: true })
onBeforeUnmount(revokeSelectedFileUrl)

const formatFileSize = (size: number) => {
  if (size < 1024) return size + ' B'
  if (size < 1024 * 1024) return (size / 1024).toFixed(1) + ' KB'
  return (size / (1024 * 1024)).toFixed(1) + ' MB'
}

const showFilePathTooltip = (event: MouseEvent | FocusEvent, path: string) => {
  const target = event.currentTarget as HTMLElement | null
  if (!target) return
  const rect = target.getBoundingClientRect()
  const tooltipWidth = 360
  const left = Math.min(rect.right + 10, window.innerWidth - tooltipWidth - 12)
  const top = Math.max(12, Math.min(rect.top + rect.height / 2, window.innerHeight - 12))
  filePathTooltipPosition.value = { left: Math.max(12, left), top }
  hoveredFilePath.value = path
}

const hideFilePathTooltip = () => {
  hoveredFilePath.value = ''
}

const expandSkillFolders = (files: SkillFile[]) => {
  const paths = new Set<string>()
  files.forEach((file) => {
    const parts = file.path.split('/')
    let path = ''
    parts.slice(0, -1).forEach((part) => {
      path = path ? path + '/' + part : part
      paths.add(path)
    })
  })
  expandedPaths.value = paths
}

const toggleFolder = (path: string) => {
  const next = new Set(expandedPaths.value)
  if (next.has(path)) next.delete(path)
  else next.add(path)
  expandedPaths.value = next
}

const expandAllFolders = () => {
  expandedPaths.value = new Set(allFolderPaths.value)
}

const collapseAllFolders = () => {
  expandedPaths.value = new Set()
}

const togglePanel = (panel: string) => {
  const next = new Set(openPanels.value)
  if (next.has(panel)) next.delete(panel)
  else next.add(panel)
  openPanels.value = next
}

const formatVersionTime = (timestamp: number) => moment(timestamp * 1000).format('YYYY-MM-DD HH:mm')
const parentVersionLabel = (versionId: string | null) => {
  if (!versionId) return ''
  const version = versions.value.find((item) => item.id === versionId)
  return version ? `v${version.version_number}` : versionId.slice(0, 8)
}
const statusLabel = (status: Skill['status']) =>
  status === 'archived' ? t('skillManager.statusArchived') : t('skillManager.statusDraft')
const statusColor = (status: Skill['status']) => (status === 'archived' ? 'gray' : 'blue')
const workspaceLabel = (status: Skill['working_tree_status']) => {
  if (status === 'external_modified') return t('skillManager.workspaceExternalModified')
  if (status === 'unavailable') return t('skillManager.workspaceUnavailable')
  if (status === 'invalid') return t('skillManager.workspaceInvalid')
  return t('skillManager.workspaceSynced')
}
const workspaceColor = (status: Skill['working_tree_status']) => {
  if (status === 'external_modified') return 'orange'
  if (status === 'unavailable' || status === 'invalid') return 'red'
  return 'green'
}
const riskLabel = (risk: string) => {
  if (risk === 'critical') return t('skillManager.riskCritical')
  if (risk === 'high') return t('skillManager.riskHigh')
  if (risk === 'medium') return t('skillManager.riskMedium')
  if (risk === 'low') return t('skillManager.riskLow')
  return t('skillManager.riskNone')
}
const riskColor = (risk: string) => (risk === 'critical' || risk === 'high' ? 'red' : risk === 'medium' ? 'orange' : risk === 'low' ? 'green' : 'gray')
const severityLabel = (severity: string) => {
  if (severity === 'critical') return t('skillManager.riskCritical')
  if (severity === 'high') return t('skillManager.riskHigh')
  if (severity === 'medium') return t('skillManager.riskMedium')
  return t('skillManager.riskLow')
}
const severityColor = (severity: string) => (severity === 'critical' || severity === 'high' ? 'red' : severity === 'medium' ? 'orange' : 'blue')
const openRiskDetails = () => {
  if (allFindings.value.length) riskDetailVisible.value = true
}
const focusRiskFinding = async (finding: Record<string, any>) => {
  focusedFinding.value = finding
  const requestedLine = Math.max(Number(finding.line) || Number(finding.location?.start_line) || 1, 1)
  focusedLine.value = requestedLine
  const path = focusedFilePath.value
  if (path && fileMap.value.has(path)) {
    const next = new Set(expandedPaths.value)
    const parts = path.split('/')
    let folder = ''
    parts.slice(0, -1).forEach((part) => {
      folder = folder ? folder + '/' + part : part
      next.add(folder)
    })
    expandedPaths.value = next
    onFileSelect(path)
    focusedLine.value = Math.min(requestedLine, focusedFileLines.value.length)
  }
  riskDetailVisible.value = false
  riskFileVisible.value = true
  await nextTick()
  document.querySelector(`[data-risk-line="${focusedLine.value}"]`)?.scrollIntoView({ block: 'center', behavior: 'smooth' })
}

const reloadSkills = async () => {
  loading.value = true
  try {
    const response = await getSkills({
      current_page: 1,
      page_size: 50,
      search_word: searchWord.value,
    })
    skills.value = response.data.list
    if (isDetailRoute.value) {
      await selectSkill(String(route.params.skill_id || ''))
    } else {
      selectedSkillId.value = ''
      current.value = null
      versions.value = []
    }
  } finally {
    loading.value = false
  }
}

const selectSkill = async (id: string) => {
  if (!id) return
  selectedSkillId.value = id
  detailLoading.value = true
  try {
    const [detail, history] = await Promise.all([getSkill(id), getSkillVersions(id)])
    current.value = detail.data
    versions.value = history.data
    displayName.value = detail.data.display_name
    selectedFile.value = 'SKILL.md'
    editorContent.value = decodeFile(detail.data.draft_files.find((file) => file.path === 'SKILL.md'))
    expandSkillFolders(detail.data.draft_files)
  } finally {
    detailLoading.value = false
  }
}

const onFileSelect = (path: string) => {
  selectedFile.value = path
  editorContent.value = decodeFile(fileMap.value.get(path))
}

const saveDraftContent = async (showMessage = true) => {
  if (!current.value || selectedFile.value !== 'SKILL.md') return
  let confirmReferencedUpdate = false
  if (current.value.references?.length) {
    const confirmed = await new Promise<boolean>((resolve) => Modal.confirm({
      title: '该 Skill 已被对话服务引用',
      content: '修改只会更新资产源文件，不会覆盖任何对话服务副本；引用服务会看到来源已有更新。是否继续？',
      onOk: () => resolve(true),
      onCancel: () => resolve(false),
    }))
    if (!confirmed) return
    confirmReferencedUpdate = true
  }
  actionLoading.value = true
  try {
    const files = current.value.draft_files.map((file) =>
      file.path === 'SKILL.md'
        ? { ...file, content: btoa(unescape(encodeURIComponent(editorContent.value))), encoding: 'base64' }
        : file,
    )
    const response = await saveSkillDraft(current.value.id, files, confirmReferencedUpdate)
    current.value = response.data
    if (showMessage) Message.success(t('skillManager.saveDraftSuccess'))
  } finally {
    actionLoading.value = false
  }
}

const commit = async () => {
  if (!current.value) return
  await saveDraftContent(false)
  actionLoading.value = true
  try {
    await commitSkillVersion(current.value.id, commitMessage.value, Boolean(current.value.references?.length))
    commitMessage.value = ''
    await selectSkill(current.value.id)
    await reloadSkills()
    Message.success(t('skillManager.commitSuccess'))
  } finally {
    actionLoading.value = false
  }
}

const openUpload = () => uploadInput.value?.click()
const openFolder = () => folderInput.value?.click()

const confirmLlmScan = () => new Promise<boolean>((resolve) => {
  Modal.confirm({
    title: t('skillManager.llmConfirmTitle'),
    content: t('skillManager.llmConfirmContent'),
    okText: t('skillManager.llmConfirmOk'),
    cancelText: t('common.cancel'),
    onOk: () => resolve(true),
    onCancel: () => resolve(false),
  })
})

const onUploadChange = async (event: Event) => {
  const input = event.target as HTMLInputElement
  const files = Array.from(input.files || [])
  if (!files.length) return
  const primary = files.find((file) => file.name.toLowerCase().endsWith('.zip')) || files.find((file) => file.name === 'SKILL.md') || files[0]
  const runLlm = await confirmLlmScan()
  const requestedName = uploadName.value
  try {
    const response = await uploadSkill(primary, files, requestedName, runLlm, locale.value)
    uploadName.value = ''
    await reloadSkills()
    if (!isDetailRoute.value) openSkillInNewTab(response.data.id)
    else await selectSkill(response.data.id)
    Message.success(t('skillManager.uploadSuccess'))
  } finally {
    input.value = ''
  }
}

const rename = async () => {
  if (!current.value || !displayName.value.trim()) return
  const response = await updateSkill(current.value.id, { display_name: displayName.value.trim() })
  current.value = response.data
  await reloadSkills()
  Message.success(t('skillManager.renameSuccess'))
}

const revealCurrentFolder = async () => {
  if (!current.value) return
  actionLoading.value = true
  try {
    const response = await openSkillFolder(current.value.id)
    current.value.workspace_path = response.data.path
    Message.success(`${t('skillManager.openFolderSuccess')}: ${response.data.path}`)
  } finally {
    actionLoading.value = false
  }
}

const setDefault = async (version: SkillVersion) => {
  if (!current.value) return
  await setDefaultSkillVersion(current.value.id, version.id)
  await selectSkill(current.value.id)
  await reloadSkills()
  Message.success(t('skillManager.defaultSuccess'))
}

const rollback = async (version: SkillVersion) => {
  if (!current.value) return
  Modal.warning({
    title: t('skillManager.rollbackTitle'),
    content: t('skillManager.rollbackContent', { version: version.version_number }),
    okText: t('skillManager.rollbackConfirm'),
    cancelText: t('common.cancel'),
    onOk: async () => {
      actionLoading.value = true
      try {
        await rollbackSkillVersion(current.value!.id, version.id)
        await selectSkill(current.value!.id)
        await reloadSkills()
        Message.success(t('skillManager.rollbackSuccess'))
      } finally {
        actionLoading.value = false
      }
    },
  })
}

const archive = async () => {
  if (!current.value) return
  Modal.warning({
    title: t('skillManager.archiveTitle'),
    content: t('skillManager.archiveContent'),
    onOk: async () => {
      await archiveSkill(current.value!.id, Boolean(current.value!.references?.length))
      selectedSkillId.value = ''
      current.value = null
      versions.value = []
      await reloadSkills()
      Message.success(t('skillManager.archiveSuccess'))
    },
  })
}

const runStatic = async () => {
  if (!current.value) return
  const response = await scanSkillStatic(current.value.id)
  current.value = response.data
  await reloadSkills()
}

const runLlm = async () => {
  if (!current.value || !(await confirmLlmScan())) return
  const response = await scanSkillLlm(current.value.id, locale.value)
  current.value = response.data
  await reloadSkills()
}

const openDiffDrawer = async () => {
  if (!current.value || versions.value.length < 2) return
  diffFromVersionId.value = versions.value[1].id
  diffToVersionId.value = versions.value[0].id
  diffDrawerVisible.value = true
  await loadDiff()
}

const loadDiff = async () => {
  if (!current.value || !diffFromVersionId.value || !diffToVersionId.value) return
  diffLoading.value = true
  try {
    const response = await getSkillDiff(current.value.id, diffFromVersionId.value, diffToVersionId.value)
    const skillMd = response.data.files.find((file: { path: string; markdown_diff?: string }) => file.path === 'SKILL.md')
    diffMarkdown.value = skillMd?.markdown_diff || t('skillManager.noMarkdownDiff')
  } finally {
    diffLoading.value = false
  }
}

onMounted(reloadSkills)

watch(
  () => route.params.skill_id,
  async (skillId) => {
    if (skillId) await reloadSkills()
  },
)
</script>

<template>
  <div :class="['skill-manager-page flex h-full min-h-0 w-full', { 'workbench-list-page': !isDetailRoute, 'skill-manager-page--detail': isDetailRoute }]">
    <div
      class="skill-file-path-tooltip"
      :class="{ 'skill-file-path-tooltip--visible': hoveredFilePath }"
      :style="{ left: `${filePathTooltipPosition.left}px`, top: `${filePathTooltipPosition.top}px` }"
      aria-hidden="true"
    >
      {{ hoveredFilePath }}
    </div>
    <aside v-if="!isDetailRoute" class="skill-library-panel flex min-w-0 flex-1 flex-col">
      <WorkbenchListHeader
        :title="t('skillManager.title')"
        :description="t('skillManager.subtitle')"
        :eyebrow="t('nav.assets')"
        icon="icon-tool"
      >
        <template #actions>
          <a-dropdown trigger="click">
            <a-button type="primary" size="small">
              <template #icon><icon-upload /></template>
              {{ t('skillManager.upload') }}
            </a-button>
            <template #content>
              <a-doption @click="openUpload">{{ t('skillManager.uploadFile') }}</a-doption>
              <a-doption @click="openFolder">{{ t('skillManager.uploadFolder') }}</a-doption>
            </template>
          </a-dropdown>
          <input ref="uploadInput" type="file" class="hidden" multiple @change="onUploadChange" />
          <input ref="folderInput" type="file" class="hidden" multiple webkitdirectory @change="onUploadChange" />
        </template>
      </WorkbenchListHeader>
      <WorkbenchListToolbar
        ref="toolbarRef"
        v-model="selectedCategoryId"
        :assets="skills.map((item) => ({ id: item.id, name: item.display_name }))"
        asset-type="skill"
        :search-value="searchWord"
        :search-placeholder="t('skillManager.searchPlaceholder')"
        :empty="visibleSkills.length === 0"
        @update:search-value="searchWord = $event"
        @search="reloadSkills"
        @filter="setCategoryFilter"
      />

      <a-spin :loading="loading" class="workbench-list-content">
        <div class="skill-card-grid workbench-list-grid">
          <WorkbenchAssetCard
            v-for="item in visibleSkills"
            :key="item.id"
            :name="item.display_name"
            :description="item.description || item.original_name || t('skillManager.noDescription')"
            :meta="`${t('skillManager.versionCount', { count: item.version_count })} · ${t('skillManager.referenceCount', { count: item.references?.length || 0 })}`"
            :status="statusLabel(item.status)"
            :status-color="statusColor(item.status)"
            open-mode="new-tab"
            @open="openSkillInNewTab(item.id)"
          >
            <template #footer>
              <a-tag size="small" :color="riskColor(item.static_risk_level || 'none')">{{ riskLabel(item.static_risk_level || 'none') }}</a-tag>
            </template>
          </WorkbenchAssetCard>
          <WorkbenchAddCard
            v-if="selectedCategoryId"
            title="添加 Skill"
            @click="toolbarRef?.openCategoryContentPicker()"
          />
        </div>
        <a-empty v-if="!loading && visibleSkills.length === 0 && !selectedCategoryId" class="mt-12" :description="t('skillManager.empty')" />
      </a-spin>
    </aside>

    <main v-if="isDetailRoute" class="min-w-0 flex-1 overflow-hidden">
      <a-spin :loading="detailLoading" class="h-full w-full min-w-0">
        <div v-if="current" class="flex h-full min-h-0 w-full min-w-0 flex-col">
          <div class="border-b border-gray-200 bg-white px-6 py-5">
            <div class="flex items-start justify-between gap-6">
              <div class="min-w-0">
                <div class="flex items-center gap-2">
                  <div class="truncate text-lg font-medium text-gray-900">{{ current.display_name }}</div>
                  <a-tag :color="statusColor(current.status)">{{ statusLabel(current.status) }}</a-tag>
                  <button v-if="allFindings.length" type="button" class="rounded-full" @click.stop="openRiskDetails">
                    <a-tag :color="riskColor(riskLevel)" class="cursor-pointer">{{ riskLabel(riskLevel) }}</a-tag>
                  </button>
                  <a-tag v-else :color="riskColor(riskLevel)">{{ riskLabel(riskLevel) }}</a-tag>
                  <a-tag :color="workspaceColor(current.working_tree_status)">
                    {{ workspaceLabel(current.working_tree_status) }}
                  </a-tag>
                </div>
                <div class="mt-2 max-w-4xl text-xs leading-5 text-gray-500">
                  <div :class="descriptionExpanded ? '' : 'line-clamp-2'">
                    {{ current.description || t('skillManager.noDescription') }}
                  </div>
                  <a-button
                    v-if="(current.description || '').length > 180"
                    type="text"
                    size="mini"
                    class="mt-1 !px-0"
                    @click="descriptionExpanded = !descriptionExpanded"
                  >
                    {{ descriptionExpanded ? t('skillManager.showLess') : t('skillManager.showMore') }}
                  </a-button>
                  <span v-if="current.original_name" class="ml-2">{{ t('skillManager.originalName', { name: current.original_name }) }}</span>
                  <a-tooltip :content="current.workspace_path || current.storage_prefix">
                    <div class="mt-2 flex min-w-0 max-w-4xl items-center gap-1.5 text-[11px] text-gray-400">
                      <icon-folder class="shrink-0 text-amber-500" />
                      <span class="shrink-0">{{ t('skillManager.currentPath') }}:</span>
                      <span class="truncate font-mono">{{ current.workspace_path || current.storage_prefix }}</span>
                    </div>
                  </a-tooltip>
                  <div class="mt-3 flex max-w-md items-center gap-2">
                    <a-input
                      v-model="displayName"
                      size="small"
                      class="min-w-0 flex-1"
                      :placeholder="t('skillManager.renamePlaceholder')"
                      @press-enter="rename"
                    />
                    <a-button type="text" size="small" @click="rename">
                      <template #icon><icon-edit /></template>
                      {{ t('skillManager.renameAction') }}
                    </a-button>
                  </div>
                </div>
                <div class="mt-4 flex flex-wrap items-center gap-3 text-xs text-gray-500">
                  <div class="rounded-md bg-gray-100 px-3 py-1.5">{{ t('skillManager.versionCount', { count: current.version_count }) }}</div>
                  <div class="rounded-md bg-gray-100 px-3 py-1.5">{{ t('skillManager.fileCount', { count: current.draft_files.length }) }}</div>
                  <div v-if="defaultVersion" class="rounded-md bg-emerald-50 px-3 py-1.5 text-emerald-700">
                    {{ t('skillManager.defaultVersionShort', { version: defaultVersion.version_number }) }}
                  </div>
                  <div v-if="allFindings.length" class="rounded-md bg-amber-50 px-3 py-1.5 text-amber-700">
                    {{ t('skillManager.findingCount', { count: allFindings.length }) }}
                  </div>
                </div>
              </div>
              <div class="flex shrink-0 items-center gap-2">
                <a-button
                  type="primary"
                  size="small"
                  :disabled="current.working_tree_status === 'unavailable' || current.working_tree_status === 'invalid'"
                  :loading="actionLoading"
                  @click="revealCurrentFolder"
                >
                  <template #icon><icon-folder /></template>
                  {{ t('skillManager.openFolder') }}
                </a-button>
                <a-button size="small" :disabled="!defaultVersion" :href="'/api/skills/' + current.id + '/export'" target="_blank">
                  <template #icon><icon-download /></template>
                  {{ t('skillManager.export') }}
                </a-button>
                <a-dropdown trigger="click">
                  <a-button type="text" size="small">
                    <template #icon><icon-more /></template>
                    {{ t('skillManager.moreActions') }}
                  </a-button>
                  <template #content>
                    <a-doption @click="archive">
                      <template #icon><icon-archive /></template>
                      {{ t('skillManager.archive') }}
                    </a-doption>
                  </template>
                </a-dropdown>
              </div>
            </div>
          </div>

          <a-alert
            v-if="current.working_tree_status === 'external_modified'"
            type="warning"
            class="!rounded-none !border-x-0"
          >
            {{ t('skillManager.workspaceExternalHint') }}
          </a-alert>
          <a-alert
            v-else-if="current.working_tree_status === 'unavailable' || current.working_tree_status === 'invalid'"
            type="error"
            class="!rounded-none !border-x-0"
          >
            {{ workspaceLabel(current.working_tree_status) }}
          </a-alert>

          <div class="grid min-h-0 w-full min-w-0 flex-1 grid-cols-[minmax(640px,1fr)_minmax(360px,28vw)]">
            <section class="flex min-h-0 flex-col border-r border-gray-200 bg-white">
              <div class="flex items-center justify-between border-b border-gray-200 px-6 py-3">
                <div>
                  <div class="text-sm font-medium text-gray-900">{{ t('skillManager.draft') }}</div>
                  <div class="mt-1 text-xs text-gray-500">{{ t('skillManager.draftHint') }}</div>
                </div>
                <a-space>
                  <a-button :disabled="current.working_tree_status === 'unavailable' || current.working_tree_status === 'invalid'" :loading="actionLoading" @click="saveDraftContent()">{{ t('skillManager.saveDraft') }}</a-button>
                  <a-button type="primary" :disabled="current.working_tree_status === 'unavailable' || current.working_tree_status === 'invalid'" :loading="actionLoading" @click="commit">{{ t('skillManager.commitVersion') }}</a-button>
                </a-space>
              </div>
              <div class="grid min-h-0 flex-1 grid-cols-[240px_minmax(0,1fr)]">
                <div class="min-h-0 overflow-auto border-r border-gray-200 bg-gray-50 px-3 py-4">
                  <div class="mb-3 flex items-center justify-between gap-2 px-2">
                    <div class="text-xs font-semibold uppercase tracking-[0.12em] text-gray-500">{{ t('skillManager.files') }}</div>
                    <a-dropdown trigger="click">
                      <a-button type="text" size="mini"><icon-more /></a-button>
                      <template #content>
                        <a-doption @click="expandAllFolders">{{ t('skillManager.expandAll') }}</a-doption>
                        <a-doption @click="collapseAllFolders">{{ t('skillManager.collapseAll') }}</a-doption>
                      </template>
                    </a-dropdown>
                  </div>
                  <button
                    v-for="node in treeNodes"
                    :key="node.path"
                    type="button"
                    class="mb-1 flex w-full items-center gap-2 rounded-md py-2 pr-2 text-left text-xs transition hover:bg-gray-100"
                    :class="!node.isFolder && selectedFile === node.path ? 'bg-white text-blue-700 shadow-sm' : 'text-gray-600'"
                    :style="{ paddingLeft: (12 + node.depth * 16) + 'px' }"
                    :aria-label="node.path"
                    @mouseenter="showFilePathTooltip($event, node.path)"
                    @mouseleave="hideFilePathTooltip"
                    @focus="showFilePathTooltip($event, node.path)"
                    @blur="hideFilePathTooltip"
                    @click="node.isFolder ? toggleFolder(node.path) : onFileSelect(node.path)"
                  >
                    <span class="w-3 shrink-0 text-center text-gray-400">{{ node.isFolder ? (expandedPaths.has(node.path) ? '▾' : '›') : '' }}</span>
                    <icon-folder v-if="node.isFolder" class="shrink-0 text-amber-500" />
                    <icon-file v-else class="shrink-0 text-gray-400" />
                    <span class="min-w-0 flex-1 truncate">{{ node.name }}</span>
                    <span v-if="!node.isFolder && node.file" class="shrink-0 text-[10px] text-gray-400">{{ formatFileSize(node.file.size) }}</span>
                  </button>
                </div>
                <div class="min-h-0 p-4">
                  <div class="mb-3 flex items-center justify-between">
                    <div
                      class="min-w-0 flex-1 truncate text-sm font-medium text-gray-900"
                      :aria-label="selectedFile"
                      @mouseenter="showFilePathTooltip($event, selectedFile)"
                      @mouseleave="hideFilePathTooltip"
                    >
                      {{ selectedFile }}
                    </div>
                    <a-tag size="small">{{ selectedFileTypeLabel }}</a-tag>
                  </div>
                  <a-textarea
                    v-if="selectedFile === 'SKILL.md'"
                    v-model="editorContent"
                    class="h-full font-mono text-sm"
                    :auto-size="false"
                    :placeholder="t('skillManager.editorPlaceholder')"
                  />
                  <article
                    v-else-if="selectedFileKind === 'markdown'"
                    class="markdown-body h-full overflow-auto rounded-lg border border-gray-200 bg-white p-6"
                    v-html="renderedSelectedMarkdown"
                  />
                  <div v-else-if="selectedFileKind === 'image'" class="flex h-full items-center justify-center overflow-auto rounded-lg border border-gray-200 bg-slate-950/5 p-4">
                    <a-image :src="selectedFileUrl" fit="contain" class="max-h-full max-w-full" />
                  </div>
                  <div v-else-if="selectedFileKind === 'video'" class="flex h-full items-center justify-center overflow-auto rounded-lg border border-gray-200 bg-slate-950 p-4">
                    <video :src="selectedFileUrl" controls playsinline class="max-h-full max-w-full rounded-lg bg-black" />
                  </div>
                  <div v-else-if="selectedFileKind === 'audio'" class="flex h-full items-center justify-center overflow-auto rounded-lg border border-gray-200 bg-slate-50 p-6">
                    <div class="w-full max-w-xl rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
                      <div class="flex items-center gap-3">
                        <div class="flex h-10 w-10 items-center justify-center rounded-full bg-blue-50 text-blue-600"><icon-file-audio /></div>
                        <div class="min-w-0">
                          <div class="truncate text-sm font-medium text-gray-900">{{ selectedFile }}</div>
                          <div class="mt-1 text-xs text-gray-500">{{ t('skillManager.audioPreview') }}</div>
                        </div>
                      </div>
                      <audio :src="selectedFileUrl" controls class="mt-5 w-full" />
                    </div>
                  </div>
                  <div v-else-if="selectedFileKind === 'code'" class="h-full overflow-auto rounded-lg border border-slate-700 bg-slate-950 p-4">
                    <div class="mb-3 flex items-center justify-between gap-3 text-[11px] uppercase tracking-[0.12em] text-slate-400">
                      <span>{{ t('skillManager.codePreview') }}</span>
                      <span>{{ selectedFileLanguage || selectedFileExtension }}</span>
                    </div>
                    <pre class="m-0 whitespace-pre-wrap break-words font-mono text-xs leading-6 text-slate-100"><code v-html="highlightedSelectedCode" /></pre>
                  </div>
                  <div v-else-if="selectedFileKind === 'structured' || selectedFileKind === 'text'" class="h-full overflow-auto rounded-lg border border-gray-200 bg-gray-50 py-3">
                    <div class="mb-2 flex items-center justify-between px-4 text-[11px] uppercase tracking-[0.12em] text-gray-400">
                      <span>{{ selectedFileKind === 'structured' ? t('skillManager.structuredPreview') : t('skillManager.textPreview') }}</span>
                      <span>{{ selectedFileExtension || 'text' }}</span>
                    </div>
                    <div v-for="(line, index) in selectedFileLines" :key="index" class="flex min-w-max px-4 py-0.5 font-mono text-xs leading-6 text-gray-700">
                      <span class="mr-4 w-10 select-none text-right text-gray-400">{{ index + 1 }}</span>
                      <code>{{ line || ' ' }}</code>
                    </div>
                  </div>
                  <div v-else class="flex h-full items-center justify-center rounded-lg border border-dashed border-gray-300 bg-gray-50 p-8 text-center">
                    <div>
                      <icon-file class="text-3xl text-gray-400" />
                      <div class="mt-3 text-sm font-medium text-gray-700">{{ t('skillManager.binaryPreview') }}</div>
                      <div class="mt-1 text-xs text-gray-500">{{ formatFileSize(selectedFileRecord?.size || 0) }}</div>
                    </div>
                  </div>
                </div>
              </div>
              <div class="border-t border-gray-200 bg-gray-50 px-6 py-3">
                <a-input v-model="commitMessage" :placeholder="t('skillManager.commitPlaceholder')" allow-clear />
              </div>
            </section>

            <aside class="min-h-0 overflow-auto bg-gray-50">
              <div class="border-b border-gray-200 bg-white">
                <button type="button" class="flex w-full items-center justify-between px-5 py-3 text-left hover:bg-gray-50" @click="togglePanel('references')">
                  <span class="flex items-center gap-2 text-sm font-medium text-gray-900">
                    <span class="text-gray-400">{{ openPanels.has('references') ? '−' : '+' }}</span>
                    {{ t('skillManager.references') }}
                  </span>
                  <a-tag size="small">{{ references.length }}</a-tag>
                </button>
                <div v-if="openPanels.has('references')" class="px-5 pb-4">
                  <div v-if="references.length" class="space-y-2">
                    <div v-for="reference in references" :key="reference.id" class="rounded-md border border-gray-200 bg-gray-50 px-3 py-2">
                      <div class="text-xs font-medium text-gray-800">{{ reference.name }}</div>
                      <div class="mt-1 text-xs text-gray-500">{{ reference.type }}</div>
                    </div>
                  </div>
                  <div v-else class="pt-2 text-center text-xs text-gray-400">{{ t('skillManager.noReferences') }}</div>
                </div>
              </div>
              <div class="border-b border-gray-200 bg-white">
                <div role="button" tabindex="0" class="flex w-full cursor-pointer items-center justify-between px-5 py-3 text-left hover:bg-gray-50" @click="togglePanel('security')" @keydown.enter="togglePanel('security')">
                  <span class="flex items-center gap-2 text-sm font-medium text-gray-900">
                    <span class="text-gray-400">{{ openPanels.has('security') ? '−' : '+' }}</span>
                    {{ t('skillManager.security') }}
                  </span>
                  <button v-if="allFindings.length" type="button" class="rounded-full" @click.stop="openRiskDetails">
                    <a-tag size="small" :color="riskColor(riskLevel)" class="cursor-pointer">{{ riskLabel(riskLevel) }}</a-tag>
                  </button>
                  <a-tag v-else size="small" :color="riskColor(riskLevel)">{{ riskLabel(riskLevel) }}</a-tag>
                </div>
                <div v-if="openPanels.has('security')" class="px-5 pb-4">
                  <div class="flex flex-wrap gap-2 pb-3">
                    <a-button size="small" :loading="actionLoading" @click="runStatic">{{ t('skillManager.staticScan') }}</a-button>
                    <a-button size="small" :loading="actionLoading" @click="runLlm">{{ t('skillManager.llmScan') }}</a-button>
                  </div>
                  <div class="space-y-2 text-xs text-gray-500">
                    <div class="flex items-center justify-between"><span>{{ t('skillManager.staticScanStatus') }}</span><span>{{ current.static_scan_status }}</span></div>
                    <div class="flex items-center justify-between"><span>{{ t('skillManager.llmScanStatus') }}</span><span>{{ current.llm_scan_status }}</span></div>
                    <div v-if="current.llm_report_language" class="flex items-center justify-between"><span>{{ t('skillManager.reportLanguage') }}</span><span>{{ current.llm_report_language }}</span></div>
                  </div>
                  <a-alert v-if="allFindings.length" type="warning" class="mt-3">
                    <div class="flex items-center justify-between gap-3">
                      <span>{{ current.static_scan_report.recommendation || current.llm_scan_report.recommendation }}</span>
                      <a-button type="text" size="mini" class="shrink-0 !px-1" @click="openRiskDetails">
                        {{ t('skillManager.viewFindings') }}
                      </a-button>
                    </div>
                  </a-alert>
                  <a-alert v-else type="success" class="mt-3">{{ t('skillManager.noStaticFindings') }}</a-alert>
                </div>
              </div>
              <div class="border-b border-gray-200 bg-white">
                <div role="button" tabindex="0" class="flex w-full cursor-pointer items-center justify-between px-5 py-3 text-left hover:bg-gray-50" @click="togglePanel('versions')" @keydown.enter="togglePanel('versions')">
                  <span class="flex items-center gap-2 text-sm font-medium text-gray-900">
                    <span class="text-gray-400">{{ openPanels.has('versions') ? '−' : '+' }}</span>
                    {{ t('skillManager.versions') }}
                  </span>
                  <a-space>
                    <a-tag size="small">{{ versions.length }}</a-tag>
                    <a-button size="mini" :disabled="versions.length < 2" @click.stop="openDiffDrawer">
                      <template #icon><icon-code /></template>
                      {{ t('skillManager.diff') }}
                    </a-button>
                  </a-space>
                </div>
                <div v-if="openPanels.has('versions')" class="space-y-3 px-5 pb-4">
                  <div class="text-xs text-gray-500">{{ t('skillManager.versionHint') }}</div>
                  <div v-for="version in versions" :key="version.id" class="rounded-lg border border-gray-200 bg-gray-50 p-3">
                    <div class="flex items-center justify-between">
                      <div class="font-medium text-gray-900">v{{ version.version_number }}</div>
                      <a-tag v-if="version.is_default" color="green">{{ t('skillManager.defaultVersion') }}</a-tag>
                    </div>
                    <div class="mt-2 line-clamp-2 text-xs leading-5 text-gray-500">{{ version.commit_message || t('skillManager.noCommitMessage') }}</div>
                    <div class="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-gray-500">
                      <span>{{ t('skillManager.changedFileCount', { count: version.changed_file_count }) }}</span>
                      <span v-if="version.parent_version_id">{{ t('skillManager.parentVersion', { version: parentVersionLabel(version.parent_version_id) }) }}</span>
                    </div>
                    <div class="mt-3 flex items-center justify-between text-xs text-gray-400">
                      <span>{{ formatVersionTime(version.created_at) }}</span>
                      <span class="flex items-center gap-2">
                        <a :href="'/api/skills/' + current.id + '/versions/' + version.id + '/export'" target="_blank" class="text-blue-600 hover:text-blue-700">{{ t('skillManager.export') }}</a>
                        <a-button v-if="!version.is_default" type="text" size="mini" @click="setDefault(version)">{{ t('skillManager.setDefault') }}</a-button>
                        <a-button type="text" size="mini" @click="rollback(version)">{{ t('skillManager.rollback') }}</a-button>
                      </span>
                    </div>
                  </div>
                  <div v-if="versions.length === 0" class="pt-2 text-center text-xs text-gray-400">{{ t('skillManager.emptyVersions') }}</div>
                </div>
              </div>
            </aside>
          </div>
        </div>

        <div v-else class="flex h-full items-center justify-center">
          <a-empty :description="t('skillManager.emptySelect')">
            <a-button type="primary" @click="openUpload">{{ t('skillManager.upload') }}</a-button>
          </a-empty>
        </div>
      </a-spin>
    </main>

    <a-drawer v-if="isDetailRoute" v-model:visible="diffDrawerVisible" :title="t('skillManager.diff')" width="900px" unmount-on-close>
      <div class="flex h-full min-h-0 flex-col gap-4">
        <div class="flex flex-wrap items-center gap-3">
          <a-select v-model="diffFromVersionId" class="w-40" :placeholder="t('skillManager.diffFrom')" @change="loadDiff">
            <a-option v-for="version in versions" :key="version.id" :value="version.id">v{{ version.version_number }}</a-option>
          </a-select>
          <span class="text-gray-400">→</span>
          <a-select v-model="diffToVersionId" class="w-40" :placeholder="t('skillManager.diffTo')" @change="loadDiff">
            <a-option v-for="version in versions" :key="version.id" :value="version.id">v{{ version.version_number }}</a-option>
          </a-select>
        </div>
        <a-spin :loading="diffLoading" class="min-h-0 flex-1">
          <pre class="h-full overflow-auto whitespace-pre-wrap break-words rounded-lg border border-gray-200 bg-gray-50 p-5 font-mono text-xs leading-6">{{ diffMarkdown }}</pre>
        </a-spin>
      </div>
    </a-drawer>

    <a-drawer v-if="isDetailRoute" v-model:visible="riskDetailVisible" :title="t('skillManager.riskDetails')" width="560px" unmount-on-close>
      <div class="space-y-4">
        <div class="flex flex-wrap items-center gap-2">
          <a-tag :color="riskColor(riskLevel)">{{ riskLabel(riskLevel) }}</a-tag>
          <span class="text-xs text-gray-500">
            {{ t('skillManager.riskScore', { score: riskScore }) }}
          </span>
          <span class="text-xs text-gray-400">{{ t('skillManager.findingCount', { count: allFindings.length }) }}</span>
        </div>
        <a-alert v-if="current?.static_scan_report?.recommendation" type="warning">
          {{ current.static_scan_report.recommendation }}
        </a-alert>
        <div v-if="allFindings.length" class="space-y-3">
          <div v-for="(finding, index) in allFindings" :key="`${finding.file || 'skill'}-${finding.line || 0}-${index}`" class="rounded-xl border border-gray-200 bg-gray-50 p-4">
            <div class="flex items-start justify-between gap-3">
              <div class="flex min-w-0 items-center gap-2">
                <a-tag size="small" :color="severityColor(finding.severity)">{{ severityLabel(finding.severity) }}</a-tag>
                <span class="truncate text-sm font-medium text-gray-900">{{ finding.kind || finding.category || t('skillManager.securityFinding') }}</span>
              </div>
              <a-tag size="small" :color="finding.source === 'llm' ? 'purple' : 'blue'">
                {{ finding.source === 'llm' ? t('skillManager.llmFinding') : t('skillManager.staticFinding') }}
              </a-tag>
            </div>
            <div class="mt-3 text-sm leading-6 text-gray-700">{{ finding.message || finding.kind }}</div>
            <button
              v-if="finding.file"
              type="button"
              class="mt-2 flex w-full items-center justify-between gap-3 rounded-lg border border-blue-100 bg-blue-50/60 px-3 py-2 text-left text-xs text-blue-700 transition hover:border-blue-200 hover:bg-blue-50"
              @click="focusRiskFinding(finding)"
            >
              <span class="min-w-0 truncate">
                {{ finding.file }}<span v-if="finding.line"> · {{ t('skillManager.lineNumber', { line: finding.line }) }}</span>
              </span>
              <span class="shrink-0 text-blue-500">→</span>
            </button>
            <div v-if="finding.recommendation" class="mt-3 rounded-lg border border-amber-100 bg-amber-50 px-3 py-2 text-xs leading-5 text-amber-800">
              {{ finding.recommendation }}
            </div>
          </div>
        </div>
        <a-empty v-else :description="t('skillManager.noRiskDetails')" />
      </div>
    </a-drawer>

    <a-drawer
      v-if="isDetailRoute"
      v-model:visible="riskFileVisible"
      :title="focusedFilePath || focusedFinding?.file || t('skillManager.filePreview')"
      width="760px"
      unmount-on-close
    >
      <div v-if="focusedFinding" class="flex h-full min-h-0 flex-col gap-4">
        <div class="flex flex-wrap items-center gap-2">
          <a-tag :color="severityColor(focusedFinding.severity)">{{ severityLabel(focusedFinding.severity) }}</a-tag>
          <span class="text-xs text-gray-500">
            {{ focusedFilePath || focusedFinding.file }}<span v-if="focusedLine"> · {{ t('skillManager.lineNumber', { line: focusedLine }) }}</span>
          </span>
        </div>
        <a-alert type="warning">{{ focusedFinding.message || focusedFinding.kind }}</a-alert>
        <div v-if="focusedFileRecord" class="min-h-0 flex-1 overflow-auto rounded-lg border border-gray-200 bg-[#fbfbfc] py-2 font-mono text-xs">
          <div
            v-for="(line, index) in focusedFileLines"
            :key="index"
            :data-risk-line="index + 1"
            class="flex min-w-max px-4 py-0.5 leading-6"
            :class="index + 1 === focusedLine ? 'bg-amber-100 text-amber-950' : 'text-gray-700'"
          >
            <span class="mr-4 w-10 select-none text-right text-gray-400">{{ index + 1 }}</span>
            <code>{{ line || ' ' }}</code>
          </div>
        </div>
        <a-alert v-else type="info">{{ t('skillManager.fileNotInSnapshot') }}</a-alert>
        <div class="text-xs text-gray-500">{{ t('skillManager.locationPreview') }}</div>
      </div>
    </a-drawer>
  </div>
</template>

<style scoped>
.skill-file-path-tooltip {
  position: fixed;
  z-index: 3000;
  width: max-content;
  max-width: 360px;
  padding: 7px 10px;
  border: 1px solid rgb(55 65 81);
  border-radius: 6px;
  color: white;
  background: rgb(31 41 55);
  box-shadow: 0 8px 18px rgb(15 23 42 / 18%);
  font-size: 12px;
  font-weight: 400;
  line-height: 18px;
  overflow-wrap: anywhere;
  pointer-events: none;
  opacity: 0;
  visibility: hidden;
  transform: translateY(-50%) translateX(-2px);
  transition: opacity 120ms ease, transform 120ms ease, visibility 120ms ease;
}

.skill-file-path-tooltip--visible {
  opacity: 1;
  visibility: visible;
  transform: translateY(-50%) translateX(0);
}

.skill-manager-page :deep(.arco-spin),
.skill-manager-page :deep(.arco-spin-children) {
  width: 100%;
  height: 100%;
  min-width: 0;
}

.skill-card-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 20px;
}

.skill-asset-card {
  display: flex;
  min-height: 184px;
  flex-direction: column;
  gap: 9px;
  padding: 14px;
  border: 1px solid color-mix(in srgb, var(--app-primary) 12%, var(--app-border));
  border-radius: 14px;
  background: var(--app-surface);
  color: var(--app-text);
  text-align: left;
  cursor: pointer;
  box-shadow: 0 6px 18px rgb(15 23 42 / 4%);
  transition: border-color 160ms ease, box-shadow 160ms ease, transform 160ms ease;
}

.skill-asset-card:hover,
.skill-asset-card--active {
  border-color: color-mix(in srgb, var(--app-primary) 48%, var(--app-border));
  box-shadow: 0 12px 24px rgb(15 23 42 / 9%);
  transform: translateY(-1px);
}

.skill-asset-card__top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 8px;
}

.skill-asset-card__name {
  overflow: hidden;
  font-size: 14px;
  font-weight: 700;
  line-height: 20px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.skill-asset-card__description {
  display: -webkit-box;
  overflow: hidden;
  color: var(--app-text-muted);
  font-size: 12px;
  line-height: 18px;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.skill-asset-card__meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 10px;
  margin-top: auto;
  color: var(--app-text-subtle);
  font-size: 11px;
}

@media (max-width: 1280px) {
  .skill-card-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 900px) {
  .skill-card-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
