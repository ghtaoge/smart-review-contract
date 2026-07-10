/**
 * @fileoverview Pinia 合同审核流状态管理
 * @description 智能合同审核前端系统的审核流状态 Store，
 *   管理审核对话消息、当前节点、风险等级、法律合规评分、中断载荷等核心状态，
 *   提供 startReview/resumeReview/handleEvent 等方法驱动审核流程。
 *   合同审核节点序列：OCR识别 → 条款提取 → 要素检查 → 风险条款检测 → 法律合规 → 风险评估 → 审批
 * @author smart-review-contract 开源社区
 * @license MIT
 */

import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import type { ReviewRequest, ResumeRequest, ReviewMessage, RiskInfo, ReviewSession } from '@/types/review'
import type { ContractData, ClauseData, EssentialCheckResult, RiskClauseDetail } from '@/types/contract'
import { SSEEventType, type SSEEvent, type InterruptPayload } from '@/types/sse'
import { streamReview } from '@/services/sse'
import { historyService } from '@/services/api'

/**
 * 合同审核流状态 Store
 *
 * 管理合同审核流程的完整生命周期状态，包括：
 * - messages: 审核对话消息列表，随 SSE 事件实时更新
 * - currentNode: 当前正在执行的审核节点名称
 * - riskLevel: 当前风险等级
 * - riskScore: 当前风险评分
 * - legalComplianceScore: 法律合规评分（0-100）
 * - contractData: OCR 提取的合同结构化数据
 * - clauses: 合同条款列表
 * - essentialCheckResult: 要素检查结果
 * - riskClauses: 识别的风险条款列表
 * - interruptPayload: 人工干预中断时的载荷数据
 * - isStreaming: SSE 连接是否活跃
 * - threadId: 当前审核会话标识
 * - nodeSequence: 节点执行序列（合同审核流程的7个节点）
 * - completedNodes: 已完成的节点列表
 * - progress: 流程执行进度百分比
 * - abortController: SSE 连接的中断控制器
 */
