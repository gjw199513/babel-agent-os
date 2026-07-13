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
  IconSpace
}

// 注册所有图标组件
export default {
  install(app) {
    app.component('icon-file-zip', IconFileZip)
    app.component('icon-file-audio', IconFileAudio)
    app.component('icon-video-camera', IconVideoCamera)
    app.component('icon-file', IconFile)
    app.component('icon-image', IconImage)
    app.component('icon-code-block', IconCodeBlock)
    app.component('icon-delete', IconDelete)
    app.component('icon-upload', IconUpload)
    app.component('icon-exclamation-circle', IconExclamationCircle)
    app.component('icon-flow-chart', IconFlowChart)
    app.component('icon-flow-chart-full', IconFlowChartFull)
    app.component('icon-merge', IconMerge)
    app.component('icon-empty', IconEmpty)
    app.component('icon-chat-service-full', IconChatServiceFull)
    app.component('icon-tool-full', IconToolFull)
    app.component('icon-openapi-full', IconOpenApiFull)
    app.component('icon-openapi', IconOpenApi)
    app.component('icon-tool', IconTool)
    app.component('icon-chat-service', IconChatService)
    app.component('icon-space-full', IconSpaceFull)
    app.component('icon-home-full', IconHomeFull)
    app.component('icon-home', IconHome)
    app.component('icon-space', IconSpace)
  }
}