<!--
  @fileoverview 法务审批决策对话框组件
  @description 当合同审核流程因风险检测需要法务审核或法务总监审批时弹出此对话框，
    展示风险信息详情、法律合规评分、合规性标记，提供通过/拒绝/补充信息三种决策按钮，
    以及审核意见输入框，用户做出决策后恢复审核流程。
  @author smart-review-contract 开源社区
  @license MIT
-->
<template>
  <!-- 决策对话框遮罩层 -->
  <div v-if="visible" class="decision-overlay" @click.self="onCancel">
    <!-- 对话框主体 -->
    <div class="decision-dialog card">
      <!-- 对话框标题 -->
      <div class="dialog-header">
        <h3 class="dialog-title">法务审批决策</h3>
        <!-- 风险等级标签 -->
        <span :class="['risk-badge', `risk-${interruptPayload?.risk_info?.risk_level || 'low'}`]">
          {{ riskLevelLabel }}
        </span>
      </div>

      <!-- 中断原因说明 -->
      <div class="reason-section" v-if="interruptPayload?.reason">
        <div class="section-label">审批原因</div>
        <p class="reason-text">{{ interruptPayload.reason }}</p>
      </div>

      <!-- 风险评分展示 -->
      <div class="risk-score-section" v-if="interruptPayload?.risk_info">
        <div class="risk-score-display">
          <span :class="['risk-score-number', `risk-${interruptPayload.risk_info.risk_level}`]">
            {{ interruptPayload.risk_info.risk_score }}
          </span>
          <span class="risk-score-unit">/ 100</span>
        </div>
        <!-- 风险详情摘要 -->
        <p class="risk-summary">{{ interruptPayload.risk_info.summary }}</p>
      </div>

      <!-- 合规性标记列表 -->
      <div class="compliance-section" v-if="interruptPayload?.risk_info?.compliance_tags?.length">
        <div class="section-label">法律合规检查结果</div>
        <ul class="compliance-list">
          <li
            v-for="tag in interruptPayload.risk_info.compliance_tags"
            :key="tag.dimension"
            :class="['compliance-item', tag.passed ? 'passed' : 'failed']"
          >
            <span :class="['compliance-icon', tag.passed ? 'icon-pass' : 'icon-fail']">
              {{ tag.passed ? '&#10003;' : '&#10007;' }}
            </span>
            <span class="compliance-dimension">{{ tag.dimension }}</span>
            <span v-if="!tag.passed && tag.reason" class="compliance-reason">{{ tag.reason }}</span>
          </li>
        </ul>
      </div>

      <!-- 审核意见输入区 -->
      <div class="comment-section">
        <div class="section-label">审批意见</div>
        <textarea
          v-model="comment"
          class="comment-input"
          placeholder="请输入法务审批意见..."
          rows="3"
          :aria-label="审批意见输入框"
        ></textarea>
      </div>

      <!-- 补充信息输入区（仅 supplement 决策时显示） -->
      <div v-if="selectedDecision === 'supplement'" class="supplement-section">
        <div class="section-label">补充信息</div>
        <textarea
          v-model="supplementData"
          class="supplement-input"
          placeholder="请输入补充信息内容..."
          rows="2"
          :aria-label="补充信息输入框"
        ></textarea>
      </div>

      <!-- 决策按钮区域 -->
      <div class="decision-actions">
        <!-- 通过按钮 -->
        <button
          :class="['decision-btn', 'btn-approve', { active: selectedDecision === 'approve' }]"
          @click="selectDecision('approve')"
        >
          &#10003; 通过审批
        </button>
        <!-- 拒绝按钮 -->
        <button
          :class="['decision-btn', 'btn-reject', { active: selectedDecision === 'reject' }]"
          @click="selectDecision('reject')"
        >
          &#10007; 拒绝审批
        </button>
        <!-- 补充信息按钮 -->
        <button
          :class="['decision-btn', 'btn-supplement', { active: selectedDecision === 'supplement' }]"
          @click="selectDecision('supplement')"
        >
          &#9998; 补充信息
        </button>
      </div>

      <!-- 确认提交按钮 -->
      <div class="submit-section">
        <button
          class="btn-primary submit-btn"
          :disabled="!canSubmit"
          @click="onSubmit"
        >
          确认提交
        </button>
        <button class="cancel-btn" @click="onCancel">取消</button>
      </div>

      <!-- 可选决策提示 -->
      <div class="decision-options" v-if="interruptPayload?.options?.length">
        <div class="section-label">可选决策说明</div>
        <ul class="options-list">
          <li v-for="option in interruptPayload.options" :key="option.value" class="option-item">
            <span class="option-label">{{ option.label }}</span>
            <span class="option-desc">{{ option.description }}</span>
          </li>
        </ul>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
