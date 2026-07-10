/**
 * @fileoverview Pinia 认证状态管理
 * @description 智能合同审核前端系统的认证状态 Store，
 *   管理用户登录/注册/退出流程，存储 JWT token 和用户信息，
 *   提供 isLoggedIn getter 供路由守卫和组件判断认证状态。
 * @author smart-review-contract 开源社区
 * @license MIT
 */

import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { authService, type UserInfo } from '@/services/api'

/**
 * 认证状态 Store
 *
 * 管理以下核心状态：
 * - token: JWT 认证令牌，存储于 localStorage 持久化
 * - userInfo: 当前登录用户信息（用户名、角色等）
 * - loading: 异步操作加载状态标记
 * - error: 错误信息
 *
 * 提供以下核心方法：
 * - login: 用户登录，获取 token 并持久化
 * - register: 用户注册，自动登录
 * - logout: 退出登录，清除认证状态
 * - isLoggedIn: 计算属性，判断是否已认证
 */
export const useAuthStore = defineStore('auth', () => {
  /** JWT 认证令牌，从 localStorage 初始化 */
  const token = ref<string>(localStorage.getItem('auth_token') || '')

  /** 当前登录用户信息 */
  const userInfo = ref<UserInfo | null>(null)

  /** 异步操作加载状态标记 */
  const loading = ref<boolean>(false)

  /** 错误信息字符串 */
  const error = ref<string>('')

  /**
   * 是否已登录的计算属性
   *
   * 基于 token 是否为空判断认证状态，
   * 路由守卫和组件均可使用此 getter 快速判断。
   */
  const isLoggedIn = computed(() => !!token.value)

  /**
   * 初始化认证状态
   *
   * 应用启动时调用，从 localStorage 恢复认证信息，
   * 若有有效 token 则同步恢复用户信息。
   */
  function initialize() {
    const savedToken = localStorage.getItem('auth_token')
    const savedUserInfo = localStorage.getItem('user_info')
    if (savedToken) {
      token.value = savedToken
      if (savedUserInfo) {
        try {
          userInfo.value = JSON.parse(savedUserInfo)
        } catch {
          /** 用户信息 JSON 解析失败，清除无效数据 */
          localStorage.removeItem('user_info')
          userInfo.value = null
        }
      }
    }
  }

  /**
   * 用户登录方法
   *
   * 调用认证 API 登录接口，成功后将 token 和用户信息
   * 存入 Store 状态并持久化至 localStorage。
   *
   * @param username - 用户名
   * @param password - 密码
   * @throws 登录失败时设置 error 状态
   */
  async function login(username: string, password: string): Promise<void> {
    loading.value = true
    error.value = ''

    try {
      const response = await authService.login(username, password)
      /** 存储 token 至状态和 localStorage */
      token.value = response.access_token
      localStorage.setItem('auth_token', response.access_token)

      /** 存储用户信息至状态和 localStorage */
      userInfo.value = response.user
      localStorage.setItem('user_info', JSON.stringify(response.user))
    } catch (err: any) {
      /** 登录失败：记录错误信息 */
      error.value = err.response?.data?.message || err.message || '登录失败，请检查用户名和密码'
      throw new Error(error.value)
    } finally {
      loading.value = false
    }
  }

  /**
   * 用户注册方法
   *
   * 调用认证 API 注册接口，注册成功后自动登录
   * （后端返回 token），无需额外登录操作。
   *
   * @param username - 用户名
   * @param password - 密码
   * @param email - 邮箱地址
   * @throws 注册失败时设置 error 状态
   */
  async function register(username: string, password: string, email: string): Promise<void> {
    loading.value = true
    error.value = ''

    try {
      const response = await authService.register(username, password, email)
      /** 注册成功后自动登录 */
      token.value = response.access_token
      localStorage.setItem('auth_token', response.access_token)

      userInfo.value = response.user
      localStorage.setItem('user_info', JSON.stringify(response.user))
    } catch (err: any) {
      /** 注册失败：记录错误信息 */
      error.value = err.response?.data?.message || err.message || '注册失败，请稍后重试'
      throw new Error(error.value)
    } finally {
      loading.value = false
    }
  }

  /**
   * 用户退出登录方法
   *
   * 清除 Store 中的认证状态和 localStorage 中的持久化数据，
   * 退出后路由守卫会自动将用户重定向至登录页。
   */
  function logout(): void {
    token.value = ''
    userInfo.value = null
    error.value = ''
    localStorage.removeItem('auth_token')
    localStorage.removeItem('user_info')
  }

  /**
   * 清除错误信息
   *
   * 用于在用户重新操作前清除上一条错误提示。
   */
  function clearError(): void {
    error.value = ''
  }

  /** 应用启动时自动初始化认证状态 */
  initialize()

  return {
    /** 响应式状态 */
    token,
    userInfo,
    loading,
    error,
    /** 计算属性 */
    isLoggedIn,
    /** 方法 */
    login,
    register,
    logout,
    clearError,
    initialize,
  }
})
