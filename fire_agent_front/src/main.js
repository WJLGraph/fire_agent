/**
 * Vue 应用入口 — 注册全局插件并挂载根组件
 * - Pinia（状态管理，备用）
 * - Vue Router（单路由，/ 指向 map.vue）
 * - Element Plus（中文语言包）
 * 底部 patch：修复 Canvas getContext willReadFrequently，兼容 OpenLayers 导出
 */
import '@/style/common.css'
import { createApp } from 'vue'
import { createPinia } from 'pinia'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import '@/style/gis-theme.css'
import '@/style/theme-v2.css'
import '@/style/qt.css'
import '@/style/markdown.css'
// 全局精修层：统一过渡节奏、中性抬升、弹层入场与 up-* 工具类，必须最后加载以接管同特异性规则
import '@/style/ui-polish.css'
// 点击反馈层：任何按钮按下即有压暗/缩放/涟漪三档回馈（最后加载）
import '@/style/click-feedback.css'
import { installClickFeedback } from '@/utils/clickFeedback'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import App from './App.vue'
import router from './router'
import { applyTheme } from '@/stores/theme'

export const app = createApp(App)

// 主题：挂载前先应用已保存的主题类，避免浅色默认主题出现深色闪烁
applyTheme(localStorage.getItem('fire_agent_theme') === 'dark' ? 'dark' : 'light')

app.use(createPinia())
app.use(router)
app.use(ElementPlus, { locale: zhCn })

app.mount('#app')

// 全局点击涟漪（指针/键盘触发均覆盖；动效闸门关闭时自动退化为压暗反馈）
installClickFeedback()

// patch：Canvas getContext 2D 添加 willReadFrequently，提升 OL 导出性能