export const useReviewStore = defineStore('review', () => {
  /** 审核对话消息列表 */
  const messages = ref<ReviewMessage[]>([])

  /** 当前正在执行的审核节点名称 */
  const currentNode = ref<string>('')

  /** 当前风险等级 */
  const riskLevel = ref<'low' | 'medium' | 'high' | 'critical'>('low')

  /** 当前风险评分（0-100） */
  const riskScore = ref<number>(0)

  /** 法律合规评分（0-100），合同审核特有的合规维度评分 */
  const legalComplianceScore = ref<number>(0)

  /** OCR 提取的合同结构化数据 */
  const contractData = ref<ContractData | null>(null)

  /** 合同条款列表 */
  const clauses = ref<ClauseData[]>([])

  /** 要素检查结果 */
  const essentialCheckResult = ref<EssentialCheckResult | null>(null)

  /** 识别的风险条款列表 */
  const riskClauses = ref<RiskClauseDetail[]>([])

  /** 人工干预中断时的载荷数据 */
  const interruptPayload = ref<InterruptPayload | null>(null)

  /** SSE 连接是否活跃（正在接收流式数据） */
  const isStreaming = ref<boolean>(false)

  /** 当前审核会话标识 */
  const threadId = ref<string>('')

  /** 合同审核节点执行序列 */
  const nodeSequence = ref<string[]>([
    'OCR识别',
    '条款提取',
    '要素检查',
    '风险条款检测',
    '法律合规',
    '风险评估',
    '审批',
  ])

  /** 已完成的审核节点列表 */
  const completedNodes = ref<string[]>([])

  /** 流程执行进度百分比（0-100） */
  const progress = ref<number>(0)

  /** SSE 连接的 AbortController，用于手动中断 */
  const abortController = ref<AbortController | null>(null)

  /** 审核会话状态 */
  const sessionStatus = ref<'idle' | 'running' | 'interrupted' | 'completed' | 'failed'>('idle')

  /** 错误信息 */
  const errorMessage = ref<string>('')

  /**
   * 是否处于人工干预状态的计算属性
   *
   * 当 interruptPayload 不为空时表示流程被中断，
   * 界面应弹出审批决策对话框。
   */
  const isInterrupted = computed(() => !!interruptPayload.value)

  /**
   * 消息数量计算属性
   *
   * 用于判断是否有审核对话内容。
   */
  const messageCount = computed(() => messages.value.length)

  /**
   * 风险条款数量计算属性
   */
  const riskClauseCount = computed(() => riskClauses.value.length)

  /**
   * 生成唯一消息 ID
   *
   * 使用时间戳 + 随机数的方式生成消息唯一标识，
   * 确保消息列表中每条消息可被唯一引用。
   *
   * @returns 消息 ID 字符串
   */
  function generateMessageId(): string {
    return `msg_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`
  }

  /**
   * 添加消息到消息列表
   *
   * 根据角色和内容创建 ReviewMessage 对象并追加到列表末尾。
   * assistant 类型消息使用追加模式（后续 TEXT_CHUNK 事件追加内容），
   * 其他类型消息直接添加新条目。
   *
   * @param role - 消息角色
   * @param content - 消息内容
   * @param node - 所属节点（可选）
   * @param riskInfo - 风险信息（可选）
   */
  function addMessage(
    role: ReviewMessage['role'],
    content: string,
    node?: string,
    riskInfo?: RiskInfo
  ): void {
    const message: ReviewMessage = {
      id: generateMessageId(),
      role,
      content,
      timestamp: new Date().toISOString(),
      node,
      risk_info: riskInfo,
      thinking_collapsed: role === 'thinking',
    }
    messages.value.push(message)
  }

  /**
   * 追加内容到最后一条指定角色的消息
   *
   * SSE TEXT_CHUNK 和 THINKING 事件产生的内容需要追加到
   * 同一节点的现有消息中，而非创建新消息条目。
   *
   * @param role - 要追加的目标消息角色
   * @param content - 追加的内容文本
   */
  function appendToLastMessage(role: ReviewMessage['role'], content: string): void {
    /** 从末尾向前查找最近一条指定角色的消息 */
    for (let i = messages.value.length - 1; i >= 0; i--) {
      if (messages.value[i].role === role) {
        messages.value[i].content += content
        return
      }
    }
    /** 未找到已有消息，创建新条目 */
    addMessage(role, content)
  }

  /**
   * SSE 事件处理函数
   *
   * 根据事件类型分发不同的状态更新逻辑，
   * 是合同审核流状态更新的核心分发器。
   *
   * @param event - SSE 事件对象
   */
  function handleEvent(event: SSEEvent): void {
    switch (event.event_type) {
      case SSEEventType.NODE_START: {
        /** 节点开始执行：更新当前节点名称 */
        const data = event.data as { node: string; description: string }
        currentNode.value = data.node
        addMessage('system', `开始执行审核节点：${data.node} - ${data.description}`, data.node)
        break
      }

      case SSEEventType.NODE_COMPLETE: {
        /** 节点完成执行：追加到已完成列表 */
        const data = event.data as { node: string; summary: string }
        completedNodes.value.push(data.node)
        addMessage('assistant', `节点 ${data.node} 完成：${data.summary}`, data.node)
        break
      }

      case SSEEventType.THINKING: {
        /** AI 思考过程：追加内容到最近一条 thinking 消息 */
        const data = event.data as { content: string; node: string }
        currentNode.value = data.node
        appendToLastMessage('thinking', data.content)
        break
      }

      case SSEEventType.TEXT_CHUNK: {
        /** AI 回复文本块：追加内容到最近一条 assistant 消息 */
        const data = event.data as { content: string; node: string }
        currentNode.value = data.node
        appendToLastMessage('assistant', data.content)
        break
      }

      case SSEEventType.RISK_UPDATE: {
        /** 风险评估更新：更新风险等级、评分和法律合规评分 */
        const data = event.data as { risk_level: 'low' | 'medium' | 'high' | 'critical'; risk_score: number; legal_compliance_score: number; summary: string }
        riskLevel.value = data.risk_level
        riskScore.value = data.risk_score
        legalComplianceScore.value = data.legal_compliance_score
        break
      }

      case SSEEventType.INTERRUPT: {
        /** 流程中断：存储中断载荷，暂停流式接收 */
        const data = event.data as InterruptPayload
        interruptPayload.value = data
        threadId.value = data.thread_id
        sessionStatus.value = 'interrupted'
        isStreaming.value = false
        addMessage('system', `合同审核流程中断：${data.reason}，等待法务审核决策`)
        break
      }

      case SSEEventType.FLOW_COMPLETE: {
        /** 流程完成：更新会话状态和最终结论 */
        const data = event.data as { conclusion: string; risk_level: 'low' | 'medium' | 'high' | 'critical'; risk_score: number; summary: string }
        riskLevel.value = data.risk_level
        riskScore.value = data.risk_score
        sessionStatus.value = 'completed'
        isStreaming.value = false
        currentNode.value = ''
        addMessage('system', `合同审核流程完成，结论：${data.conclusion}，风险等级：${data.risk_level}`)
        break
      }

      case SSEEventType.FLOW_ERROR: {
        /** 流程错误：记录错误信息并停止流式接收 */
        const data = event.data as { message: string; error_type: string }
        errorMessage.value = data.message
        sessionStatus.value = 'failed'
        isStreaming.value = false
        addMessage('system', `合同审核流程错误：${data.message}`)
        break
      }

      case SSEEventType.PROGRESS: {
        /** 进度更新：更新进度百分比和节点信息 */
        const data = event.data as { percentage: number; current_node: string; completed_count: number; total_count: number }
        progress.value = data.percentage
        currentNode.value = data.current_node
        break
      }

      default:
        /** 未识别的事件类型，记录日志 */
        console.warn(`未处理的 SSE 事件类型: ${event.event_type}`)
    }
  }

  /**
   * 发起合同审核请求
   *
   * 创建新的审核会话，建立 SSE 流式连接，
   * 实时接收审核进度和结果推送。
   *
   * @param request - 审核请求参数（合同文件标识、模式、说明）
   */
  async function startReview(request: ReviewRequest): Promise<void> {
    /** 重置所有审核状态 */
    messages.value = []
    currentNode.value = ''
    riskLevel.value = 'low'
    riskScore.value = 0
    legalComplianceScore.value = 0
    interruptPayload.value = null
    threadId.value = ''
    completedNodes.value = []
    contractData.value = null
    clauses.value = []
    essentialCheckResult.value = null
    riskClauses.value = []
    progress.value = 0
    errorMessage.value = ''
    sessionStatus.value = 'running'
    isStreaming.value = true

    /** 添加用户输入消息 */
    addMessage('user', request.description || `提交合同审核请求，模式：${request.mode}`)

    /** 建立 SSE 流式连接 */
    abortController.value = streamReview({
      request,
      onEvent: handleEvent,
      onError: (error: Error) => {
        errorMessage.value = error.message
        sessionStatus.value = 'failed'
        isStreaming.value = false
        addMessage('system', `连接错误：${error.message}`)
      },
      onComplete: () => {
        isStreaming.value = false
      },
    })
  }

  /**
   * 恢复被中断的合同审核流程
   *
   * 法务审核员或总监做出审批决策后，调用此方法恢复流程，
   * 重新建立 SSE 连接继续接收审核结果。
   *
   * @param resumeRequest - 恢复请求参数（决策、意见等）
   */
  async function resumeReview(resumeRequest: ResumeRequest): Promise<void> {
    /** 清除中断状态 */
    interruptPayload.value = null
    sessionStatus.value = 'running'
    isStreaming.value = true

    /** 添加用户决策消息 */
    addMessage(
      'user',
      `法务审核决策：${resumeRequest.decision}，意见：${resumeRequest.comment}`
    )

    /** 通过 API 恢复审核，后端返回新的 SSE 流 */
    try {
      const session = await historyService.resumeReview(resumeRequest)
      threadId.value = session.thread_id

      /** 建立新的 SSE 连接继续接收后续事件 */
      abortController.value = streamReview({
        request: { file_id: session.file_id, mode: session.mode },
        onEvent: handleEvent,
        onError: (error: Error) => {
          errorMessage.value = error.message
          sessionStatus.value = 'failed'
          isStreaming.value = false
          addMessage('system', `恢复审核连接错误：${error.message}`)
        },
        onComplete: () => {
          isStreaming.value = false
        },
      })
    } catch (err: any) {
      errorMessage.value = err.message || '恢复审核失败'
      sessionStatus.value = 'failed'
      isStreaming.value = false
      addMessage('system', `恢复审核失败：${errorMessage.value}`)
    }
  }

  /**
   * 中断当前合同审核流程
   *
   * 用户手动停止正在进行的审核（如发现错误输入时），
   * 调用 AbortController 中断 SSE 连接。
   */
  function abortReview(): void {
    if (abortController.value) {
      abortController.value.abort()
      abortController.value = null
    }
    isStreaming.value = false
    sessionStatus.value = 'idle'
    addMessage('system', '用户手动中断了合同审核流程')
  }

  /**
   * 重置审核状态
   *
   * 清除所有审核相关的状态数据，回到初始状态，
   * 用于开始新一轮合同审核前的准备。
   */
  function resetReview(): void {
    if (abortController.value) {
      abortController.value.abort()
    }
    messages.value = []
    currentNode.value = ''
    riskLevel.value = 'low'
    riskScore.value = 0
    legalComplianceScore.value = 0
    interruptPayload.value = null
    threadId.value = ''
    completedNodes.value = []
    contractData.value = null
    clauses.value = []
    essentialCheckResult.value = null
    riskClauses.value = []
    progress.value = 0
    errorMessage.value = ''
    sessionStatus.value = 'idle'
    isStreaming.value = false
    abortController.value = null
  }

  /**
   * 切换思考内容折叠状态
   *
   * 点击思考消息的展开/折叠按钮时调用，
   * 切换指定消息的 thinking_collapsed 属性。
   *
   * @param messageId - 要切换折叠状态的消息 ID
   */
  function toggleThinkingCollapse(messageId: string): void {
    const message = messages.value.find((m) => m.id === messageId)
    if (message && message.role === 'thinking') {
      message.thinking_collapsed = !message.thinking_collapsed
    }
  }

  /**
   * 更新合同数据
   *
   * 当 SSE 事件推送合同 OCR 提取结果时调用，
   * 更新 contractData、clauses、essentialCheckResult 和 riskClauses。
   *
   * @param data - 合同结构化数据
   */
  function updateContractData(data: ContractData): void {
    contractData.value = data
    clauses.value = data.clauses
    essentialCheckResult.value = data.essential_check_result
    riskClauses.value = data.clauses
      .filter(c => c.is_risk_clause && c.risk_detail)
      .map(c => c.risk_detail!)
  }

  return {
    /** 响应式状态 */
    messages,
    currentNode,
    riskLevel,
    riskScore,
    legalComplianceScore,
    contractData,
    clauses,
    essentialCheckResult,
    riskClauses,
    interruptPayload,
    isStreaming,
    threadId,
    nodeSequence,
    completedNodes,
    progress,
    sessionStatus,
    errorMessage,
    /** 计算属性 */
    isInterrupted,
    messageCount,
    riskClauseCount,
    /** 方法 */
    startReview,
    resumeReview,
    handleEvent,
    abortReview,
    resetReview,
    toggleThinkingCollapse,
    addMessage,
    updateContractData,
  }
})
