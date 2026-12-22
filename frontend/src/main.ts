import ElementPlus from 'element-plus'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import 'element-plus/dist/index.css'
import { createApp } from 'vue'

import App from './App.vue'
import router from './router'
import './styles/tokens.css' // 必须在 element-plus 样式之后，覆盖它的主题变量

createApp(App).use(router).use(ElementPlus, { locale: zhCn }).mount('#app')
