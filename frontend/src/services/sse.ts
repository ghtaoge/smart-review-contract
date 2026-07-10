/**
 * @fileoverview SSE 流式客户端
 * @description 智能合同审核前端系统的 SSE（Server-Sent Events）流式通信客户端，
 *   核心函数 streamReview 使用 fetch + ReadableStream 实现流式请求，
 *   支持实时接收合同审核进度、节点状态、风险条款信息等推送事件。
 *   采用 POST 方法发起 SSE 连接（而非传统 GET），因为需要传递审核参数。
 * @author smart-review-contract 开源社区
 * @license MIT
 */

import type { ReviewRequest } from '@/types/review'
import { SSEEventType, type SSEEvent, type SSEEventData } from '@/types/sse'

/**
 * SSE 事件回调函数类型
 *
 * 当 SSE 客户端解析到新事件时调用此回调，
 * 回调参数为解析后的 SSEEvent 对象。
 */
export type SSEEventHandler = (event: SSEEvent) => void

/**
 * SSE 错误回调函数类型
 *
 * 当 SSE 连接发生错误时调用此回调，
 * 回调参数为 Error 对象。
 */
export type SSEErrorHandler = (error: Error) => void

/**
 * SSE 连接完成回调函数类型
 *
 * 当 SSE 连接正常关闭时调用此回调（后端推送 FLOW_COMPLETE 事件后）。
 */
export type SSECompleteHandler = () => void

/**
 * 流式审核连接配置
 *
 * 发起 SSE 连接时需提供的配置项，
 * 包括请求参数、事件回调函数等。
 */
export interface StreamConfig {
  /** 审核请求参数（合同文件标识、模式、说明） */
  request: ReviewRequest
  /** 事件处理回调 - 每收到一个 SSE 事件时触发 */
  onEvent: SSEEventHandler
  /** 错误处理回调 - 连接异常时触发 */
  onError: SSEErrorHandler
  /** 连接完成回调 - 合同审核流程结束时触发 */
  onComplete?: SSECompleteHandler
}

/**
 * 流式审核核心函数
 *
 * 使用 fetch API 发起 POST 请求并建立 SSE 流式连接，
 * 通过 ReadableStream 逐行解析后端推送的事件数据。
 *
 * 工作流程：
 * 1. 构造 POST 请求，携带 JWT token 和合同审核参数
 * 2. 接收响应后获取 ReadableStream 的 TextDecoder
 * 3. 逐行解析 SSE 格式数据（event: xxx \n data: xxx \n\n）
 * 4. 将解析结果转换为 SSEEvent 对象，调用回调函数
 * 5. 收到 FLOW_COMPLETE 事件后自动关闭连接
 *
 * @param config - 流式连接配置对象
 * @returns AbortController 实例，可用于手动中断连接
 *
 * @example
 * ```typescript
 * const controller = streamReview({
 *   request: { file_id: 'xxx', mode: 'normal' },
 *   onEvent: (event) => console.log('收到事件:', event),
 *   onError: (err) => console.error('连接错误:', err),
 *   onComplete: () => console.log('合同审核完成'),
 * })
 * // 手动中断连接
 * controller.abort()
 * ```
 */
