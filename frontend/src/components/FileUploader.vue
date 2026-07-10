<!--
  @fileoverview 合同文件上传组件
  @description 合同审核对话界面中的文件拖拽上传组件，
    支持拖拽上传和点击选择两种交互方式，
    展示已上传合同文件列表及上传进度，上传成功后返回 file_id 供审核请求使用。
    支持合同 PDF 和图片格式文件。
  @author smart-review-contract 开源社区
  @license MIT
-->
<template>
  <!-- 文件上传区域容器 -->
  <div class="file-uploader">
    <!-- 拖拽上传区域 -->
    <div
      :class="['upload-area', { 'drag-over': isDragOver }]"
      @dragover.prevent="onDragOver"
      @dragleave.prevent="onDragLeave"
      @drop.prevent="onDrop"
      @click="triggerFileInput"
      role="button"
      tabindex="0"
      aria-label="点击或拖拽合同文件至此上传"
    >
      <!-- 拖拽状态图标与提示 -->
      <div class="upload-icon">
        <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
          <polyline points="17 8 12 3 7 8" />
          <line x1="12" y1="3" x2="12" y2="15" />
        </svg>
      </div>
      <p class="upload-text">点击或拖拽合同文件至此区域上传</p>
      <p class="upload-hint">支持 PDF、PNG、JPG 格式，最大 20MB</p>
    </div>

    <!-- 隐藏的文件选择输入框 -->
    <input
      ref="fileInput"
      type="file"
      accept=".pdf,.png,.jpg,.jpeg"
      class="file-input-hidden"
      @change="onFileSelected"
      aria-hidden="true"
    />

    <!-- 上传进度展示 -->
    <div v-if="uploadProgress > 0 && uploadProgress < 100" class="upload-progress">
      <div class="progress-bar-container">
        <div
          class="progress-bar-fill"
          :style="{ width: `${uploadProgress}%` }"
        ></div>
      </div>
      <span class="progress-text">上传中 {{ uploadProgress }}%</span>
    </div>

    <!-- 已上传合同文件列表 -->
    <div v-if="uploadedFiles.length > 0" class="uploaded-files">
      <div class="files-header">
        <span class="files-title">已上传合同文件</span>
      </div>
      <ul class="files-list">
        <li v-for="file in uploadedFiles" :key="file.file_id" class="file-item">
          <!-- 文件图标 -->
          <span class="file-icon">{{ getFileIcon(file.mime_type) }}</span>
          <!-- 文件名 -->
          <span class="file-name text-ellipsis">{{ file.original_name }}</span>
          <!-- 文件大小 -->
          <span class="file-size">{{ formatFileSize(file.file_size) }}</span>
          <!-- 删除按钮 -->
          <button class="file-delete" @click="removeFile(file.file_id)" aria-label="删除文件">
            &#10007;
          </button>
        </li>
      </ul>
    </div>

    <!-- 上传错误提示 -->
    <div v-if="uploadError" class="upload-error">
      <span class="error-icon">&#9888;</span>
      {{ uploadError }}
    </div>
  </div>
</template>

<script setup lang="ts">
/**
 * 合同文件上传组件逻辑
 *
 * - 支持拖拽上传和点击选择两种交互方式
 * - 使用 uploadFile 服务进行文件上传，追踪进度
 * - 上传成功后通过 emit 通知父组件 file_id
 * - 维护已上传文件列表，支持删除操作
 * - 合同 PDF 文件最大支持 20MB
 */

import { ref } from 'vue'
import { uploadFile, type UploadResponse } from '@/services/file-upload'

/** 拖拽悬浮状态标记 */
const isDragOver = ref<boolean>(false)

/** 上传进度百分比（0-100） */
const uploadProgress = ref<number>(0)

/** 已上传合同文件列表 */
const uploadedFiles = ref<UploadResponse[]>([])

/** 上传错误信息 */
const uploadError = ref<string>('')

/** 隐藏的文件选择 input DOM 引用 */
const fileInput = ref<HTMLInputElement | null>(null)

/**
 * 组件事件定义
 *
 * - file-uploaded：合同文件上传成功时触发，参数为 file_id
 * - file-removed：合同文件被删除时触发，参数为被删除的 file_id
 */
const emit = defineEmits<{
  (e: 'file-uploaded', fileId: string): void
  (e: 'file-removed', fileId: string): void
}>()

/**
 * 触发隐藏的文件选择输入框
 *
 * 点击上传区域时调用，打开浏览器文件选择对话框。
 */
function triggerFileInput(): void {
  if (fileInput.value) {
    fileInput.value.click()
  }
}

/**
 * 文件选择事件处理
 *
 * 用户通过文件选择对话框选中合同文件后触发，
 * 调用上传服务处理文件上传。
 */
function onFileSelected(event: Event): void {
  const target = event.target as HTMLInputElement
  if (target.files && target.files.length > 0) {
    handleFileUpload(target.files[0])
  }
  /** 重置 input 值，允许重复选择同一文件 */
  target.value = ''
}

/**
 * 拖拽悬浮事件处理
 */
function onDragOver(): void {
  isDragOver.value = true
}

/**
 * 拖拽离开事件处理
 */
function onDragLeave(): void {
  isDragOver.value = false
}

/**
 * 拖拽放下事件处理
 *
 * 从拖拽事件中提取合同文件对象并调用上传服务。
 */
