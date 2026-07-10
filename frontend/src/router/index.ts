/**
 * @fileoverview Vue Router 路由配置
 * @description 智能合同审核前端系统的路由定义与导航守卫配置，
 *   包含审核对话、登录注册、历史记录、系统设置等页面路由，
 *   以及基于认证状态的路由守卫逻辑。
 * @author smart-review-contract 开源社区
 * @license MIT
 */

import { createRouter, createWebHistory } from 'vue-router'
import type { RouteRecordRaw } from 'vue-router'

/**
 * 路由定义列表
 *
 * 所有页面路由均采用懒加载方式（动态 import），
 * 减小首屏包体积，提升应用加载速度。
 * 每个路由携带 meta 字段用于路由守卫判断。
 */
const routes: RouteRecordRaw[] = [
  {
    /** 根路径重定向至审核页 */
    path: '/',
    redirect: '/review',
  },
  {
    /** 合同审核对话主页面 - 系统核心功能页 */
    path: '/review',
    name: 'Review',
    component: () => import('@/views/ReviewView.vue'),
    meta: {
      /** 需要登录认证才能访问 */
      requiresAuth: true,
      /** 页面标题 */
      title: '智能审核',
    },
  },
  {
    /** 登录/注册页面 - 无需认证 */
    path: '/login',
    name: 'Login',
    component: () => import('@/views/LoginView.vue'),
    meta: {
      requiresAuth: false,
      title: '登录',
    },
  },
  {
    /** 审核历史记录页面 - 查看过往合同审核记录 */
    path: '/history',
    name: 'History',
    component: () => import('@/views/HistoryView.vue'),
    meta: {
      requiresAuth: true,
      title: '审核历史',
    },
  },
  {
    /** 系统设置页面 - LLM 供应商选择等配置 */
    path: '/settings',
    name: 'Settings',
    component: () => import('@/views/SettingsView.vue'),
    meta: {
      requiresAuth: true,
      title: '设置',
    },
  },
]

/**
 * Vue Router 实例
 *
 * 使用 HTML5 History 模式（无 # 前缀），URL 更美观。
 * 生产部署时需配置服务器将所有路径重写至 index.html。
 */
const router = createRouter({
  history: createWebHistory(),
  routes,
})

/**
 * 全局前置路由守卫
 *
 * 检查目标路由是否需要认证（meta.requiresAuth），
 * 若未登录则自动跳转至登录页，并记录原始目标路径以便登录后回跳。
 * 已登录用户访问登录页时自动跳转至审核主页。
 */
router.beforeEach((to, _from, next) => {
  /** 从 localStorage 读取 JWT token 判断登录状态 */
  const token = localStorage.getItem('auth_token')
  const isLoggedIn = !!token

  /** 设置页面标题 */
  document.title = `${to.meta.title || '智能合同审核'} - 智能合同审核`

  if (to.meta.requiresAuth && !isLoggedIn) {
    /** 需认证但未登录：重定向至登录页，携带原始路径 */
    next({
      name: 'Login',
      query: { redirect: to.fullPath },
    })
  } else if (to.name === 'Login' && isLoggedIn) {
    /** 已登录用户访问登录页：重定向至审核主页 */
    next({ name: 'Review' })
  } else {
    /** 正常放行 */
    next()
  }
})

export default router