/**
 * 法务审批决策对话框组件逻辑
 *
 * - 接收 interruptPayload 作为风险信息数据源
 * - 提供三种决策选择：approve（通过审批）/reject（拒绝审批）/supplement（补充信息）
 * - 审批意见为必填项，补充信息仅 supplement 决策时需要
 * - 用户确认提交后通过 emit 通知父组件恢复审核流程
 */

import { ref, computed } from 'vue'
import type { InterruptPayload } from '@/types/sse'

/**
 * 组件属性定义
 *
 * visible: 控制对话框显示/隐藏
 * interruptPayload: 中断事件载荷数据（包含风险信息和决策选项）
 */
const props = defineProps<{
  visible: boolean
  interruptPayload: InterruptPayload | null
}>()

/**
 * 组件事件定义
 *
 * - submit: 用户确认提交决策时触发，参数为决策类型、意见和补充数据
 * - cancel: 用户取消对话框时触发
 */
const emit = defineEmits<{
  (e: 'submit', decision: 'approve' | 'reject' | 'supplement', comment: string, supplementData?: string): void
  (e: 'cancel'): void
}>()

/** 当前选中的决策类型 */
const selectedDecision = ref<'approve' | 'reject' | 'supplement' | null>(null)

/** 审批意见文本 */
const comment = ref<string>('')

/** 补充信息文本（仅 supplement 决策时使用） */
const supplementData = ref<string>('')

/**
 * 是否可以提交决策的计算属性
 *
 * 提交条件：已选择决策类型 + 已填写审批意见
 * supplement 决策时还需要填写补充信息
 */
const canSubmit = computed(() => {
  if (!selectedDecision.value) return false
  if (!comment.value.trim()) return false
  if (selectedDecision.value === 'supplement' && !supplementData.value.trim()) return false
  return true
})

/**
 * 风险等级中文标签映射
 */
const riskLevelLabel = computed(() => {
  const level = props.interruptPayload?.risk_info?.risk_level || 'low'
  const labels: Record<string, string> = {
    low: '低风险',
    medium: '中风险',
    high: '高风险',
    critical: '严重风险',
  }
  return labels[level] || '未知'
})

/**
 * 选择决策类型
 *
 * @param decision - 决策类型：approve/reject/supplement
 */
function selectDecision(decision: 'approve' | 'reject' | 'supplement'): void {
  selectedDecision.value = decision
}

/**
 * 确认提交决策
 *
 * 验证必填字段后通过 emit 通知父组件。
 */
function onSubmit(): void {
  if (!canSubmit.value || !selectedDecision.value) return

  emit(
    'submit',
    selectedDecision.value,
    comment.value.trim(),
    selectedDecision.value === 'supplement' ? supplementData.value.trim() : undefined
  )

  /** 重置表单状态 */
  selectedDecision.value = null
  comment.value = ''
  supplementData.value = ''
}

/**
 * 取消对话框
 *
 * 通过 emit 通知父组件关闭对话框，不做任何决策。
 */
function onCancel(): void {
  emit('cancel')
}
</script>

<style scoped>
/* 对话框遮罩层 */
.decision-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background-color: rgba(0, 0, 0, 0.7);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
}

/* 对话框主体 */
.decision-dialog {
  width: 600px;
  max-height: 80vh;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: var(--spacing-md);
  box-shadow: var(--shadow-modal);
}

/* 对话框标题行 */
.dialog-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.dialog-title {
  font-size: var(--font-size-xl);
  font-weight: 600;
  color: var(--color-text-primary);
  margin: 0;
}

/* 风险等级徽章 */
.risk-badge {
  font-size: var(--font-size-sm);
  padding: var(--spacing-xs) var(--spacing-md);
  border-radius: var(--radius-md);
  font-weight: 600;
}

.risk-low { color: var(--color-risk-low); background-color: rgba(46, 204, 113, 0.2); }
.risk-medium { color: var(--color-risk-medium); background-color: rgba(243, 156, 18, 0.2); }
.risk-high { color: var(--color-risk-high); background-color: rgba(231, 76, 60, 0.2); }
.risk-critical { color: var(--color-risk-critical); background-color: rgba(192, 57, 43, 0.3); }

