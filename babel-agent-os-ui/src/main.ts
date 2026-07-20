import { createApp } from 'vue'

import { createPinia } from 'pinia'
import ArcoVue from '@arco-design/web-vue'
import ArcoVueIcon from '@arco-design/web-vue/es/icon'
import { MotionPlugin } from '@vueuse/motion'
import mermaid from 'mermaid'

import App from '@/App.vue'
import router from '@/router'
import CustomIcons from '@/components/icons'

import '@arco-design/web-vue/dist/arco.css'
import '@/assets/styles/main.css'
import '@/assets/styles/theme.css'
import '@/assets/styles/workbench-list.css'
import { i18n } from '@/i18n'

const appTitle = import.meta.env.VITE_TITLE || '巴别塔Babel Agent OS'
const appDescription = import.meta.env.VITE_DESCRIPTION || 'Ai/Agent应用开发平台'

document.title = `${appTitle}-${appDescription}`
document.querySelector('meta[name="description"]')?.setAttribute('content', appDescription)

// 初始化mermaid全局配置
mermaid.initialize({
  startOnLoad: true,
  theme: 'default',
  securityLevel: 'loose',
  fontFamily: 'Arial, sans-serif',
  flowchart: {
    htmlLabels: true,
    curve: 'linear',
    useMaxWidth: false
  }
})

// 确保mermaid全局可用
window.mermaid = mermaid

const app = createApp(App)

app.use(createPinia())
app.use(router)
app.use(i18n)
app.use(ArcoVue)
app.use(ArcoVueIcon)
app.use(MotionPlugin)
app.use(CustomIcons) // 注册自定义图标组件

app.mount('#app')
