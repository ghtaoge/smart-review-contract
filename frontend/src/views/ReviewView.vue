<!--
  @fileoverview 合同审核主页面
  @description 智能合同审核系统的核心交互页面，采用三栏布局：
    左栏：合同信息卡片 + 文件上传组件 + 审核请求输入框
    中栏：消息列表组件（实时展示审核进度与 AI 输出）
    右栏：进度面板 + 风险与合规面板
    当审核流程被中断时弹出法务审批决策对话框。
  @author smart-review-contract 开源社区
  @license MIT
-->
<template>
  <!-- 页面容器：三栏布局 -->
  <div class="review-page">
    <!-- ===== 左栏：合同信息与文件上传 ===== -->
    <aside class="review-sidebar">
      <!-- 文件上传组件 -->
      <FileUploader
        @file-uploaded="onFileUploaded"
        @file-removed="onFileRemoved"
      />

      <!-- 合同信息卡片（OCR 提取结果后展示） -->
      <ContractCard
        v-if="contractData"
        :contract="contractData"
      />

      <!-- 审核参数区域 -->
      <div class="review-params">
        <!-- 审核模式选择 -->
        <div class="param-group">
          <label class="param-label">审核模式</label>
          <div class="mode-selector">
            <!-- 标准审核按钮 -->
            <button
              :class="['mode-btn', { active: reviewMode === 'normal' }]"
              @click="reviewMode = 'normal'"
            >
              标准审核
            </button>
            <!-- 严格审核按钮（增加法律合规与盖章检查节点） -->
            <button
              :class="['mode-btn', { active: reviewMode === 'strict' }]"
              @click="reviewMode = 'strict'"
            >
              严格审核
            </button>
          </div>
        </div>

        <!-- 补充说明输入 -->
        <div class="param-group">
          <label class="param-label">补充说明</label>
          <textarea
            v-model="description"
            class="description-input"
            placeholder="可选：提供合同类型、行业背景等额外审核上下文..."
            rows="2"
          ></textarea>
        </div>
      </div>

      <!-- 开始审核按钮 -->
      <button
        class="btn-primary start-btn"
        :disabled="!canStartReview"
        @click="onStartReview"
      >
        {{ isStreaming ? '审核进行中...' : '开始审核' }}
      </button>

      <!-- 中断审核按钮（审核进行中时显示） -->
      <button
        v-if="isStreaming"
        class="btn-danger abort-btn"
        @click="onAbortReview"
      >
        中断审核
      </button>

      <!-- 重新开始按钮（审核完成或失败时显示） -->
      <button
        v-if="sessionStatus === 'completed' || sessionStatus === 'failed'"
        class="start-btn"
        @click="onResetReview"
      >
        重新审核
      </button>

      <!-- 已上传文件的 file_id 列表展示 -->
      <div v-if="uploadedFileIds.length > 0" class="file-ids-section">
        <div class="param-label">待审核合同文件</div>
        <ul class="file-ids-list">
          <li v-for="fid in uploadedFileIds" :key="fid" class="file-id-item text-mono">
            {{ fid }}
          </li>
        </ul>
      </div>
    </aside>

    <!-- ===== 中栏：消息列表 ===== -->
    <main class="review-main">
      <!-- 消息列表组件 -->
      <MessageList />
    </main>

    <!-- ===== 右栏：进度与风险面板 ===== -->
    <aside class="review-panels">
      <!-- 进度面板 -->
      <ProgressPanel />

      <!-- 风险与合规面板 -->
      <RiskPanel />
    </aside>

    <!-- ===== 法务审批决策对话框 ===== -->
    <ReviewDecision
      :visible="isInterrupted"
      :interruptPayload="interruptPayload"
      @submit="onDecisionSubmit"
      @cancel="onDecisionCancel"
    />
  </div>
</template>

<script setup lang="ts">
/**
 * 合同审核主页面逻辑
 *
 * - 管理合同审核请求的完整生命周期：文件选择 -> 参数配置 -> 发起审核 -> 接收结果
 * - 协调三个子组件的数据流：FileUploader -> ContractCard -> MessageList -> ProgressPanel/RiskPanel
 * - 处理法务审批中断：弹出 ReviewDecision 对话框，恢复审核流程
 * - 所有审核状态通过 review store 统一管理
 */

import { ref, computed } from 'vue'
import { useReviewStore } from '@/stores/review'
import type { ContractData } from '@/types/contract'
import MessageList from '@/components/MessageList.vue'
import ProgressPanel from '@/components/ProgressPanel.vue'
import RiskPanel from '@/components/RiskPanel.vue'
import FileUploader from '@/components/FileUploader.vue'
import ContractCard from '@/components/ContractCard.vue'
import ReviewDecision from '@/components/ReviewDecision.vue'

/** 审核流 Store 实例 */
const reviewStore = useReviewStore()

/** 当前选择的审核模式 */
const reviewMode = ref<'normal' | 'strict'>('normal')

/** 补充说明文本 */
const description = ref<string>('')

/** 已上传文件的 file_id 列表 */
const uploadedFileIds = ref<string[]>([])

/** 合同结构化数据（从 Store 获取） */
const contractData = computed<ContractData | null>(() => reviewStore.contractData)

/** SSE 流式连接是否活跃 */
const isStreaming = computed(() => reviewStore.isStreaming)

