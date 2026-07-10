/**
 * @fileoverview SSE（Server-Sent Events）事件类型定义
 * @description 智能合同审核系统中 SSE 流式通信的事件类型定义，
 *   包括事件类型枚举、SSE 事件基础结构、中断载荷等。
 *   后端通过 SSE 推送合同审核进度、节点状态、风险条款信息等实时数据，
 *   前端根据事件类型进行相应的 UI 更新。
 * @author smart-review-contract 开源社区
 * @license MIT
 */

/**
 * SSE 事件类型枚举
 *
 * 定义后端可能推送的所有 SSE 事件类型，
 * 前端根据此枚举分发事件处理逻辑。
 */
export enum SSEEventType {
  /** 节点开始执行事件：某个合同审核节点开始运行 */
  NODE_START = 'node_start',
  /** 节点执行完成事件：某个合同审核节点完成处理 */
  NODE_COMPLETE = 'node_complete',
  /** AI 思考过程事件：推送 AI 的推理过程文本（可折叠展示） */
  THINKING = 'thinking',
  /** AI 回复文本事件：推送合同审核节点的输出结果 */
  TEXT_CHUNK = 'text_chunk',
  /** 风险评估事件：推送当前风险等级、评分及法律合规评分 */
  RISK_UPDATE = 'risk_update',
  /** 流程中断事件：需要人工干预决策（如法务审核或总监审批） */
  INTERRUPT = 'interrupt',
  /** 流程完成事件：整个合同审核流程结束 */
  FLOW_COMPLETE = 'flow_complete',
  /** 流程错误事件：审核过程中发生异常 */
  FLOW_ERROR = 'flow_error',
  /** 进度更新事件：推送流程执行百分比 */
  PROGRESS = 'progress',
}

/**
 * SSE 事件基础结构
 *
 * 所有 SSE 事件遵循的统一数据格式，
 * 包含事件类型、事件数据体以及时间戳。
 * 后端以 `event: {type}\ndata: {json}\n\n` 格式推送。
 */
export interface SSEEvent {
  /** 事件类型，对应 SSEEventType 枚举值 */
  event_type: SSEEventType
  /** 事件数据体，具体结构因事件类型不同而异 */
  data: SSEEventData
  /** 事件推送时间（ISO 8601 格式） */
  timestamp: string
}

/**
 * SSE 事件数据体（联合类型）
 *
 * 根据不同的 SSEEventType，data 字段承载不同的数据结构。
 * 使用 TypeScript 联合类型确保类型安全。
 */
export type SSEEventData =
  | NodeStartData
  | NodeCompleteData
  | ThinkingData
  | TextChunkData
  | RiskUpdateData
  | InterruptPayload
  | FlowCompleteData
  | FlowErrorData
  | ProgressData

/**
 * 节点开始执行事件数据
 */
export interface NodeStartData {
  /** 正在执行的合同审核节点名称 */
  node: string
  /** 节点在流程序列中的序号（从 0 开始） */
  node_index: number
  /** 节点执行说明 */
  description: string
}

/**
 * 节点执行完成事件数据
 */
export interface NodeCompleteData {
  /** 已完成的合同审核节点名称 */
  node: string
  /** 节点执行结果摘要 */
  summary: string
  /** 该节点的风险等级（如有） */
  risk_level?: string
  /** 该节点的风险评分（如有） */
  risk_score?: number
}

/**
 * AI 思考过程事件数据
 */
export interface ThinkingData {
  /** 思考过程文本内容 */
  content: string
  /** 当前执行节点名称 */
  node: string
}

/**
 * AI 回复文本块事件数据
 */
export interface TextChunkData {
  /** 文本块内容 */
  content: string
  /** 当前执行节点名称 */
  node: string
}

/**
 * 风险评估更新事件数据
 */
export interface RiskUpdateData {
  /** 当前风险等级 */
  risk_level: 'low' | 'medium' | 'high' | 'critical'
  /** 当前风险评分（0-100） */
  risk_score: number
  /** 法律合规评分（0-100） */
  legal_compliance_score: number
  /** 风险摘要 */
  summary: string
}

/**
 * 流程中断事件载荷
 *
 * 当合同审核流程需要人工干预时推送，
 * 前端弹出审批决策对话框，用户选择通过/拒绝/补充信息后恢复流程。
 */
export interface InterruptPayload {
  /** 中断原因说明 */
  reason: string
  /** 当前风险信息 */
  risk_info: {
    risk_level: 'low' | 'medium' | 'high' | 'critical'
    risk_score: number
    summary: string
    details: string
    compliance_tags: Array<{
      dimension: string
      passed: boolean
      reason?: string
    }>
  }
  /** 当前审核节点名称 */
  node: string
  /** 审核会话标识，恢复流程时需携带 */
  thread_id: string
  /** 可选的审核决策选项列表 */
  options: Array<{
    label: string
    value: 'approve' | 'reject' | 'supplement'
    description: string
  }>
}

/**
 * 流程完成事件数据
 */
export interface FlowCompleteData {
  /** 最终审核结论 */
  conclusion: 'approved' | 'rejected' | 'needs_review'
  /** 最终风险等级 */
  risk_level: 'low' | 'medium' | 'high' | 'critical'
  /** 最终风险评分 */
  risk_score: number
  /** 审核总结摘要 */
  summary: string
  /** 完成的审核节点总数 */
  completed_node_count: number
}

/**
 * 流程错误事件数据
 */
export interface FlowErrorData {
  /** 错误类型标识 */
  error_type: string
  /** 错误详细消息 */
  message: string
  /** 建议的恢复操作 */
  suggestion?: string
}

/**
 * 进度更新事件数据
 */
export interface ProgressData {
  /** 当前执行进度百分比（0-100） */
  percentage: number
  /** 当前正在执行的合同审核节点名称 */
  current_node: string
  /** 已完成的节点数量 */
  completed_count: number
  /** 总节点数量 */
  total_count: number
}
