/**
 * @fileoverview 文件上传服务
 * @description 智能合同审核前端系统的文件上传功能封装，
 *   支持合同 PDF/图片等文件的上传，返回文件唯一标识（file_id）
 *   用于后续审核请求。包含上传进度追踪与错误处理。
 * @author smart-review-contract 开源社区
 * @license MIT
 */

import axios from 'axios'
import type { AxiosProgressEvent } from 'axios'

/**
 * 文件上传响应数据
 *
 * 后端在文件成功上传后返回的数据结构，
 * 包含文件唯一标识和元信息，file_id 用于发起审核请求。
 */
export interface UploadResponse {
  /** 文件唯一标识，由后端生成，用于 ReviewRequest.file_id */
  file_id: string
  /** 文件原始名称 */
  original_name: string
  /** 文件 MIME 类型（如 application/pdf、image/png） */
  mime_type: string
  /** 文件大小（字节） */
  file_size: number
  /** 文件上传时间（ISO 8601 格式） */
  uploaded_at: string
}

/**
 * 文件上传进度回调类型
 *
 * 上传过程中定期触发，参数为 0-100 的进度百分比。
 */
export type UploadProgressCallback = (percentage: number) => void

/**
 * 文件上传核心函数
 *
 * 将用户选择的合同文件上传至后端服务器，
 * 返回文件唯一标识（file_id）用于发起审核请求。
 *
 * 工作流程：
 * 1. 构造 FormData，将文件附加到 file 字段
 * 2. 从 localStorage 获取 JWT token 注入请求头
 * 3. 使用 Axios 发起 POST 请求至 /api/upload
 * 4. 通过 onUploadProgress 回调追踪上传进度
 * 5. 返回 UploadResponse 包含 file_id
 *
 * @param file - 待上传的文件对象（File 或 Blob）
 * @param onProgress - 上传进度回调函数（可选）
 * @returns UploadResponse 包含 file_id 和文件元信息
 *
 * @example
 * ```typescript
 * const result = await uploadFile(fileObject, (pct) => {
 *   console.log(`上传进度: ${pct}%`)
 * })
 * console.log(`合同文件标识: ${result.file_id}`)
 * ```
 */
export async function uploadFile(
  file: File | Blob,
  onProgress?: UploadProgressCallback
): Promise<UploadResponse> {
  /** 从 localStorage 获取认证 token */
  const token = localStorage.getItem('auth_token')

  /** 构造 FormData，文件字段名为 file */
  const formData = new FormData()
  formData.append('file', file)

  /** 如果是 File 类型（而非 Blob），附加文件名信息 */
  if (file instanceof File) {
    formData.append('original_name', file.name)
  }

  /** 配置请求头 */
  const headers: Record<string, string> = {}
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }

  /** 发起上传请求 */
  const response = await axios.post<UploadResponse>('/api/upload', formData, {
    headers: {
      ...headers,
      /** FormData 上传需要 multipart/form-data 类型 */
      'Content-Type': 'multipart/form-data',
    },
    /** 上传超时时间（5 分钟），合同 PDF 文件可能较大 */
    timeout: 5 * 60 * 1000,
    /** 上传进度追踪回调 */
    onUploadProgress: (progressEvent: AxiosProgressEvent) => {
      if (onProgress && progressEvent.total) {
        /** 计算百分比进度（0-100） */
        const percentage = Math.round((progressEvent.loaded / progressEvent.total) * 100)
        onProgress(percentage)
      }
    },
  })

  return response.data
}

/**
 * 批量文件上传函数
 *
 * 同时上传多个合同文件，每个文件独立上传并追踪进度。
 * 使用 Promise.allSettled 确保所有上传尝试均完成（不论成功或失败），
 * 返回每个文件的上传结果或错误信息。
 *
 * @param files - 待上传的文件数组
 * @param onProgress - 总体上传进度回调（基于已完成数量计算）
 * @returns 每个文件的 PromiseSettledResult 数组
 *
 * @example
 * ```typescript
 * const results = await uploadFiles([contractPdf, appendixFile], (pct) => {
 *   console.log(`总体进度: ${pct}%`)
 * })
 * const successfulUploads = results
 *   .filter(r => r.status === 'fulfilled')
 *   .map(r => r.value as UploadResponse)
 * ```
 */
export async function uploadFiles(
  files: File[],
  onProgress?: UploadProgressCallback
): Promise<PromiseSettledResult<UploadResponse>[]> {
  const totalFiles = files.length
  let completedCount = 0

  /** 为每个文件创建上传 Promise */
  const uploadPromises = files.map((file) =>
    uploadFile(file).then((result) => {
      completedCount++
      /** 更新总体进度 */
      if (onProgress) {
        const percentage = Math.round((completedCount / totalFiles) * 100)
        onProgress(percentage)
      }
      return result
    })
  )

  /** 使用 allSettled 确保所有上传完成 */
  return Promise.allSettled(uploadPromises)
}

/**
 * 获取已上传合同的预览 URL
 *
 * 根据文件标识生成后端预览接口 URL，
 * 用于在审核界面中展示已上传的合同文件。
 *
 * @param fileId - 文件唯一标识
 * @returns 文件预览 URL
 */
export function getFilePreviewUrl(fileId: string): string {
  return `/api/upload/preview/${fileId}`
}