/** 审核会话状态 */
const sessionStatus = computed(() => reviewStore.sessionStatus)

/** 是否处于人工干预状态 */
const isInterrupted = computed(() => reviewStore.isInterrupted)

/** 中断载荷数据 */
const interruptPayload = computed(() => reviewStore.interruptPayload)

/**
 * 是否可以开始审核的计算属性
 *
 * 条件：至少上传了一个合同文件 + 当前不在审核流程中
 */
const canStartReview = computed(() => {
  return uploadedFileIds.value.length > 0 && !isStreaming.value && !isInterrupted.value
})

/**
 * 文件上传成功回调
 *
 * 将新的 file_id 添加到列表中。
 *
 * @param fileId - 上传成功返回的合同文件标识
 */
function onFileUploaded(fileId: string): void {
  uploadedFileIds.value.push(fileId)
}

/**
 * 文件删除回调
 *
 * 从列表中移除指定的 file_id。
 *
 * @param fileId - 被删除的合同文件标识
 */
function onFileRemoved(fileId: string): void {
  const index = uploadedFileIds.value.indexOf(fileId)
  if (index !== -1) {
    uploadedFileIds.value.splice(index, 1)
  }
}

/**
 * 开始审核按钮处理
 *
 * 使用第一个上传的合同文件 ID 和当前配置发起审核请求。
 */
function onStartReview(): void {
  if (!canStartReview.value) return

  reviewStore.startReview({
    file_id: uploadedFileIds.value[0],
    mode: reviewMode.value,
    description: description.value.trim() || undefined,
  })
}

/**
 * 中断审核按钮处理
 *
 * 手动停止正在进行的合同审核流程。
 */
function onAbortReview(): void {
  reviewStore.abortReview()
}

/**
 * 重新审核按钮处理
 *
 * 重置审核状态，允许用户开始新一轮合同审核。
 */
function onResetReview(): void {
  reviewStore.resetReview()
}

/**
 * 法务审批决策提交回调
 *
 * 法务审核员或总监在决策对话框中做出选择后调用，
 * 通过 review store 恢复审核流程。
 *
 * @param decision - 审批决策类型
 * @param comment - 审批意见
 * @param supplementData - 补充信息（仅 supplement 决策）
 */
function onDecisionSubmit(
  decision: 'approve' | 'reject' | 'supplement',
  comment: string,
  supplementData?: string
): void {
  if (!interruptPayload.value) return

  reviewStore.resumeReview({
    thread_id: interruptPayload.value.thread_id,
    decision,
    comment,
    supplement_data: supplementData,
  })
}

/**
 * 决策对话框取消回调
 *
 * 法务人员关闭对话框但未做出决策，保持中断状态。
 */
function onDecisionCancel(): void {
  /** 不做任何操作，保持中断状态等待法务人员再次操作 */
  console.info('用户取消了法务审批决策对话框')
}
</script>

<style scoped>
/* 审核页面：三栏布局 */
.review-page {
  display: grid;
  grid-template-columns: 280px 1fr 300px;
  grid-template-rows: 1fr;
  gap: var(--spacing-md);
  height: 100vh;
  padding: var(--spacing-md);
  background-color: var(--color-bg-primary);
}

/* ===== 左栏：侧边栏 ===== */
.review-sidebar {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-md);
  padding: var(--spacing-md);
  background-color: var(--color-bg-sidebar);
  border-radius: var(--radius-lg);
  overflow-y: auto;
}

/* 审核参数区域 */
.review-params {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-md);
}

/* 参数组 */
.param-group {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-xs);
}

/* 参数标签 */
.param-label {
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
  font-weight: 500;
}

/* 模式选择器 */
.mode-selector {
  display: flex;
  gap: var(--spacing-sm);
}

/* 模式按钮 */
.mode-btn {
  flex: 1;
  padding: var(--spacing-sm);
  border-radius: var(--radius-md);
  background-color: var(--color-bg-tertiary);
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
}

.mode-btn.active {
  background-color: var(--color-info);
  color: #ffffff;
  border-color: var(--color-info);
}

/* 补充说明输入 */
.description-input {
  resize: vertical;
  min-height: 40px;
}

/* 开始审核按钮 */
.start-btn {
  width: 100%;
  padding: var(--spacing-md);
  font-size: var(--font-size-lg);
  font-weight: 600;
}

.start-btn:disabled {
  opacity: 0.5;
}

/* 中断审核按钮 */
.abort-btn {
  width: 100%;
  padding: var(--spacing-sm);
}

/* 文件 ID 列表 */
.file-ids-section {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-xs);
}

.file-ids-list {
  list-style: none;
  padding: 0;
  margin: 0;
}

.file-id-item {
  padding: var(--spacing-xs) var(--spacing-sm);
  background-color: var(--color-bg-tertiary);
  border-radius: var(--radius-sm);
  font-size: var(--font-size-sm);
  color: var(--color-info);
}

/* ===== 中栏：消息列表主区域 ===== */
.review-main {
  display: flex;
  flex-direction: column;
  background-color: var(--color-bg-secondary);
  border-radius: var(--radius-lg);
  overflow: hidden;
}

/* ===== 右栏：进度与风险面板 ===== */
.review-panels {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-md);
  padding: var(--spacing-md);
  background-color: var(--color-bg-sidebar);
  border-radius: var(--radius-lg);
  overflow-y: auto;
}
</style>
