// 导入所有图标组件
import IconFileZip from './IconFileZip.vue'
import IconFileAudio from './IconFileAudio.vue'
import IconVideoCamera from './IconVideoCamera.vue'
import IconFile from './IconFile.vue'
import IconImage from './IconImage.vue'
import IconCodeBlock from './IconCodeBlock.vue'
import IconDelete from './IconDelete.vue'
import IconUpload from './IconUpload.vue'
import IconExclamationCircle from './IconExclamationCircle.vue'
import IconFlowChart from './IconFlowChart.vue'

// 其他现有图标
import IconFlowChartFull from './IconFlowChartFull.vue'
import IconMerge from './IconMerge.vue'
import IconEmpty from './IconEmpty.vue'
import IconChatServiceFull from './IconChatServiceFull.vue'
import IconToolFull from './IconToolFull.vue'
import IconOpenApiFull from './IconOpenApiFull.vue'
import IconOpenApi from './IconOpenApi.vue'
import IconTool from './IconTool.vue'
import IconChatService from './IconChatService.vue'
import IconSpaceFull from './IconSpaceFull.vue'
import IconHomeFull from './IconHomeFull.vue'
import IconHome from './IconHome.vue'
import IconSpace from './IconSpace.vue'

// 导出图标组件，方便按需导入
export {
  IconFileZip,
  IconFileAudio,
  IconVideoCamera,
  IconFile,
  IconImage,
  IconCodeBlock,
  IconDelete,
  IconUpload,
  IconExclamationCircle,
  IconFlowChart,
  IconFlowChartFull,
  IconMerge,
  IconEmpty,
  IconChatServiceFull,
  IconToolFull,
  IconOpenApiFull,
  IconOpenApi,
  IconTool,
  IconChatService,
  IconSpaceFull,
  IconHomeFull,
  IconHome,
  IconSpace,
}

// 注册所有图标组件
export default {
  install(app) {
    // Arco 已经全局注册了 icon-delete、icon-file 等标准图标。
    // 不要再用同名自定义组件覆盖它们：Arco 图标使用 1em 跟随按钮尺寸，
    // 而旧自定义 SVG 多数默认为 24px，会把 mini 图标按钮撑得过大。
    app.component('icon-file-zip', IconFileZip)
    app.component('icon-flow-chart', IconFlowChart)
    app.component('icon-flow-chart-full', IconFlowChartFull)
    app.component('icon-merge', IconMerge)
    app.component('icon-chat-service-full', IconChatServiceFull)
    app.component('icon-tool-full', IconToolFull)
    app.component('icon-openapi-full', IconOpenApiFull)
    app.component('icon-openapi', IconOpenApi)
    app.component('icon-chat-service', IconChatService)
    app.component('icon-space-full', IconSpaceFull)
    app.component('icon-home-full', IconHomeFull)
    app.component('icon-space', IconSpace)

    // 仍保留旧自定义图标供特殊视觉场景显式使用，但必须通过
    // babel-icon-* 命名空间调用，避免再与组件库同名。
    app.component('babel-icon-file-audio', IconFileAudio)
    app.component('babel-icon-video-camera', IconVideoCamera)
    app.component('babel-icon-file', IconFile)
    app.component('babel-icon-image', IconImage)
    app.component('babel-icon-code-block', IconCodeBlock)
    app.component('babel-icon-delete', IconDelete)
    app.component('babel-icon-upload', IconUpload)
    app.component('babel-icon-exclamation-circle', IconExclamationCircle)
    app.component('babel-icon-empty', IconEmpty)
    app.component('babel-icon-tool', IconTool)
    app.component('babel-icon-home', IconHome)
  },
}
