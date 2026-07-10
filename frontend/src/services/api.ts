/**
 * @fileoverview HTTP API 服务层
 * @description 智能合同审核前端系统的 HTTP 请求封装，
 *   基于 Axios 创建三个 API 客户端实例：
 *   - authApi：认证相关接口（登录、注册、刷新 token）
 *   - historyApi：审核历史记录接口
 *   - topologyApi：审核拓扑/流程定义接口
 *   所有实例均配备 JWT token 拦截器与统一错误处理。
 * @author smart-review-contract 开源社区
 * @license MIT
 */

import axios from 'axios'
import type { AxiosInstance, AxiosRequestConfig, InternalAxiosRequestConfig, AxiosResponse } from 'axios'
import type { ReviewSession, ResumeRequest } from '@/types/review'

/**
 * Axios 请求拦截器
 *
 * 在每个请求发出前自动注入 JWT token 到 Authorization 头部。
 * token 从 localStorage 的 auth_token 字段读取。
 * 若 token 不存在则跳过注入（如登录请求本身无需 token）。
 *
 * @param config - Axios 请求配置对象
 * @returns 注入 token 后的请求配置
 */
function requestInterceptor(config: InternalAxiosRequestConfig): InternalAxiosRequestConfig {
  const token = localStorage.getItem('auth_token')
  if (token && config.headers) {
    /** 使用 Bearer 认证方案，token 格式遵循 JWT 标准 */
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
}

/**
 * Axios 响应拦截器
 *
 * 统一处理 HTTP 响应错误：
 * - 401 Unauthorized：token 过期或无效，清除本地认证信息并跳转登录页
 * - 403 Forbidden：无权限访问，提示用户
 * - 500 Server Error：服务器内部错误，提示用户稍后重试
 * - 其他错误：按状态码分类提示
 *
 * @param error - Axios 错误对象
 * @returns 拒绝的 Promise，携带错误信息
 */
function responseErrorInterceptor(error: any): Promise<never> {
  if (error.response) {
    const status = error.response.status
    switch (status) {
      case 401:
        /** token 过期：清除认证状态，跳转登录页 */
        localStorage.removeItem('auth_token')
        localStorage.removeItem('user_info')
        window.location.href = '/login'
        break
      case 403:
        console.error('权限不足，无法访问该资源')
        break
      case 500:
        console.error('服务器内部错误，请稍后重试')
        break
      default:
        console.error(`请求失败，状态码：${status}`)
    }
  } else if (error.request) {
    /** 请求已发出但未收到响应（网络超时或断连） */
    console.error('网络请求超时，请检查网络连接')
  } else {
    /** 请求配置错误 */
    console.error('请求配置错误', error.message)
  }
  return Promise.reject(error)
}

/**
 * 创建带拦截器的 Axios 实例
 *
 * @param baseURL - API 基础路径
 * @returns 配置好的 Axios 实例
 */
function createApiClient(baseURL: string): AxiosInstance {
  const client = axios.create({
    baseURL,
    timeout: 30000,
    headers: {
      'Content-Type': 'application/json',
    },
  })
  client.interceptors.request.use(requestInterceptor)
  client.interceptors.response.use(
    (response: AxiosResponse) => response,
    responseErrorInterceptor
  )
  return client
}

/**
 * 认证 API 客户端
 *
 * 处理用户登录、注册、token 刷新等认证相关接口。
 * 基础路径：/api/auth
 */
export const authApi = createApiClient('/api/auth')

/**
 * 认证接口方法
 */
export const authService = {
  /**
   * 用户登录
   *
   * @param username - 用户名
   * @param password - 密码
   * @returns 登录响应，包含 access_token 和用户信息
   */
  async login(username: string, password: string): Promise<{ access_token: string; user: UserInfo }> {
    const response = await authApi.post('/login', { username, password })
    return response.data
  },

  /**
   * 用户注册
   *
   * @param username - 用户名
   * @param password - 密码
   * @param email - 邮箱地址
   * @returns 注册响应，包含 access_token 和用户信息
   */
  async register(username: string, password: string, email: string): Promise<{ access_token: string; user: UserInfo }> {
    const response = await authApi.post('/register', { username, password, email })
    return response.data
  },

  /**
   * 刷新认证 token
   *
   * @returns 新的 access_token
   */
  async refreshToken(): Promise<{ access_token: string }> {
    const response = await authApi.post('/refresh')
    return response.data
  },
}

/**
 * 用户信息类型（认证接口返回）
 */
export interface UserInfo {
  id: string
  username: string
  email: string
  /** 用户角色：admin（管理员）、legal_reviewer（法务审核员）、legal_director（法务总监）、viewer（查看者） */
  role: 'admin' | 'legal_reviewer' | 'legal_director' | 'viewer'
}

/**
 * 审核历史 API 客户端
 *
 * 处理合同审核历史记录查询、会话详情、恢复审核等接口。
 * 基础路径：/api/history
 */
export const historyApi = createApiClient('/api/history')

/**
 * 历史记录接口方法
 */
export const historyService = {
  /**
   * 获取审核历史列表
   *
   * @param params - 分页与过滤参数
   * @returns 审核会话分页列表
   */
  async getList(params: HistoryListParams): Promise<HistoryListResponse> {
    const response = await historyApi.get('/list', { params })
    return response.data
  },

  /**
   * 获取单个审核会话详情
   *
   * @param threadId - 审核会话标识
   * @returns 完整的审核会话数据
   */
  async getDetail(threadId: string): Promise<ReviewSession> {
    const response = await historyApi.get(`/detail/${threadId}`)
    return response.data
  },

  /**
   * 恢复被中断的审核流程
   *
   * @param resumeRequest - 恢复请求参数（决策、意见等）
   * @returns 恢复后的审核会话状态
   */
  async resumeReview(resumeRequest: ResumeRequest): Promise<ReviewSession> {
    const response = await historyApi.post('/resume', resumeRequest)
    return response.data
  },

  /**
   * 删除审核历史记录
   *
   * @param threadId - 要删除的会话标识
   * @returns 删除操作结果
   */
  async deleteRecord(threadId: string): Promise<{ success: boolean }> {
    const response = await historyApi.delete(`/delete/${threadId}`)
    return response.data
  },
}

/**
 * 历史列表查询参数
 */
export interface HistoryListParams {
  /** 页码（从 1 开始） */
  page?: number
  /** 每页数量 */
  pageSize?: number
  /** 状态过滤 */
  status?: string
  /** 风险等级过滤 */
  risk_level?: string
  /** 合同类型过滤 */
  contract_type?: string
  /** 时间范围起始 */
  start_date?: string
  /** 时间范围截止 */
  end_date?: string
}

/**
 * 历史列表分页响应
 */
export interface HistoryListResponse {
  /** 审核会话列表 */
  items: ReviewSession[]
  /** 总记录数 */
  total: number
  /** 当前页码 */
  page: number
  /** 每页数量 */
  pageSize: number
}

/**
 * 审核拓扑/流程定义 API 客户端
 *
 * 处理合同审核流程定义、节点拓扑查询等接口。
 * 基础路径：/api/topology
 */
export const topologyApi = createApiClient('/api/topology')

/**
 * 拓扑接口方法
 */
export const topologyService = {
  /**
   * 获取审核流程定义
   *
   * @param mode - 审核模式（normal 或 strict）
   * @returns 流程定义，包含节点列表与执行顺序
   */
  async getFlowDefinition(mode: 'normal' | 'strict'): Promise<FlowDefinition> {
    const response = await topologyApi.get(`/definition/${mode}`)
    return response.data
  },

  /**
   * 获取审核节点详细信息
   *
   * @param nodeId - 节点标识
   * @returns 节点详细信息
   */
  async getNodeDetail(nodeId: string): Promise<NodeDetail> {
    const response = await topologyApi.get(`/node/${nodeId}`)
    return response.data
  },
}

/**
 * 审核流程定义
 */
export interface FlowDefinition {
  /** 流程名称 */
  name: string
  /** 审核模式 */
  mode: 'normal' | 'strict'
  /** 节点执行序列 */
  nodes: FlowNode[]
  /** 流程描述 */
  description: string
}

/**
 * 流程节点定义
 */
export interface FlowNode {
  /** 节点标识 */
  id: string
  /** 节点名称 */
  name: string
  /** 节点类型：ocr（OCR识别）、extract（条款提取）、check（要素检查）、detect（风险检测）、compliance（法律合规）、risk（风险评估）、interrupt（人工审批） */
  type: 'ocr' | 'extract' | 'check' | 'detect' | 'compliance' | 'risk' | 'interrupt'
  /** 节点描述 */
  description: string
  /** 是否必须节点 */
  required: boolean
}

/**
 * 节点详细信息
 */
export interface NodeDetail {
  /** 节点标识 */
  id: string
  /** 节点名称 */
  name: string
  /** 输入参数定义 */
  input_schema: Record<string, any>
  /** 输出参数定义 */
  output_schema: Record<string, any>
  /** 节点处理逻辑描述 */
  logic_description: string
}