function onDrop(event: DragEvent): void {
  isDragOver.value = false
  if (event.dataTransfer?.files && event.dataTransfer.files.length > 0) {
    handleFileUpload(event.dataTransfer.files[0])
  }
}

/**
 * 合同文件上传处理函数
 *
 * 执行文件上传流程：验证文件大小 -> 调用上传服务 -> 处理结果。
 * 合同 PDF 文件最大支持 20MB。
 *
 * @param file - 待上传的合同文件对象
 */
async function handleFileUpload(file: File): void {
  /** 文件大小验证（最大 20MB，合同文件通常较大） */
  const maxSize = 20 * 1024 * 1024
  if (file.size > maxSize) {
    uploadError.value = `文件 ${file.name} 超过 20MB 大小限制`
    return
  }

  /** 清除之前的错误信息 */
  uploadError.value = ''
  uploadProgress.value = 0

  try {
    /** 调用上传服务，追踪进度 */
    const result = await uploadFile(file, (percentage: number) => {
      uploadProgress.value = percentage
    })

    /** 上传成功：将文件信息添加到列表 */
    uploadedFiles.value.push(result)
    uploadProgress.value = 100

    /** 通过 emit 通知父组件新的 file_id */
    emit('file-uploaded', result.file_id)
  } catch (err: any) {
    /** 上传失败：记录错误信息 */
    uploadError.value = err.message || '合同文件上传失败，请重试'
    uploadProgress.value = 0
  }
}

/**
 * 删除已上传合同文件
 *
 * 从列表中移除指定文件并通知父组件。
 *
 * @param fileId - 要删除的文件标识
 */
function removeFile(fileId: string): void {
  const index = uploadedFiles.value.findIndex((f) => f.file_id === fileId)
  if (index !== -1) {
    uploadedFiles.value.splice(index, 1)
    emit('file-removed', fileId)
  }
}

/**
 * 根据 MIME 类型获取文件图标字符
 *
 * @param mimeType - 文件 MIME 类型
 * @returns 图标字符
 */
function getFileIcon(mimeType: string): string {
  if (mimeType.includes('pdf')) return '&#128196;'
  if (mimeType.includes('image')) return '&#128247;'
  return '&#128196;'
}

/**
 * 格式化文件大小为人类可读字符串
 *
 * @param bytes - 文件大小（字节）
 * @returns 格式化后的字符串（如 "2.5 MB"）
 */
function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}
</script>

<style scoped>
/* 文件上传器容器 */
.file-uploader {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-md);
}

/* 拖拽上传区域 */
.upload-area {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: var(--spacing-lg);
  border: 2px dashed var(--color-border);
  border-radius: var(--radius-lg);
  background-color: var(--color-bg-secondary);
  cursor: pointer;
  transition: all var(--transition-fast);
  min-height: 120px;
}

.upload-area:hover {
  border-color: var(--color-info);
  background-color: var(--color-bg-hover);
}

.upload-area.drag-over {
  border-color: var(--color-info);
  background-color: rgba(93, 173, 226, 0.1);
}

/* 上传图标 */
.upload-icon {
  color: var(--color-text-muted);
  margin-bottom: var(--spacing-sm);
}

.upload-area:hover .upload-icon {
  color: var(--color-info);
}

/* 上传文字 */
.upload-text {
  font-size: var(--font-size-base);
  color: var(--color-text-primary);
  margin-bottom: var(--spacing-xs);
}

.upload-hint {
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
}

/* 隐藏的文件输入框 */
.file-input-hidden {
  display: none;
}

/* 上传进度 */
.upload-progress {
  display: flex;
  align-items: center;
  gap: var(--spacing-sm);
}

.progress-bar-container {
  flex: 1;
  height: 4px;
  background-color: var(--color-bg-tertiary);
  border-radius: var(--radius-sm);
  overflow: hidden;
}

.progress-bar-fill {
  height: 100%;
  background-color: var(--color-info);
  transition: width var(--transition-fast);
}

.progress-text {
  font-size: var(--font-size-sm);
  color: var(--color-info);
}

/* 已上传文件列表 */
.uploaded-files {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-xs);
}

.files-header {
  display: flex;
  align-items: center;
}

.files-title {
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
  font-weight: 500;
}

.files-list {
  list-style: none;
  padding: 0;
  margin: 0;
}

/* 单个文件条目 */
.file-item {
  display: flex;
  align-items: center;
  gap: var(--spacing-sm);
  padding: var(--spacing-xs) var(--spacing-sm);
  background-color: var(--color-bg-secondary);
  border-radius: var(--radius-sm);
  border: 1px solid var(--color-border);
}

.file-icon {
  font-size: 16px;
}

.file-name {
  flex: 1;
  color: var(--color-text-primary);
}

.file-size {
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
}

/* 删除按钮 */
.file-delete {
  background: transparent;
  border: none;
  color: var(--color-text-muted);
  font-size: 14px;
  padding: 4px;
  cursor: pointer;
  line-height: 1;
}

.file-delete:hover {
  color: var(--color-error);
}

/* 上传错误提示 */
.upload-error {
  display: flex;
  align-items: center;
  gap: var(--spacing-sm);
  padding: var(--spacing-sm);
  background-color: rgba(231, 76, 60, 0.1);
  border: 1px solid var(--color-error);
  border-radius: var(--radius-md);
  color: var(--color-error);
  font-size: var(--font-size-sm);
}

.error-icon {
  font-size: 16px;
}
</style>
