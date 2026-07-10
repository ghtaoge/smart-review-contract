/**
 * @fileoverview 合同审核业务类型定义
 * @description 智能合同审核系统中所有与审核流程相关的 TypeScript 类型定义，
 *   包括审核请求、恢复请求、审核会话、风险信息等核心数据结构。
 *   所有类型均使用中文 JSDoc 注释说明字段用途，便于开源社区理解。
 * @author smart-review-contract 开源社区
 * @license MIT
 */

/**
 * 审核请求参数
 *
 * 用户发起一次新的合同审核时提交的数据结构，
 * 包含待审核的合同文件标识、审核模式选择以及可选的补充说明。
 */
export interface ReviewRequest {
  /** 待审核合同文件的唯一标识，由文件上传服务返回 */
  file_id: string
  /** 审核模式：normal（标准审核）或 strict（严格审核，增加法律合规与盖章检查节点） */
  mode: 'normal' | 'strict'
  /** 用户补充说明，可为空；用于向 AI 提供额外的审核上下文（如合同类型、行业背景） */
  description?: string
}

/**
 * 恢复审核请求参数
 *
 * 当审核流程因人工干预（interrupt）而暂停后，
 * 用户通过此请求恢复流程，附带审核决策和意见。
 */
export interface ResumeRequest {
  /** 审核会话的唯一标识 */
  thread_id: string
  /** 人工审核决策：approve（通过）、reject（拒绝）、supplement（补充信息后继续） */
  decision: 'approve' | 'reject' | 'supplement'
  /** 人工审核意见，必填；reject 决策时需详细说明拒绝理由 */
  comment: string
  /** 补充信息内容，仅 decision 为 supplement 时有效 */
  supplement_data?: string
}

/**
 * 审核会话状态
 *
 * 一次完整的合同审核会话生命周期中记录的元数据，
 * 包括会话标识、当前执行节点、风险等级、执行进度等。
 */
export interface ReviewSession {
  /** 会话唯一标识，由后端在创建审核时生成 */
  thread_id: string
  /** 会话创建时间（ISO 8601 格式） */
  created_at: string
  /** 会话最后更新时间（ISO 8601 格式） */
  updated_at: string
  /** 当前审核状态：pending（等待开始）、running（正在审核）、
   *  interrupted（人工干预暂停）、completed（审核完成）、failed（审核失败） */
  status: 'pending' | 'running' | 'interrupted' | 'completed' | 'failed'
  /** 审核模式，继承自 ReviewRequest */
  mode: 'normal' | 'strict'
  /** 当前正在执行的审核节点名称 */
  current_node: string
  /** 已完成的审核节点列表 */
  completed_nodes: string[]
  /** 审核流程定义中的全部节点序列 */
  node_sequence: string[]
  /** 风险等级：low（低风险）、medium（中风险）、high（高风险）、critical（严重风险） */
  risk_level: 'low' | 'medium' | 'high' | 'critical'
  /** 风险评分（0-100），数值越高风险越大 */
  risk_score: number
  /** 最终审核结论：approved（通过）、rejected（拒绝）、needs_review（需人工复审） */
  conclusion?: 'approved' | 'rejected' | 'needs_review'
  /** 待审核合同文件的标识 */
  file_id: string
}

/**
 * 风险信息详情
 *
 * AI 审核节点输出的风险分析结果，
 * 包含风险等级、评分、法律合规性标记以及详细审核意见。
 */
export interface RiskInfo {
  /** 风险等级标签 */
  risk_level: 'low' | 'medium' | 'high' | 'critical'
  /** 风险评分（0-100） */
  risk_score: number
  /** 法律合规性检查标记列表，每个标记包含合规维度与是否通过 */
  compliance_tags: ComplianceTag[]
  /** AI 生成的审核意见摘要 */
  summary: string
  /** 风险详情说明，可能包含具体的违约条目或法律风险 */
  details: string
  /** 建议的处理方式（如修改条款、补充附件、拒绝签约等） */
  recommendation: string
}

/**
 * 合规性检查标记
 *
 * 单个合规维度的检查结果，
 * 例如"合同要素完整性"、"条款合法性"、"盖章合规"等。
 */
export interface ComplianceTag {
  /** 合规维度名称（如"要素完整性"、"条款合法性"、"盖章合规"） */
  dimension: string
  /** 该维度是否通过合规检查 */
  passed: boolean
  /** 未通过时的具体原因说明 */
  reason?: string
}

/**
 * 审核消息类型
 *
 * 审核对话界面中展示的消息数据结构，
 * 支持多种消息来源：AI 回复、系统通知、思考过程展示。
 */
export interface ReviewMessage {
  /** 消息唯一标识 */
  id: string
  /** 消息来源角色：assistant（AI 回复）、system（系统通知）、
   *  thinking（AI 思考过程）、user（用户输入） */
  role: 'assistant' | 'system' | 'thinking' | 'user'
  /** 消息正文内容 */
  content: string
  /** 消息创建时间（ISO 8601 格式） */
  timestamp: string
  /** 当前审核节点名称（仅 assistant/thinking 类型消息携带） */
  node?: string
  /** 风险信息（仅 AI 审核节点输出时携带） */
  risk_info?: RiskInfo
  /** 思考内容是否已折叠（仅 thinking 类型消息使用） */
  thinking_collapsed?: boolean
}
