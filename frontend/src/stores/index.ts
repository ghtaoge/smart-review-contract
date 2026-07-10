/**
 * @fileoverview Pinia Store 统一导出索引
 * @description 智能合同审核前端系统的 Pinia Store 统一出口文件，
 *   将所有 Store 实例集中导出，便于组件中统一引用。
 * @author smart-review-contract 开源社区
 * @license MIT
 */

/** 认证状态 Store - 管理用户登录/注册/退出流程 */
export { useAuthStore } from './auth'

/** 合同审核流状态 Store - 管理审核对话、节点进度、风险条款、法律合规评分 */
export { useReviewStore } from './review'