/* 中断原因区域 */
.reason-section {
  padding: var(--spacing-sm);
  background-color: var(--color-bg-tertiary);
  border-radius: var(--radius-md);
}

.reason-text {
  color: var(--color-text-primary);
  font-size: var(--font-size-base);
  line-height: 1.6;
}

/* 风险评分展示 */
.risk-score-section {
  display: flex;
  align-items: center;
  gap: var(--spacing-md);
  padding: var(--spacing-sm);
}

.risk-score-display {
  display: flex;
  align-items: baseline;
  gap: 4px;
}

.risk-score-number {
  font-size: 36px;
  font-weight: 700;
}

.risk-low .risk-score-number { color: var(--color-risk-low); }
.risk-medium .risk-score-number { color: var(--color-risk-medium); }
.risk-high .risk-score-number { color: var(--color-risk-high); }
.risk-critical .risk-score-number { color: var(--color-risk-critical); }

.risk-score-unit {
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
}

.risk-summary {
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
  line-height: 1.6;
}

/* 合规检查列表 */
.compliance-section {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-xs);
}

.compliance-list {
  list-style: none;
  padding: 0;
  margin: 0;
}

.compliance-item {
  display: flex;
  align-items: center;
  gap: var(--spacing-sm);
  padding: var(--spacing-xs) var(--spacing-sm);
  font-size: var(--font-size-sm);
}

.compliance-item.passed { color: var(--color-success); }
.compliance-item.failed { color: var(--color-error); background-color: rgba(231, 76, 60, 0.1); }

.compliance-icon { width: 20px; text-align: center; }
.compliance-dimension { flex: 1; }
.compliance-reason { color: var(--color-error); opacity: 0.8; }

/* 审核意见输入区 */
.comment-section {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-xs);
}

.comment-input {
  resize: vertical;
  min-height: 60px;
}

/* 补充信息输入区 */
.supplement-section {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-xs);
}

.supplement-input {
  resize: vertical;
  min-height: 40px;
}

/* 决策按钮区域 */
.decision-actions {
  display: flex;
  gap: var(--spacing-sm);
}

.decision-btn {
  flex: 1;
  padding: var(--spacing-sm) var(--spacing-md);
  border-radius: var(--radius-md);
  font-size: var(--font-size-base);
  font-weight: 500;
  transition: all var(--transition-fast);
}

.btn-approve {
  background-color: var(--color-bg-tertiary);
  color: var(--color-success);
  border-color: var(--color-success);
}

.btn-approve:hover, .btn-approve.active {
  background-color: var(--color-success);
  color: #ffffff;
}

.btn-reject {
  background-color: var(--color-bg-tertiary);
  color: var(--color-error);
  border-color: var(--color-error);
}

.btn-reject:hover, .btn-reject.active {
  background-color: var(--color-error);
  color: #ffffff;
}

.btn-supplement {
  background-color: var(--color-bg-tertiary);
  color: var(--color-info);
  border-color: var(--color-info);
}

.btn-supplement:hover, .btn-supplement.active {
  background-color: var(--color-info);
  color: #ffffff;
}

/* 提交与取消按钮 */
.submit-section {
  display: flex;
  gap: var(--spacing-sm);
  justify-content: flex-end;
}

.submit-btn {
  min-width: 120px;
}

.submit-btn:disabled {
  opacity: 0.5;
}

.cancel-btn {
  background-color: var(--color-bg-tertiary);
  color: var(--color-text-secondary);
}

/* 决策选项说明 */
.decision-options {
  padding: var(--spacing-sm);
  background-color: var(--color-bg-tertiary);
  border-radius: var(--radius-md);
}

.options-list {
  list-style: none;
  padding: 0;
  margin: 0;
}

.option-item {
  display: flex;
  align-items: center;
  gap: var(--spacing-sm);
  padding: var(--spacing-xs) 0;
  font-size: var(--font-size-sm);
}

.option-label {
  font-weight: 600;
  color: var(--color-text-primary);
}

.option-desc {
  color: var(--color-text-secondary);
}

/* 分区标签 */
.section-label {
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
  font-weight: 500;
  margin-bottom: var(--spacing-xs);
}
</style>
