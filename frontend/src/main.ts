/**
 * @fileoverview Vue 3 应用入口文件
 * @description 智能合同审核前端系统的应用初始化与挂载配置，
 *   创建 Vue 3 应用实例，注册 Pinia 状态管理、Vue Router 路由，
 *   并将应用挂载至 HTML 入口文件的 #app 节点。
 * @author smart-review-contract 开源社区
 * @license MIT
 */

import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from '@/App.vue'
import router from '@/router'
import '@/style.css'

/**
 * Vue 3 应用实例
 *
 * 使用 createApp 创建应用，依次注册以下插件：
 * 1. Pinia - 全局状态管理（认证状态、合同审核流状态等）
 * 2. Router - 页面导航与路由守卫
 *
 * 应用挂载至 public/index.html 中的 <div id="app"> 节点。
 */
const app = createApp(App)

/** 注册 Pinia 状态管理插件 */
app.use(createPinia())

/** 注册 Vue Router 路由插件 */
app.use(router)

/** 将应用挂载至 DOM */
app.mount('#app')