export function streamReview(config: StreamConfig): AbortController {
  /** 创建 AbortController 用于手动中断请求 */
  const controller = new AbortController()

  /** 从 localStorage 获取认证 token */
  const token = localStorage.getItem('auth_token')

  /** 构造请求头，包含认证和内容类型信息 */
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    'Accept': 'text/event-stream',
  }
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }

  /** 发起 fetch POST 请求 */
  fetch('/api/stream/contract-review', {
    method: 'POST',
    headers,
    body: JSON.stringify(config.request),
    signal: controller.signal,
  })
    .then(async (response) => {
      /** 检查响应状态 */
      if (!response.ok) {
        const errorText = await response.text()
        throw new Error(`SSE 连接失败，状态码 ${response.status}: ${errorText}`)
      }

      /** 获取 ReadableStream 并创建 TextDecoder */
      const reader = response.body?.getReader()
      if (!reader) {
        throw new Error('响应流不可读，无法建立 SSE 连接')
      }

      const decoder = new TextDecoder('utf-8')
      /** SSE 数据缓冲区，用于拼接不完整的行 */
      let buffer = ''
      /** 当前 SSE 事件类型（从 event: 行解析） */
      let currentEventType = ''
      /** 当前 SSE 事件数据（从 data: 行解析） */
      let currentEventData = ''

      /** 逐块读取流数据 */
      while (true) {
        const { done, value } = await reader.read()
        if (done) {
          /** 流结束，处理缓冲区中剩余数据 */
          if (buffer.trim()) {
            processSSELine(buffer, currentEventType, currentEventData, config)
          }
          break
        }

        /** 将二进制块解码为文本并追加到缓冲区 */
        buffer += decoder.decode(value, { stream: true })

        /** 按换行符拆分缓冲区内容，逐行处理 */
        const lines = buffer.split('\n')
        /** 最后一行可能不完整（未以换行符结束），保留在缓冲区 */
        buffer = lines.pop() || ''

        for (const line of lines) {
          /** SSE 规范：空行表示事件边界（一个完整事件的结束标记） */
          if (line.trim() === '') {
            if (currentEventType && currentEventData) {
              /** 解析完整事件并调用回调 */
              const event = parseSSEEvent(currentEventType, currentEventData)
              config.onEvent(event)

              /** 收到流程完成事件，关闭读取循环 */
              if (event.event_type === SSEEventType.FLOW_COMPLETE) {
                config.onComplete?.()
                reader.cancel()
                return
              }
            }
            /** 重置事件解析状态 */
            currentEventType = ''
            currentEventData = ''
            continue
          }

          /** 解析 event: 行 */
          if (line.startsWith('event:')) {
            currentEventType = line.slice(6).trim()
          }
          /** 解析 data: 行 */
          else if (line.startsWith('data:')) {
            currentEventData = line.slice(5).trim()
          }
          /** 忽略其他 SSE 字段（id:、retry: 等） */
        }
      }

      /** 流正常结束但未收到 FLOW_COMPLETE 事件 */
      config.onComplete?.()
    })
    .catch((error) => {
      /** AbortController 中断不视为错误 */
      if (error.name === 'AbortError') {
        return
      }
      config.onError(error)
    })

  /** 返回 AbortController，允许外部手动中断连接 */
  return controller
}

/**
 * SSE 行处理函数
 *
 * 处理缓冲区中最后可能残留的不完整事件数据。
 *
 * @param line - 残留行内容
 * @param eventType - 已记录的事件类型
 * @param eventData - 已记录的事件数据
 * @param config - 流式连接配置
 */
function processSSELine(
  line: string,
  eventType: string,
  eventData: string,
  config: StreamConfig
): void {
  if (line.startsWith('event:')) {
    eventType = line.slice(6).trim()
  } else if (line.startsWith('data:')) {
    eventData = line.slice(5).trim()
  }
  if (eventType && eventData) {
    const event = parseSSEEvent(eventType, eventData)
    config.onEvent(event)
  }
}

/**
 * SSE 事件解析函数
 *
 * 将 SSE 原始文本格式转换为结构化的 SSEEvent 对象。
 * event: 行提供事件类型，data: 行提供 JSON 格式的事件数据。
 *
 * @param eventType - SSE event 字段值
 * @param eventData - SSE data 字段值（JSON 字符串）
 * @returns 解析后的 SSEEvent 对象
 */
function parseSSEEvent(eventType: string, eventData: string): SSEEvent {
  /** 将事件类型字符串映射为 SSEEventType 枚举值 */
  const type = eventType as SSEEventType

  /** 解析 JSON 数据体，解析失败时返回空对象 */
  let data: SSEEventData
  try {
    data = JSON.parse(eventData)
  } catch {
    console.warn(`SSE 事件数据 JSON 解析失败，原始数据: ${eventData}`)
    data = {} as SSEEventData
  }

  return {
    event_type: type,
    data,
    timestamp: new Date().toISOString(),
  }
}
